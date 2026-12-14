"""Batch 4a: standing home moves, no gym kit: calf raises, wall sit, hinges, and household loads
(water bottles, a backpack, shopping bags) on the IK rig + depth renderer."""
import os, sys, json, math, time, traceback
import numpy as np
from paths import OUT_ROOT
from rig import fk, q_from, PI, dumbbell, box_pen
from model3d import unit, torso_points, surface_spheres
from draw3d import Camera
import front as F
import b2a, b2b
from b2a import (X, Y, Z, chk, deg_, lean, side_tilt, from_down, palm, hax, aim, medial, outward, side_off, palm_aim,
                 straight_wrists, no_shrug, sym_arms, no_humeral_twist, FIST, keep, y_, toes_fwd, STAND_Q, TRUE_SIDE,
                 FRONT, FRONT34, SIDE, upright, palm_to_shoulder, grip_pron, solve)
from b2b import box_gap, upper_back, glutes, head_items, shin_items, hang_terms, row_top_terms, PAD, FRAME
from b2c import (ball, com_w, foot_frac, SIDE_BY_SIDE, FACE, fwd_lean, NO_LEAN_BACK, flat, hang_arms, back_flat_terms,
                 shin_lean, stepped, spec, box, leg_line_pt, leg_from_down)

OUT = os.path.join(OUT_ROOT, "batch4a")
OPEN = {"N": "open", "F": "open"}
NO_LOAD = lambda P: []
WALL_COL = "#E9CF9C"
BAG_COL, BAG_DARK, TOTE_COL = "#2F5F73", "#203F4D", "#5E6E7C"

# ---------------- props ----------------
def wall_at(x, behind=False):
    """A wall whose surface is the plane x = const. In front of the person (they face +x) unless behind=True."""
    t = 0.04
    cx = x - t / 2 if behind else x + t / 2
    return dict(c=np.array([cx, 0.70, 0.0]), ax=np.diag([t / 2, 0.70, 0.55]), color=WALL_COL)

def hands_on_wall(WALL, sides="NF", drop=0.05, w=3):
    """Palms flat on a wall in front, a little below shoulder height, each hand in line with its shoulder."""
    t = []
    for s in sides:
        t += [(w, lambda P, s=s: (P.p("palm" + s)[0] - (WALL - 0.012)) * 100), (2, lambda P, s=s: (P.p("palm" + s)[1] - P["shoulder" + s][1] + drop) * 100),
              (2, lambda P, s=s: (P["wrist" + s][2] - P["shoulder" + s][2]) * 100), (2, lambda P, s=s: aim(P, palm(P, s), X) / 10),
              (1, lambda P, s=s: aim(P, P.frames["hand" + s] @ np.array([0, -1.0, 0]), Y) / 15)]       # fingers point up the wall
    return t

def on_wall_chk(WALL, sides="NF", cid="HW"):
    return chk(cid, "all", "Hands resting on the wall", lambda P: max(abs(P.p("palm" + s)[0] - (WALL - 0.012)) for s in sides), 0, 0.01, " H")

def body_items(P, skip_hands=True):
    """Body spheres and torso surface points (hands left out: they hold the load)."""
    out = []
    for c, r in surface_spheres(P):
        if skip_hands and min(np.linalg.norm(c - P["wrist" + s]) for s in "NF") < 0.10:     # the fists hold the handle
            continue
        out.append((c, r))
    return out + [(c, 0.0) for c in torso_points(P, 10)]

def load_guard(loads, w=30):
    """Held bags can't pass through the body or the floor."""
    def fn(P):
        out = []
        items = body_items(P)
        for bx in loads(P):
            out.append(max(0.0, max(box_pen(c, r, bx) for c, r in items) - 0.002) * 100)
            corners = [bx["c"] + bx["ax"] @ np.array(sg) for sg in ((1, -1, 1), (-1, -1, 1), (1, -1, -1), (-1, -1, -1))]
            out.append(max(0.0, -min(c[1] for c in corners)) * 100)
        return out
    return [(w, fn)]

def load_pen(P, loads):
    items = body_items(P)
    pen = 0.0
    for bx in loads(P):
        pen = max(pen, max(box_pen(c, r, bx) for c, r in items))
        corners = [bx["c"] + bx["ax"] @ np.array(sg) for sg in ((1, -1, 1), (-1, -1, 1), (1, -1, -1), (-1, -1, -1))]
        pen = max(pen, -min(c[1] for c in corners))
    return pen

def hanging_box(top_mid, width_dir, out_dir, w, h, d, color):
    """A bag hanging straight down from top_mid (gravity): width along width_dir, depth along out_dir."""
    a = unit(width_dir - (width_dir @ Y) * Y); o = unit(out_dir - (out_dir @ Y) * Y - (out_dir @ a) * a)
    return dict(c=top_mid - (h / 2) * Y, ax=np.column_stack([a * w / 2, Y * h / 2, o * d / 2]), color=color)

# backpack held by its top handle (both fists on the handle) or by its two shoulder straps (one in each hand)
BP = dict(w=0.17, h=0.22, d=0.075)
def backpack(P, mode):
    gN, gF = dumbbell(P, "N")[0], dumbbell(P, "F")[0]
    mid = (gN + gF) / 2
    drop = 0.035 if mode == "handle" else 0.10
    return hanging_box(mid - drop * Y, P.lat_p(), P.ant_p(), BP["w"], BP["h"], BP["d"], BAG_COL)

def backpack_draw(mode):
    def boxes(P):
        b = backpack(P, mode)
        a, hh, o = b["ax"][:, 0], b["ax"][:, 1], b["ax"][:, 2]
        pocket = dict(c=b["c"] - 0.35 * hh + o + 0.012 * unit(o), ax=np.column_stack([a * 0.75, hh * 0.45, unit(o) * 0.012]), color=BAG_DARK)
        return [b, pocket]
    def rods(P):
        b = backpack(P, mode)
        a = unit(b["ax"][:, 0]); top = b["c"] + b["ax"][:, 1]
        gN, gF = dumbbell(P, "N")[0], dumbbell(P, "F")[0]
        if mode == "handle":
            return [(gN + 0.03 * unit(gN - gF), gF - 0.03 * unit(gN - gF), 0.008, BAG_DARK),
                    (gN + 0.03 * unit(gN - gF), top + 0.05 * a * np.sign((gN - gF) @ a), 0.007, BAG_DARK),
                    (gF - 0.03 * unit(gN - gF), top - 0.05 * a * np.sign((gN - gF) @ a), 0.007, BAG_DARK)]
        sg = np.sign((gN - gF) @ a)
        return [(gN, top + sg * 0.065 * a, 0.009, BAG_DARK), (gF, top - sg * 0.065 * a, 0.009, BAG_DARK)]
    return boxes, rods

# shopping / sports bag held by its handles in one fist, hanging at the side
TOTE = dict(w=0.17, h=0.20, d=0.075)
def tote(P, s):
    g = dumbbell(P, s)[0]
    return hanging_box(g - 0.085 * Y, P.ant_p(), outward(P, s), TOTE["w"], TOTE["h"], TOTE["d"], TOTE_COL)

