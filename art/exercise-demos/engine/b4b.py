"""Batch 4b: floor and side moves, no gym kit: wide / pike / handstand push-ups, face-down back raises,
bird dog, side planks, Russian twist (IK rig + depth renderer)."""
import os, sys, json, math, time, traceback
import numpy as np
from scipy.spatial.transform import Rotation as _Rot
from paths import OUT_ROOT
from rig import fk, q_from, PI, box_pen, hand_turn, keep_hands, self_collision, _pt_seg
from model3d import unit, torso_points, surface_spheres
from draw3d import Camera
import front as F
import b2a
from b2a import X, Y, Z, chk, deg_, lean, palm, aim, keep, y_, TRUE_SIDE, FRONT34, solve
from b2b import torso_band, glutes, upper_back
from b4a import wall_at, box_gap_x

OUT = os.path.join(OUT_ROOT, "batch4b")
OPEN = {"N": "open", "F": "open"}
FIST2 = {"N": "fist", "F": "fist"}
TOWEL = "#7FA7B5"
L_ARM = 0.186 + 0.146
SROT = 40
SHOULDER_W = 0.259             # true shoulder width (same measure as batch 3 grip widths)

def HIGH34(): return Camera([-0.55, -0.45, -1], dist=3.0)        # raised side three-quarter, a little toward the head
def RAISED_SIDE(): return Camera([0.0, -0.32, -1], dist=3.1)
def HEAD34(): return Camera([-0.9, -0.55, -0.55], dist=3.0)      # raised, from the head end and the near side

def root(ant, up):
    ant = unit(np.asarray(ant, float)); up = unit(np.asarray(up, float))
    return _Rot.from_matrix(np.column_stack([ant, up, np.cross(ant, up)])).as_rotvec()

def qr(ant, up, **kw):
    q = q_from(**kw)
    q[PI["rx"]], q[PI["ry"]], q[PI["rz"]] = root(ant, up)
    return q

# ---------------- floor contact ----------------
def side_spheres(P, s, key):
    """Surface spheres of one limb part: th, sh, ua, fa, hand, foot."""
    sp = surface_spheres(P); base = 0 if s == "N" else 25
    rng = dict(th=(0, 5), sh=(5, 10), ua=(10, 15), fa=(15, 20), hand=(20, 22), foot=(22, 25))[key]
    return sp[base + rng[0]: base + rng[1]]

def low(items): return min(float(c[1] - r) for c, r in items)
def torso_low(P, lo=-0.06, hi=0.33): return min(float(p[1]) for p, _ in torso_band(P, lo, hi))
def on_floor(items_fn, w=3, h=0.0): return (w, lambda P: (low(items_fn(P)) - h) * 100)
def off_floor(items_fn, h, w=3): return (w, lambda P: max(0.0, h - low(items_fn(P))) * 100)

def flat_hand(s, out_dir, w=2):
    """Palm flat on the floor, fingers pointing along out_dir (horizontal)."""
    od = unit(np.asarray(out_dir, float))
    return [y_("wrist" + s, 0.03, w), y_("hand" + s, 0.012, 1),
            (1, lambda P: list((unit(P["hand" + s] - P["wrist" + s]) * np.array([1, 0, 1]) - od) * 5)),
            (1, lambda P: (1 + float(palm(P, s) @ Y)) * 10)]

def hand_gap(P, s): return low(side_spheres(P, s, "hand"))

# ---------------- push-ups ----------------
def body_line(P):
    a = (P["ankleN"] + P["ankleF"]) / 2
    return F.ang(a, P.pelvis, P["neck"]) if hasattr(F, "ang") else b2a_ang(a, P.pelvis, P["neck"])

def b2a_ang(a, b, c):
    u, v = unit(a - b), unit(c - b)
    return math.degrees(math.acos(max(-1, min(1, float(u @ v)))))

def tuck(P, s):
    v = P["elbow" + s] - P["shoulder" + s]
    return math.degrees(math.atan2(abs(float(v @ P.lat_s())), max(1e-6, float(v @ -P.up_t()))))

def straight_body(w=2):
    return [(w, lambda P: (body_line(P) - 180) / 5), (2, lambda P: (P["hipN"][1] - P["hipF"][1]) * 100),
            (1, lambda P: (P.knee("N") - 178) / 8), (1, lambda P: (P.knee("F") - 178) / 8)]

