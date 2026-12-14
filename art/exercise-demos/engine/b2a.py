"""Batch 2a: standing and seated dumbbell arm/shoulder work on the IK rig + depth renderer."""
from paths import OUT_ROOT
import os, sys, json, math, time, traceback
import numpy as np
from rig import fk, q_from, solve_rig, mirror_q, PI, dumbbell, bell_spheres, box_pen, self_collision, LO, HI
from model3d import unit, ang
from draw3d import Camera, fit_frame, penetration3
from zdraw import render_z, coverage_z
import front as F
from PIL import Image

OUT = os.path.join(OUT_ROOT, "batch2")
Y = np.array([0, 1.0, 0]); X = np.array([1.0, 0, 0]); Z = np.array([0, 0, 1.0])
chk = F.chk

def SIDE():  return Camera([-0.30, -0.12, -1], dist=3.2)
def FRONT(): return Camera([-1, -0.12, -0.30], dist=3.2)
def TRUE_SIDE(): return Camera([0.0, -0.10, -1], dist=3.2)     # square-on side view: torso lean reads at its real angle
def FRONT34(): return Camera([-0.75, -0.15, -0.65], dist=3.2)
def FRONT_HIGH(): return Camera([-0.9, -0.55, -0.6], dist=3.2)

def deg_(P, n): return math.degrees(P.q[PI[n]])
def y_(n, y, w=2): return (w, lambda P: (P[n][1] - y) * 100)
def keep(P, names, w=10): return [(w, lambda Q, n=n, v=P[n].copy(): list((Q[n] - v) * 100)) for n in names]
def lean(P): return math.degrees(math.acos(max(-1, min(1, float(P.up_t() @ Y)))))
def side_tilt(P): u = P.up_t(); return math.degrees(math.atan2(abs(u[2]), u[1]))
def from_down(v): return math.degrees(math.acos(max(-1, min(1, float(unit(v) @ -Y)))))
def upper_vs_torso(P, s): return ang(P["elbow" + s], P["shoulder" + s], P["shoulder" + s] - P.up_t())   # 0 = upper arm along the torso
def both(fn, s_list="NF"): return [(fn, s) for s in s_list]
def palm(P, s): return P.frames["hand" + s] @ X
def hax(P, s): return dumbbell(P, s)[1]
def no_humeral_twist(w=2): return [(w, lambda P, s=s: deg_(P, "s_rot" + s) / 8) for s in "NF"]
def sym_arms(w=1):
    """Both arms do the same thing (mirror-image joint angles)."""
    return [(w, lambda P, n=n: (deg_(P, n + "N") - deg_(P, n + "F")) / 6) for n in ("s_flex", "s_abd", "s_rot", "elbow", "pron", "w_flex", "w_dev")]
def palm_to_shoulder(P, s):
    """Angle between the palm and the direction from the forearm toward the shoulder (0 = palm faces the shoulder = supinated)."""
    f = unit(P["wrist" + s] - P["elbow" + s]); u = P["shoulder" + s] - P["elbow" + s]
    u = unit(u - (u @ f) * f)
    return math.degrees(math.acos(np.clip(palm(P, s) @ u, -1, 1)))
def bells2(P): return [dumbbell(P, "N"), dumbbell(P, "F")]
FIST = {"N": "fist", "F": "fist"}

def com_b(P, bells=True):
    """Body centre of mass including two light dumbbells (each ~4% of body weight)."""
    c = P.com() * 1.0
    if bells:
        c = (c + 0.04 * dumbbell(P, "N")[0] + 0.04 * dumbbell(P, "F")[0]) / 1.08
    return c

def midfoot(P):
    return (P["heelN"] + P["toeN"] + P["heelF"] + P["toeF"]) / 4

def toes_fwd(w=2):
    return [(w, lambda P, s=s: max(0.0, F.foot_turn(P, s) - 12) / 5) for s in "NF"]

def balance(w=3):
    return [(w, lambda P: (com_b(P)[0] - midfoot(P)[0]) * 100), (w, lambda P: (com_b(P)[2] - midfoot(P)[2]) * 100)]

def stand_base(width=0.20):
    """Feet hip-width, flat, soft knees, upright and square, weight over the middle of the feet."""
    return balance() + toes_fwd() + [(1, lambda P: from_down(P["kneeN"] - P["ankleN"] * 1) * 0 + (P["kneeN"][0] - P["ankleN"][0] - 0.03) * 30),
            (1, lambda P: (P["kneeF"][0] - P["ankleF"][0] - 0.03) * 30),
            y_("heelN", 0), y_("toeN", 0), y_("heelF", 0), y_("toeF", 0),
            (1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - width) * 100), (1, lambda P: P.pelvis[2] * 100),
            (1, lambda P: (P.knee("N") - 175) / 10), (1, lambda P: (P.knee("F") - 175) / 10),
            
            (2, lambda P: float(P.lat_p() @ X) * 100), (2, lambda P: float(P.lat_p() @ Y) * 100)]

def upright(w=1):
    return [(w, lambda P: lean(P) / 3), (w, lambda P: side_tilt(P) / 3)]

def grip_pron(deg_val, w=1):
    return [(w, lambda P, s=s: (deg_(P, "pron" + s) - deg_val) / 10) for s in "NF"] + \
           [(0.5, lambda P, s=s: deg_(P, "w_flex" + s) / 10) for s in "NF"] + [(0.5, lambda P, s=s: deg_(P, "w_dev" + s) / 10) for s in "NF"]

def sym(fn):
    """Same target on both arms."""
    return [(1, lambda P, s=s: fn(P, s)) for s in "NF"]

def solve(q0, terms, ex):
    return solve_rig(q0, terms, boxes=ex.get("boxes", ()), bells=ex.get("bells"), guard2=3000.0)

STAND_Q = dict(py=0.535, h_rotN=5, h_rotF=5, kneeN=5, kneeF=5)