def tote_draw(sides):
    def boxes(P): return [tote(P, s) for s in sides]
    def rods(P):
        out = []
        for s in sides:
            b = tote(P, s); g = dumbbell(P, s)[0]
            a = unit(b["ax"][:, 0]); top = b["c"] + b["ax"][:, 1]
            out += [(g, top + 0.05 * a, 0.007, "#3B4651"), (g, top - 0.05 * a, 0.007, "#3B4651")]
        return out
    return boxes, rods

# ---------------- calf raises ----------------
def rise_terms(bottom, dorsi):
    """Up on the toe tips: tips stay where they were on the floor, ankles extended, weight moves over the toes."""
    return [(3, lambda P, s=s: (P["toe" + s][1] - bottom["toe" + s][1]) * 100) for s in "NF"] + \
           [(3, lambda P, s=s: (P["toe" + s][0] - bottom["toe" + s][0]) * 100) for s in "NF"] + \
           [(2, lambda P, s=s: (P["toe" + s][2] - bottom["toe" + s][2]) * 100) for s in "NF"] + \
           [(3, lambda P, s=s: (deg_(P, "dorsi" + s) - dorsi) / 4) for s in "NF"] + \
           [(3, lambda P: (com_w(P, NO_LOAD)[0] - P["toeN"][0] + 0.02) * 100)] + [(3, lambda P: (deg_(P, "n_flex")) / 3)]

def calf_raise():
    """Both feet flat on the floor, both hands on a wall in front; up onto the toe tips (rigid foot), knees straight."""
    WALL = 0.42
    ex = dict(grip=OPEN, boxes=[wall_at(WALL)])
    feet = [(2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.18) * 100), (1, lambda P: P.pelvis[2] * 100)] + toes_fwd() + SIDE_BY_SIDE
    common = feet + [(3, lambda P, s=s: (P.knee(s) - 177) / 4) for s in "NF"] + upright(3) + back_flat_terms() + FACE + no_shrug() + \
             hands_on_wall(WALL) + sym_arms(1)
    q0 = q_from(**dict(STAND_Q, s_flexN=70, s_flexF=70, elbowN=30, elbowF=30, pronN=90, pronF=90))
    bottom = solve(q0, common + flat("N") + flat("F") + [(3, lambda P: (foot_frac(P, NO_LOAD, "N") - 0.5) * 20)], ex)
    q1 = bottom.q.copy()
    for s in "NF":
        q1[PI["dorsi" + s]] = math.radians(-30)
    q1[PI["py"]] += 0.07
    q1[PI["px"]] += 0.05
    top = solve(q1, common + rise_terms(bottom, -32) + toes_fwd(4), ex)
    checks = [
        chk("CB1", "bottom", "Heels down, feet flat at the bottom", lambda P: max(abs(P["heelN"][1]), abs(P["heelF"][1]), abs(P["toeN"][1])), 0, 0.006, " H"),
        chk("CB2", "top", "Up on the toes as high as possible (ankle extended at least 25°)", lambda P: -deg_(P, "dorsiN"), 25, 50),
        chk("CB3", "top", "Heels lifted well off the floor", lambda P: min(P["heelN"][1], P["heelF"][1]), 0.05, 0.12, " H"),
        chk("CB4", "all", "Knees straight", lambda P: min(P.knee("N"), P.knee("F")), 170, 180),
        chk("CB5", "all", "Body tall", lean, 0, 8),
        chk("CB6", "top", "Weight over the toes (centre of mass vs toe tips, front-back)", over_toes, 0, 0.04, " H"),
        chk("CB7", "bottom", "Balanced over the middle of the feet", lambda P: foot_frac(P, NO_LOAD, "N"), 0.3, 0.7, " of foot"),
        chk("CB8", "all", "Both feet do the same (heel heights match)", lambda P: abs(P["heelN"][1] - P["heelF"][1]), 0, 0.006, " H"),
        on_wall_chk(WALL)]
    return spec("calf-raise", "Calf raise", [("bottom", bottom), ("top", top)], checks, ex,
                [("bottom", 600), ("top", 800)], ["toeN", "toeF"], "bottom")

def over_toes(P):
    return abs(float(com_w(P, NO_LOAD)[0] - (P["toeN"][0] + P["toeF"][0]) / 2 + 0.02))

def single_leg_calf_raise():
    """Stands on the near (N) foot at the step edge; the far leg bends behind; hands on the wall."""
    STEP, EDGE, WALL = 0.10, 0.04, 0.36
    step = box(EDGE, 0.34, STEP, half_w=0.24, pad=False)
    ex = dict(grip=OPEN, boxes=[step, wall_at(WALL)])
    free = [(2, lambda P: (P.knee("F") - 95) / 6), (2, lambda P: (deg_(P, "h_flexF") - 0) / 6), (2, lambda P: max(0.0, STEP + 0.10 - P["toeF"][1]) * 100),
            (1, lambda P: (P["ankleF"][2] - P["ankleN"][2] + 0.13) * 100)]
    common = [(3, lambda P: (P.knee("N") - 177) / 4), (2, lambda P: max(0.0, F.foot_turn(P, "N") - 10) / 5),
              (3, lambda P: float(P.lat_p() @ Y) * 100)] + upright(3) + back_flat_terms() + FACE + no_shrug() + hands_on_wall(WALL) + free + sym_arms(1)
    bot_t = [(3, lambda P: (ball(P, "N")[1] - STEP) * 100), (3, lambda P: (ball(P, "N")[0] - (EDGE + 0.005)) * 100),
             (3, lambda P: (deg_(P, "dorsiN") - 20) / 4), (3, lambda P: (com_w(P, NO_LOAD)[0] - ball(P, "N")[0]) * 100),
             (2, lambda P: (com_w(P, NO_LOAD)[2] - ball(P, "N")[2]) * 100)]
    q0 = q_from(**dict(STAND_Q, py=0.535 + STEP, px=-0.08, s_flexN=70, s_flexF=70, elbowN=30, elbowF=30, pronN=90, pronF=90,
                       dorsiN=15, kneeF=90, pz=-0.05))
    bottom = solve(q0, common + bot_t, ex)
    top_t = [(3, lambda P: (P["toeN"][1] - STEP) * 100), (3, lambda P: (P["toeN"][0] - (ball(bottom, "N")[0] + 0.03)) * 100),
             (3, lambda P: (deg_(P, "dorsiN") + 32) / 4), (3, lambda P: (com_w(P, NO_LOAD)[0] - P["toeN"][0] + 0.02) * 100),
             (2, lambda P: (com_w(P, NO_LOAD)[2] - P["toeN"][2]) * 100)]
    q1 = bottom.q.copy(); q1[PI["dorsiN"]] = math.radians(-30); q1[PI["py"]] += 0.09
    top = solve(q1, common + top_t, ex)
    checks = [
        chk("SL1", "bottom", "Ball of the foot on the step edge", lambda P: abs(ball(P, "N")[1] - STEP), 0, 0.006, " H"),
        chk("SL1b", "top", "Up on the toes on the step", lambda P: abs(P["toeN"][1] - STEP), 0, 0.006, " H"),
        chk("SL2", "bottom", "Heel dropped below the step (ankle bent up at least 10°)", lambda P: deg_(P, "dorsiN"), 10, 40),
        chk("SL3", "top", "Up on the toes as high as possible (ankle extended at least 25°)", lambda P: -deg_(P, "dorsiN"), 25, 50),
        chk("SL4", "all", "Standing knee straight", lambda P: P.knee("N"), 170, 180),
        chk("SL5", "all", "Other foot off the step, knee bent behind", lambda P: P["toeF"][1] - STEP, 0.06, 0.5, " H"),
        chk("SL6", "all", "Hips level", lambda P: math.degrees(math.asin(min(1, abs(float(P.lat_p() @ Y))))), 0, 6),
        chk("SL7", "all", "Body tall", lean, 0, 8),
        chk("SL8", "all", "Weight over the standing foot (sideways)", lambda P: abs(com_w(P, NO_LOAD)[2] - P["ankleN"][2]), 0, 0.04, " H"),
        on_wall_chk(WALL)]
    return spec("single-leg-calf-raise", "Single-leg calf raise", [("bottom", bottom), ("top", top)], checks, ex,
                [("bottom", 650), ("top", 800)], [], "bottom", turn_feet="N")

