"""Constrained IK rig.

Every joint is a rotation in its parent's frame with HARD anatomical limits (solver bounds, not
penalties): knees and elbows are 1-axis hinges that only flex 0..150°, hips and shoulders are
ball joints with ranges, the spine and neck have small ranges. The solver moves joint angles, so a
joint physically cannot bend the wrong way. Forward kinematics outputs the same joint positions as
model3d.Pose3, so drawing and checks are shared.

Local frames (rest = standing, arms down): x forward, y up, z toward the N side.
"""
import math
import numpy as np
from scipy.optimize import least_squares
from model import L
from model3d import torso_points, Pose3, JOINTS, IDX, surface_spheres, torso_low, unit

def Rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])

def Ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])

def Rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])

def rotvec(v):
    th = float(np.linalg.norm(v))
    if th < 1e-12:
        return np.eye(3)
    k = v / th
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K

D = math.radians
# (name, lower, upper) in degrees (sc in body heights)
PARAMS = [("px", -9, 9), ("py", -9, 9), ("pz", -9, 9), ("rx", -9, 9), ("ry", -9, 9), ("rz", -9, 9),
          ("l_flex", -15, 40), ("l_bend", -15, 15), ("l_twist", -15, 15),
          ("t_flex", -15, 35), ("t_bend", -15, 15), ("t_twist", -20, 20),
          ("n_flex", -35, 50), ("n_bend", -15, 15), ("n_turn", -50, 50), ("sc", -0.005, 0.03), ("elev", -0.01, 0.045)]
for s in "NF":
    PARAMS += [(f"h_flex{s}", -25, 130), (f"h_abd{s}", -25, 55), (f"h_rot{s}", -35, 45), (f"knee{s}", 0, 150),
               (f"dorsi{s}", -50, 40), (f"inv{s}", -10, 10),
               (f"s_flex{s}", -60, 180), (f"s_abd{s}", -20, 170), (f"s_rot{s}", -80, 90), (f"elbow{s}", 0, 148),
               (f"pron{s}", -10, 175), (f"w_flex{s}", -85, 85), (f"w_dev{s}", -20, 30)]
NAMES = [p[0] for p in PARAMS]
PI = {n: i for i, n in enumerate(NAMES)}
LINEAR = ("px", "py", "pz", "rx", "ry", "rz", "sc", "elev")       # not angles
LO = np.array([p[1] if p[0] in LINEAR else D(p[1]) for p in PARAMS], float)
HI = np.array([p[2] if p[0] in LINEAR else D(p[2]) for p in PARAMS], float)

def q_from(**kw):
    """Joint vector from degrees (and px..pz, rx..rz radians-vector, sc). Unlisted joints = 0 (rest)."""
    q = np.zeros(len(NAMES))
    for k, v in kw.items():
        q[PI[k]] = v if k in LINEAR else D(v)
    return np.clip(q, LO, HI)