# ---------------- curls ----------------
def curl(slug, name, pron, kind="curl"):
    ex = dict(grip=FIST, bells=bells2)
    base = stand_base() + upright(2) + grip_pron(pron) + no_humeral_twist(2 if kind != "cross" else 0) + (sym_arms() if kind != "cross" else [])
    if kind == "cross":     # one arm at a time; the other hangs still at the side
        ex = dict(grip=FIST, bells=bells2)
    pinned_elbow = lambda P, s: [(P["elbow" + s][0] - P["shoulder" + s][0] + 0.01) * 100, (P["elbow" + s][2] - P["shoulder" + s][2]) * 60]
    q0 = q_from(**STAND_Q, elbowN=8, elbowF=8, pronN=pron, pronF=pron, s_abdN=6, s_abdF=6)
    bottom = solve(q0, base + [(1, lambda P, s=s: (P.elbow(s) - 172) / 8) for s in "NF"] + [(1, lambda P, s=s: pinned_elbow(P, s)) for s in "NF"], ex)
    pins = keep(bottom, ["heelN", "toeN", "heelF", "toeF"])
    top_elbow = {"curl": 42, "reverse": 55, "drag": 55, "cross": 50}[kind]
    def arm_terms(target, P_ref=None, frac=1.0):
        t = []
        for s in ("N" if kind == "cross" else "NF"):
            t.append((2, lambda P, s=s: (P.elbow(s) - target) / 6))
            if kind == "drag":
                t.append((2, lambda P, s=s: (P["elbow" + s][2] - P["shoulder" + s][2]) * 100))
                t.append((1, lambda P, s=s: (P["elbow" + s][0] - (P["shoulder" + s][0] - 0.12 * frac)) * 100))
                t.append((2, lambda P, s=s: (dumbbell(P, s)[0][0] - (P.p("chest")[0] + 0.05)) * 100))
            elif kind == "cross":
                t.append((1, lambda P, s=s: pinned_elbow(P, s)))
                g = 1 if s == "N" else -1
                t.append((2, lambda P, s=s, g=g: (dumbbell(P, s)[0][2] - (-g * 0.0 * frac + g * 0.09 * (1 - frac))) * 100))
                t.append((1, lambda P, s=s: (dumbbell(P, s)[0][0] - (P.p("chest")[0] + 0.09)) * 100))
            else:
                t.append((1, lambda P, s=s: pinned_elbow(P, s)))
        return t
    if kind == "cross":
        pins = pins + [(10, lambda Q, v=bottom.q.copy(), n=n: (Q.q[PI[n + "F"]] - v[PI[n + "F"]]) * 30) for n in ("s_flex", "s_abd", "s_rot", "elbow", "pron", "w_flex", "w_dev")]
    q1 = bottom.q.copy()
    for s in ("N" if kind == "cross" else "NF"):
        q1[PI["elbow" + s]] = math.radians(top_elbow)
    top = solve(q1, pins + base + arm_terms(top_elbow), ex)
    middle = solve((bottom.q + top.q) / 2, pins + base + arm_terms(95, frac=0.5), ex)
    checks = [chk("C1", "bottom", "Arms long at the bottom", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("C10", "all", "Both arms match" if kind != "cross" else "Resting arm stays still at the side", (lambda P: abs(P.elbow("N") - P.elbow("F"))) if kind != "cross" else (lambda P: abs(P.elbow("F") - bottom.elbow("F"))), 0, 5),
              chk("C3", "top", "Elbow fully bent at the top", lambda P: P.elbow("N"), top_elbow - 15, top_elbow + 15),
              chk("C5", "all", "No body swing (torso lean)", lean, 0, 6),
              chk("C6", "all", "Wrists straight", lambda P: max(abs(deg_(P, "w_flexN")), abs(deg_(P, "w_flexF"))), 0, 15)]
    if kind == "drag":
        checks += [chk("C4d", "top", "Elbows travel back behind the torso", lambda P: P["shoulderN"][0] - P["elbowN"][0], 0.05, 0.25, " H"),
                   chk("C4e", "all", "Elbows stay in, not flaring out", lambda P: abs(P["elbowN"][2] - P["shoulderN"][2]), 0, 0.05, " H"),
                   chk("C7d", "all", "Dumbbell drags close to the body", lambda P: dumbbell(P, "N")[0][0] - P.p("chest")[0], -0.2, 0.08, " H")]
    else:
        checks += [chk("C4", "all", "Elbows stay by the sides (upper arm from vertical)", lambda P: max(from_down(P["elbowN"] - P["shoulderN"]), from_down(P["elbowF"] - P["shoulderF"])), 0, 18)]
    if kind == "cross":
        checks += [chk("C8", "top", "Dumbbell comes across toward the opposite chest", lambda P: -dumbbell(P, "N")[0][2], -0.04, 0.1, " H")]
    if pron == 0:
        checks += [chk("C2", "bottom", "Palms face forward at the bottom", lambda P: math.degrees(math.acos(np.clip(palm(P, "N") @ P.ant_p(), -1, 1))), 0, 35),
                   chk("C2b", "middle", "Palms turned up toward the shoulders", lambda P: palm_to_shoulder(P, "N"), 0, 30),
                   chk("C2c", "top", "Palms turned up toward the shoulders", lambda P: palm_to_shoulder(P, "N"), 0, 30)]
    elif pron == 90:
        checks += [chk("C2", "all", "Neutral grip: palms face in, handle in line with the forearm's swing", lambda P: math.degrees(math.asin(min(1, abs(hax(P, "N") @ P.lat_p())))), 0, 25 if kind != "cross" else 90),
                   chk("C2b", "middle", "Neutral grip: palm sideways, thumb up", lambda P: abs(90 - palm_to_shoulder(P, "N")), 0, 20)]
    else:
        checks += [chk("C2", "bottom", "Palms face back at the bottom", lambda P: math.degrees(math.acos(np.clip(-palm(P, "N") @ P.ant_p(), -1, 1))), 0, 40),
                   chk("C2b", "middle", "Palms turned down, away from the shoulders", lambda P: 180 - palm_to_shoulder(P, "N"), 0, 30),
                   chk("C2c", "top", "Palms turned down, away from the shoulders", lambda P: 180 - palm_to_shoulder(P, "N"), 0, 30)]
    checks += [chk("C9", "middle", "Forearm swings straight forward, not out to the side", lambda P: math.degrees(math.asin(min(1, abs(unit(P["wristN"] - P["elbowN"]) @ P.lat_p())))), 0, 15 if kind != "cross" else 90)]
    cam = FRONT if kind == "cross" else SIDE
    return dict(slug=slug, name=name, camera=cam, extras=ex, stills=[("bottom", bottom), ("middle", middle), ("top", top)],
                pins=["heelN", "toeN", "heelF", "toeF"], pin_from="bottom", checks=checks,
                loop=[("bottom", 500), ("middle", 350), ("top", 600), ("middle", 350)])

# ---------------- presses ----------------
def upper_out(P, s):
    """How far the upper arm is raised out to the side, seen from the front (0 = hanging, 90 = level)."""
    v = P["elbow" + s] - P["shoulder" + s]
    return math.degrees(math.atan2(abs(v @ P.lat_p()), -(v @ Y)))
def medial(P, s): return -P.lat_p() if s == "N" else P.lat_p()
UPPER_ARM, BELL_REACH = 0.186, 0.19       # shoulder->elbow; elbow->dumbbell centre with a straight wrist
def mid_elbow(P, s, fwd_deg=27, up_deg=12):
    f, u = math.radians(fwd_deg), math.radians(up_deg)
    d = math.cos(u) * (math.cos(f) * outward(P, s) + math.sin(f) * P.ant_p()) + math.sin(u) * Y
    return P["shoulder" + s] + UPPER_ARM * d
def mid_bell(P, s, inside=0.035):
    return mid_elbow(P, s) - inside * outward(P, s) + math.sqrt(BELL_REACH ** 2 - inside ** 2) * Y
def elbow_plane_deg(P, s):
    """Seen from above: how far the upper arm points forward of straight out to the side (0 = out to the side, negative = behind)."""
    v = P["elbow" + s] - P["shoulder" + s]
    return math.degrees(math.atan2(float(v @ P.ant_p()), float(v @ outward(P, s))))
def elbow_fwd(P, s):
    """How far the elbow is in front of the shoulder (negative = behind the body)."""
    return float((P["elbow" + s] - P["shoulder" + s]) @ P.ant_p())
def elbows_front(target, w=3):
    """Elbows a little in front of the body (scapular plane), never flared back behind it."""
    return [(w, lambda P, s=s: (elbow_fwd(P, s) - target) * 100) for s in "NF"]
def side_off(P, p, s):
    """How far a point is out to the side of the same-side shoulder (positive = outside)."""
    return float((p - P["shoulder" + s]) @ outward(P, s))
def outward(P, s): return -medial(P, s)
def aim(P, v, target): return math.degrees(math.acos(np.clip(unit(v) @ unit(target), -1, 1)))
def palm_aim(target_fn, w=2, sides="NF"):
    """Palm faces target_fn(P, s)."""
    return [(w, lambda P, s=s: aim(P, palm(P, s), target_fn(P, s)) / 10) for s in sides]
def straight_wrists(w=3): return [(w, lambda P, s=s: deg_(P, "w_flex" + s) / 6) for s in "NF"] + [(w, lambda P, s=s: deg_(P, "w_dev" + s) / 6) for s in "NF"]
def no_shrug(w=3): return [(w, lambda P: P.q[PI["elev"]] * 200)]
def bell_at(s, fn, w=2): return [(w, lambda P, s=s: list((dumbbell(P, s)[0] - fn(P, s)) * 100))]

def seat_gap(P, bench):
    """Gap between the lowest body point over the seat and the seat top (0 = sitting on it)."""
    from model3d import surface_spheres
    top = bench["c"][1] + bench["ax"][1, 1]
    lo, hi = bench["c"] - np.abs(bench["ax"]).sum(axis=1), bench["c"] + np.abs(bench["ax"]).sum(axis=1)
    g = [c[1] - r - top for c, r in surface_spheres(P) if lo[0] <= c[0] <= hi[0] and lo[2] <= c[2] <= hi[2] and c[1] < top + 0.15]
    return min(g) if g else 1.0

def press(slug, name, seated=False, arnold=False):
    ex = dict(grip=FIST, bells=bells2)
    common = straight_wrists() + no_shrug() + sym_arms(2)
    if seated:
        bench = dict(c=np.array([-0.04, 0.12, 0.0]), ax=np.diag([0.17, 0.12, 0.17]), color="#8E8578")
        ex["boxes"] = [bench]
        base = [y_("heelN", 0), y_("toeN", 0), y_("heelF", 0), y_("toeF", 0), (3, lambda P: seat_gap(P, bench) * 100),
                (1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.30) * 100), (1, lambda P: P.pelvis[2] * 100),
                (1, lambda P: (P["kneeN"][0] - P["ankleN"][0] - 0.02) * 40), (1, lambda P: (P["kneeF"][0] - P["ankleF"][0] - 0.02) * 40),
                (2, lambda P: float(P.lat_p() @ X) * 100), (2, lambda P: float(P.lat_p() @ Y) * 100)] + upright(2) + toes_fwd()
        q0 = q_from(px=-0.03, py=0.32, h_flexN=88, h_flexF=88, kneeN=88, kneeF=88, h_abdN=10, h_abdF=10)
    else:
        base = stand_base() + upright(2)
        q0 = q_from(**STAND_Q)
    base = base + common
    fwd = lambda P, s: P.ant_p()
    if arnold:   # start: dumbbells in front of the shoulders at chin height, palms toward you, elbows down in front
        start_t = bell_at("N", lambda P, s: P["shoulder" + s] + 0.09 * P.ant_p() + 0.05 * Y) + bell_at("F", lambda P, s: P["shoulder" + s] + 0.09 * P.ant_p() + 0.05 * Y) + \
                  palm_aim(lambda P, s: -P.ant_p()) + [(2, lambda P, s=s: (P["elbow" + s][1] - (P["shoulder" + s][1] - 0.15)) * 100) for s in "NF"]
        q1 = q0.copy()
        for s in "NF":
            q1[PI["s_flex" + s]] = math.radians(35); q1[PI["elbow" + s]] = math.radians(140)
    else:        # start: dumbbells at shoulder height beside the head, elbows under the wrists, palms forward
        start_t = [(2, lambda P, s=s: (dumbbell(P, s)[0][1] - (P["shoulder" + s][1] + 0.03)) * 100) for s in "NF"] + \
                  [(2, lambda P, s=s: (dumbbell(P, s)[0][0] - P["shoulder" + s][0] - 0.03) * 100) for s in "NF"] + \
                  [(2, lambda P, s=s: (P["wrist" + s][2] - P["elbow" + s][2]) * 100) for s in "NF"] + \
                  [(2, lambda P, s=s: (P["wrist" + s][0] - P["elbow" + s][0]) * 100) for s in "NF"] + palm_aim(fwd) + \
                  [(2, lambda P, s=s: (upper_out(P, s) - 50) / 6) for s in "NF"] + elbows_front(0.05)
        q1 = q0.copy()
        for s in "NF":
            q1[PI["s_abd" + s]] = math.radians(80); q1[PI["elbow" + s]] = math.radians(95); q1[PI["s_rot" + s]] = math.radians(80)
    start = solve(q1, base + start_t, ex)
    pins = keep(start, ["heelN", "toeN", "heelF", "toeF"])
    top_t = [(2, lambda P, s=s: (P.elbow(s) - 174) / 6) for s in "NF"] + \
            [(2, lambda P, s=s: (dumbbell(P, s)[0][2] - P["shoulder" + s][2] - 0.03 * np.sign(P["shoulder" + s][2])) * 100) for s in "NF"] + \
            [(2, lambda P, s=s: (dumbbell(P, s)[0][0] - P["shoulder" + s][0]) * 100) for s in "NF"] + palm_aim(fwd)
    q2 = start.q.copy()
    for s in "NF":
        q2[PI["s_abd" + s]] = math.radians(165); q2[PI["elbow" + s]] = math.radians(8)
    top = solve(q2, pins + base + top_t, ex)
    if arnold:
        mid_y = lambda P, s: (dumbbell(start, s)[0][1] + dumbbell(top, s)[0][1]) / 2 - P["shoulder" + s][1]
        mid_t = [(3, lambda P, s=s: list((P["elbow" + s] - mid_elbow(P, s)) * 100)) for s in "NF"] + \
                [(3, lambda P, s=s: list((dumbbell(P, s)[0] - mid_bell(P, s)) * 100)) for s in "NF"] + \
                palm_aim(lambda P, s: medial(P, s)) + [(3, lambda P: lean(P) / 2)]
        q3 = start.q.copy()
        for s in "NF":
            q3[PI["s_abd" + s]] = math.radians(70); q3[PI["s_flex" + s]] = math.radians(10)
    else:
        # one consistent middle position (scapular plane): upper arm 27° forward of straight out to the side and
        # 12° above shoulder level; forearm upright, dumbbell just inside the elbow (lengths from the rig)
        mid_t = [(3, lambda P, s=s: list((P["elbow" + s] - mid_elbow(P, s)) * 100)) for s in "NF"] + \
                [(3, lambda P, s=s: list((dumbbell(P, s)[0] - mid_bell(P, s)) * 100)) for s in "NF"] + \
                palm_aim(fwd) + [(3, lambda P: lean(P) / 2)]
        q3 = start.q.copy()
    middle = solve(q3, pins + base + mid_t, ex)
    checks = [chk("SP2", "top", "Arms straight overhead", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              chk("SP3", "top", "Dumbbells stacked over the shoulders (front-back gap)", lambda P: abs(dumbbell(P, "N")[0][0] - P["shoulderN"][0]), 0, 0.06, " H"),
              chk("SP3b", "top", "Dumbbells over the shoulders, not out wide", lambda P: abs(dumbbell(P, "N")[0][2] - P["shoulderN"][2]), 0, 0.07, " H"),
              chk("SP4", "all", "No leaning back (torso lean)", lean, 0, 6),
              chk("SP5", "all", "Wrists straight", lambda P: max(abs(deg_(P, "w_flexN")), abs(deg_(P, "w_flexF"))), 0, 15),
              chk("SP7", "all", "Shoulders stay down (no shrug)", lambda P: P.q[PI["elev"]], -0.01, 0.01, " H"),
              chk("SP8", "top", "Palms face forward at the top", lambda P: aim(P, palm(P, "N"), P.ant_p()), 0, 30),
              chk("C10", "all", "Both arms match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5),
              chk("SP12", "middle", "Middle: elbows forward of the body (upper arm 15–45° in front of straight out to the side)", lambda P: elbow_plane_deg(P, "N"), 15, 45),
              chk("SP14", "start", "Elbows in front of the body, not behind (elbow ahead of shoulder)", lambda P: elbow_fwd(P, "N"), 0.02, 0.20, " H"),

              chk("SP13", "middle", "Middle: hands slightly inside the elbows", lambda P: side_off(P, P["elbowN"], "N") - side_off(P, dumbbell(P, "N")[0], "N"), 0.0, 0.08, " H")]
    if not arnold:
        checks += [chk("SP11", "middle", "Middle: dumbbells no wider than at the start (travel up and slightly in)", lambda P: side_off(P, dumbbell(P, "N")[0], "N") - max(0.07, side_off(start, dumbbell(start, "N")[0], "N")), -0.12, 0.02, " H")]
    if arnold:
        checks += [chk("AP1", "start", "Start: palms face you", lambda P: aim(P, palm(P, "N"), -P.ant_p()), 0, 30),
                   chk("AP2", "start", "Start: dumbbells in front of the shoulders at chin height", lambda P: float(np.linalg.norm(dumbbell(P, "N")[0] - (P["shoulderN"] + 0.09 * P.ant_p() + 0.05 * Y))), 0, 0.05, " H"),
                   chk("AP3", "start", "Start: elbows bent fully, pointing down in front", lambda P: P.elbow("N"), 25, 55),
                   chk("AP4", "middle", "Middle: arms open toward the sides while the palms turn", lambda P: side_off(P, P["elbowN"], "N"), 0.05, 0.18, " H")]
    else:
        checks += [chk("SP1", "start", "Start: dumbbells between shoulder and ear height", lambda P: dumbbell(P, "N")[0][1] - P["shoulderN"][1], 0.0, 0.12, " H"),
                   chk("SP6", "start", "Start: forearms upright (wrists over elbows)", lambda P: 180 - from_down(P["wristN"] - P["elbowN"]), 0, 15),
                   chk("SP10", "start", "Start: elbows out about 45° from the body, below the wrists", lambda P: upper_out(P, "N"), 35, 80),
                   chk("SP9", "start", "Start: palms face forward", lambda P: aim(P, palm(P, "N"), P.ant_p()), 0, 30)]
    if seated:
        checks += [chk("SS1", "all", "Sitting on the bench (gap between seat and body)", lambda P: abs(seat_gap(P, bench)), 0, 0.008, " H")]
    return dict(slug=slug, name=name, camera=FRONT34, extras=ex, stills=[("start", start), ("middle", middle), ("top", top)],
                pins=["heelN", "toeN", "heelF", "toeF"], pin_from="start", checks=checks, stand=not seated,
                loop=[("start", 500), ("middle", 350), ("top", 600), ("middle", 350)])

# ---------------- raises ----------------
def raise_(slug, name, kind):
    ex = dict(grip=FIST, bells=bells2)
    common = straight_wrists() + no_shrug() + sym_arms(2)
    if kind == "rear":   # hinge forward, flat back, soft knees
        base = stand_base() + [(2, lambda P: (lean(P) - 65) / 4), (2, lambda P: side_tilt(P) / 3), (1, lambda P: (P.knee("N") - 160) / 10), (1, lambda P: (P.knee("F") - 160) / 10)]
        q0 = q_from(**dict(STAND_Q, h_flexN=60, h_flexF=60, kneeN=20, kneeF=20, px=-0.1))
    else:
        base = stand_base() + upright(2)
        q0 = q_from(**STAND_Q)
    base = base + common
    soft = lambda v: [(1, lambda P, s=s: (P.elbow(s) - v) / 8) for s in "NF"]
    if kind == "lateral":
        flat = [(4, lambda P, s=s: (1 - abs(hax(P, s) @ P.ant_p())) * 30) for s in "NF"]
        base = base + flat
        bot_t = soft(165) + palm_aim(medial) + bell_at("N", lambda P, s: P["hip" + s] + 0.09 * outward(P, s) + 0.03 * P.ant_p() - 0.02 * Y, 1) + \
                bell_at("F", lambda P, s: P["hip" + s] + 0.09 * outward(P, s) + 0.03 * P.ant_p() - 0.02 * Y, 1)
        top_t = soft(160) + palm_aim(lambda P, s: -Y) + [(2, lambda P, s=s: (P["elbow" + s][1] - P["shoulder" + s][1]) * 100) for s in "NF"] + \
                [(2, lambda P, s=s: (P["wrist" + s] - P["shoulder" + s]) @ P.ant_p() * 100 - 6) for s in "NF"] + \
                [(1, lambda P, s=s: max(0, dumbbell(P, s)[0][1] - P["elbow" + s][1]) * 100) for s in "NF"]
        mid_lvl = lambda P, s: P["shoulder" + s][1] - 0.16
        q0 = q0.copy()
        for s in "NF":
            q0[PI["pron" + s]] = math.radians(90)          # neutral grip: handle points forward
        qt = q0.copy()
        for s in "NF":
            qt[PI["s_abd" + s]] = math.radians(85); qt[PI["elbow" + s]] = math.radians(15)
        cam = FRONT
    elif kind == "front":
        bot_t = soft(168) + palm_aim(lambda P, s: -P.ant_p()) + bell_at("N", lambda P, s: P["hip" + s] + 0.11 * P.ant_p() - 0.07 * Y, 1) + \
                bell_at("F", lambda P, s: P["hip" + s] + 0.11 * P.ant_p() - 0.07 * Y, 1)
        top_t = soft(170) + palm_aim(lambda P, s: -Y) + [(2, lambda P, s=s: (dumbbell(P, s)[0][1] - P["shoulder" + s][1]) * 100) for s in "NF"] + \
                [(2, lambda P, s=s: (P["wrist" + s] - P["shoulder" + s]) @ P.lat_p() * 100) for s in "NF"]
        mid_lvl = lambda P, s: P["shoulder" + s][1] - 0.20
        qt = q0.copy()
        for s in "NF":
            qt[PI["s_flex" + s]] = math.radians(88)
        cam = SIDE
    else:  # rear delt fly: arms out to the sides in line with the shoulders, palms facing down at the top
        bot_t = soft(160) + palm_aim(medial) + [(1, lambda P, s=s: from_down(P["wrist" + s] - P["shoulder" + s]) / 8) for s in "NF"]
        top_t = soft(158) + palm_aim(lambda P, s: -Y) + [(2, lambda P, s=s: (P["elbow" + s][1] - P["shoulder" + s][1]) * 100) for s in "NF"] + \
                [(2, lambda P, s=s: (P["wrist" + s][0] - P["shoulder" + s][0]) * 100) for s in "NF"] + \
                [(1, lambda P: (P.q[PI["sc"]] - 0.025) * 100)]
        mid_lvl = lambda P, s: P["shoulder" + s][1] - 0.16
        qt = q0.copy()
        for s in "NF":
            qt[PI["s_abd" + s]] = math.radians(80); qt[PI["elbow" + s]] = math.radians(20)
        cam = FRONT
    bottom = solve(q0, base + bot_t, ex)
    pins = keep(bottom, ["heelN", "toeN", "heelF", "toeF"])
    hold = [(2, lambda P, v=lean(bottom): (lean(P) - v) / 3)]
    top = solve(qt, pins + base + hold + top_t, ex)
    middle = solve((bottom.q + top.q) / 2, pins + base + hold + soft(162) + [(2, lambda P, s=s: (P["wrist" + s][1] - (bottom["wrist" + s][1] + top["wrist" + s][1]) / 2) * 100) for s in "NF"] +
                   [(1, lambda P, s=s: list((unit(P["wrist" + s] - P["shoulder" + s]) - unit((bottom["wrist" + s] - bottom["shoulder" + s]) + (top["wrist" + s] - top["shoulder" + s]))) * 20)) for s in "NF"], ex)
    checks = [chk("R2", "top", "Elbows soft, not locked or bent a lot", lambda P: min(P.elbow("N"), P.elbow("F")), 145, 178),
              chk("R5", "all", "No shrugging", lambda P: P.q[PI["elev"]], -0.01, 0.01, " H"),
              chk("R6", "all", "Wrists straight", lambda P: max(abs(deg_(P, "w_flexN")), abs(deg_(P, "w_flexF"))), 0, 15),
              chk("C10", "all", "Both arms match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5)]
    if kind == "lateral":
        checks += [chk("LR1", "top", "Arms out to the sides at shoulder height (elbow vs shoulder height)", lambda P: abs(P["elbowN"][1] - P["shoulderN"][1]), 0, 0.03, " H"),
                   chk("LR2", "top", "Wrists no higher than elbows", lambda P: dumbbell(P, "N")[0][1] - P["elbowN"][1], -0.2, 0.01, " H"),
                   chk("LR5", "top", "Arms slightly in front of the body, not behind", lambda P: (P["wristN"] - P["shoulderN"]) @ P.ant_p(), 0.0, 0.12, " H"),
                   chk("LR6", "top", "Palms face down at the top", lambda P: aim(P, palm(P, "N"), -Y), 0, 30),
                   chk("LR7", "bottom", "Palms face in at the bottom", lambda P: aim(P, palm(P, "N"), medial(P, "N")), 0, 30),
                   chk("LR4", "all", "Torso still (lean)", lean, 0, 6),
                   chk("LR8", "all", "Dumbbells stay flat, handle pointing forward (as at the top)", lambda P: math.degrees(math.acos(min(1, abs(hax(P, "N") @ P.ant_p())))), 0, 15)]
    elif kind == "front":
        checks += [chk("FR1", "top", "Dumbbells at shoulder height", lambda P: abs(dumbbell(P, "N")[0][1] - P["shoulderN"][1]), 0, 0.04, " H"),
                   chk("FR4", "top", "Arms straight out in front", lambda P: abs((P["wristN"] - P["shoulderN"]) @ P.lat_p()), 0, 0.04, " H"),
                   chk("FR5", "bottom", "Dumbbells rest in front of the thighs", lambda P: (dumbbell(P, "N")[0] - P["hipN"]) @ P.ant_p(), 0.05, 0.16, " H"),
                   chk("FR2", "all", "No leaning back", lean, 0, 6),
                   chk("FR3", "top", "Palms face down at the top", lambda P: aim(P, palm(P, "N"), -Y), 0, 30)]
    else:
        checks += [chk("RF1", "all", "Hinged forward, back flat (torso lean)", lean, 55, 80),
                   chk("RF2", "top", "Arms out to the sides, level with the back", lambda P: abs(P["elbowN"][1] - P["shoulderN"][1]), 0, 0.04, " H"),
                   chk("RF5", "top", "Arms open straight out to the sides, not swept back", lambda P: abs(P["wristN"][0] - P["shoulderN"][0]), 0, 0.05, " H"),
                   chk("RF3", "all", "Torso doesn't rise to help (lean change)", lambda P, v=lean(bottom): abs(lean(P) - v), 0, 5),
                   chk("RF4", "all", "Knees soft", lambda P: P.knee("N"), 145, 175)]
    return dict(slug=slug, name=name, camera=cam, extras=ex, stills=[("bottom", bottom), ("middle", middle), ("top", top)],
                pins=["heelN", "toeN", "heelF", "toeF"], pin_from="bottom", checks=checks, loop=[("bottom", 500), ("middle", 350), ("top", 600), ("middle", 350)])

# ---------------- triceps ----------------
def overhead_ext():
    """One dumbbell held in both palms under the top plate; it always hangs straight down from the hands."""
    def palms(P): return (P.p("palmN") + P.p("palmF")) / 2
    def bell(P): return [(palms(P) - 0.045 * Y, Y.copy())]
    ex = dict(grip={"N": "open", "F": "open"}, bells=bell)
    base = stand_base() + upright(2) + no_shrug() + sym_arms(2)
    cup = [(2, lambda P: (np.linalg.norm(P.p("palmN") - P.p("palmF")) - 0.05) * 100),
           (2, lambda P: (abs(P["wristN"][2] - P["wristF"][2]) - 0.11) * 100),
           (1, lambda P: (P.p("palmN")[1] - P.p("palmF")[1]) * 100)]
    ears = [(2, lambda P, s=s: (180 - from_down(P["elbow" + s] - P["shoulder" + s]) - 8) / 6) for s in "NF"] + \
           [(2, lambda P, s=s: (P["elbow" + s][0] - P["shoulder" + s][0] - 0.01) * 100) for s in "NF"]
    behind = [(3, lambda P: max(0.0, bell(P)[0][0][0] - (P.p("crown")[0] - 0.11)) * 100)]
    q0 = q_from(**STAND_Q, s_flexN=165, s_flexF=165, s_abdN=10, s_abdF=10, pronN=90, pronF=90)
    top = solve(q0, base + cup + ears + [(2, lambda P, s=s: (P.elbow(s) - 170) / 6) for s in "NF"], ex)
    pins = keep(top, ["heelN", "toeN", "heelF", "toeF"])
    q1 = top.q.copy()
    for s in "NF":
        q1[PI["elbow" + s]] = math.radians(110)
    bottom = solve(q1, pins + base + cup + ears + behind + [(2, lambda P, s=s: (P.elbow(s) - 70) / 6) for s in "NF"], ex)
    middle = solve((top.q + bottom.q) / 2, pins + base + cup + ears + behind + [(2, lambda P, s=s: (P.elbow(s) - 120) / 6) for s in "NF"], ex)
    checks = [chk("OE1", "top", "Arms straight overhead", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("OE2", "bottom", "Elbows bent, dumbbell lowered behind the head", lambda P: P.elbow("N"), 55, 90),
              chk("OE3", "all", "Upper arms stay by the ears (pointing up)", lambda P: 180 - from_down(P["elbowN"] - P["shoulderN"]), 0, 20),
              chk("OE4", "all", "Elbows don't flare (elbow gap vs shoulder gap)", lambda P: abs(P["elbowN"][2] - P["elbowF"][2]) - abs(P["shoulderN"][2] - P["shoulderF"][2]), -0.1, 0.07, " H"),
              chk("OE6", "all", "Both palms under the top plate (hands together)", lambda P: float(np.linalg.norm(P.p("palmN") - P.p("palmF"))), 0.02, 0.08, " H"),
              chk("OE7", "bottom", "Dumbbell behind the head, not hitting it", lambda P: (P.p("crown")[0] - bell(P)[0][0][0]), 0.08, 0.3, " H"),
              chk("OE5", "all", "No arching back (torso lean)", lean, 0, 6)]
    return dict(slug="overhead-dumbbell-extension", name="Overhead dumbbell extension", camera=SIDE, extras=ex,
                stills=[("top", top), ("middle", middle), ("bottom", bottom)], pins=["heelN", "toeN", "heelF", "toeF"], pin_from="top",
                checks=checks, loop=[("top", 500), ("middle", 350), ("bottom", 600), ("middle", 350)])

def kickback():
    """Hinged close to parallel; upper arm held level and tight to the side; only the forearm moves."""
    ex = dict(grip=FIST, bells=bells2)
    base = stand_base() + [(2, lambda P: (lean(P) - 65) / 4), (2, lambda P: side_tilt(P) / 3),
                           (1, lambda P: (P.knee("N") - 160) / 10), (1, lambda P: (P.knee("F") - 160) / 10)] + \
           straight_wrists() + no_shrug() + sym_arms(2) + no_humeral_twist(2) + palm_aim(medial, 2)
    q0 = q_from(**dict(STAND_Q, h_flexN=60, h_flexF=60, kneeN=20, kneeF=20, s_flexN=-40, s_flexF=-40, elbowN=90, elbowF=90, pronN=90, pronF=90))
    upper = [(3, lambda P, s=s: (from_down(P["elbow" + s] - P["shoulder" + s]) - 82) / 5) for s in "NF"] + \
            [(2, lambda P, s=s: (P["elbow" + s][2] - P["shoulder" + s][2]) * 100) for s in "NF"] + \
            [(2, lambda P, s=s: (P["elbow" + s] - P["shoulder" + s]) @ P.ant_p() * -0 + max(0.0, (P["elbow" + s] - P["shoulder" + s]) @ X) * 100) for s in "NF"]
    start = solve(q0, base + upper + [(3, lambda P, s=s: from_down(P["wrist" + s] - P["elbow" + s]) / 5) for s in "NF"], ex)
    pins = keep(start, ["heelN", "toeN", "heelF", "toeF"]) + [(2, lambda P, v=lean(start): (lean(P) - v) / 3)] + \
           [(3, lambda P, s=s, v=start["elbow" + s] - start["shoulder" + s]: list(((P["elbow" + s] - P["shoulder" + s]) - v) * 100)) for s in "NF"]
    top = solve(start.q, pins + base + [(2, lambda P, s=s: (P.elbow(s) - 172) / 6) for s in "NF"], ex)
    middle = solve((start.q + top.q) / 2, pins + base + [(2, lambda P, s=s: (P.elbow(s) - 130) / 6) for s in "NF"], ex)
    checks = [chk("K1", "all", "Hinged forward, back flat (torso lean)", lean, 55, 80),
              chk("K2", "all", "Upper arm held about level with the floor", lambda P: from_down(P["elbowN"] - P["shoulderN"]), 65, 100),
              chk("K2b", "all", "Upper arm tight to the side (sideways gap)", lambda P: abs(P["elbowN"][2] - P["shoulderN"][2]), 0, 0.04, " H"),
              chk("K2c", "all", "Upper arm doesn't move (elbow drift from start)", lambda P: float(np.linalg.norm((P["elbowN"] - P["shoulderN"]) - (start["elbowN"] - start["shoulderN"]))), 0, 0.02, " H"),
              chk("K3", "start", "Start: forearm hangs straight down (elbow about 90°)", lambda P: from_down(P["wristN"] - P["elbowN"]), 0, 15),
              chk("K4", "top", "Arm straight back at the top", lambda P: P.elbow("N"), 162, 180),
              chk("K6", "all", "Forearm swings straight back, not out to the side", lambda P: math.degrees(math.asin(min(1, abs(unit(P["wristN"] - P["elbowN"]) @ P.lat_p())))), 0, 12),
              chk("K7", "all", "Palms face in (neutral grip)", lambda P: aim(P, palm(P, "N"), medial(P, "N")), 0, 30),
              chk("K5", "all", "Knees soft", lambda P: P.knee("N"), 145, 175)]
    return dict(slug="dumbbell-kickback", name="Dumbbell kickback", camera=TRUE_SIDE, extras=ex, stills=[("start", start), ("middle", middle), ("top", top)],
                pins=["heelN", "toeN", "heelF", "toeF"], pin_from="start", checks=checks, loop=[("start", 500), ("middle", 350), ("top", 600), ("middle", 350)])

# ---------------- shrug and carries ----------------
def shrug():
    ex = dict(grip=FIST, bells=bells2)
    base = stand_base() + upright(2) + grip_pron(90, 0.5) + [(2, lambda P, s=s: (P.elbow(s) - 174) / 6) for s in "NF"] + \
           [(1, lambda P, s=s: from_down(P["wrist" + s] - P["shoulder" + s]) / 6) for s in "NF"]
    q0 = q_from(**STAND_Q, pronN=90, pronF=90, s_abdN=8, s_abdF=8)
    bottom = solve(q0, base + [(3, lambda P: P.q[PI["elev"]] * 100)], ex)
    pins = keep(bottom, ["heelN", "toeN", "heelF", "toeF"])
    top = solve(bottom.q, pins + base + [(3, lambda P: (P.q[PI["elev"]] - 0.035) * 100)], ex)
    checks = [chk("SH1", "top", "Shoulders lift straight up toward the ears", lambda P: P.q[PI["elev"]], 0.025, 0.045, " H"),
              chk("SH2", "all", "Arms stay straight (no curling)", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              chk("SH3", "all", "Head still and level", lean, 0, 6)]
    return dict(slug="dumbbell-shrug", name="Dumbbell shrug", camera=FRONT, extras=ex, stills=[("bottom", bottom), ("top", top)],
                pins=["heelN", "toeN", "heelF", "toeF"], pin_from="bottom", checks=checks, loop=[("bottom", 500), ("top", 700)])

def carry(slug, name, suitcase=False):
    ex = dict(grip=FIST, bells=(lambda P: [dumbbell(P, "N")]) if suitcase else bells2)
    arms = grip_pron(90, 0.5) + [(2, lambda P, s=s: (P.elbow(s) - 172) / 6) for s in "NF"] + \
           [(1, lambda P, s=s: from_down(P["wrist" + s] - P["shoulder" + s]) / 6) for s in "NF"] + \
           [(2, lambda P: P.q[PI["elev"]] * 100), (2, lambda P: (P["shoulderN"][1] - P["shoulderF"][1]) * 100)] + upright(3)
    def step(lead, g):
        trail = "F" if lead == "N" else "N"
        return [y_("heel" + lead, 0, 2), (2, lambda P, l=lead, t=trail: (P["heel" + l][0] - P["toe" + t][0] - 0.12) * 100),
                y_("toe" + trail, 0, 2), (1, lambda P, t=trail: (P["heel" + t][1] - 0.06) * 100),
                (1, lambda P, l=lead: (P.knee(l) - 172) / 10), (1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.18) * 100),
                (2, lambda P: float(P.lat_p() @ X) * 100), (1, lambda P: float(P.lat_p() @ Y) * 100), (1, lambda P: P.pelvis[2] * 100)] + toes_fwd(3)
    q0 = q_from(**dict(STAND_Q, h_flexN=20, h_flexF=-10, kneeN=5, kneeF=15, pronN=90, pronF=90))
    s1 = solve(q0, step("N", 1) + arms, ex)
    q_mid = q_from(**dict(STAND_Q, pronN=90, pronF=90))
    mid = solve(q_mid, [y_("heelN", 0), y_("toeN", 0), (1, lambda P: (P["heelF"][1] - 0.05) * 100), (1, lambda P: (P.knee("F") - 140) / 10),
                        (1, lambda P: (P.knee("N") - 172) / 10), (1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.18) * 100),
                        (2, lambda P: float(P.lat_p() @ X) * 100), (1, lambda P: P.pelvis[2] * 100)] + toes_fwd(3) + arms, ex)
    s2 = solve(fk(mirror_q(s1.q)).q, step("F", -1) + arms, ex)
    checks = [chk("FC1", "all", "Tall posture (torso lean)", lean, 0, 6),
              chk("FC2", "all", "No leaning to the side", side_tilt, 0, 4),
              chk("FC3", "all", "Shoulders level and down", lambda P: abs(P["shoulderN"][1] - P["shoulderF"][1]), 0, 0.012, " H"),
              chk("FC4", "all", "Arms straight at the sides", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180)]
    return dict(slug=slug, name=name, camera=FRONT if suitcase else SIDE, extras=ex, stills=[("step", s1), ("pass", mid), ("step 2", s2)],
                pins=[], pin_from="step", checks=checks, stand=False, loop=[("step", 450), ("pass", 300), ("step 2", 450), ("pass", 300)])

# ---------------- seated: concentration curl, wrist curls ----------------
CHAIR = dict(c=np.array([-0.06, 0.13, 0.0]), ax=np.diag([0.15, 0.13, 0.15]), color="#8E8578")

def seated_base(wide=0.30, lean_deg=0):
    return [y_("heelN", 0), y_("toeN", 0), y_("heelF", 0), y_("toeF", 0), (6, lambda P: seat_gap(P, CHAIR) * 100),
            (2, lambda P: (P.pelvis[0] - (CHAIR["c"][0] + 0.02)) * 100), (1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - wide) * 100),
            (1, lambda P: P.pelvis[2] * 100), (2, lambda P: float(P.lat_p() @ X) * 100), (2, lambda P: float(P.lat_p() @ Y) * 100),
            (2, lambda P: (lean(P) - lean_deg) / 4), (2, lambda P: side_tilt(P) / 3)] + toes_fwd()

def inner_thigh(P, s, f=0.72):
    """Point on the inside of the thigh, f of the way from hip to knee."""
    h, k = P["hip" + s], P["knee" + s]
    return h + f * (k - h) + 0.047 * medial(P, s)

def concentration():
    """Working arm = N. Back of the upper arm, just above the elbow, rests on the inside of the N thigh; F hand rests on the F thigh."""
    ex = dict(grip={"N": "fist", "F": "open"}, bells=lambda P: [dumbbell(P, "N")], boxes=[CHAIR])
    base = seated_base(0.46, 45) + no_shrug() + straight_wrists(1)
    brace_pt = lambda P: inner_thigh(P, "N") + 0.035 * medial(P, "N")
    brace = [(3, lambda P: list((P["elbowN"] + 0.03 * unit(P["shoulderN"] - P["elbowN"]) - brace_pt(P)) * 100)),
             (2, lambda P: list((P.p("palmF") - (P["hipF"] + 0.6 * (P["kneeF"] - P["hipF"]) + 0.055 * Y)) * 100)),
             (2, lambda P: from_down(P["elbowN"] - P["shoulderN"]) / 6)] + palm_aim(lambda P, s: unit(P["shoulderF"] - P["elbowN"]), 1, "N")
    q0 = q_from(px=-0.03, py=0.32, h_flexN=100, h_flexF=100, kneeN=85, kneeF=85, h_abdN=25, h_abdF=25, l_flex=15, t_flex=15, s_flexN=30, elbowN=10, s_flexF=40, elbowF=60)
    bottom = solve(q0, base + brace + [(2, lambda P: (P.elbow("N") - 165) / 6)], ex)
    pins = keep(bottom, ["heelN", "toeN", "heelF", "toeF"]) + [(3, lambda P, v=lean(bottom): (lean(P) - v) / 2)]
    q1 = bottom.q.copy(); q1[PI["elbowN"]] = math.radians(130)
    under_chest = lambda P: P.p("chest") - 0.10 * P.up_t() + 0.07 * P.ant_t() + 0.015 * P.lat_p()
    inward = lambda f: [(2, lambda P: (float((dumbbell(P, "N")[0] - P.p("chest")) @ P.lat_p()) - (0.015 * f + float((dumbbell(bottom, "N")[0] - bottom.p("chest")) @ bottom.lat_p()) * (1 - f))) * 100)]
    top = solve(q1, pins + base + brace + [(2, lambda P: (P.elbow("N") - 45) / 6)] + inward(1.0) +
                [(1, lambda P: list((dumbbell(P, "N")[0] - under_chest(P)) * 60))], ex)
    middle = solve((bottom.q + top.q) / 2, pins + base + brace + [(2, lambda P: (P.elbow("N") - 100) / 6)] + inward(0.6), ex)
    checks = [chk("CC1", "all", "Back of the arm braced on the inner thigh", lambda P: float(np.linalg.norm(P["elbowN"] + 0.03 * unit(P["shoulderN"] - P["elbowN"]) - brace_pt(P))), 0, 0.04, " H"),
              chk("CC6", "all", "Upper arm stays still, pointing down", lambda P: from_down(P["elbowN"] - P["shoulderN"]), 0, 30),
              chk("CC2", "bottom", "Arm long at the bottom", lambda P: P.elbow("N"), 155, 180),
              chk("CC3", "top", "Elbow fully bent at the top", lambda P: P.elbow("N"), 30, 60),
              chk("CC4", "all", "Leaning forward from the hips, back flat", lean, 30, 55),
              chk("CC7", "all", "Other hand resting on the other thigh", lambda P: float(np.linalg.norm(P.p("palmF") - (P["hipF"] + 0.6 * (P["kneeF"] - P["hipF"]) + 0.055 * Y))), 0, 0.04, " H"),
              chk("CC5", "all", "Sitting on the bench", lambda P: abs(seat_gap(P, CHAIR)), 0, 0.008, " H"),
              chk("CC8", "top", "Dumbbell finishes under the chest, near the middle (side gap from chest centre)", lambda P: abs(float((dumbbell(P, "N")[0] - P.p("chest")) @ P.lat_p())), 0, 0.04, " H"),
              chk("CC9", "top", "Dumbbell close in under the chest", lambda P: float(np.linalg.norm(dumbbell(P, "N")[0] - P.p("chest"))), 0, 0.17, " H")]
    return dict(slug="concentration-curl", name="Concentration curl", camera=FRONT, extras=ex, stills=[("bottom", bottom), ("middle", middle), ("top", top)],
                pins=["heelN", "toeN", "heelF", "toeF"], pin_from="bottom", checks=checks, stand=False, loop=[("bottom", 500), ("middle", 350), ("top", 600), ("middle", 350)])

def wrist_curl(slug, name, reverse=False):
    ex = dict(grip=FIST, bells=bells2, boxes=[CHAIR])
    base = seated_base(0.22, 30)
    pron = 170 if reverse else 0
    on_thigh = [(2, lambda P, s=s: list((P["wrist" + s] - (P["knee" + s] + np.array([0.035, 0.055, 0]))) * 100)) for s in "NF"] + \
               [(2, lambda P, s=s: (P["elbow" + s][1] - (P["hip" + s][1] + 0.06)) * 100) for s in "NF"] + \
               [(1, lambda P, s=s: (deg_(P, "pron" + s) - pron) / 10) for s in "NF"]
    q0 = q_from(px=-0.03, py=0.32, h_flexN=90, h_flexF=90, kneeN=90, kneeF=90, l_flex=10, t_flex=10, s_flexN=50, s_flexF=50, elbowN=60, elbowF=60, pronN=pron, pronF=pron)
    lo_w, hi_w = (-50, 40)
    sign = 1 if not reverse else -1
    down = solve(q0, base + on_thigh + [(2, lambda P, s=s: (deg_(P, "w_flex" + s) - sign * -45) / 6) for s in "NF"], ex)
    pins = keep(down, ["heelN", "toeN", "heelF", "toeF", "wristN", "wristF"])
    up = solve(down.q, pins + base + on_thigh + [(2, lambda P, s=s: (deg_(P, "w_flex" + s) - sign * 40) / 6) for s in "NF"], ex)
    checks = [chk("WC1", "all", "Forearms resting on the thighs, wrists past the knees", lambda P: abs(P["wristN"][1] - (P["kneeN"][1] + 0.055)), 0, 0.03, " H"),
              chk("WC2", "down", "Wrist bends down at the bottom", lambda P: abs(deg_(P, "w_flexN")), 30, 70),
              chk("WC3", "up", "Wrist bends up at the top", lambda P: abs(deg_(P, "w_flexN")), 30, 60),
              chk("WC4", "all", "Palms " + ("down" if reverse else "up"), lambda P: deg_(P, "pronN"), pron - 20, pron + 20)]
    return dict(slug=slug, name=name, camera=lambda: Camera([0.35, -0.3, -1], dist=3.2), extras=ex, stills=[("down", down), ("up", up)],
                focus=["hipN", "kneeN", "elbowN", "wristN", "handN", "shoulderN", "headC"], pad=0.09,
                pins=["heelN", "toeN", "heelF", "toeF", "wristN", "wristF"], pin_from="down", checks=checks, stand=False, loop=[("down", 600), ("up", 600)])

EX = {
    "dumbbell-curl": lambda: curl("dumbbell-curl", "Dumbbell curl", 0),
    "hammer-curl": lambda: curl("hammer-curl", "Hammer curl", 90),
    "reverse-curl": lambda: curl("reverse-curl", "Reverse curl", 170, "reverse"),
    "dumbbell-drag-curl": lambda: curl("dumbbell-drag-curl", "Dumbbell drag curl", 0, "drag"),
    "cross-body-hammer-curl": lambda: curl("cross-body-hammer-curl", "Cross-body hammer curl", 90, "cross"),
    "concentration-curl": concentration,
    "standing-dumbbell-press": lambda: press("standing-dumbbell-press", "Standing dumbbell press"),
    "arnold-press": lambda: press("arnold-press", "Arnold press", arnold=True),
    "seated-dumbbell-shoulder-press": lambda: press("seated-dumbbell-shoulder-press", "Seated dumbbell shoulder press", seated=True),
    "dumbbell-lateral-raise": lambda: raise_("dumbbell-lateral-raise", "Dumbbell lateral raise", "lateral"),
    "dumbbell-front-raise": lambda: raise_("dumbbell-front-raise", "Dumbbell front raise", "front"),
    "dumbbell-reverse-fly": lambda: raise_("dumbbell-reverse-fly", "Dumbbell reverse fly", "rear"),
    "overhead-dumbbell-extension": overhead_ext,
    "dumbbell-kickback": kickback,
    "dumbbell-shrug": shrug,
    "dumbbell-farmer-carry": lambda: carry("dumbbell-farmer-carry", "Dumbbell farmer carry"),
    "suitcase-carry": lambda: carry("suitcase-carry", "Suitcase carry", suitcase=True),
    "dumbbell-wrist-curl": lambda: wrist_curl("dumbbell-wrist-curl", "Dumbbell wrist curl"),
    "dumbbell-reverse-wrist-curl": lambda: wrist_curl("dumbbell-reverse-wrist-curl", "Dumbbell reverse wrist curl", reverse=True),
}

def frame_for(spec, cam, poses):
    """Shared framing; a spec may ask for a close-up on some joints (e.g. the hands in a wrist curl)."""
    frame = fit_frame(poses, cam)
    if spec.get("focus"):
        from draw3d import W, HH
        pts = [P[n] for P in poses for n in spec["focus"]]
        cam.target = np.mean(pts, axis=0)
        xy = [cam.project(p)[:2] for p in pts]
        xs, ys = [a for a, _ in xy], [b for _, b in xy]
        pad = spec.get("pad", 0.12)
        sc = min(W / (max(xs) - min(xs) + 2 * pad), HH / (max(ys) - min(ys) + 2 * pad))
        frame = ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, sc)
    elif spec.get("frame_pts"):            # props that must stay in the picture (e.g. a pull-up bar above the head)
        from draw3d import W, HH
        from model3d import surface_spheres
        pts = [c for P in poses for c, _ in surface_spheres(P)] + [np.asarray(p, float) for p in spec["frame_pts"]]
        xy = [cam.project(p)[:2] for p in pts]
        xs, ys = [a for a, _ in xy], [b for _, b in xy]
        m = 60
        sc = min((W - 2 * m) / max(max(xs) - min(xs), 1e-6), (HH - 2 * m) / max(max(ys) - min(ys), 1e-6), 560)
        frame = ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, sc)
    return frame

def evaluate(spec):
    cam = spec["camera"]()
    poses = [P for _, P in spec["stills"]]
    frame = frame_for(spec, cam, poses)
    ex = spec["extras"]
    F.COVERAGE = lambda P: coverage_z(P, cam, frame, f"/tmp/covz_{spec['slug']}.png", ex)
    if not spec["pins"]:
        spec = dict(spec, pins=["heelN"], pin_from=spec["stills"][0][0])
        rows = [r for r in F.evaluate3(spec) if r["id"] != "0.2"]
    else:
        rows = F.evaluate3(spec)
    for name, P in spec["stills"]:
        if spec.get("stand", True):
            b = abs(com_b(P)[0] - midfoot(P)[0])
            rows.append(dict(id="0.10", still=name, text="Body balanced over the feet (centre of mass vs mid-foot)", value=b, lo=0, hi=0.04, unit=" H", ok=b <= 0.04))
        sc = max(self_collision(P)) / 300
        ft = max([F.foot_turn(P, s) for s in spec.get("turn_feet", "NF")] or [0.0])
        rows.append(dict(id="0.11", still=name, text="Toes point forward (turn-out)", value=ft, lo=0, hi=spec.get("turn_max", 25), unit="°", ok=ft <= spec.get("turn_max", 25)))
        rows.append(dict(id="0.9", still=name, text="No body part passes through another", value=sc, lo=0, hi=0.004, unit=" H", ok=sc <= 0.004))
        bs = bell_spheres(ex["bells"](P)) if ex.get("bells") else []
        from model3d import surface_spheres
        pen = 0.0
        from model3d import torso_points
        tp = [(c, 0.0) for c in torso_points(P, 10)]
        for bx in ex.get("boxes", []):
            for c, r in surface_spheres(P) + bs + tp:
                pen = max(pen, box_pen(c, r, bx))
        for c, r in bs:
            pen = max(pen, r - c[1])
        rows.append(dict(id="0.4b", still=name, text="Body (torso included) and dumbbells clear of props and floor", value=pen, lo=0, hi=0.008, unit=" H", ok=pen <= 0.008))
    return rows

def render(spec):
    d = os.path.join(OUT, spec["slug"]); os.makedirs(d, exist_ok=True)
    cam = spec["camera"]()
    poses = dict(spec["stills"])
    frame = frame_for(spec, cam, list(poses.values()))
    files = {}
    for name, P in poses.items():
        f = os.path.join(d, name.replace(" ", "_") + ".png")
        render_z(P, cam, frame, f, extras=spec["extras"])
        files[name] = f
    frames = [Image.open(files[n]).convert("RGB") for n, _ in spec["loop"]]
    frames[0].save(os.path.join(d, spec["slug"] + ".gif"), save_all=True, append_images=frames[1:], duration=[t for _, t in spec["loop"]], loop=0)
    np.save(os.path.join(d, "q.npy"), np.array([P.q for _, P in spec["stills"]]))
    return files

if __name__ == "__main__":
    import run
    os.makedirs(OUT, exist_ok=True)
    which = sys.argv[1:] or list(EX)
    for slug in which:
        t = time.time()
        try:
            spec = EX[slug](); rows = evaluate(spec); files = render(spec)
        except Exception:
            print("ERROR", slug); traceback.print_exc(); continue
        bad = [x for x in rows if not x["ok"]]
        print(f"{slug:32} {len(rows)-len(bad):3}/{len(rows)}  {time.time()-t:6.1f}s  " + "; ".join(f'{b["id"]}@{b["still"]} {b["text"][:40]}={b["value"]:.3g}' for b in bad), flush=True)
        json.dump(dict(slug=slug, name=spec["name"], rows=rows, files=files), open(os.path.join(OUT, slug, "result.json"), "w"), default=float)
    res = [json.load(open(os.path.join(OUT, s, "result.json"))) for s in EX if os.path.exists(os.path.join(OUT, s, "result.json"))]
    for i in range(0, len(res), 6):
        run.sheet(res[i:i + 6], os.path.join(OUT, f"sheet_{i//6+1}.png"), f"Batch 2a · page {i//6+1}")