def bent_knee_calf_raise():
    WALL = 0.46
    ex = dict(grip=OPEN, boxes=[wall_at(WALL)])
    feet = [(2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.18) * 100), (1, lambda P: P.pelvis[2] * 100)] + toes_fwd() + SIDE_BY_SIDE
    common = feet + back_flat_terms() + FACE + no_shrug() + hands_on_wall(WALL, drop=0.10) + sym_arms(1) + \
             [(2, lambda P: (lean(P) - 12) / 4), (2, lambda P: side_tilt(P) / 3)]
    q0 = q_from(**dict(STAND_Q, py=0.50, h_flexN=30, h_flexF=30, kneeN=40, kneeF=40, dorsiN=15, dorsiF=15,
                       s_flexN=70, s_flexF=70, elbowN=30, elbowF=30, pronN=90, pronF=90))
    bottom = solve(q0, common + flat("N") + flat("F") + [(3, lambda P, s=s: (P.knee(s) - 140) / 4) for s in "NF"] +
                   [(3, lambda P: (foot_frac(P, NO_LOAD, "N") - 0.5) * 20)], ex)
    q1 = bottom.q.copy()
    for s in "NF":
        q1[PI["dorsi" + s]] = math.radians(-15)
    q1[PI["py"]] += 0.05
    q1[PI["px"]] += 0.04
    top = solve(q1, common + rise_terms(bottom, -22) + toes_fwd(4) + [(3, lambda P, s=s, v=bottom.knee(s): (P.knee(s) - v) / 3) for s in "NF"] +
                [(3, lambda P: (P["heelN"][1] - 0.075) * 100)], ex)
    checks = [
        chk("BK1", "all", "Quarter squat: knees bent a little", lambda P: P.knee("N"), 128, 152),
        chk("BK2", "all", "Knee bend stays the same as the heels rise", lambda P: abs(P.knee("N") - bottom.knee("N")), 0, 4),
        chk("BK3", "bottom", "Heels down at the bottom", lambda P: max(abs(P["heelN"][1]), abs(P["heelF"][1])), 0, 0.006, " H"),
        chk("BK4", "top", "Heels lifted off the floor", lambda P: min(P["heelN"][1], P["heelF"][1]), 0.05, 0.12, " H"),
        chk("BK5", "all", "Chest up, small forward lean, back flat", lean, 0, 20),
        chk("BK6", "top", "Weight over the toes (centre of mass vs toe tips, front-back)", over_toes, 0, 0.04, " H"),
        chk("BK7", "bottom", "Balanced over the middle of the feet", lambda P: foot_frac(P, NO_LOAD, "N"), 0.3, 0.7, " of foot"),
        on_wall_chk(WALL)]
    return spec("bent-knee-calf-raise", "Bent-knee calf raise", [("bottom", bottom), ("top", top)], checks, ex,
                [("bottom", 600), ("top", 800)], ["toeN", "toeF"], "bottom")

# ---------------- wall sit and hinges ----------------
def wall_sit():
    """Back flat on a wall behind; slide down until thighs are level and shins upright; hold."""
    WALL = -0.30
    wall = wall_at(WALL, behind=True)
    ex = dict(grip=OPEN, boxes=[wall])
    back_on = [(4, lambda P: box_gap_x(wall, upper_back(P)) * 100), (4, lambda P: box_gap_x(wall, glutes(P)) * 100)]
    arms = [(2, lambda P, s=s: from_down(P["wrist" + s] - P["shoulder" + s]) / 6) for s in "NF"] + [(2, lambda P, s=s: (P.elbow(s) - 168) / 6) for s in "NF"] + \
           palm_aim(medial, 1) + [(2, lambda P, s=s: max(0.0, 0.035 - side_off(P, P["wrist" + s], s)) * 100) for s in "NF"] + no_shrug() + sym_arms(1)
    feet = [(2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.20) * 100), (1, lambda P: P.pelvis[2] * 100)] + toes_fwd() + SIDE_BY_SIDE + flat("N") + flat("F")
    body = back_on + arms + feet + FACE + back_flat_terms(3) + [(3, lambda P: fwd_lean(P) / 3)]
    q0 = q_from(**dict(STAND_Q, px=-0.12, py=0.30, h_flexN=90, h_flexF=90, kneeN=90, kneeF=90))
    hold = solve(q0, body + [(3, lambda P, s=s: (P.knee(s) - 92) / 4) for s in "NF"] + [(3, lambda P, s=s: shin_lean(P, s) / 3) for s in "NF"], ex)
    pins = keep(hold, ["heelN", "toeN", "heelF", "toeF"])
    q1 = hold.q.copy(); q1[PI["py"]] = 0.48
    for s in "NF":
        q1[PI["h_flex" + s]] = math.radians(30); q1[PI["knee" + s]] = math.radians(30)
    up = solve(q1, pins + body + [(3, lambda P: (P.knee("N") - 158) / 4), (3, lambda P: (P.knee("F") - 158) / 4)], ex)
    middle = solve((up.q + hold.q) / 2, pins + body + [(3, lambda P: (P.knee("N") - 125) / 4), (3, lambda P: (P.knee("F") - 125) / 4)], ex)
    checks = [
        chk("WS1", "hold", "Knees bent at about a right angle", lambda P: P.knee("N"), 82, 100),
        chk("WS2", "hold", "Thighs about level (hip height vs knee height)", lambda P: abs(P["hipN"][1] - P["kneeN"][1]), 0, 0.03, " H"),
        chk("WS3", "hold", "Knees above the ankles (shins upright)", lambda P: abs(shin_lean(P, "N")), 0, 8),
        chk("WS4", "all", "Upper back flat on the wall", lambda P: abs(box_gap_x(wall, upper_back(P))), 0, 0.008, " H"),
        chk("WS5", "all", "Bottom on the wall", lambda P: abs(box_gap_x(wall, glutes(P))), 0, 0.008, " H"),
        chk("WS6", "all", "Feet flat, hip-width", lambda P: max(abs(P["heelN"][1]), abs(P["toeN"][1]), abs(P["heelF"][1]), abs(P["toeF"][1])), 0, 0.006, " H"),
        chk("WS7", "all", "Back flat (lower vs upper back)", lambda P: abs(deg_(P, "l_flex") - deg_(P, "t_flex")), 0, 6),
        chk("WS8", "all", "Arms relaxed at the sides", lambda P: from_down(P["wristN"] - P["shoulderN"]), 0, 12)]
    return spec("wall-sit", "Wall sit", [("up", up), ("middle", middle), ("hold", hold)], checks, ex,
                [("up", 500), ("middle", 400), ("hold", 1600), ("middle", 400)], ["heelN", "toeN", "heelF", "toeF"], "hold")