def fk(q):
    g = lambda n: q[PI[n]]
    X = np.zeros((len(JOINTS), 3))
    put = lambda k, v: X.__setitem__(IDX[k], v)
    c = np.array([g("px"), g("py"), g("pz")])
    Rp = rotvec(np.array([g("rx"), g("ry"), g("rz")]))
    Rl = Rp @ Rz(-g("l_flex")) @ Rx(g("l_bend")) @ Ry(g("l_twist"))
    waist = c + Rl @ np.array([0, L["lumbar"], 0])
    Rt = Rl @ Rz(-g("t_flex")) @ Rx(g("t_bend")) @ Ry(g("t_twist"))
    neck = waist + Rt @ np.array([0, L["thor"], 0])
    put("waist", waist); put("neck", neck)
    Rh = Rt @ Rz(-g("n_flex")) @ Rx(g("n_bend")) @ Ry(g("n_turn"))
    hc = neck + Rh @ np.array([0, 0.135, 0])
    put("headC", hc); put("headF", hc + Rh @ np.array([0.065, 0, 0]))
    back = Rt @ np.array([-1.0, 0, 0])
    lift = g("elev") * (Rt @ np.array([0, 1.0, 0]))          # shoulder shrug (scapular elevation)
    frames = {"thorax": Rt, "pelvis": Rp, "head": Rh}
    for s, sg in (("N", 1), ("F", -1)):
        hip = c + Rp @ np.array([0, 0, sg * 0.05])
        Rth = Rp @ Rz(g("h_flex" + s)) @ Rx(-sg * g("h_abd" + s)) @ Ry(-sg * g("h_rot" + s))
        knee = hip + Rth @ np.array([0, -L["thigh"], 0])
        Rsh = Rth @ Rz(-g("knee" + s))
        ankle = knee + Rsh @ np.array([0, -L["shank"], 0])
        Rf = Rsh @ Rz(g("dorsi" + s)) @ Rx(-sg * g("inv" + s))
        put("hip" + s, hip); put("knee" + s, knee); put("ankle" + s, ankle)
        put("heel" + s, ankle + Rf @ np.array([-0.050, -0.044, 0])); put("toe" + s, ankle + Rf @ np.array([0.115, -0.044, 0]))
        sh = neck + Rt @ np.array([0, 0, sg * 0.10]) + g("sc") * back + lift
        Rua = Rt @ Rz(g("s_flex" + s)) @ Rx(-sg * g("s_abd" + s)) @ Ry(-sg * g("s_rot" + s))
        el = sh + Rua @ np.array([0, -L["upper"], 0])
        Rfa = Rua @ Rz(g("elbow" + s))
        wr = el + Rfa @ np.array([0, -L["fore"], 0])
        Rhd = Rfa @ Ry(sg * g("pron" + s)) @ Rz(g("w_flex" + s)) @ Rx(-sg * g("w_dev" + s))
        put("shoulder" + s, sh); put("elbow" + s, el); put("wrist" + s, wr); put("hand" + s, wr + Rhd @ np.array([0, -0.095, 0]))
        frames["hand" + s] = Rhd; frames["fore" + s] = Rfa; frames["upper" + s] = Rua
    P = Pose3(X)
    P.q = q.copy()
    P.frames = frames
    return P

def deg(P, name):
    return math.degrees(P.q[PI[name]])

def _pt_seg(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, float((p - a) @ ab) / float(ab @ ab)))
    return float(np.linalg.norm(p - (a + t * ab)))

def self_collision(P):
    """Hands/forearms can't enter the head or torso; legs can't cross through each other."""
    r = []
    torso_a, torso_b = P.pelvis + 0.02 * P.up_l(), P["neck"] - 0.03 * P.up_t()
    for s in "NF":
        for pt, rad in ((P["hand" + s], 0.012), (P.p("palm" + s), 0.016), (P["wrist" + s], 0.02), ((P["elbow" + s] + P["wrist" + s]) / 2, 0.026)):
            r.append(max(0, 0.068 + rad - float(np.linalg.norm(pt - P["headC"]))) * 300)
            r.append(max(0, 0.080 + rad - _pt_seg(pt, torso_a, torso_b)) * 300)
        r.append(max(0, 0.08 + 0.03 - _pt_seg(P["elbow" + s], torso_a, torso_b)) * 200)
    for a, b in (("kneeN", "kneeF"), ("ankleN", "ankleF")):
        r.append(max(0, 0.085 - float(np.linalg.norm(P[a] - P[b]))) * 300)
    return r

def dumbbell(P, s):
    """Dumbbell gripped in hand s: (centre, handle axis). The handle runs across the palm, through the fist."""
    R = P.frames["hand" + s]
    return P["wrist" + s] + R @ np.array([0.010, -0.048, 0]), R @ np.array([0, 0, 1.0])

BELL_HEAD = dict(off=0.062, r=0.040, half=0.022)            # head centre distance from the middle, radius, half-length

def bell_spheres(bells):
    out = []
    for c, ax in bells:
        for sg in (1, -1):
            out.append((c + sg * BELL_HEAD["off"] * ax, BELL_HEAD["r"]))
    return out

def box_pen(c, r, box):
    """How deep a sphere (c, r) sits inside an oriented box (0 if clear)."""
    ax = box["ax"]
    h = np.linalg.norm(ax, axis=0)
    u = ax / h
    q = u.T @ (c - box["c"])
    outside = np.maximum(np.abs(q) - h, 0)
    if outside.any():
        return max(0.0, r - float(np.linalg.norm(outside)))
    return r + float(np.min(h - np.abs(q)))

