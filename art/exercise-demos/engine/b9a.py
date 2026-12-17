"""Batch 9a: bars and benches (5 moves): chest dip, parallel bar dip, inverted row, back extension, ab wheel rollout.
Built from scratch on the rig with the same rules as before: wrists locked straight where the hands grip, back flat,
props placed against the body surface, and the parts that carry the body (bars, wheel, pads) placed from each still."""
import os, sys, json, math, time, traceback
import numpy as np
from paths import OUT_ROOT
from rig import fk, q_from, PI, dumbbell, self_collision, box_pen
from model3d import unit, surface_spheres, torso_points, LIMB_R
from draw3d import Camera
import b2a, b3, b4b, b4d, b7a, b8a, b8b
from b2a import X, Y, Z, chk, deg_, palm, aim, keep, solve, no_shrug, STAND_Q
from b4b import side_spheres, low, SHOULDER_W
from b4c import neutral_neck, flat_spine
from b4d import lean_fwd
from b7a import wrist_lock, wrist_chk, bar_line, bar_terms, flat_back_chk, FIST
from b8a import FRAME, PAD, LEVER, GRIPC, grip_axis, spec
from b8b import S2, SIDECAM, trunk, pad_against, pen_of, leg_spheres

OUT = os.path.join(OUT_ROOT, "batch9a")
SIDE_HI = lambda: Camera([-0.25, -0.28, -1])

def ang3(a, b, c):
    u, v = unit(a - b), unit(c - b)
    return math.degrees(math.acos(max(-1.0, min(1.0, float(u @ v)))))

def body_line(P):
    """Angle at the hips between the shoulders and the ankles (180 = one straight line)."""
    sh = (P["shoulderN"] + P["shoulderF"]) / 2
    an = (P["ankleN"] + P["ankleF"]) / 2
    return ang3(sh, P.pelvis, an)

# ---------------- dips ----------------
DIP_H = 0.82          # bar height
DIP_Z = 0.155         # bars this far either side of the middle (about 55 cm apart)