def box_gap_x(box, items):
    """Gap between spheres and the face of a wall that points toward the person (walls are boxes thin in x)."""
    ax = box["ax"]; h = np.linalg.norm(ax, axis=0); u = ax / h
    g = []
    for c, r in items:
        q = u.T @ (c - box["c"])
        if abs(q[1]) <= h[1] and abs(q[2]) <= h[2]:
            g.append(abs(q[0]) - h[0] - r)
    return min(g) if g else 1.0

def hinge_arms(w=3):
    """Arms hang long and relaxed straight down from the shoulders, palms toward the thighs."""
    return [(w, lambda P, s=s: from_down(P["wrist" + s] - P["shoulder" + s]) / 4) for s in "NF"] + \
           [(2, lambda P, s=s: (P.elbow(s) - 168) / 6) for s in "NF"] + palm_aim(lambda P, s: -P.ant_p(), 1) + no_shrug() + sym_arms(2)

def hinge_core(knee=160):
    feet = flat("N") + flat("F") + SIDE_BY_SIDE + [(2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.20) * 100), (1, lambda P: P.pelvis[2] * 100)] + toes_fwd()
    soft = [(3, lambda P, s=s: (P.knee(s) - knee) / 5) for s in "NF"]
    bal = [(3, lambda P: (foot_frac(P, NO_LOAD, "N") - 0.5) * 20)]
    return feet + soft + bal + back_flat_terms(4) + FACE

def wall_hip_hinge():
    """Back to a wall, heels about a foot away (0.13 H, so the bottom meets it at a 45-60° hinge); push the hips back until the bottom touches the wall."""
    ex = dict(grip=OPEN)
    common = hinge_core(162) + hinge_arms()
    q0 = q_from(**dict(STAND_Q, kneeN=15, kneeF=15))
    stand = solve(q0, common + upright(3), ex)
    WALL = float(stand["heelN"][0]) - 0.13
    wall = wall_at(WALL, behind=True); ex["boxes"] = [wall]
    pins = keep(stand, ["heelN", "toeN", "heelF", "toeF"]) + [(3, lambda P, s=s, v=stand.knee(s): (P.knee(s) - v) / 3) for s in "NF"]
    q1 = stand.q.copy()
    for s in "NF":
        q1[PI["h_flex" + s]] = math.radians(35)
    middle = solve(q1, pins + common + [(3, lambda P: (lean(P) - 25) / 4)], ex)
    touch = solve(middle.q, pins + common + [(4, lambda P: box_gap_x(wall, glutes(P)) * 100)], ex)
    checks = [
        chk("WH1", "touch", "Bottom touches the wall", lambda P: abs(box_gap_x(wall, glutes(P))), 0, 0.008, " H"),
        chk("WH2", "stand", "Starts standing tall, a step away from the wall", lambda P: box_gap_x(wall, glutes(P)), 0.03, 0.3, " H"),
        chk("WH3", "all", "Knees soft, the same all the way (not a squat)", lambda P: P.knee("N"), 150, 172),
        chk("WH4", "touch", "Hips pushed back behind the heels", lambda P: P["heelN"][0] - P.pelvis[0], 0.0, 0.3, " H"),
        chk("WH5", "touch", "Chest tips forward as the hips go back (torso lean)", lean, 30, 70),
        chk("WH6", "all", "Back flat like a table (lower vs upper back)", lambda P: abs(deg_(P, "l_flex") - deg_(P, "t_flex")), 0, 6),
        chk("WH7", "all", "Shins stay about vertical", lambda P: abs(shin_lean(P, "N")), 0, 15),
        chk("WH8", "all", "Balanced over the middle of the feet", lambda P: foot_frac(P, NO_LOAD, "N"), 0.25, 0.75, " of foot")]
    return spec("wall-hip-hinge-drill", "Wall hip hinge drill", [("stand", stand), ("middle", middle), ("touch", touch)], checks, ex,
                [("stand", 500), ("middle", 400), ("touch", 650), ("middle", 400)], ["heelN", "toeN", "heelF", "toeF"], "stand")