def solve_rig(q0, terms, flat_back=True, boxes=(), bells=None, rects=(), guard2=300.0):
    """IK: least squares over joint angles inside hard anatomical bounds.
    boxes: solid props (body and dumbbells can't enter); bells(P) -> [(centre, axis)] dumbbells held."""
    q0 = np.clip(np.asarray(q0, float), LO, HI)
    gw = [30.0]

    def res(q):
        P = fk(q)
        out = []
        for w, fn in terms:
            v = fn(P)
            out += [w * float(x) for x in (v if isinstance(v, (list, tuple, np.ndarray)) else [v])]
        out += self_collision(P)
        if flat_back:          # lower and upper back in line (spine flex/bend/twist near zero)
            out += [2.0 * math.degrees(q[PI[k]]) / 3 for k in ("l_flex", "t_flex", "l_bend", "t_bend", "l_twist", "t_twist")]
            out += [1.0 * math.degrees(q[PI[k]]) / 4 for k in ("n_flex", "n_bend", "n_turn")]   # head neutral by default
        out.append(100.0 * q[PI["elev"]])                  # shoulders don't shrug unless a term asks for it
        sph = surface_spheres(P)
        for c, rr in sph:
            out.append(gw[0] * max(0, rr - c[1] - 0.002))
        out.append(gw[0] * max(0, -torso_low(P) - 0.002))
        bs = bell_spheres(bells(P)) if bells else []
        for c, rr in bs:                                    # dumbbells: above the floor, clear of torso and thighs
            out.append(gw[0] * max(0, rr - c[1] - 0.002))
            out.append(gw[0] * max(0, rr + 0.075 - _pt_seg(c, P.pelvis, P["neck"])))
            for s in "NF":
                out.append(gw[0] * max(0, rr + 0.045 - _pt_seg(c, P["hip" + s], P["knee" + s])))
        tp = [(c, 0.004) for c in torso_points(P, 8)] if boxes else []
        for bx in boxes:                                    # solid props (limbs, head, dumbbells and the torso surface)
            for c, rr in sph + bs + tp:
                out.append(gw[0] * max(0, box_pen(c, rr, bx) - 0.003))
        out += list(0.01 * (q - q0))
        return out

    r = least_squares(res, q0, bounds=(LO, HI), method="trf", max_nfev=300, xtol=1e-10, ftol=1e-10)
    gw[0] = guard2
    r = least_squares(res, r.x, bounds=(LO, HI), method="trf", max_nfev=150, xtol=1e-10, ftol=1e-10)
    P = fk(r.x)
    return P

def mirror_q(q):
    """Same pose on the other side (N<->F, root mirrored across the body's mid-plane z=0)."""
    m = q.copy()
    for s, o in (("N", "F"), ("F", "N")):
        for base in ("h_flex", "h_abd", "h_rot", "knee", "dorsi", "inv", "s_flex", "s_abd", "s_rot", "elbow", "pron", "w_flex", "w_dev"):
            m[PI[base + s]] = q[PI[base + o]]
    m[PI["pz"]] = -q[PI["pz"]]
    m[PI["rx"]] = -q[PI["rx"]]; m[PI["ry"]] = -q[PI["ry"]]          # reflect rotation vector across z=0
    for k in ("l_bend", "l_twist", "t_bend", "t_twist", "n_bend", "n_turn"):
        m[PI[k]] = -q[PI[k]]
    return m


def hand_turn(P, P0, s):
    """Degrees a hand has turned compared with pose P0 (palm direction and finger direction)."""
    R, R0 = P.frames["hand" + s], P0.frames["hand" + s]
    c = np.clip((np.trace(R0.T @ R) - 1) / 2, -1, 1)
    return math.degrees(math.acos(c))

def keep_hands(P0, sides, w=10):
    """A planted hand keeps its exact orientation (no rolling or twisting on the floor)."""
    return [(w, lambda P, s=s, R0=P0.frames["hand" + s].copy(): list((P.frames["hand" + s] - R0).ravel() * 30)) for s in sides]