def wide_push_up():
    yaw = math.radians(30)
    out_N, out_F = np.array([math.cos(yaw), 0, math.sin(yaw)]), np.array([math.cos(yaw), 0, -math.sin(yaw)])
    on_toes = [y_("toeN", 0.0), y_("toeF", 0.0), (1, lambda P: (P["toeN"][2] - 0.07) * 100), (1, lambda P: (P["toeF"][2] + 0.07) * 100)]
    hands = flat_hand("N", out_N) + flat_hand("F", out_F)
    wide = [(2, lambda P: (P["wristN"][2] - 0.25) * 100), (2, lambda P: (P["wristF"][2] + 0.25) * 100),
            (2, lambda P: (P["wristN"][0] - P["shoulderN"][0] - 0.02) * 100), (2, lambda P: (P["wristF"][0] - P["shoulderF"][0] - 0.02) * 100)]
    arms = [(1, lambda P, s=s: (P.elbow(s) - 176) / 8) for s in "NF"]
    neck = [(2, lambda P: deg_(P, "n_flex") / 4), (2, lambda P: deg_(P, "n_turn") / 4)]
    q0 = qr((0.29, -0.96, 0), (0.96, 0.29, 0), py=0.33, s_flexN=80, s_flexF=80, s_abdN=40, s_abdF=40, pronN=160, pronF=160)
    top = solve(q0, on_toes + hands + wide + straight_body() + arms + neck, {})
    pins = keep(top, ["wristN", "wristF", "handN", "handF", "toeN", "toeF"], 20) + keep_hands(top, "NF", w=2)
    sym = [(2, lambda P: (P.elbow("N") - P.elbow("F")) / 4), (2, lambda P: (P["chest"][2]) * 100)] + \
          [(3, lambda P, s=s: (P["elbow" + s][2] - P["wrist" + s][2]) * 100) for s in "NF"]
    q = top.q.copy()
    for s in "NF":
        q[PI["elbow" + s]] = max(q[PI["elbow" + s]], math.radians(20))
    for t in np.linspace(1 / 6, 1.0, 6):
        d = top["chest"][1] + (0.065 - top["chest"][1]) * t
        P = solve(q, pins + straight_body() + sym + neck + [(4, lambda P, d=d: (P["chest"][1] - d) * 100)], {}); q = P.q
    bottom = P
    middle = solve((top.q + bottom.q) / 2, pins + straight_body() + sym + neck +
                   [(2, lambda P: (P["chest"][1] - (top["chest"][1] + bottom["chest"][1]) / 2) * 100)], {})
    sw = lambda P: abs(P["shoulderN"][2] - P["shoulderF"][2])
    checks = [chk("WP1", "top", "Hands much wider than the shoulders (hand gap / shoulder width)", lambda P: abs(P["wristN"][2] - P["wristF"][2]) / SHOULDER_W, 1.6, 2.4, "x"),
              chk("WP2", "top", "Both arms straight", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              chk("WP3", "bottom", "Chest about a fist from the floor", lambda P: P["chest"][1], 0.03, 0.08, " H"),
              chk("WP4", "bottom", "Elbows well bent", lambda P: max(P.elbow("N"), P.elbow("F")), 70, 115),
              chk("WP5", "bottom", "Elbows out to the sides, not tucked (angle from the body)", lambda P: min(tuck(P, "N"), tuck(P, "F")), 45, 80),
              chk("WP6", "all", "Body in one straight line", body_line, 168, 180),
              chk("WP7", "all", "Hips level", lambda P: abs(P["hipN"][1] - P["hipF"][1]), 0, 0.02, " H"),
              chk("WP8", "all", "Both sides match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5),
              chk("P12", "all", "Hands flat on the floor", lambda P: max(abs(hand_gap(P, "N")), abs(hand_gap(P, "F"))), 0, 0.006, " H")]
    return dict(slug="wide-push-up", name="Wide push-up", camera=HIGH34, extras=dict(grip=OPEN),
                stills=[("top", top), ("middle", middle), ("bottom", bottom)], pins=["wristN", "wristF", "toeN", "toeF"], pin_from="top",
                planted_hands="NF", checks=checks, stand=False, turn_feet="",
                loop=[("top", 600), ("middle", 300), ("bottom", 600), ("middle", 300)])

def flare(P, s):
    """How far the upper arm points out to the side (0 = along the body, 90 = straight out sideways), degrees."""
    v = unit(P["elbow" + s] - P["shoulder" + s])
    return math.degrees(math.asin(max(-1, min(1, float(v @ lat_out(P, s))))))

def press_arms(flare_deg, w=3):
    """Pressing from the floor (pike / handstand): forearms close to upright, elbows bend out to the sides (reference photos)."""
    return [(4, lambda P, s=s: max(0.0, forearm_lean(P, s) - 12) / 3) for s in "NF"] + \
           [(w, lambda P, s=s: (flare(P, s) - flare_deg) / 5) for s in "NF"] + [(3, lambda P: (P.elbow("N") - P.elbow("F")) / 3)]

def press_checks(prefix, flo, fhi):
    return [chk(prefix + "a", "bottom", "Forearms close to upright, wrists under the elbows (forearm lean)", lambda P: max(forearm_lean(P, s) for s in "NF"), 0, 20),
            chk(prefix + "b", "bottom", "Elbows bend out to the sides, not back or forward (upper arm out from the body)", lambda P: min(flare(P, s) for s in "NF"), flo, fhi)]

def pike_family(slug, name, chair=False):
    """Inverted V on the hands; lower the top of the head toward the floor just in front of the hands, elbows out to the sides."""
    SEAT = 0.26
    hw = 0.21                                                       # hands ~1.6x shoulder width, as in the reference
    hands = flat_hand("N", [1, 0, 0.25]) + flat_hand("F", [1, 0, -0.25])
    width = [(2, lambda P: (P["wristN"][2] - hw) * 100), (2, lambda P: (P["wristF"][2] + hw) * 100), (1, lambda P: P["wristN"][0] * 100)]
    legs = [(2, lambda P, s=s: (P.knee(s) - 176) / 6) for s in "NF"] + [(1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.14) * 100)]
    neck = [(5, lambda P: deg_(P, "n_flex") / 3), (3, lambda P: deg_(P, "n_turn") / 3), (3, lambda P: deg_(P, "n_bend") / 3)]
    flat = [(3, lambda P: (deg_(P, "t_flex")) / 3), (2, lambda P: deg_(P, "l_flex") / 4)]
    square = [(3, lambda P: float(P.lat_s() @ X) * 100), (3, lambda P: float(P.lat_s() @ Y) * 100), (3, lambda P: float(P.lat_p() @ X) * 100)]
    ex = dict(grip=OPEN)
    if chair:
        seat = dict(c=np.array([-0.50, SEAT / 2, 0.0]), ax=np.diag([0.14, SEAT / 2, 0.16]), color="#A0866A")
        back = dict(c=np.array([-0.62, SEAT + 0.20, 0.0]), ax=np.diag([0.02, 0.20, 0.16]), color="#8E7458")
        ex["boxes"] = [seat, back]
        feet = [(3, lambda P, s=s: (P["toe" + s][1] - SEAT) * 100) for s in "NF"] + [(2, lambda P, s=s: (P["toe" + s][0] + 0.44) * 100) for s in "NF"]
        hips = [(3, lambda P: (P.pelvis[0] - (P["shoulderN"][0] + P["shoulderF"][0]) / 2 + 0.02) * 100)]      # hips stacked over the shoulders
        q0 = qr((-1, 0, 0), (0, -1, 0), px=0.0, py=0.68, h_flexN=90, h_flexF=90, s_flexN=170, s_flexF=170, pronN=160, pronF=160, dorsiN=-30, dorsiF=-30)
    else:
        feet = [y_("toeN", 0.0), y_("toeF", 0.0), y_("heelN", 0.06, 1), y_("heelF", 0.06, 1)]
        hips = [(3, lambda P: (hip_angle(P) - 75) / 4)]
        q0 = qr((-0.78, -0.62, 0), (0.62, -0.78, 0), px=-0.20, py=0.62, h_flexN=100, h_flexF=100, s_flexN=150, s_flexF=150, s_abdN=15, s_abdF=15, pronN=160, pronF=160)
    common = hands + width + legs + neck + flat + square + ([] if chair else feet)
    top = solve(q0, common + (feet if chair else []) + hips + [(2, lambda P, s=s: (P.elbow(s) - 176) / 6) for s in "NF"], ex)
    pins = keep(top, ["wristN", "wristF", "handN", "handF", "toeN", "toeF"], 25) + keep_hands(top, "NF", w=5)
    hip_keep = [(1, lambda P, v=hip_angle(top): max(0.0, hip_angle(P) - v - 5) / 4)] if not chair else hips
    # Bottom built from the reference photo: shoulders come forward over the hands at about elbow height, elbows go out
    # to the sides and a little back (upper arms near level), forearms lean forward to the hands, the top of the head
    # lands just in front of the hands.
    def el_t(s, f):
        o = 1.0 if s == "N" else -1.0
        return top["wrist" + s] + f * np.array([-0.09, 0.0, 0.05 * o]) + np.array([0, 0.12 + (1 - f) * 0.2, 0])
    def sh_t(s, f):
        o = 1.0 if s == "N" else -1.0
        b = np.array([0.0, 0.24 if chair else 0.19, top["shoulder" + s][2]])      # torso upright on the chair: shoulders a little higher
        return top["shoulder" + s] + f * (b - top["shoulder" + s])
    def arm_t(f, w=4):
        return [(w, lambda P, s=s: list((P["elbow" + s] - el_t(s, f)) * 100)) for s in "NF"] + \
               [(3, lambda P, s=s: list((P["shoulder" + s] - sh_t(s, f)) * 100)) for s in "NF"] + [(3, lambda P: (P.elbow("N") - P.elbow("F")) / 3)]
    q = top.q.copy()
    if chair:          # torso upright over the hands: press like the wall handstand (forearms upright, elbows out to the sides)
        for s in "NF":
            q[PI["elbow" + s]] = math.radians(40); q[PI["s_abd" + s]] += math.radians(30); q[PI["s_rot" + s]] = math.radians(40)
        for t in np.linspace(0.25, 1.0, 4):
            d = crown(top)[1] + (0.035 - crown(top)[1]) * t
            P = solve(q, pins + common + hip_keep + press_arms(15 + 55 * t) + [(3, lambda P, d=d: (crown(P)[1] - d) * 100),
                                                                               (2, lambda P, t=t: (crown_ahead(P) - 0.05) * 100 * t)], ex); q = P.q
        bottom = P
        middle = solve((top.q + bottom.q) / 2, pins + common + hip_keep + press_arms(40) +
                       [(3, lambda P: (crown(P)[1] - (crown(top)[1] + crown(bottom)[1]) / 2) * 100)], ex)
    else:
        for s in "NF":
            q[PI["elbow" + s]] = math.radians(60); q[PI["s_abd" + s]] += math.radians(25)
        for f in np.linspace(0.25, 1.0, 4):
            P = solve(q, pins + common + hip_keep + arm_t(f) + [(2, lambda P, f=f: (crown_ahead(P) - 0.07 * f) * 100)], ex); q = P.q
        bottom = solve(q, pins + common + hip_keep + arm_t(1.0) + [(3, lambda P: (crown(P)[1] - 0.05) * 100), (2, lambda P: (crown_ahead(P) - 0.07) * 100)], ex)
        middle = solve((top.q + bottom.q) / 2, pins + common + hip_keep + arm_t(0.5, 2) +
                       [(3, lambda P: (crown(P)[1] - (crown(top)[1] + crown(bottom)[1]) / 2) * 100)], ex)
    checks = [chk("PK1", "top", "Arms straight at the top", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              chk("PK2", "bottom", "Top of the head close to the floor", lambda P: crown(P)[1], 0.02, 0.08, " H"),
              chk("PK3", "bottom", "Head goes slightly in front of the hands (a triangle)", crown_ahead, 0.03, 0.14, " H"),
              chk("PK4", "bottom", "Elbows bent", lambda P: max(P.elbow("N"), P.elbow("F")), 70, 115),
              chk("PK5", "all", "Hands wider than the shoulders (hand gap / shoulder width)", lambda P: abs(P["wristN"][2] - P["wristF"][2]) / SHOULDER_W, 1.4, 1.8, "x"),
              chk("PK6", "all", "Legs straight", lambda P: min(P.knee("N"), P.knee("F")), 165, 180),
              chk("PK7", "all", "Back flat (lower vs upper back)", lambda P: P.spine_bend(), 0, 6),
              chk("P12", "all", "Hands flat on the floor", lambda P: max(abs(hand_gap(P, "N")), abs(hand_gap(P, "F"))), 0, 0.006, " H"),
              chk("C10", "all", "Both arms match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5)]
    if chair:
        checks += press_checks("PK10", 35, 85)
    else:
        checks += [chk("PK10a", "bottom", "Forearms lean only a little (elbows stay well off the floor)", lambda P: max(forearm_lean(P, s) for s in "NF"), 0, 45),
                   chk("PK10b", "bottom", "Elbows bend out to the sides (upper arm out from the body)", lambda P: min(flare(P, s) for s in "NF"), 40, 80),
                   chk("PK11", "bottom", "Upper arms about level (elbows near shoulder height)", lambda P: max(abs(P["elbow" + s][1] - P["shoulder" + s][1]) for s in "NF"), 0, 0.07, " H")]
    if chair:
        checks += [chk("FE1", "all", "Hips stacked over the shoulders (front-back)", lambda P: abs(P.pelvis[0] - (P["shoulderN"][0] + P["shoulderF"][0]) / 2), 0, 0.06, " H"),
                   chk("FE2", "all", "Toes on the chair seat", lambda P: max(abs(P["toeN"][1] - SEAT), abs(P["toeF"][1] - SEAT)), 0, 0.008, " H")]
    else:
        checks += [chk("PK8", "all", "Hips high: upside-down V (shoulder-hip-ankle angle)", hip_angle, 55, 100),
                   chk("PK9", "all", "Hips stay high (hips above the shoulders)", lambda P: P.pelvis[1] - (P["shoulderN"][1] + P["shoulderF"][1]) / 2, 0.15, 0.6, " H")]
    return dict(slug=slug, name=name, camera=HIGH34, extras=ex, stills=[("top", top), ("middle", middle), ("bottom", bottom)],
                pins=["wristN", "wristF", "toeN", "toeF"], pin_from="top", planted_hands="NF", checks=checks, stand=False, turn_feet="",
                loop=[("top", 600), ("middle", 350), ("bottom", 600), ("middle", 350)])

def forearm_lean(P, s):
    v = unit(P["elbow" + s] - P["wrist" + s])
    return math.degrees(math.acos(max(-1, min(1, float(v @ Y)))))

def crown(P): return P["headC"] + 0.068 * unit(P["headC"] - P["neck"])
def crown_ahead(P): return float(crown(P)[0] - (P["wristN"][0] + P["wristF"][0]) / 2)
def crown_x(P): return crown_ahead(P)
def hip_angle(P):
    a = (P["ankleN"] + P["ankleF"]) / 2; sh = (P["shoulderN"] + P["shoulderF"]) / 2
    return b2a_ang(sh, P.pelvis, a)

def HSPU_CAM(): return Camera([0.75, -0.12, -0.65], dist=3.3)       # in front of the chest, a little to the side (like the reference photo)

def wall_hspu():
    """Handstand, back to the wall with the heels resting on it; elbows bend out to the sides with forearms upright,
    lowering the top of the head toward a folded towel just in front of the hands (reference photo)."""
    WALL = 0.30
    towel = dict(c=np.array([-0.03, 0.012, 0.0]), ax=np.diag([0.10, 0.012, 0.13]), color=TOWEL)
    ex = dict(grip=OPEN, boxes=[wall_at(WALL), towel], draw_boxes=[])
    hw = 0.22                                                       # hands ~1.7x shoulder width, as in the reference
    hands = flat_hand("N", [-1, 0, 0.35]) + flat_hand("F", [-1, 0, -0.35])      # fingers forward and a little out
    width = [(2, lambda P: (P["wristN"][2] - hw) * 100), (2, lambda P: (P["wristF"][2] + hw) * 100), (2, lambda P: P["wristN"][0] * 100)]
    heels = [(3, lambda P, s=s: (P["heel" + s][0] - (WALL - 0.03)) * 100) for s in "NF"] + [(1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.12) * 100)]
    legs = [(2, lambda P, s=s: (P.knee(s) - 176) / 6) for s in "NF"] + [(2, lambda P, s=s: (deg_(P, "dorsi" + s) + 30) / 6) for s in "NF"]
    neck = [(5, lambda P: deg_(P, "n_flex") / 3), (3, lambda P: deg_(P, "n_turn") / 3), (3, lambda P: deg_(P, "n_bend") / 3)]
    flat = [(3, lambda P: deg_(P, "t_flex") / 3), (2, lambda P: deg_(P, "l_flex") / 4)]
    line = [(4, lambda P: (body_line_hs(P) - 178) / 5)]
    square = [(3, lambda P: float(P.lat_s() @ X) * 100), (3, lambda P: float(P.lat_s() @ Y) * 100), (3, lambda P: float(P.lat_p() @ X) * 100)]
    common = hands + width + heels + legs + neck + flat + line + square
    q0 = qr((-1, 0, 0), (0, -1, 0), py=0.90, px=0.05, s_flexN=165, s_flexF=165, s_abdN=20, s_abdF=20, pronN=160, pronF=160)
    top = solve(q0, common + [(2, lambda P, s=s: (P.elbow(s) - 176) / 6) for s in "NF"], ex)
    pins = keep(top, ["wristN", "wristF", "handN", "handF"], 25) + keep_hands(top, "NF", w=8)
    q = top.q.copy()
    for s in "NF":
        q[PI["elbow" + s]] = math.radians(40); q[PI["s_abd" + s]] += math.radians(30); q[PI["s_rot" + s]] = math.radians(40)
    for t in np.linspace(0.25, 1.0, 4):
        d = crown(top)[1] + (0.04 - crown(top)[1]) * t
        P = solve(q, pins + common + press_arms(15 + 55 * t) + [(3, lambda P, d=d: (crown(P)[1] - d) * 100),
                                                                (2, lambda P, t=t: (-crown_ahead(P) - 0.05) * 100 * t)], ex); q = P.q
    bottom = P
    middle = solve((top.q + bottom.q) / 2, pins + common + press_arms(40) +
                   [(3, lambda P: (crown(P)[1] - (crown(top)[1] + crown(bottom)[1]) / 2) * 100)], ex)
    checks = [chk("HS1", "top", "Arms straight at the top", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              chk("HS2", "all", "Heels resting on the wall", lambda P: max(abs(P["heel" + s][0] - (WALL - 0.03)) for s in "NF"), 0, 0.012, " H"),
              chk("HS3", "all", "Body straight from shoulders to heels", body_line_hs, 165, 180),
              chk("HS4", "bottom", "Top of the head lowered close to the towel", lambda P: crown(P)[1] - 0.024, 0.0, 0.05, " H"),
              chk("HS5", "bottom", "Head level with or slightly in front of the hands", lambda P: -crown_ahead(P), 0.0, 0.12, " H"),
              chk("HS6", "bottom", "Elbows bent", lambda P: max(P.elbow("N"), P.elbow("F")), 70, 115),
              chk("HS7", "all", "Hands wider than the shoulders (hand gap / shoulder width)", lambda P: abs(P["wristN"][2] - P["wristF"][2]) / SHOULDER_W, 1.5, 1.9, "x"),
              chk("HS8", "all", "Legs straight and together", lambda P: min(P.knee("N"), P.knee("F")), 165, 180),
              chk("HS9", "all", "Body square to the wall, not twisted", lambda P: math.degrees(math.asin(min(1, abs(float(P.lat_s() @ X))))), 0, 6),
              chk("P12", "all", "Hands flat on the floor", lambda P: max(abs(hand_gap(P, "N")), abs(hand_gap(P, "F"))), 0, 0.006, " H"),
              chk("C10", "all", "Both arms match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5)] + press_checks("HS10", 35, 85)
    return dict(slug="wall-handstand-push-up", name="Wall handstand push-up", camera=HSPU_CAM, extras=ex,
                stills=[("top", top), ("middle", middle), ("bottom", bottom)], pins=["wristN", "wristF"], pin_from="top",
                planted_hands="NF", checks=checks, stand=False, turn_feet="", loop=[("top", 600), ("middle", 450), ("bottom", 600), ("middle", 450)])

def body_line_hs(P):
    sh = (P["shoulderN"] + P["shoulderF"]) / 2; a = (P["ankleN"] + P["ankleF"]) / 2
    return b2a_ang(sh, P.pelvis, a)

# ---------------- face-down back work ----------------
def towel_box(P):
    """Folded towel under the forehead (placed from the resting pose)."""
    f = P["headC"] + 0.064 * P.ant_t()
    return dict(c=np.array([f[0], 0.0125, 0.0]), ax=np.diag([0.09, 0.0125, 0.13]), color=TOWEL)

def prone_q(**kw):
    return qr((0, -1, 0), (1, 0, 0), py=0.10, **kw)

def belly_down(w=3): return [(w, lambda P: torso_low(P, -0.06, 0.12) * 100)]
def chest_down(w=3): return [(w, lambda P: torso_low(P, 0.18, 0.30) * 100)]
def legs_rest(w=2):
    return [on_floor(lambda P, s=s: side_spheres(P, s, "sh") + side_spheres(P, s, "foot"), w) for s in "NF"] + \
           [(1, lambda P, s=s: (P.knee(s) - 176) / 6) for s in "NF"] + [(1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.14) * 100)] + \
           [(1, lambda P, s=s: (deg_(P, "dorsi" + s) + 45) / 6) for s in "NF"]
def no_arch(w=3): return [(w, lambda P: deg_(P, "l_flex") / 3), (w, lambda P: deg_(P, "t_flex") / 3)]
def head_on_towel(tw, w=3):
    return [(w, lambda P: (P["headC"][1] - 0.064 - 0.025) * 100 if False else (low([(P["headC"], 0.064)]) - 2 * tw["ax"][1, 1]) * 100),
            (2, lambda P: deg_(P, "n_turn") / 4)]

def arm_dir_terms(dir_fn, lift, w=3, bend=None):
    """Arm points along dir_fn(P, s) from the shoulder (straight unless bend given), hand lifted `lift` off the floor."""
    t = []
    for s in "NF":
        t += [(w, lambda P, s=s: list((unit(P["wrist" + s] - P["shoulder" + s]) * np.array([1, 0, 1]) - unit(dir_fn(P, s) * np.array([1, 0, 1]))) * 30)),
              (w, lambda P, s=s: (P["wrist" + s][1] - lift) * 100)]
        if bend is None:
            t += [(2, lambda P, s=s: (P.elbow(s) - 174) / 6)]
    return t

def lat_out(P, s): return P.lat_s() if s == "N" else -P.lat_s()

def prone_raise(slug, name, kind):
    """kind: 'y' (Y lift), 'ytw' (Y, T and W lifts), 'angel' (arms sweep from the sides to overhead, hovering)."""
    rest_q = prone_q(s_flexN=165, s_flexF=165, s_abdN=20, s_abdF=20, pronN=90, pronF=90, dorsiN=-45, dorsiF=-45)
    if kind == "angel":
        rest_q = prone_q(s_flexN=0, s_flexF=0, pronN=10, pronF=10, dorsiN=-45, dorsiF=-45)
    base0 = belly_down() + chest_down() + legs_rest() + no_arch(2) + [(2, lambda P: deg_(P, "n_flex") / 4), (2, lambda P: deg_(P, "n_turn") / 4)]
    rest = solve(rest_q, base0 + [(2, lambda P, s=s: (P.elbow(s) - 174) / 6) for s in "NF"] +
                 [(1, lambda P: low(side_spheres(P, "N", "hand")) * 100), (1, lambda P: low(side_spheres(P, "F", "hand")) * 100)], {})
    tw = towel_box(rest)
    ex = dict(grip=OPEN, boxes=[tw])
    base = belly_down() + chest_down() + legs_rest() + no_arch() + head_on_towel(tw)
    pins = keep(rest, ["hipN", "hipF", "toeN", "toeF"], 3)
    thumbs_up = [(2, lambda P, s=s: aim(P, palm(P, s), -lat_out(P, s)) / 10) for s in "NF"]
    palms_down = [(2, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"]
    Ydir = lambda P, s: math.cos(math.radians(35)) * P.up_t() + math.sin(math.radians(35)) * lat_out(P, s)
    Tdir = lambda P, s: lat_out(P, s)
    def W_terms(lift):
        t = []
        for s in "NF":
            el = lambda P, s=s: P["shoulder" + s] + 0.186 * unit(lat_out(P, s) - 0.75 * P.up_t()) + np.array([0, lift, 0])
            t += [(3, lambda P, s=s, el=el: list((P["elbow" + s] - el(P)) * 100)), (2, lambda P, s=s: (P.elbow(s) - 95) / 6),
                  (2, lambda P, s=s: (P["wrist" + s][1] - lift - 0.01) * 100)]
        return t
    stills, checks = [], []
    lifted = lambda P: min(P["wristN"][1], P["wristF"][1])
    chest_chk = chk("PR1", "all", "Chest stays on the floor (no back arch)", lambda P: abs(torso_low(P, 0.18, 0.30)), 0, 0.012, " H")
    arch_chk = chk("PR2", "all", "Lower back not arched", lambda P: max(-deg_(P, "l_flex"), 0), 0, 6)
    head_chk = chk("PR3", "all", "Forehead resting on the towel", lambda P: abs(low([(P["headC"], 0.064)]) - 0.025), 0, 0.01, " H")
    if kind in ("y", "ytw"):
        q = rest.q.copy()
        ylift = solve(q, pins + base + arm_dir_terms(Ydir, 0.08) + thumbs_up, ex)
        stills += [("Y down", rest), ("Y lift", ylift)] if kind == "y" else [("Y lift", ylift)]
        checks += [chk("PY1", "Y lift", "Arms in a Y: about 35° out from the line of the body", lambda P: max(abs(arm_out(P, s) - 35) for s in "NF"), 0, 10),
                   chk("PY2", "Y lift", "Arms lifted off the floor", lifted, 0.05, 0.14, " H"),
                   chk("PY3", "Y lift", "Arms straight", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
                   chk("PY4", "Y lift", "Thumbs up (palms face in)", lambda P: max(aim(P, palm(P, s), -lat_out(P, s)) for s in "NF"), 0, 30)]
        if kind == "y":
            checks += [chk("PY5", "Y down", "Arms resting on the floor", lambda P: max(low(side_spheres(P, s, "hand")) for s in "NF"), 0, 0.012, " H")]
    if kind == "ytw":
        tlift = solve(stills[-1][1].q, pins + base + arm_dir_terms(Tdir, 0.08) + thumbs_up, ex)
        q = tlift.q.copy()
        for s in "NF":
            q[PI["elbow" + s]] = math.radians(80)
        wlift = solve(q, pins + base + W_terms(0.07) + palms_down + [(3, lambda P: (arm_out(P, "N") - arm_out(P, "F")) / 3)], ex)
        stills += [("T lift", tlift), ("W lift", wlift)]
        checks += [chk("PT1", "T lift", "Arms straight out to the sides (T)", lambda P: max(abs(arm_out(P, s) - 90) for s in "NF"), 0, 12),
                   chk("PT2", "T lift", "Arms lifted off the floor", lifted, 0.05, 0.14, " H"),
                   chk("PT3", "T lift", "Arms straight, thumbs up", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
                   chk("PW1", "W lift", "Elbows bent into a W", lambda P: max(abs(P.elbow(s) - 95) for s in "NF"), 0, 20),
                   chk("PW2", "W lift", "Elbows pulled down toward the ribs (upper arm angle from the body line)", lambda P: max(arm_out(P, s) for s in "NF"), 90, 150),
                   chk("PW3", "W lift", "Elbows and hands lifted off the floor (shoulder blades squeezed)", lambda P: min(P["elbowN"][1], P["elbowF"][1], lifted(P)), 0.04, 0.14, " H")]
    if kind == "angel":
        hover = 0.06
        sides = solve(rest.q, pins + base + arm_dir_terms(lambda P, s: -P.up_t() + 0.12 * lat_out(P, s), hover) + palms_down, ex)
        out = solve(sides.q, pins + base + arm_dir_terms(lambda P, s: lat_out(P, s), hover) + palms_down, ex)
        over = solve(out.q, pins + base + arm_dir_terms(lambda P, s: math.cos(math.radians(20)) * P.up_t() + math.sin(math.radians(20)) * lat_out(P, s), hover) +
                     [(2, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"], ex)
        stills += [("sides", sides), ("out", out), ("overhead", over)]
        checks += [chk("RA1", "all", "Arms hover off the floor the whole time", lifted, 0.03, 0.12, " H"),
                   chk("RA2", "all", "Arms straight", lambda P: min(P.elbow("N"), P.elbow("F")), 155, 180),
                   chk("RA3", "sides", "Start: arms by the sides", lambda P: max(arm_out(P, s) for s in "NF"), 160, 180),
                   chk("RA4", "out", "Arms swept out wide", lambda P: max(abs(arm_out(P, s) - 90) for s in "NF"), 0, 12),
                   chk("RA5", "overhead", "Arms swept above the head", lambda P: max(arm_out(P, s) for s in "NF"), 0, 30),
                   chk("RA6", "sides", "Palms down", lambda P: max(aim(P, palm(P, s), -Y) for s in "NF"), 0, 35)]
    checks += [chest_chk, arch_chk, head_chk, chk("PR4", "all", "Legs relaxed on the floor", lambda P: max(abs(low(side_spheres(P, s, "foot"))) for s in "NF"), 0, 0.012, " H"),
               chk("C10", "all", "Both arms match", lambda P: abs(arm_out(P, "N") - arm_out(P, "F")), 0, 6)]
    if kind == "y":
        loop = [("Y down", 600), ("Y lift", 900)]
    elif kind == "ytw":
        loop = [("Y lift", 900), ("T lift", 900), ("W lift", 900)]
    else:
        loop = [("sides", 500), ("out", 450), ("overhead", 550), ("out", 450)]
    return dict(slug=slug, name=name, camera=HEAD34, extras=ex, stills=stills, pins=["toeN", "toeF"], pin_from=stills[0][0],
                checks=checks, stand=False, turn_feet="", loop=loop)

def arm_out(P, s):
    """Angle of the arm from the line of the body toward the head, seen from above: 0 = overhead, 90 = straight out, 180 = by the side."""
    v = (P["wrist" + s] - P["shoulder" + s]) * np.array([1, 0, 1])
    return math.degrees(math.atan2(abs(float(v @ lat_out(P, s))), float(v @ P.up_t())))

def superman():
    rest_q = prone_q(s_flexN=172, s_flexF=172, s_abdN=8, s_abdF=8, pronN=10, pronF=10, dorsiN=-45, dorsiF=-45)
    base0 = belly_down() + chest_down() + legs_rest() + no_arch(2) + [(2, lambda P: deg_(P, "n_flex") / 4)]
    over = lambda P, s: P.up_t() + 0.12 * lat_out(P, s)
    rest = solve(rest_q, base0 + arm_dir_terms(over, 0.02) + [(1, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"], {})
    ex = dict(grip=OPEN)
    pins = keep(rest, ["hipN", "hipF"], 3)
    lift = belly_down(4) + [(3, lambda P: (torso_low(P, 0.24, 0.32) - 0.06) * 100)] + \
           [(3, lambda P, s=s: (low(side_spheres(P, s, "foot")) - 0.06) * 100) for s in "NF"] + \
           [(2, lambda P, s=s: (P.knee(s) - 175) / 6) for s in "NF"] + [(1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.14) * 100)] + \
           [(1, lambda P, s=s: (deg_(P, "dorsi" + s) + 45) / 6) for s in "NF"] + \
           [(3, lambda P: deg_(P, "t_flex") / 3), (2, lambda P: (deg_(P, "n_flex")) / 3), (2, lambda P: deg_(P, "n_turn") / 4)] + \
           arm_dir_terms(over, 0.0, w=1) + [(2, lambda P, s=s: (P["wrist" + s][1] - P["shoulder" + s][1] - 0.02) * 100) for s in "NF"] + \
           [(1, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"]
    q = rest.q.copy(); q[PI["l_flex"]] = math.radians(-12)
    top = solve(q, pins + lift, ex)
    checks = [chk("SM1", "top", "Chest lifted a little off the floor", lambda P: torso_low(P, 0.24, 0.32), 0.03, 0.10, " H"),
              chk("SM2", "top", "Arms lifted in line with the body", lambda P: min(P["wristN"][1], P["wristF"][1]), 0.06, 0.20, " H"),
              chk("SM3", "top", "Legs lifted a little", lambda P: min(low(side_spheres(P, s, "foot")) for s in "NF"), 0.03, 0.12, " H"),
              chk("SM4", "all", "Hips and belly stay on the floor", lambda P: torso_low(P, -0.06, 0.12), 0, 0.012, " H"),
              chk("SM5", "top", "Small lift: lower back arches only a little", lambda P: -deg_(P, "l_flex"), 0, 15),
              chk("SM6", "all", "Neck in line, eyes on the floor", lambda P: abs(deg_(P, "n_flex")), 0, 12),
              chk("SM7", "all", "Arms straight overhead", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("SM8", "all", "Legs straight", lambda P: min(P.knee("N"), P.knee("F")), 160, 180),
              chk("SM9", "rest", "Starts resting flat: hands and feet on the floor", lambda P: max(low(side_spheres(P, s, k)) for s in "NF" for k in ("hand", "foot")), 0, 0.012, " H")]
    return dict(slug="superman", name="Superman", camera=RAISED_SIDE, extras=ex, stills=[("rest", rest), ("top", top)], pins=[], pin_from="rest",
                checks=checks, stand=False, turn_feet="", loop=[("rest", 600), ("top", 1000)])

# ---------------- bird dog ----------------
def bird_dog():
    """All fours; near arm (N) reaches forward, far leg (F) reaches back, both level with the back."""
    ex = dict(grip=OPEN)
    hands = flat_hand("N", [1, 0, 0]) + flat_hand("F", [1, 0, 0])
    under = [(2, lambda P, s=s: (P["wrist" + s][0] - P["shoulder" + s][0]) * 100) for s in "NF"] + \
            [(2, lambda P, s=s: (P["wrist" + s][2] - P["shoulder" + s][2]) * 100) for s in "NF"]
    knees = [(3, lambda P, s=s: (low([(P["knee" + s], 0.037)])) * 100) for s in "NF"] + \
            [(2, lambda P, s=s: (P["knee" + s][0] - P["hip" + s][0]) * 100) for s in "NF"] + [(1, lambda P, s=s: (P["knee" + s][2] - P["hip" + s][2]) * 100) for s in "NF"]
    toes = [y_("toe" + s, 0.0, 2) for s in "NF"] + [(1, lambda P, s=s: (deg_(P, "dorsi" + s) - 5) / 6) for s in "NF"]
    spine = [(3, lambda P: deg_(P, "t_flex") / 3), (3, lambda P: deg_(P, "l_flex") / 3), (2, lambda P: deg_(P, "n_flex") / 4),
             (2, lambda P: deg_(P, "n_turn") / 4), (3, lambda P: (P["hipN"][1] - P["hipF"][1]) * 100), (2, lambda P: (P["shoulderN"][1] - P["shoulderF"][1]) * 100)]
    arms = [(2, lambda P, s=s: (P.elbow(s) - 175) / 6) for s in "NF"]
    q0 = qr((0, -1, 0), (1, 0, 0), py=0.30, h_flexN=90, h_flexF=90, kneeN=90, kneeF=90, s_flexN=75, s_flexF=75, pronN=160, pronF=160, dorsiN=5, dorsiF=5)
    table = solve(q0, hands + under + knees + toes + spine + arms, ex)
    pins = keep(table, ["wristF", "handF", "kneeN", "toeN"], 6) + keep_hands(table, "F", w=2)
    tilt = lambda P: math.degrees(math.asin(max(-1, min(1, float(P.up_t() @ Y)))))
    hold = [(3, lambda P, v=tilt(table): (tilt(P) - v) / 3)]
    reach_arm = [(3, lambda P: (P["wristN"][1] - P["shoulderN"][1]) * 100), (2, lambda P: (P["wristN"][2] - P["shoulderN"][2]) * 100),
                 (3, lambda P: (P.elbow("N") - 176) / 5), (2, lambda P: aim(P, palm(P, "N"), -P.lat_s()) / 10)]
    reach_leg = [(3, lambda P: (P["ankleF"][1] - P["hipF"][1]) * 100), (2, lambda P: (P["ankleF"][2] - P["hipF"][2]) * 100),
                 (3, lambda P: (P.knee("F") - 176) / 5), (1, lambda P: (deg_(P, "dorsiF") + 20) / 6)]
    q = table.q.copy(); q[PI["s_flexN"]] = math.radians(150); q[PI["h_flexF"]] = math.radians(10); q[PI["kneeF"]] = math.radians(30)
    reach = solve(q, pins + spine + hold + [(2, lambda P: (P.elbow("F") - 175) / 6)] + reach_arm + reach_leg, ex)
    ang_h = lambda a, b: math.degrees(math.atan2(abs(float(b[1] - a[1])), float(np.hypot(b[0] - a[0], b[2] - a[2]))))
    checks = [chk("BD1", "table", "Hands under the shoulders", lambda P: max(abs(P["wrist" + s][0] - P["shoulder" + s][0]) for s in "NF"), 0, 0.03, " H"),
              chk("BD2", "table", "Knees under the hips", lambda P: max(abs(P["knee" + s][0] - P["hip" + s][0]) for s in "NF"), 0, 0.04, " H"),
              chk("BD3", "reach", "Reaching arm straight and level with the back", lambda P: ang_h(P["shoulderN"], P["wristN"]), 0, 10),
              chk("BD3b", "reach", "Reaching arm straight", lambda P: P.elbow("N"), 165, 180),
              chk("BD4", "reach", "Back leg straight and level, not lifted too high", lambda P: ang_h(P["hipF"], P["ankleF"]), 0, 10),
              chk("BD4b", "reach", "Back leg straight", lambda P: P.knee("F"), 165, 180),
              chk("BD5", "all", "Hips level (no rolling open)", lambda P: abs(P["hipN"][1] - P["hipF"][1]), 0, 0.02, " H"),
              chk("BD6", "all", "Back flat, the same tilt as on all fours (tea cup stays on)", lambda P: abs(tilt(P) - tilt(table)), 0, 5),
              chk("BD7", "all", "Supporting arm straight", lambda P: P.elbow("F"), 165, 180),
              chk("P12", "all", "Supporting hand flat on the floor", lambda P: abs(hand_gap(P, "F")), 0, 0.006, " H")]
    return dict(slug="bird-dog", name="Bird dog", camera=RAISED_SIDE, extras=ex, stills=[("table", table), ("reach", reach)],
                pins=["wristF", "kneeN", "toeN"], pin_from="table", planted_hands="F", checks=checks, stand=False, turn_feet="",
                loop=[("table", 600), ("reach", 1000)])

# ---------------- side planks ----------------
# Lying on the far (F) side, head toward +x, chest facing the camera (+z); N is the top side (+y).
def side_q(**kw): return qr((0, 0, 1), (1, 0, 0), **kw)
def SIDE_PLANK_CAM(): return Camera([-0.55, -0.30, -1], dist=3.1)      # in front, turned toward the head so the forearm on the floor shows

def forearm_on_floor():
    return [(3, lambda P: low(side_spheres(P, "F", "fa")) * 100), (3, lambda P: (P["elbowF"][0] - P["shoulderF"][0]) * 100),
            (3, lambda P: (P["elbowF"][2] - P["shoulderF"][2]) * 100),
            (2, lambda P: list((unit(P["wristF"] - P["elbowF"]) * np.array([1, 0, 1]) - unit(P.ant_t() * np.array([1, 0, 1]))) * 10)),
            (2, lambda P: (deg_(P, "pronF") - 90) / 8), (2, lambda P: deg_(P, "w_flexF") / 6), (2, lambda P: deg_(P, "w_devF") / 6)]

def hand_on_hip(w=2):
    return [(w, lambda P: list((P.p("palmN") - (P["hipN"] + 0.085 * P.lat_p() + 0.03 * P.up_t())) * 100)),
            (1, lambda P: aim(P, palm(P, "N"), -P.lat_p()) / 10)]

def stacked_square(w=3):
    return [(w, lambda P: float(P.lat_s() @ Z) * 100), (w, lambda P: float(P.lat_p() @ Z) * 100),
            (2, lambda P: deg_(P, "n_flex") / 4), (2, lambda P: deg_(P, "n_bend") / 4), (2, lambda P: deg_(P, "n_turn") / 4),
            (3, lambda P: deg_(P, "t_flex") / 3), (3, lambda P: deg_(P, "l_flex") / 3), (3, lambda P: deg_(P, "t_bend") / 3), (3, lambda P: deg_(P, "l_bend") / 3),
            (2, lambda P: deg_(P, "t_twist") / 3), (2, lambda P: deg_(P, "l_twist") / 3)]

def down_q(up, drop=0.08, tilt=20):
    """Start for the hips-down still: torso tilted up from the floor, legs angled down at the hips (spine stays straight)."""
    q = up.q.copy()
    a = math.radians(tilt)
    q[PI["rx"]], q[PI["ry"]], q[PI["rz"]] = root((0, 0, 1), (math.cos(a), math.sin(a), 0))
    q[PI["py"]] -= drop
    q[PI["h_abdF"]] = math.radians(18); q[PI["h_abdN"]] = math.radians(-18)
    return q

def line_dev(P, end):
    """How far the hips sit off the straight line from end point to shoulders: (+ up/- down, + forward/- back)."""
    sh = (P["shoulderN"] + P["shoulderF"]) / 2
    a = end(P); d = unit(sh - a); v = P.pelvis - a
    off = v - (v @ d) * d
    return float(off @ Y), float(off @ Z)

def side_plank_family(slug, name, kind):
    """kind: 'straight' (feet stacked), 'knees' (knees bent, resting on the bottom knee), 'reach' (top arm reaches up, then threads under)."""
    ex = dict(grip={"N": "open", "F": "fist"})
    if kind == "knees":
        end = lambda P: P["kneeF"]
        legs = [(3, lambda P: low([(P["kneeF"], 0.037)]) * 100)] + [(2, lambda P, s=s: (P.knee(s) - 90) / 5) for s in "NF"] + \
               [(2, lambda P: list((P["kneeN"] - P["kneeF"] - 0.09 * P.lat_p()) * 100)), (2, lambda P: list((P["ankleN"] - P["ankleF"] - 0.09 * P.lat_p()) * 100)),
                (2, lambda P: (P["ankleF"][2] - P["kneeF"][2] + 0.22) * 100)] + [(2, lambda P, s=s: (deg_(P, "h_flex" + s) - 10) / 6) for s in "NF"]
        line_end = lambda P: P["kneeF"]
    else:
        end = lambda P: P["ankleF"]
        legs = [(4, lambda P: low(side_spheres(P, "F", "foot")) * 100)] + [(2, lambda P, s=s: (P.knee(s) - 178) / 5) for s in "NF"] + \
               [(2, lambda P: list((P["ankleN"] - P["ankleF"] - 0.09 * P.lat_p()) * 100))]
        line_end = lambda P: P["ankleF"]
    hips_line = lambda target_y: [(3, lambda P: (line_dev(P, line_end)[0] - target_y) * 100), (3, lambda P: line_dev(P, line_end)[1] * 100)]
    base = forearm_on_floor() + legs + stacked_square()
    q0 = side_q(py=0.24, s_abdF=85, elbowF=90, s_rotF=0, s_abdN=10, elbowN=60, kneeN=90 if kind == "knees" else 0,
                kneeF=90 if kind == "knees" else 0, h_flexN=0, h_flexF=0)
    top_arm = hand_on_hip() if kind != "reach" else \
        [(3, lambda P: (P["wristN"][0] - P["shoulderN"][0]) * 100), (3, lambda P: (P["wristN"][2] - P["shoulderN"][2]) * 100),
         (3, lambda P: (P.elbow("N") - 176) / 5), (1, lambda P: aim(P, palm(P, "N"), Z) / 10)]
    up = solve(q0, base + hips_line(0.0) + top_arm, ex)
    pins = keep(up, ["elbowF", "wristF"], 12) + (keep(up, ["kneeF"], 12) if kind == "knees" else keep(up, ["heelF", "toeF"], 12))
    stills = []
    if kind == "reach":
        hy = up.pelvis[1]
        def under(P):          # under the chest, between the body and the floor, past the supporting arm
            sh = P["shoulderF"]
            return np.array([sh[0] - 0.08, 0.15, sh[2] + 0.05])
        q = up.q.copy(); q[PI["l_twist"]] = math.radians(-12); q[PI["t_twist"]] = math.radians(-18); q[PI["elbowN"]] = math.radians(40)
        thread_t = forearm_on_floor() + legs + [(2, lambda P: deg_(P, "n_flex") / 4), (2, lambda P: deg_(P, "n_bend") / 4), (2, lambda P: deg_(P, "n_turn") / 4),
                    (3, lambda P: deg_(P, "t_flex") / 3), (3, lambda P: deg_(P, "l_flex") / 3),
                    (5, lambda P, hy=hy: (P.pelvis[1] - hy) * 100), (3, lambda P: line_dev(P, line_end)[1] * 100),
                    (3, lambda P: list((P["wristN"] - under(P)) * 100)), (2, lambda P: (P.elbow("N") - 160) / 6),
                    (4, lambda P: (chest_turn(P) - 45) / 4), (3, lambda P: deg_(P, "t_bend") / 3), (3, lambda P: deg_(P, "l_bend") / 3)]
        thread = solve(q, pins + thread_t, ex)
        stills = [("reach up", up), ("thread", thread)]
        checks = [chk("SR1", "reach up", "Top arm reaches straight up to the ceiling", lambda P: math.degrees(math.acos(max(-1, min(1, float(unit(P["wristN"] - P["shoulderN"]) @ Y))))), 0, 12),
                  chk("SR2", "thread", "Chest turns toward the floor", chest_turn, 30, 75),
                  chk("SR3", "thread", "Top hand reaches down beneath the turned chest, next to the supporting arm (front-back from that shoulder)", lambda P: float((P["wristN"] - P["shoulderF"]) @ Z), -0.2, 0.19, " H"),
                  chk("SR3b", "thread", "Top hand low, under the chest", lambda P: float(P["wristN"][1]), 0.03, 0.20, " H"),
                  chk("SR4", "thread", "Hips stay up as you twist", lambda P: P.pelvis[1] / up.pelvis[1], 0.9, 1.1, "x"),
                  chk("SR5", "reach up", "Body in one straight line, hips lifted", lambda P: abs(line_dev(P, line_end)[0]), 0, 0.025, " H")]
        loop = [("reach up", 700), ("thread", 900)]
    else:
        down_t = base + [(5, lambda P: torso_low(P, -0.06, 0.10) * 100), (2, lambda P: line_dev(P, line_end)[1] * 100)] + top_arm
        down = solve(down_q(up, 0.12, 25), pins + down_t, ex)
        if -line_dev(down, line_end)[0] < 0.07:                    # short lever: lower the hips by the line instead
            down = solve(up.q, pins + base + top_arm + [(5, lambda P: (line_dev(P, line_end)[0] + 0.08) * 100), (2, lambda P: line_dev(P, line_end)[1] * 100)], ex)
        stills = [("down", down), ("up", up)]
        checks = [chk("SK1", "up", "Body in one straight line, no sagging (hips vs the line)", lambda P: abs(line_dev(P, line_end)[0]), 0, 0.02, " H"),
                  chk("SK2", "up", "Hips not pushed back (hips vs the line, front-back)", lambda P: abs(line_dev(P, line_end)[1]), 0, 0.02, " H"),
                  chk("SK3", "down", "Starts with the hips lowered (hips below the straight line)", lambda P: -line_dev(P, line_end)[0], 0.04, 0.25, " H"),
                  chk("SK4", "all", "Top hand resting on the hip", lambda P: float(np.linalg.norm(P.p("palmN") - (P["hipN"] + 0.085 * P.lat_p() + 0.03 * P.up_t()))), 0, 0.035, " H")]
        loop = [("down", 600), ("up", 1300)]
    checks += [chk("SPL1", "all", "Elbow under the shoulder", lambda P: float(np.hypot(P["elbowF"][0] - P["shoulderF"][0], P["elbowF"][2] - P["shoulderF"][2])), 0, 0.03, " H"),
               chk("SPL2", "all", "Forearm on the floor", lambda P: abs(low(side_spheres(P, "F", "fa"))), 0, 0.008, " H"),
               chk("SPL3", "up" if kind != "reach" else "reach up", "Shoulders stacked (not rolling forward or back)", lambda P: math.degrees(math.asin(min(1, abs(float(P.lat_s() @ Z))))), 0, 10)]
    if kind == "knees":
        checks += [chk("SPL4", "all", "Knees bent, bottom knee on the floor", lambda P: abs(low([(P["kneeF"], 0.037)])), 0, 0.008, " H"),
                   chk("SPL5", "all", "Knees bent about a right angle", lambda P: P.knee("F"), 70, 110)]
    else:
        checks += [chk("SPL4", "all", "Legs straight, feet stacked", lambda P: min(P.knee("N"), P.knee("F")), 165, 180),
                   chk("SPL5", "all", "Bottom foot on the floor", lambda P: abs(low(side_spheres(P, "F", "foot"))), 0, 0.008, " H")]
    return dict(slug=slug, name=name, camera=SIDE_PLANK_CAM, extras=ex, stills=stills, pins=["elbowF"] + (["kneeF"] if kind == "knees" else ["heelF"]),
                pin_from=stills[0][0], checks=checks, stand=False, turn_feet="", loop=loop)

def chest_turn(P):
    """How far the chest has turned from facing forward toward the floor (degrees)."""
    a = P.ant_t()
    return math.degrees(math.atan2(-float(a @ Y), float(a @ Z)))

def copenhagen():
    """Lying on the far side on the forearm, top (near) knee and shin on a chair seat; lift the hips into a straight line."""
    SEAT, ST = 0.26, 0.035
    KX = -0.56
    seat = dict(c=np.array([KX - 0.02, SEAT - ST / 2, 0.0]), ax=np.diag([0.15, ST / 2, 0.17]), color="#A0866A", top=True)
    legs = [dict(c=np.array([KX - 0.02 + dx, (SEAT - ST) / 2, dz]), ax=np.diag([0.016, (SEAT - ST) / 2, 0.016]), color="#8E7458")
            for dx in (-0.13, 0.13) for dz in (-0.15, 0.15)]
    back = dict(c=np.array([KX - 0.16, SEAT + 0.19, 0.0]), ax=np.diag([0.015, 0.19, 0.17]), color="#8E7458")
    ex = dict(grip={"N": "open", "F": "fist"}, boxes=[seat, back] + legs)
    top_leg = [(3, lambda P: (low([(P["kneeN"], 0.037)]) - SEAT) * 100), (2, lambda P: (P["kneeN"][0] - KX) * 100),
               (2, lambda P: (P.knee("N") - 90) / 5), (2, lambda P: (P["ankleN"][1] - P["kneeN"][1]) * 100)]
    bottom_leg = [(2, lambda P: (P.knee("F") - 95) / 6), (2, lambda P: list((P["kneeF"] - P["kneeN"] + 0.10 * P.lat_p()) * np.array([100, 0, 100])))]
    base = forearm_on_floor() + top_leg + bottom_leg + stacked_square() + hand_on_hip()
    line_end = lambda P: P["kneeN"]
    q0 = side_q(py=0.27, s_abdF=85, elbowF=90, s_abdN=10, elbowN=60, kneeN=90, kneeF=90, h_abdN=8)
    up = solve(q0, base + [(3, lambda P: line_dev(P, line_end)[0] * 100), (3, lambda P: line_dev(P, line_end)[1] * 100),
                           (2, lambda P: max(0.0, 0.04 - low(side_spheres(P, "F", "foot") + side_spheres(P, "F", "sh"))) * 100)], ex)
    pins = keep(up, ["elbowF", "wristF", "kneeN"], 25)
    down = solve(up.q, pins + base + [(5, lambda P: (line_dev(P, line_end)[0] + 0.09) * 100), (2, lambda P: line_dev(P, line_end)[1] * 100)], ex)
    checks = [chk("CP1", "up", "Body in one straight line from head to top knee (hips vs the line)", lambda P: abs(line_dev(P, line_end)[0]), 0, 0.025, " H"),
              chk("CP2", "up", "Hips stacked, not pushed back", lambda P: abs(line_dev(P, line_end)[1]), 0, 0.025, " H"),
              chk("CP3", "all", "Top knee resting on the chair seat", lambda P: abs(low([(P["kneeN"], 0.037)]) - SEAT), 0, 0.01, " H"),
              chk("CP4", "up", "Bottom leg lifted off the floor", lambda P: low(side_spheres(P, "F", "foot") + side_spheres(P, "F", "sh")), 0.02, 0.3, " H"),
              chk("CP5", "down", "Starts with the hips lowered (hips below the straight line)", lambda P: -line_dev(P, line_end)[0], 0.04, 0.25, " H"),
              chk("SPL1", "all", "Elbow under the shoulder", lambda P: float(np.hypot(P["elbowF"][0] - P["shoulderF"][0], P["elbowF"][2] - P["shoulderF"][2])), 0, 0.03, " H"),
              chk("SPL2", "all", "Forearm on the floor", lambda P: abs(low(side_spheres(P, "F", "fa"))), 0, 0.008, " H"),
              chk("SPL3", "up", "Shoulders stacked", lambda P: math.degrees(math.asin(min(1, abs(float(P.lat_s() @ Z))))), 0, 10)]
    return dict(slug="copenhagen-side-plank", name="Copenhagen side plank", camera=SIDE_PLANK_CAM, extras=ex, stills=[("down", down), ("up", up)],
                pins=["elbowF", "kneeN"], pin_from="up", checks=checks, stand=False, turn_feet="", loop=[("down", 600), ("up", 1300)])

# ---------------- Russian twist ----------------
def russian_twist():
    ex = dict(grip=FIST2)
    sit = [(3, lambda P: torso_low(P, -0.06, 0.04) * 100)] + [y_("heel" + s, 0.0, 2) for s in "NF"] + [y_("toe" + s, 0.0, 2) for s in "NF"] + \
          [(2, lambda P, s=s: (P.knee(s) - 90) / 5) for s in "NF"] + [(1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.16) * 100), (1, lambda P: P.pelvis[2] * 100)] + \
          [(2, lambda P: float(P.lat_p() @ X) * 100), (2, lambda P: float(P.lat_p() @ Y) * 100)]
    chest_up = [(3, lambda P: deg_(P, "t_flex") / 3), (3, lambda P: deg_(P, "l_flex") / 3), (2, lambda P: deg_(P, "n_flex") / 4), (2, lambda P: deg_(P, "n_turn") / 4),
                (3, lambda P: (lean_back(P) - 38) / 4), (2, lambda P: float(P.lat_s() @ Y) * 100),
                (3, lambda P: deg_(P, "t_bend") / 3), (3, lambda P: deg_(P, "l_bend") / 3)]
    def clasp(P, s):
        c = P["neck"] - 0.14 * P.up_t() + 0.22 * P.ant_t() + (0.03 if s == "N" else -0.03) * P.lat_s()
        return list((P["wrist" + s] - c) * 100)
    hands = [(2, lambda P: clasp(P, "N")), (2, lambda P: clasp(P, "F"))] + [(1, lambda P, s=s: aim(P, palm(P, s), (-1 if s == "N" else 1) * P.lat_s()) / 10) for s in "NF"]
    q0 = q_from(py=0.10, h_flexN=100, h_flexF=100, kneeN=90, kneeF=90, s_flexN=60, s_flexF=60, elbowN=100, elbowF=100)
    q0[PI["rz"]] = math.radians(38)                     # torso leans back (head toward -x), facing +x
    q0[PI["px"]] = 0.0
    centre = solve(q0, sit + chest_up + hands, ex)
    pins = keep(centre, ["heelN", "toeN", "heelF", "toeF"], 6) + [(4, lambda P, v=centre.pelvis.copy(): list((P.pelvis - v) * 100)),
                                                                    (4, lambda P: max(0.0, abs(hip_yaw(P)) - 10) / 3)]
    def turn(sg):
        q = centre.q.copy(); q[PI["l_twist"]] = math.radians(15 * sg); q[PI["t_twist"]] = math.radians(20 * sg)
        return solve(q, pins + chest_up + hands + [(3, lambda P: (shoulder_turn(P) - 38 * sg) / 4)], ex)
    left, right = turn(1), turn(-1)
    checks = [chk("RT1", "all", "Leaning back a little, chest up (torso from vertical)", lean_back, 25, 50),
              chk("RT2", "all", "Back flat, not rounded (lower vs upper back)", lambda P: P.spine_bend(), 0, 6),
              chk("RT3", "left", "Shoulders turn to one side (shoulder line vs the feet)", lambda P: abs(shoulder_turn(P)), 25, 50),
              chk("RT3", "right", "Shoulders turn to the other side (shoulder line vs the feet)", lambda P: abs(shoulder_turn(P)), 25, 50),
              chk("RT9", "all", "Hips stay square (only a little turn)", lambda P: abs(hip_yaw(P)), 0, 15),
              chk("RT4", "all", "Hands stay in front of the chest (the shoulders turn, not just the arms)", lambda P: abs(float((((P["wristN"] + P["wristF"]) / 2) - P["neck"]) @ P.lat_s())), 0, 0.04, " H"),
              chk("RT5", "all", "Knees bent", lambda P: min(P.knee("N"), P.knee("F")), 75, 105),
              chk("RT6", "all", "Heels on the floor", lambda P: max(abs(P["heelN"][1]), abs(P["heelF"][1])), 0, 0.008, " H"),
              chk("RT7", "all", "Hips stay still, sitting on the floor", lambda P: abs(torso_low(P, -0.06, 0.04)), 0, 0.01, " H"),
              chk("RT8", "all", "Balanced between the seat and the feet", lambda P: float(P.com()[0] - P.pelvis[0]), -0.02, 0.25, " H")]
    return dict(slug="russian-twist", name="Russian twist", camera=lambda: Camera([-0.75, -0.40, -0.65], dist=3.0), extras=ex,
                stills=[("centre", centre), ("left", left), ("right", right)], pins=["heelN", "toeN", "heelF", "toeF"], pin_from="centre",
                checks=checks, stand=False, turn_feet="NF", loop=[("centre", 450), ("left", 650), ("centre", 450), ("right", 650)])

def lean_back(P):
    return math.degrees(math.acos(max(-1, min(1, float(P.up_t() @ Y)))))

def hip_yaw(P):
    a = P.lat_p() * np.array([1, 0, 1])
    return math.degrees(math.atan2(-float(a[0]), float(a[2])))

def shoulder_turn(P):
    """Shoulder line turned away from the line across the feet, measured around the spine (degrees)."""
    u = P.up_t(); a = P.lat_s(); b = Z
    a = unit(a - (a @ u) * u); b = unit(b - (b @ u) * u)
    return math.degrees(math.atan2(float(np.cross(b, a) @ u), float(a @ b)))

def shoulder_yaw(P):
    """Shoulder line turned against the hips, seen along the spine (degrees, + toward the near side)."""
    a, b = P.lat_p(), P.lat_s()
    u = P.up_t()
    a = unit(a - (a @ u) * u); b = unit(b - (b @ u) * u)
    return math.degrees(math.atan2(float(np.cross(a, b) @ u), float(a @ b)))

EX = {
    "wide-push-up": wide_push_up,
    "pike-push-up": lambda: pike_family("pike-push-up", "Pike push-up"),
    "feet-elevated-pike-push-up": lambda: pike_family("feet-elevated-pike-push-up", "Feet-elevated pike push-up", chair=True),
    "wall-handstand-push-up": wall_hspu,
    "superman": superman,
    "prone-y-raise": lambda: prone_raise("prone-y-raise", "Prone Y raise", "y"),
    "prone-y-t-w-raise": lambda: prone_raise("prone-y-t-w-raise", "Prone Y-T-W raise", "ytw"),
    "reverse-snow-angel": lambda: prone_raise("reverse-snow-angel", "Reverse snow angel", "angel"),
    "bird-dog": bird_dog,
    "side-plank": lambda: side_plank_family("side-plank", "Side plank", "straight"),
    "knee-side-plank": lambda: side_plank_family("knee-side-plank", "Knee side plank", "knees"),
    "side-plank-with-reach": lambda: side_plank_family("side-plank-with-reach", "Side plank with reach", "reach"),
    "copenhagen-side-plank": copenhagen,
    "russian-twist": russian_twist,
}

def evaluate(sp):
    rows = b2a.evaluate(dict(sp))
    for r in rows:
        r["text"] = r["text"].replace(" and dumbbells", "")
    st = dict(sp["stills"]); P0 = st[sp["pin_from"]]
    hs = sp.get("planted_hands", "")
    for name, P in sp["stills"]:
        for s in hs:
            t = hand_turn(P, P0, s)
            rows.append(dict(id="0.12", still=name, text=f"Planted hand ({s}) stays flat and doesn't turn", value=t, lo=0, hi=3, unit="°", ok=t <= 3))
    return rows

def render(sp):
    os.makedirs(os.path.join(OUT, sp["slug"]), exist_ok=True)
    old = b2a.OUT; b2a.OUT = OUT
    try:
        return b2a.render(sp)
    finally:
        b2a.OUT = old

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for slug in sys.argv[1:] or list(EX):
        t = time.time()
        try:
            sp = EX[slug](); rows = evaluate(sp); files = render(sp)
        except Exception:
            print("ERROR", slug); traceback.print_exc(); continue
        bad = [x for x in rows if not x["ok"]]
        print(f"{slug:30} {len(rows)-len(bad):3}/{len(rows)}  {time.time()-t:6.1f}s  " + "; ".join(f'{b["id"]}@{b["still"]} {b["text"][:38]}={b["value"]:.3g}' for b in bad), flush=True)
        json.dump(dict(slug=slug, name=sp["name"], rows=rows, files=files), open(os.path.join(OUT, slug, "result.json"), "w"), default=float)