def good_morning():
    """Hands behind the head, elbows out wide; knees soft; hinge until the torso is close to level."""
    ex = dict(grip=OPEN)
    behind = lambda P, s: P["headC"] - 0.090 * P.ant_t() + (0.035 if s == "N" else -0.035) * P.lat_s() + 0.005 * P.up_t()
    hands = [(3, lambda P, s=s: list((P.p("palm" + s) - behind(P, s)) * 100)) for s in "NF"] + \
            [(2, lambda P, s=s: (abs(float((P["elbow" + s] - P["shoulder" + s]) @ P.lat_s())) - 0.15) * 100) for s in "NF"] + \
            [(3, lambda P, s=s: float((P["elbow" + s] - P["shoulder" + s]) @ P.ant_t()) * 100) for s in "NF"] + \
            [(1, lambda P, s=s: aim(P, palm(P, s), P.ant_t()) / 10) for s in "NF"] + no_shrug() + sym_arms(2)
    common = hinge_core(160) + hands + [(3, lambda P: deg_(P, "n_flex") / 3), (3, lambda P: deg_(P, "n_turn") / 3), (3, lambda P: deg_(P, "n_bend") / 3)]
    q0 = q_from(**dict(STAND_Q, kneeN=15, kneeF=15, s_abdN=100, s_abdF=100, s_flexN=10, s_flexF=10, elbowN=130, elbowF=130, s_rotN=40, s_rotF=40))
    stand = solve(q0, common + upright(3), ex)
    pins = keep(stand, ["heelN", "toeN", "heelF", "toeF"]) + [(3, lambda P, s=s, v=stand.knee(s): (P.knee(s) - v) / 3) for s in "NF"]
    q1 = stand.q.copy()
    for s in "NF":
        q1[PI["h_flex" + s]] = math.radians(45)
    middle = solve(q1, pins + common + [(3, lambda P: (lean(P) - 35) / 4)], ex)
    bottom = solve(middle.q, pins + common + [(3, lambda P: (lean(P) - 68) / 4)], ex)
    checks = [
        chk("GM1", "all", "Hands behind the head", lambda P: max(float(np.linalg.norm(P.p("palm" + s) - behind(P, s))) for s in "NF"), 0, 0.03, " H"),
        chk("GM2", "all", "Elbows out wide (not pulling on the neck)", lambda P: min(abs(float((P["elbow" + s] - P["shoulder" + s]) @ P.lat_s())) for s in "NF"), 0.10, 0.25, " H"),
        chk("GM2b", "all", "Elbows out in line with the ears, not pointing forward", lambda P: max(float((P["elbow" + s] - P["shoulder" + s]) @ P.ant_t()) for s in "NF"), -0.06, 0.05, " H"),
        chk("GM3", "all", "Knees slightly bent, the same all the way", lambda P: P.knee("N"), 150, 172),
        chk("GM4", "bottom", "Hinged forward until the torso is close to level", lean, 55, 80),
        chk("GM5", "bottom", "Hips pushed back behind the heels", lambda P: P["heelN"][0] - P.pelvis[0], 0.0, 0.3, " H"),
        chk("GM6", "all", "Back flat (lower vs upper back)", lambda P: abs(deg_(P, "l_flex") - deg_(P, "t_flex")), 0, 6),
        chk("GM7", "all", "Balanced over the middle of the feet", lambda P: foot_frac(P, NO_LOAD, "N"), 0.25, 0.75, " of foot"),
        chk("GM8", "all", "Shins stay about vertical", lambda P: abs(shin_lean(P, "N")), 0, 15)]
    return spec("bodyweight-good-morning", "Bodyweight good morning", [("stand", stand), ("middle", middle), ("bottom", bottom)], checks, ex,
                [("stand", 500), ("middle", 400), ("bottom", 650), ("middle", 400)], ["heelN", "toeN", "heelF", "toeF"], "stand")

def single_leg_rdl():
    """Stand on the far leg (F), near leg (N) lifts straight behind, both arms hang straight down."""
    ex = dict(grip=OPEN)
    stand_F = flat("F", 0, 3) + [(2, lambda P: (P.knee("F") - 165) / 5)] + [(2, lambda P: max(0.0, F.foot_turn(P, "F") - 10) / 5)]
    level_hips = [(4, lambda P: float(P.lat_p() @ Y) * 100), (2, lambda P: float(P.lat_s() @ Y) * 100), (2, lambda P: float(P.up_t() @ Z) * 100)]
    arms = [(3, lambda P, s=s: from_down(P["wrist" + s] - P["shoulder" + s]) / 4) for s in "NF"] + [(2, lambda P, s=s: (P.elbow(s) - 168) / 6) for s in "NF"] + \
           palm_aim(medial, 1) + no_shrug() + sym_arms(2)
    bal = [(4, lambda P: (foot_frac(P, NO_LOAD, "F") - 0.5) * 20), (3, lambda P: (com_w(P, NO_LOAD)[2] - (P["heelF"][2] + P["toeF"][2]) / 2) * 100)]
    leg_line = lambda deg: [(3, lambda P: (P.knee("N") - 176) / 5), (2, lambda P: (P["ankleN"][2] - P["hipN"][2]) * 100),
                            (3, lambda P: (leg_from_down(P) - deg) / 4)]
    common = stand_F + level_hips + arms + bal + back_flat_terms(4)
    q0 = q_from(**dict(STAND_Q, h_flexN=-8, pronN=90, pronF=90))
    top = solve(q0, common + leg_line(8) + upright(3), ex)
    pins = keep(top, ["heelF", "toeF"])
    def tilt(deg):
        return pins + common + leg_line(deg) + [(3, lambda P: (lean(P) - deg) / 4)]
    q1 = top.q.copy(); q1[PI["h_flexF"]] = math.radians(45); q1[PI["h_flexN"]] = math.radians(-20)
    middle = solve(q1, tilt(40), ex)
    bottom = stepped(middle.q, tilt, ex, (60, 78))[-1]
    checks = [
        chk("SR1", "all", "Hips level, not twisted open", lambda P: math.degrees(math.asin(min(1, abs(float(P.lat_p() @ Y))))), 0, 6),
        chk("SR2", "bottom", "Body and back leg form one line", lambda P: abs(lean(P) - leg_from_down(P)), 0, 15),
        chk("SR3", "bottom", "Body nearly level with the floor (torso lean)", lean, 65, 90),
        chk("SR4", "all", "Back leg straight", lambda P: P.knee("N"), 165, 180),
        chk("SR5", "all", "Standing knee slightly bent", lambda P: P.knee("F"), 150, 175),
        chk("SR6", "all", "Balanced over the standing foot", lambda P: foot_frac(P, NO_LOAD, "F"), 0.25, 0.75, " of foot"),
        chk("SR7", "all", "Standing foot flat", lambda P: max(abs(P["heelF"][1]), abs(P["toeF"][1])), 0, 0.006, " H"),
        chk("SR8", "all", "Arms hang straight down", lambda P: max(from_down(P["wrist" + s] - P["shoulder" + s]) for s in "NF"), 0, 10),
        chk("SR9", "all", "Back flat (lower vs upper back)", lambda P: abs(deg_(P, "l_flex") - deg_(P, "t_flex")), 0, 6),
        chk("SR10", "middle", "Back foot off the floor", lambda P: P["toeN"][1], 0.02, 1, " H")]
    return spec("single-leg-romanian-deadlift", "Single-leg Romanian deadlift", [("top", top), ("middle", middle), ("bottom", bottom)],
                checks, ex, [("top", 500), ("middle", 400), ("bottom", 650), ("middle", 400)], ["heelF", "toeF"], "top", turn_feet="F")

# ---------------- household loads ----------------
def renamed(sp, words):
    for c in sp["checks"]:
        for a, b in words:
            c["text"] = c["text"].replace(a, b)
    return sp

def bottle_lateral_raise():
    sp = b2a.raise_("water-bottle-lateral-raise", "Water bottle lateral raise", "lateral")
    sp["extras"] = dict(sp["extras"], bell_style="bottle")
    sp["camera"] = FRONT34
    sp["load_word"] = "bottles"
    return renamed(sp, [("Dumbbells", "Bottles"), ("dumbbells", "bottles"), ("handle pointing forward", "pointing forward")])