def dip(slug, name, kind):
    ex = dict(grip=FIST)
    LEAN = 32 if kind == "chest" else 8
    G = lambda s: np.array([0.0, DIP_H, DIP_Z if s == "N" else -DIP_Z])
    hands = [(14, lambda P, s=s: list((dumbbell(P, s)[0] - G(s)) * 100)) for s in "NF"] + grip_axis(X) + wrist_lock(5) + \
            [(3, lambda P, s=s: aim(P, palm(P, s), (-Z if s == "N" else Z)) / 10) for s in "NF"]          # neutral grip: palms face each other
    legs = [(2, lambda P, s=s: (P.knee(s) - 95) / 4) for s in "NF"] + [(2, lambda P, s=s: (deg_(P, "h_flex" + s) - 10) / 5) for s in "NF"] + \
           [(2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.10) * 100), (2, lambda P: (P["kneeN"][2] - P["kneeF"][2] - 0.12) * 100)]
    tuck = 0.02 if kind == "triceps" else 0.06          # elbows straight back (triceps) or a little out (chest)
    elbows = [(3, lambda P, s=s: max(0.0, abs(P["elbow" + s][2] - P["wrist" + s][2]) - tuck) * 100) for s in "NF"] + \
             [(2, lambda P, s=s: aim(P, unit(P["elbow" + s] - P["wrist" + s]), Y) / 10) for s in "NF"]      # forearms stay roughly upright
    body = [(4, lambda P: (lean_fwd(P) - LEAN) / 3), (4, lambda P: (P.com()[0] - 0.0) * 100), (3, lambda P: P.pelvis[2] * 100),
            (2, lambda P: float(P.lat_p() @ Y) * 100), (2, lambda P: float(P.lat_p() @ X) * 100)] + flat_spine(3) + neutral_neck(3) + no_shrug(3)
    q = q_from(**dict(STAND_Q, py=DIP_H + 0.02, kneeN=90, kneeF=90, h_flexN=10, h_flexF=10))
    def pose(el, q, ref=None):
        hold = keep(ref, ["handN", "handF"], 30) if ref is not None else []
        return solve(q, hands + hold + legs + elbows + body + [(4, lambda P, s=s: (P.elbow(s) - el) / 4) for s in "NF"], ex)
    top = pose(172, q); top = pose(172, top.q)
    mid = pose(130, top.q, top)
    bottom = pose(86 if kind == "chest" else 78, mid.q, top)
    stills = [("top", top), ("middle", mid), ("bottom", bottom)]
    def rods(P):
        out = []
        for g in (DIP_Z, -DIP_Z):
            gz = g + (0.0 if g > 0 else 0.0)
            out += [(np.array([-0.40, DIP_H, g]), np.array([0.40, DIP_H, g]), 0.018, FRAME)]
            for x in (-0.36, 0.36):
                out += [(np.array([x, 0.0, g * 1.6]), np.array([x, DIP_H, g]), 0.022, FRAME)]
        return out
    ua_level = lambda P: max(P["shoulder" + s][1] - P["elbow" + s][1] for s in "NF")
    checks = [chk("DP1", "top", "Arms straight at the top, shoulders pressed down (not shrugged)", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              chk("DP2", "bottom", "Lowers until the upper arms are about level", ua_level, -0.04, 0.04, " H"),
              chk("DP3", "all", ("Chest leans forward over the bars" if kind == "chest" else "Torso stays nearly upright"), lean_fwd,
                  24 if kind == "chest" else 0, 42 if kind == "chest" else 20),
              chk("DP4", "all", ("Elbows go back and a little out" if kind == "chest" else "Elbows go straight back, close to the body"),
                  lambda P: max(abs(P["elbow" + s][2] - P["wrist" + s][2]) for s in "NF"), 0, tuck + 0.02, " H"),
              chk("DP5", "all", "Body balanced over the hands", lambda P: abs(P.com()[0]), 0, 0.03, " H"),
              chk("DP6", "all", "Feet clear of the floor", lambda P: min(c[1] - r for c, r in leg_spheres(P)), 0.03, 2, " H"),
              flat_back_chk(), wrist_chk()]
    return spec(slug, name, stills, checks, SIDECAM, [("top", 550), ("middle", 350), ("bottom", 600), ("middle", 350)], dict(ex, rods=rods),
                pins=["handN", "handF"], pin_from="top", skip=("0.10", "0.11"), planted_hands="",
                frame_pts=[np.array([-0.40, 0.0, DIP_Z * 1.6]), np.array([0.40, 0.0, -DIP_Z * 1.6])])

# ---------------- inverted row ----------------
ROW_H = 0.50
ROW_W = 0.20

def inverted_row():
    ex = dict(grip=FIST)
    T = lambda P: np.array([0.0, ROW_H, 0.0])
    HX = 0.62
    feet = [(15, lambda P, s=s: list((P["heel" + s][[0, 2]] - np.array([HX, 0.08 if s == "N" else -0.08])) * 100)) for s in "NF"] + \
           [(10, lambda P, s=s: low(side_spheres(P, s, "foot")) * 100) for s in "NF"] + \
           [(3, lambda P, s=s: (deg_(P, "dorsi" + s) - 0) / 4) for s in "NF"]
    straight = [(5, lambda P: (body_line(P) - 180) / 2)] + [(3, lambda P, s=s: (P.knee(s) - 178) / 3) for s in "NF"] + flat_spine(4) + neutral_neck(3) + \
               [(2, lambda P: P.pelvis[2] * 100), (2, lambda P: float(P.lat_p() @ Y) * 100)]
    grip = bar_terms(T, ROW_W, lambda P, s: -P.up_t(), lock=5)        # overhand: palms face toward the feet
    # the two arms mirror each other, and the elbows bend the natural way: down toward the floor and back toward the feet
    grip += [(3, lambda P, k=k: (deg_(P, k + "N") - deg_(P, k + "F")) / 4) for k in ("s_flex", "s_abd", "s_rot", "pron", "elbow")] + \
            [(4, lambda P, s=s: max(0.0, P["elbow" + s][1] - P["wrist" + s][1] + 0.06) * 100) for s in "NF"] + \
            [(3, lambda P, s=s: max(0.0, float((P["shoulder" + s] - P["elbow" + s]) @ P.up_t()) * -1 + 0.0) * 100) for s in "NF"] + \
            [(3, lambda P: (P["shoulderN"][2] + P["shoulderF"][2]) * 100)]
    q = q_from(**dict(STAND_Q, px=0.35, py=0.28, s_flexN=90, s_flexF=90))
    q[PI["rz"]] = math.radians(72)
    def pose(extra, q):
        return solve(q, feet + straight + grip + extra, ex)
    bottom = pose([(3, lambda P, s=s: (P.elbow(s) - 175) / 4) for s in "NF"], q); bottom = pose([(3, lambda P, s=s: (P.elbow(s) - 175) / 4) for s in "NF"], bottom.q)
    chest_pt = lambda P: P["chest"] + 0.03 * P.ant_t()
    top = pose([(4, lambda P: list((chest_pt(P) - T(P)) * 100))] +
               [(2, lambda P, s=s: max(0.0, abs(float((P["elbow" + s] - P["shoulder" + s]) @ Z)) - 0.10) * 100) for s in "NF"], bottom.q)
    mid_q = (bottom.q + top.q) / 2
    mid = pose([(3, lambda P, s=s: (P.elbow(s) - (bottom.elbow(s) + top.elbow(s)) / 2) / 4) for s in "NF"], mid_q)
    stills = [("bottom", bottom), ("middle", mid), ("top", top)]
    rack = []
    for g in (0.55, -0.55):          # rack uprights stand just behind the bar (on the head side) with hooks holding it
        rack += [(np.array([-0.05, 0.0, g]), np.array([-0.05, ROW_H + 0.25, g]), 0.022, FRAME),
                 (np.array([-0.17, 0.0, g]), np.array([0.07, 0.0, g]), 0.022, FRAME),
                 (np.array([-0.05, ROW_H - 0.015, g]), np.array([0.015, ROW_H - 0.015, g]), 0.012, FRAME)]
    checks = [chk("IR1", "bottom", "Arms straight at the bottom", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              chk("IR2", "top", "Chest pulled up to the bar", lambda P: float(np.linalg.norm(chest_pt(P) - T(P))), 0, 0.03, " H"),
              chk("IR3", "all", "Body straight from heels to shoulders (hips don't sag or pike)", lambda P: 180 - body_line(P), 0, 8),
              chk("IR4", "all", "Heels stay planted on the floor", lambda P: max(abs(low(side_spheres(P, s, "foot"))) for s in "NF"), 0, 0.006, " H"),
              chk("IR5", "top", "Elbows close-ish to the body, not flared wide", lambda P: max(abs(float((P["elbow" + s] - P["shoulder" + s]) @ Z)) for s in "NF"), 0, 0.13, " H"),
              chk("IR6", "all", "Grip a little wider than the shoulders", lambda P: abs(dumbbell(P, "N")[0][2] - dumbbell(P, "F")[0][2]) / SHOULDER_W, 1.3, 1.8, "x"),
              chk("IR8", "all", "Elbows bend the natural way: down toward the floor, below the hands, never up past the bar", lambda P: max(P["elbow" + s][1] - P["wrist" + s][1] for s in "NF"), -1, -0.05, " H"),
              chk("IR9", "all", "Both arms move the same (mirror images)", lambda P: float(np.linalg.norm((P["elbowN"] - P["elbowF"]) * np.array([1, 1, 0]))), 0, 0.01, " H"),
              chk("IR7", "all", "Heels don't slide (they only roll as the body tilts)", lambda P: max(float(np.linalg.norm(P["heel" + s][[0, 2]] - bottom["heel" + s][[0, 2]])) for s in "NF"), 0, 0.004, " H"),
              flat_back_chk(), wrist_chk()]
    sp = b7a.spec("inverted-row", "Inverted row", stills, checks, lambda: Camera([-0.70, -0.28, -0.66]), [("bottom", 550), ("middle", 350), ("top", 600), ("middle", 350)], ex,
                  plates=False, pins=[], skip=("0.10", "0.11"))
    br = sp["extras"]["rods"]
    sp["extras"] = dict(sp["extras"], rods=lambda P: br(P) + rack)
    sp["frame_pts"] = sp["frame_pts"] + [np.array([0.0, 0.0, 0.55]), np.array([HX + 0.15, 0.0, 0.0]), np.array([0.0, ROW_H + 0.27, 0.55]), np.array([0.0, ROW_H + 0.27, -0.55])]
    return sp

# ---------------- back extension (45° bench) ----------------
BE_DIR = S2(45)          # legs and the top position run up and forward at 45°

def back_extension():
    ex = dict(grip=FIST)
    HIP = np.array([0.0, 0.80, 0.0])
    legs = [(6, lambda P: list((P.pelvis - HIP) * 100))] + \
           [(5, lambda P, s=s: aim(P, unit(P["hip" + s] - P["ankle" + s]), BE_DIR) / 3) for s in "NF"] + \
           [(3, lambda P, s=s: (P.knee(s) - 176) / 3) for s in "NF"] + \
           [(3, lambda P, s=s: (deg_(P, "dorsi" + s) - 0) / 4) for s in "NF"] + \
           [(2, lambda P, s=s: (P["ankle" + s][2] - (0.07 if s == "N" else -0.07)) * 100) for s in "NF"] + \
           [(3, lambda P: float(P.lat_p() @ Y) * 100), (3, lambda P: float(P.lat_p() @ X) * 100)]
    arms = [(3, lambda P, s=s: list((P["wrist" + s] - (P["chest"] + 0.11 * P.ant_t() + (-0.06 if s == "N" else 0.06) * P.lat_s() + 0.10 * P.up_t())) * 100)) for s in "NF"] + \
           wrist_lock(2) + [(2, lambda P: self_collision(P))]
    spine = flat_spine(5) + neutral_neck(4) + no_shrug(3)
    q = q_from(**dict(STAND_Q, px=0.0, py=0.80))
    q[PI["rz"]] = math.radians(-45)
    def pose(tdir, q):
        return solve(q, legs + arms + spine + [(5, lambda P: aim(P, unit(P["neck"] - P.pelvis), tdir) / 3)], ex)
    top = pose(BE_DIR, q); top = pose(BE_DIR, top.q)
    mid = pose(S2(-20), top.q)
    bottom = pose(S2(-58), mid.q)            # hangs down over the front edge of the pad
    stills = [("bottom", bottom), ("middle", mid), ("top", top)]
    # hip pad under the fronts of the thighs just below the hip crease; foot plate and ankle roller
    n_pad = S2(-45)           # the side of the body that faces the bench (the front, since he lies face down)
    pad_items = [x for s in "NF" for x in side_spheres(top, s, "th")]
    pad = pad_against(pad_items, BE_DIR, -n_pad, top.pelvis - 0.22 * BE_DIR, 0.09, half_w=0.16, H=0.035)
    an = (top["ankleN"] + top["ankleF"]) / 2
    heel_c = (top["heelN"] + top["heelF"]) / 2; toe_c = (top["toeN"] + top["toeF"]) / 2
    sole_n = unit(heel_c - (top["ankleN"] + top["ankleF"]) / 2 - ((heel_c - an) @ BE_DIR) * BE_DIR)
    plate = dict(c=np.zeros(3), ax=np.column_stack([BE_DIR * 0.012, S2(-45) * 0.10, Z * 0.15]), color="#4A515C")
    # plate under the soles: just past the toes/heels along the leg line
    sole_pts = [top["heel" + s] for s in "NF"] + [top["toe" + s] for s in "NF"]
    d_low = min(float((p - HIP) @ BE_DIR) for p in sole_pts)
    plate["c"] = HIP + (d_low - 0.012) * BE_DIR + float(np.mean([(p - HIP) @ S2(-45) for p in sole_pts])) * S2(-45)
    plate["c"][2] = 0.0
    RR = 0.035
    calf = [(c, r) for s in "NF" for c, r in side_spheres(top, s, "sh")]
    post_dir = -n_pad          # the backs of the legs
    rc = an + 0.04 * BE_DIR
    rc = rc + (max(float((c - rc) @ post_dir) + r for c, r in calf if abs(float((c - rc) @ BE_DIR)) < 0.05) + RR) * post_dir
    rc[2] = 0.0
    roller = (rc, np.column_stack([BE_DIR * RR, post_dir * RR, Z * 0.15]), PAD)
    base_lo = plate["c"] - 0.15 * S2(-45)
    def rods(P):
        out = [(pad["c"] + 0.04 * n_pad, np.array([pad["c"][0] + 0.02, 0.0, 0.0]), 0.025, FRAME),
               (pad["c"] + 0.04 * n_pad, plate["c"] + 0.02 * n_pad, 0.025, FRAME),
               (plate["c"], np.array([plate["c"][0], 0.0, 0.0]), 0.025, FRAME),
               (np.array([plate["c"][0] - 0.05, 0.012, 0.0]), np.array([pad["c"][0] + 0.15, 0.012, 0.0]), 0.025, FRAME),
               (rc - 0.16 * Z, rc + 0.16 * Z, 0.01, FRAME), (rc + 0.16 * Z, np.array([rc[0], plate["c"][1], 0.17]), 0.012, FRAME)]
        return out
    tilt = lambda P: aim(P, unit(P["neck"] - P.pelvis), BE_DIR)
    checks = [chk("BE1", "top", "Rises only to a straight line with the legs (no over-arching)", lambda P: 180 - ang3(P["neck"], P.pelvis, (P["ankleN"] + P["ankleF"]) / 2), 0, 8),
              chk("BE2", "bottom", "Hinges at the hips, torso lowered toward the floor", lambda P: aim(P, unit(P["neck"] - P.pelvis), -Y), 0, 38),
              chk("BE3", "all", "Hips stay on the pad, legs still", lambda P: float(np.linalg.norm(P.pelvis - HIP)) + max(float(np.linalg.norm(P["ankle" + s] - top["ankle" + s])) for s in "NF"), 0, 0.012, " H"),
              chk("BE4", "all", "Pad under the fronts of the thighs, below the hip crease (hips free to bend)", lambda P: pen_of(trunk(P), [pad]), 0, 0.004, " H"),
              chk("BE5", "all", "Arms crossed on the chest", lambda P: max(float(np.linalg.norm(P["wrist" + s] - (P["chest"] + 0.11 * P.ant_t() + (-0.06 if s == "N" else 0.06) * P.lat_s() + 0.10 * P.up_t()))) for s in "NF"), 0, 0.04, " H"),
              flat_back_chk()]
    ex = dict(ex, boxes=[pad, plate], rods=rods, ellipsoids=lambda P: [roller])
    return spec("back-extension", "Back extension", stills, checks, SIDE_HI, [("bottom", 550), ("middle", 350), ("top", 650), ("middle", 350)], ex,
                pins=["ankleN", "ankleF"], pin_from="top", skip=("0.10", "0.11", "0.8"), frame_pts=[np.array([plate["c"][0] - 0.1, 0.0, 0.0]), bottom["headC"] - 0.08 * Y])

# ---------------- ab wheel rollout ----------------
WR = 0.06                # wheel radius (about 10 cm)

def ab_wheel_rollout():
    ex = dict(grip=FIST)
    KX = 0.0
    knees = [(6, lambda P, s=s: list((P["knee" + s] - np.array([KX, 0.045, 0.08 if s == "N" else -0.08])) * 100)) for s in "NF"] + \
            [(4, lambda P, s=s: P["toe" + s][1] * 100) for s in "NF"] + [(2, lambda P, s=s: (deg_(P, "dorsi" + s) + 35) / 6) for s in "NF"] + \
            [(3, lambda P, s=s: (P["ankle" + s][2] - (0.08 if s == "N" else -0.08)) * 100) for s in "NF"] + \
            [(3, lambda P: float(P.lat_p() @ Y) * 100), (3, lambda P: P.pelvis[2] * 100)]
    def wheel_c(P):
        c = (dumbbell(P, "N")[0] + dumbbell(P, "F")[0]) / 2
        return c
    hands = [(10, lambda P: (wheel_c(P)[1] - WR) * 100), (5, lambda P: wheel_c(P)[2] * 100),
             (4, lambda P: (dumbbell(P, "N")[0][2] - dumbbell(P, "F")[0][2] - 0.20) * 100),
             (4, lambda P: (dumbbell(P, "N")[0][0] - dumbbell(P, "F")[0][0]) * 100), (4, lambda P: (dumbbell(P, "N")[0][1] - dumbbell(P, "F")[0][1]) * 100)] + \
            grip_axis(Z) + wrist_lock(5) + [(3, lambda P, s=s: (P.elbow(s) - 175) / 4) for s in "NF"]
    spine = flat_spine(6) + neutral_neck(4) + no_shrug(2)
    q = q_from(**dict(STAND_Q, px=-0.08, py=0.32, h_flexN=-10, h_flexF=-10, kneeN=90, kneeF=90, s_flexN=60, s_flexF=60))
    q[PI["rz"]] = math.radians(-50)
    def pose(wx, q, extra=()):
        return solve(q, knees + hands + spine + [(5, lambda P: (wheel_c(P)[0] - wx) * 100)] + list(extra), ex)
    under = [(4, lambda P: ((P["shoulderN"][0] + P["shoulderF"][0]) / 2 - wheel_c(P)[0]) * 100)]
    start = pose(KX + 0.36, q, under)
    start = pose(KX + 0.36, start.q, under)
    mid = pose(KX + 0.62, start.q)
    out = pose(KX + 0.86, mid.q, [(3, lambda P: (body_line_k(P) - 175) / 3)])
    stills = [("start", start), ("middle", mid), ("rolled out", out)]
    def ells(P):
        c = wheel_c(P); c = np.array([c[0], WR, 0.0])
        return [(c, np.column_stack([X * WR, Y * WR, Z * 0.028]), "#2B2B2B"), (c, np.column_stack([X * WR * 0.45, Y * WR * 0.45, Z * 0.03]), "#8A9099")]
    def rods(P):
        c = wheel_c(P); c = np.array([c[0], WR, 0.0])
        return [(c - 0.13 * Z, c + 0.13 * Z, 0.011, GRIPC)]
    mat = dict(c=np.array([KX + 0.05, 0.004, 0.0]), ax=np.diag([0.16, 0.004, 0.16]), color="#3E4A5C")
    checks = [chk("AW1", "all", "Knees stay planted on the floor", lambda P: max(float(np.linalg.norm(P["knee" + s] - start["knee" + s])) for s in "NF"), 0, 0.01, " H"),
              chk("AW2", "all", "Arms straight the whole time", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              chk("AW3", "rolled out", "Rolls out long: hips open, body in a line from knees to shoulders", lambda P: 180 - body_line_k(P), 0, 15),
              chk("AW4", "start", "Starts with the wheel under the shoulders, hips back", lambda P: abs(wheel_c(P)[0] - (P["shoulderN"][0] + P["shoulderF"][0]) / 2), 0, 0.1, " H"),
              chk("AW5", "all", "Wheel stays on the floor, hands on the handles", lambda P: abs(wheel_c(P)[1] - WR) + abs(wheel_c(P)[2]), 0, 0.006, " H"),
              chk("AW6", "all", "Body stays off the floor (only knees, shins and toes down)", lambda P: torso_low_pt(P), 0.03, 2, " H"),
              flat_back_chk(), wrist_chk()]
    ex = dict(ex, boxes=[mat], rods=rods, ellipsoids=ells)
    return spec("ab-wheel-rollout", "Ab wheel rollout", stills, checks, SIDE_HI, [("start", 550), ("middle", 400), ("rolled out", 650), ("middle", 400)], ex,
                pins=["kneeN", "kneeF"], pin_from="start", skip=("0.10", "0.11", "0.4b"))

def body_line_k(P):
    """Angle at the hips between the shoulders and the knees."""
    sh = (P["shoulderN"] + P["shoulderF"]) / 2
    kn = (P["kneeN"] + P["kneeF"]) / 2
    return ang3(sh, P.pelvis, kn)

def torso_low_pt(P):
    return min(float(c[1]) for c in torso_points(P, 10))

EX = {
    "chest-dip": lambda: dip("chest-dip", "Chest dip", "chest"),
    "parallel-bar-dip": lambda: dip("parallel-bar-dip", "Parallel bar dip", "triceps"),
    "inverted-row": inverted_row, "back-extension": back_extension, "ab-wheel-rollout": ab_wheel_rollout,
}
ONE_SIDE = []

def evaluate(sp): return b4d.evaluate(sp)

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
        print(f"{slug:24} {len(rows)-len(bad):3}/{len(rows)}  {time.time()-t:6.1f}s  " + "; ".join(f'{b["id"]}@{b["still"]} {b["text"][:30]}={b["value"]:.3g}' for b in bad), flush=True)
        json.dump(dict(slug=slug, name=sp["name"], rows=rows, files=files), open(os.path.join(OUT, slug, "result.json"), "w"), default=float)