def bag_curl(slug, name, mode, pron):
    """Backpack held by the top handle (both fists on it) or by its two shoulder straps; curled like a dumbbell curl."""
    loads = lambda P: [backpack(P, mode)]
    boxes, rods = backpack_draw(mode)
    ex = dict(grip=FIST, draw_boxes=boxes, rods=rods, loads=loads)
    gap = 0.085 if mode == "handle" else 0.19
    if mode == "handle":
        hold = [(3, lambda P: float((dumbbell(P, "N")[0] - dumbbell(P, "F")[0]) @ P.ant_p()) * 100),
                (3, lambda P: float(dumbbell(P, "N")[0][1] - dumbbell(P, "F")[0][1]) * 100),
                (3, lambda P: (float(np.linalg.norm(dumbbell(P, "N")[0] - dumbbell(P, "F")[0])) - gap) * 100)] + \
               [(3, lambda P, s=s: (1 - abs(float(hax(P, s) @ P.lat_p()))) * 30) for s in "NF"]
    else:
        hold = [(2, lambda P: float((dumbbell(P, "N")[0] - dumbbell(P, "F")[0]) @ P.ant_p()) * 100),
                (2, lambda P: float(dumbbell(P, "N")[0][1] - dumbbell(P, "F")[0][1]) * 100),
                (2, lambda P: (float(np.linalg.norm(dumbbell(P, "N")[0] - dumbbell(P, "F")[0])) - gap) * 100)]
    base = b2a.stand_base() + upright(2) + grip_pron(pron) + (no_humeral_twist(2) if mode != "handle" else []) + sym_arms() + hold + \
           load_guard(loads) + straight_wrists(3)
    by_side = lambda P, s: [(P["elbow" + s][0] - P["shoulder" + s][0] - 0.01) * 60, ]
    sa, sf = (-10, 28) if mode == "handle" else (2, 18)      # hands together in front of the hips: start from arms already in a V
    q0 = q_from(**STAND_Q, elbowN=8, elbowF=8, pronN=pron, pronF=pron, s_abdN=sa, s_abdF=sa, s_flexN=sf, s_flexF=sf)
    bottom = solve(q0, base + [(1, lambda P, s=s: (P.elbow(s) - 172) / 8) for s in "NF"] +
                   [(0.5, lambda P, s=s: from_down(P["elbow" + s] - P["shoulder" + s]) / 4) for s in "NF"], ex)
    pins = keep(bottom, ["heelN", "toeN", "heelF", "toeF"])
    top_elbow = 55
    arm = lambda target: [(2, lambda P, s=s: (P.elbow(s) - target) / 6) for s in "NF"] + \
                         [(3, lambda P, s=s: max(0.0, from_down(P["elbow" + s] - P["shoulder" + s]) - 16) / 4) for s in "NF"] + \
                         [(3, lambda P, s=s: max(0.0, 0.115 - torso_dist(P, P["wrist" + s])) * 100) for s in "NF"]     # wrists clear of the chest at the top
    q1 = bottom.q.copy()
    for s in "NF":
        q1[PI["elbow" + s]] = math.radians(180 - top_elbow); q1[PI["s_flex" + s]] = math.radians(10)
    top = solve(q1, pins + base + arm(top_elbow), ex)
    middle = solve((bottom.q + top.q) / 2, pins + base + arm(100), ex)
    word = "bag"
    checks = [chk("C1", "bottom", "Arms long at the bottom", lambda P: min(P.elbow("N"), P.elbow("F")), 158, 180),
              chk("C10", "all", "Both arms match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5),
              chk("C3", "top", "Elbows fully bent at the top", lambda P: P.elbow("N"), top_elbow - 15, top_elbow + 15),
              chk("C4", "middle", "Elbows stay by the sides (upper arm from vertical)", lambda P: max(from_down(P["elbow" + s] - P["shoulder" + s]) for s in "NF"), 0, 22),
              chk("C4", "top", "Elbows stay by the sides (upper arm from vertical)", lambda P: max(from_down(P["elbow" + s] - P["shoulder" + s]) for s in "NF"), 0, 22),
              chk("C4b", "bottom", "Arms angle forward only enough for the bag to clear the thighs", lambda P: max(from_down(P["elbow" + s] - P["shoulder" + s]) for s in "NF"), 0, 30),
              chk("C5", "all", "No body swing (torso lean)", lean, 0, 6),
              chk("C6", "all", "Wrists straight", lambda P: max(abs(deg_(P, "w_flexN")), abs(deg_(P, "w_flexF"))), 0, 15),
              chk("BG1", "all", "Bag hangs clear of the body and the floor", lambda P: load_pen(P, loads), 0, 0.008, " H"),
              chk("BG2", "top", "Bag curled up toward the chest", lambda P: float(backpack(P, mode)["c"][1] - bottom_bag_y(bottom, mode)), 0.15, 0.5, " H")]
    if mode == "handle":
        checks += [chk("BG3", "all", "Both fists side by side on the top handle (gap between grips)", lambda P: float(np.linalg.norm(dumbbell(P, "N")[0] - dumbbell(P, "F")[0])), 0.07, 0.11, " H")]
    if pron == 0:
        checks += [chk("C2", "top", "Palms turned up toward the shoulders", lambda P: palm_to_shoulder(P, "N"), 0, 35)]
    elif pron == 90:
        checks += [chk("C2", "all", "Thumbs up (palms face in)", lambda P: abs(90 - palm_to_shoulder(P, "N")) if P.elbow("N") < 150 else aim(P, palm(P, "N"), medial(P, "N")), 0, 30)]
    else:
        checks += [chk("C2", "top", "Palms turned down, away from the shoulders", lambda P: 180 - palm_to_shoulder(P, "N"), 0, 35)]
    sp = dict(slug=slug, name=name, camera=SIDE, extras=ex, stills=[("bottom", bottom), ("middle", middle), ("top", top)],
              pins=["heelN", "toeN", "heelF", "toeF"], pin_from="bottom", checks=checks,
              loop=[("bottom", 500), ("middle", 350), ("top", 600), ("middle", 350)])
    return sp

def torso_dist(P, p):
    from rig import _pt_seg
    return _pt_seg(p, P.pelvis + 0.02 * P.up_l(), P["neck"] - 0.03 * P.up_t())

def bottom_bag_y(P, mode): return float(backpack(P, mode)["c"][1])

def bag_shrug():
    loads = lambda P: [tote(P, "N"), tote(P, "F")]
    boxes, rods = tote_draw("NF")
    ex = dict(grip=FIST, draw_boxes=boxes, rods=rods, loads=loads)
    beside = [(2, lambda P, s=s: max(0.0, 0.075 - side_off(P, P["wrist" + s], s)) * 100) for s in "NF"]
    base = b2a.stand_base() + upright(2) + grip_pron(90, 0.5) + [(2, lambda P, s=s: (P.elbow(s) - 174) / 6) for s in "NF"] + \
           [(1, lambda P, s=s: from_down(P["wrist" + s] - P["shoulder" + s]) / 6) for s in "NF"] + beside + sym_arms(1) + load_guard(loads)
    q0 = q_from(**STAND_Q, pronN=90, pronF=90, s_abdN=14, s_abdF=14)
    bottom = solve(q0, base + [(3, lambda P: P.q[PI["elev"]] * 100)], ex)
    pins = keep(bottom, ["heelN", "toeN", "heelF", "toeF"])
    top = solve(bottom.q, pins + base + [(3, lambda P: (P.q[PI["elev"]] - 0.035) * 100)], ex)
    checks = [chk("SH1", "top", "Shoulders lift straight up toward the ears", lambda P: P.q[PI["elev"]], 0.025, 0.045, " H"),
              chk("SH2", "all", "Arms stay straight", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              chk("SH3", "all", "Body still and tall", lean, 0, 6),
              chk("SH4", "all", "Bags hang at the sides, clear of the legs", lambda P: load_pen(P, loads), 0, 0.008, " H"),
              chk("C10", "all", "Both arms match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5)]
    return dict(slug="backpack-shrug", name="Backpack shrug", camera=FRONT, extras=ex, stills=[("bottom", bottom), ("top", top)],
                pins=["heelN", "toeN", "heelF", "toeF"], pin_from="bottom", checks=checks, loop=[("bottom", 500), ("top", 700)])

def bag_carry():
    """One heavy bag in the near (N) hand; walking tall without leaning toward or away from it."""
    loads = lambda P: [tote(P, "N")]
    boxes, rods = tote_draw("N")
    ex = dict(grip={"N": "fist", "F": "open"}, draw_boxes=boxes, rods=rods, loads=loads)
    arms = [(2, lambda P: (deg_(P, "pronN") - 90) / 10), (2, lambda P: (P.elbow("N") - 172) / 6), (1, lambda P: (P.elbow("F") - 165) / 6),
            (2, lambda P: from_down(P["wristN"] - P["shoulderN"]) / 6), (1, lambda P: from_down(P["wristF"] - P["shoulderF"]) / 6),
            (2, lambda P: max(0.0, 0.075 - side_off(P, P["wristN"], "N")) * 100), (1, lambda P: aim(P, palm(P, "F"), medial(P, "F")) / 10),
            (2, lambda P: P.q[PI["elev"]] * 100), (3, lambda P: (P["shoulderN"][1] - P["shoulderF"][1]) * 100)] + upright(3) + load_guard(loads)
    def step(lead):
        trail = "F" if lead == "N" else "N"
        return [y_("heel" + lead, 0, 2), (2, lambda P, l=lead, t=trail: (P["heel" + l][0] - P["toe" + t][0] - 0.12) * 100),
                y_("toe" + trail, 0, 2), (1, lambda P, t=trail: (P["heel" + t][1] - 0.06) * 100),
                (1, lambda P, l=lead: (P.knee(l) - 172) / 10), (1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.18) * 100),
                (2, lambda P: float(P.lat_p() @ X) * 100), (1, lambda P: float(P.lat_p() @ Y) * 100), (1, lambda P: P.pelvis[2] * 100)] + toes_fwd(3)
    q0 = q_from(**dict(STAND_Q, h_flexN=20, h_flexF=-10, kneeN=5, kneeF=15, pronN=90, pronF=90, s_abdN=12))
    s1 = solve(q0, step("N") + arms, ex)
    mid = solve(q_from(**dict(STAND_Q, pronN=90, pronF=90, s_abdN=12)),
                [y_("heelN", 0), y_("toeN", 0), (1, lambda P: (P["heelF"][1] - 0.05) * 100), (1, lambda P: (P.knee("F") - 140) / 10),
                 (1, lambda P: (P.knee("N") - 172) / 10), (1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.18) * 100),
                 (2, lambda P: float(P.lat_p() @ X) * 100), (1, lambda P: P.pelvis[2] * 100)] + toes_fwd(3) + arms, ex)
    s2 = solve(q_from(**dict(STAND_Q, h_flexN=-10, h_flexF=20, kneeN=15, kneeF=5, pronN=90, pronF=90, s_abdN=12)), step("F") + arms, ex)
    checks = [chk("FC1", "all", "Tall posture (torso lean)", lean, 0, 6),
              chk("FC2", "all", "No leaning toward or away from the bag", side_tilt, 0, 4),
              chk("FC3", "all", "Shoulders level and down", lambda P: abs(P["shoulderN"][1] - P["shoulderF"][1]), 0, 0.012, " H"),
              chk("FC4", "all", "Bag arm straight at the side", lambda P: P.elbow("N"), 160, 180),
              chk("FC5", "all", "Bag hangs clear of the leg", lambda P: load_pen(P, loads), 0, 0.008, " H")]
    return dict(slug="loaded-bag-carry", name="Loaded bag carry", camera=FRONT, extras=ex, stills=[("step", s1), ("pass", mid), ("step 2", s2)],
                pins=[], pin_from="step", checks=checks, stand=False, loop=[("step", 450), ("pass", 300), ("step 2", 450), ("pass", 300)])

def backpack_row():
    """Far (F) knee and hand on a bed, near (N) foot on the floor; the near hand rows a backpack held by its top handle."""
    TOP = 0.25                    # a low bed: with a higher one the standing leg can't reach the floor
    # same footprint edge as the approved dumbbell row's bench (near edge z = 0.085, kneeling foot hangs off the back end), but a bed
    bed_top = dict(c=np.array([0.28, TOP - 0.06, -0.335]), ax=np.diag([0.47, 0.06, 0.42]), color="#E4DCCD", top=True)
    bed_base = dict(c=np.array([0.28, (TOP - 0.12) / 2, -0.335]), ax=np.diag([0.47, (TOP - 0.12) / 2, 0.42]), color="#8E6F55")
    pad = bed_top
    def bag(P):
        g = dumbbell(P, "N")[0]
        return hanging_box(g - 0.035 * Y, X, Z, 0.17, 0.19, 0.08, BAG_COL)
    loads = lambda P: [bag(P)]
    def draw(P):
        b = bag(P); a, hh, o = b["ax"][:, 0], b["ax"][:, 1], b["ax"][:, 2]
        return [b, dict(c=b["c"] - 0.35 * hh + o + 0.012 * unit(o), ax=np.column_stack([a * 0.75, hh * 0.45, unit(o) * 0.012]), color=BAG_DARK)]
    def rods(P):
        b = bag(P); a = unit(b["ax"][:, 0]); top = b["c"] + b["ax"][:, 1]; g = dumbbell(P, "N")[0]
        return [(g, top + 0.045 * a, 0.007, BAG_DARK), (g, top - 0.045 * a, 0.007, BAG_DARK)]
    ex = dict(grip={"N": "fist", "F": "open"}, boxes=[bed_base, bed_top], draw_boxes=draw, rods=rods, loads=loads)
    knee_on = [(3, lambda P: box_gap(pad, [(P["kneeF"], 0.037)]) * 100), (3, lambda P: box_gap(pad, shin_items(P, "F")) * 100),
               (2, lambda P: (P["kneeF"][2] + 0.0) * 100)]
    hand_on = [(3, lambda P: (P["wristF"][1] - (TOP + 0.017)) * 100), (3, lambda P: (P["handF"][1] - (TOP + 0.012)) * 100),
               (3, lambda P: (P["wristF"][0] - P["shoulderF"][0]) * 100), (3, lambda P: (P["wristF"][2] - P["shoulderF"][2]) * 100), (4, lambda P: (P.elbow("F") - 174) / 6),
               (2, lambda P: (1 + float(palm(P, "F") @ Y)) * 10)]
    foot = [y_("heelN", 0, 2), y_("toeN", 0, 2), (2, lambda P: (P["ankleN"][2] - 0.22) * 100), (1, lambda P: (P.knee("N") - 160) / 8)] + toes_fwd()
    body = [(3, lambda P: (lean(P) - 72) / 4), (3, lambda P: float(P.lat_s() @ Y) * 100), (2, lambda P: float(P.lat_p() @ Y) * 100),
            (2, lambda P: float(P.up_t() @ Z) * 100)] + no_shrug() + back_flat_terms(4) + \
           [(2, lambda P: deg_(P, "w_flexN") / 6), (2, lambda P: deg_(P, "w_devN") / 6)] + palm_aim(medial, 3, "N") + load_guard(loads)
    q0 = q_from(**dict(STAND_Q, rz=-math.radians(72), px=0.0, py=0.52, h_flexN=60, kneeN=10, h_flexF=72, kneeF=88,
                       s_flexN=72, s_flexF=72, pronN=90, pronF=170, w_flexF=-80))
    base = knee_on + hand_on + foot + body
    bottom = solve(q0, base + hang_terms("N"), ex)
    if os.environ.get("DBG"):
        for nm, grp in (("knee_on", knee_on), ("hand_on", hand_on), ("foot", foot), ("body", body), ("hang", hang_terms("N"))):
            for i, (w, fn) in enumerate(grp):
                v = fn(bottom); v = np.atleast_1d(np.asarray(v, float)) * w
                if np.linalg.norm(v) > 0.5: print(nm, i, np.round(v, 2))
        bb = bag(bottom)
        for c, r in body_items(bottom):
            if box_pen(c, r, bb) > 0.005: print("bag hits", np.round(c, 3), r)
        print("grip", dumbbell(bottom, "N")[0], "kneeF", bottom["kneeF"], "wristF", bottom["wristF"], "shF", bottom["shoulderF"], "ankleN", bottom["ankleN"], "lean", lean(bottom))
    pins = keep(bottom, ["heelN", "toeN", "kneeF", "wristF", "handF"]) + [(3, lambda P, v=lean(bottom): (lean(P) - v) / 2)] + \
           [(3, lambda P, v=bottom.lat_s().copy(): list((P.lat_s() - v) * 100))]
    q1 = bottom.q.copy(); q1[PI["elbowN"]] = math.radians(90); q1[PI["s_flexN"]] = math.radians(10)
    top = solve(q1, pins + base + row_top_terms("N", squeeze=False) +
                [(2, lambda P: (float((dumbbell(P, "N")[0] - P.pelvis) @ P.up_t()) - 0.06) * 100)], ex)
    middle = solve((bottom.q + top.q) / 2, pins + base + [(2, lambda P: (P.elbow("N") - 125) / 6), (2, lambda P: side_off(P, P["elbowN"], "N") * 100 - 2)], ex)
    checks = b2b.ROW_CHECKS("N", bottom) + [
        chk("OR1", "all", "Back flat like a table (torso close to level, shoulders a little above hips)", lean, 65, 85),
        chk("OR7", "all", "Supporting hand under the shoulder", lambda P: float(np.hypot(P["wristF"][0] - P["shoulderF"][0], P["wristF"][2] - P["shoulderF"][2])), 0, 0.04, " H"),
        chk("OR2", "all", "Shoulders level, no twisting to swing the bag", lambda P: math.degrees(math.asin(min(1, abs(float(P.lat_s() @ Y))))), 0, 8),
        chk("OR3", "all", "Supporting knee and hand on the bed", lambda P: max(abs(box_gap(pad, [(P["kneeF"], 0.037)])), abs(box_gap(pad, [(P["wristF"], 0.014), (P["handF"], 0.014)]))), 0, 0.008, " H"),
        chk("OR4", "top", "Bag pulled up toward the hip, elbow leading", lambda P: float((dumbbell(P, "N")[0] - P.pelvis) @ P.up_t()), -0.02, 0.16, " H"),
        chk("OR5", "all", "Supporting arm straight", lambda P: P.elbow("F"), 160, 180),
        chk("BG1", "all", "Bag hangs clear of the body, the bed and the floor", lambda P: max(load_pen(P, loads), max(box_pen(c, 0.0, pad) for c in corners8(bag(P)))), 0, 0.008, " H")]
    return dict(slug="loaded-backpack-row", name="Loaded backpack row", camera=lambda: Camera([0.1, -0.2, -1], dist=3.2), extras=ex,
                stills=[("bottom", bottom), ("middle", middle), ("top", top)], pins=["heelN", "toeN", "kneeF", "wristF"], pin_from="bottom",
                checks=checks, stand=False, loop=[("bottom", 500), ("middle", 350), ("top", 600), ("middle", 350)])

def corners8(bx):
    return [bx["c"] + bx["ax"] @ np.array([a, b, c]) for a in (1, -1) for b in (1, -1) for c in (1, -1)]

EX = {
    "calf-raise": calf_raise,
    "single-leg-calf-raise": single_leg_calf_raise,
    "bent-knee-calf-raise": bent_knee_calf_raise,
    "wall-sit": wall_sit,
    "wall-hip-hinge-drill": wall_hip_hinge,
    "bodyweight-good-morning": good_morning,
    "single-leg-romanian-deadlift": single_leg_rdl,
    "water-bottle-lateral-raise": bottle_lateral_raise,
    "backpack-curl": lambda: bag_curl("backpack-curl", "Backpack curl", "handle", 0),
    "backpack-hammer-curl": lambda: bag_curl("backpack-hammer-curl", "Backpack hammer curl", "straps", 90),
    "backpack-reverse-curl": lambda: bag_curl("backpack-reverse-curl", "Backpack reverse curl", "handle", 170),
    "backpack-shrug": bag_shrug,
    "loaded-bag-carry": bag_carry,
    "loaded-backpack-row": backpack_row,
}

def evaluate(sp):
    rows = b2a.evaluate(dict(sp))
    lw = sp.get("load_word")
    if lw:
        for r in rows:
            r["text"] = r["text"].replace("dumbbells", lw)
    elif not sp["extras"].get("bells"):
        for r in rows:
            r["text"] = r["text"].replace(" and dumbbells", "")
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
        print(f"{slug:32} {len(rows)-len(bad):3}/{len(rows)}  {time.time()-t:6.1f}s  " + "; ".join(f'{b["id"]}@{b["still"]} {b["text"][:40]}={b["value"]:.3g}' for b in bad), flush=True)
        json.dump(dict(slug=slug, name=sp["name"], rows=rows, files=files), open(os.path.join(OUT, slug, "result.json"), "w"), default=float)
