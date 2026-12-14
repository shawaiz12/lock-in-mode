"""Batch 4c: table, chair and sliding moves with no gym kit: table rows, bench dip, bodyweight triceps extension,
sliding leg curls, assisted Nordic curl, assisted sissy squat (IK rig + depth renderer)."""
import os, sys, json, math, time, traceback
import numpy as np
from paths import OUT_ROOT
from rig import fk, q_from, PI, dumbbell, keep_hands
from model3d import unit
from draw3d import Camera
import front as F
import b2a, b4b
from b2a import X, Y, Z, chk, deg_, lean, palm, aim, keep, y_, solve, hax
from b4b import (qr, side_spheres, low, torso_low, hand_gap, RAISED_SIDE, b2a_ang, lat_out, tuck, forearm_lean, flare, OPEN, FIST2, TOWEL)
from b2b import upper_back, glutes, torso_band

OUT = os.path.join(OUT_ROOT, "batch4c")
WOOD, WOOD_DK, SOFA, MAT = "#A0866A", "#8E7458", "#6F7F8C", "#9DB7A5"
def SIDE_CAM(): return Camera([0.0, -0.14, -1], dist=3.1)
def SIDE_HI(): return Camera([-0.15, -0.30, -1], dist=3.1)
def TABLE_CAM(): return Camera([0.0, -0.03, -1], dist=3.2)         # level side view: the table top reads as a thin slab, the body shows under it
def TABLE_CAM2(): return Camera([-0.35, -0.22, -1], dist=3.2)

def slab(x0, x1, y0, y1, z0, z1, color):
    return dict(c=np.array([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]), ax=np.diag([(x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2]), color=color)

def flat_hand_at(s, out_dir, y0=0.0, w=2):
    od = unit(np.asarray(out_dir, float))
    return [y_("wrist" + s, y0 + 0.03, w), y_("hand" + s, y0 + 0.012, 1),
            (1, lambda P: list((unit(P["hand" + s] - P["wrist" + s]) * np.array([1, 0, 1]) - od) * 5)),
            (1, lambda P: (1 + float(palm(P, s) @ Y)) * 10)]

def hand_gap_at(P, s, y0): return low(side_spheres(P, s, "hand")) - y0
def ang3(a, b, c): return b2a_ang(a, b, c)
def neutral_neck(w=3): return [(w, lambda P: deg_(P, "n_flex") / 3), (w, lambda P: deg_(P, "n_turn") / 3), (w, lambda P: deg_(P, "n_bend") / 3)]
def flat_spine(w=3): return [(w, lambda P, n=n: deg_(P, n) / 3) for n in ("l_flex", "t_flex", "l_bend", "t_bend", "l_twist", "t_twist")]
def square(w=3): return [(w, lambda P: float(P.lat_s() @ X) * 100), (w, lambda P: float(P.lat_s() @ Y) * 100), (w, lambda P: float(P.lat_p() @ X) * 100), (w, lambda P: float(P.lat_p() @ Y) * 100)]

# ---------------- table rows ----------------
# Lying face up under a table, head toward -x; the table edge runs across the body (along z) above the chest.
TOP, EDGE = 0.42, 0.0

def table_props():
    t = 0.03
    top = slab(EDGE - 0.62, EDGE, TOP - t, TOP, -0.45, 0.45, WOOD)
    legs = [slab(x - 0.015, x + 0.015, 0.0, TOP - t, -0.435, -0.405, WOOD_DK) for x in (EDGE - 0.03, EDGE - 0.59)]   # near legs left out: cutaway view
    return [top] + legs

def grip_edge(hw=0.17, w=4):
    """Fists round the table edge, hands hw H from the midline; the edge runs through the fists like a bar."""
    g = lambda s: np.array([EDGE - 0.012, TOP - 0.015, hw if s == "N" else -hw])
    return [(w * 2, lambda P, s=s: list((dumbbell(P, s)[0] - g(s)) * 100)) for s in "NF"] + \
           [(3, lambda P, s=s: (1 - abs(float(hax(P, s) @ Z))) * 30) for s in "NF"]

def body_line_row(P, end):
    sh = (P["shoulderN"] + P["shoulderF"]) / 2
    return ang3(sh, P.pelvis, end(P))

def table_row(slug, name, kind):
    """kind: 'knees' (knees bent, feet flat), 'feet_up' (heels on a chair, legs straight), 'underhand' (palms toward you, elbows close)."""
    boxes = table_props()
    SEAT = 0.26
    if kind == "feet_up":
        chair = slab(0.62, 0.88, 0.0, SEAT, -0.20, 0.20, WOOD)
        boxes.append(chair)
        feet = [(3, lambda P, s=s: (low(side_spheres(P, s, "foot")) - SEAT) * 100) for s in "NF"] + [(2, lambda P, s=s: (P["heel" + s][0] - 0.72) * 100) for s in "NF"] + \
               [(2, lambda P, s=s: (P.knee(s) - 176) / 6) for s in "NF"]
        end = lambda P: (P["ankleN"] + P["ankleF"]) / 2
        q0 = qr((0, 1, 0), (-1, 0, 0), px=0.40, py=0.22, s_flexN=95, s_flexF=95, pronN=160, pronF=160)
    else:
        feet = [y_("heel" + s, 0.0, 3) for s in "NF"] + [y_("toe" + s, 0.0, 3) for s in "NF"] + [(2, lambda P, s=s: (P.knee(s) - 85) / 6) for s in "NF"]
        end = lambda P: (P["kneeN"] + P["kneeF"]) / 2
        q0 = qr((0, 1, 0), (-1, 0, 0), px=0.33, py=0.15, h_flexN=70, h_flexF=70, kneeN=90, kneeF=90, s_flexN=95, s_flexF=95,
                pronN=10 if kind == "underhand" else 160, pronF=10 if kind == "underhand" else 160)
    under = kind == "underhand"
    pron = 10 if under else 165
    hw = 0.13 if under else 0.16
    feet += [(1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.16) * 100)]
    ex = dict(grip=FIST2, boxes=boxes)
    line = [(8 if kind == "feet_up" else 6, lambda P: (body_line_row(P, end) - 178) / 4)]
    grip_turn = [(6, lambda P, s=s: aim(P, palm(P, s), P.up_t()) / 10) for s in "NF"] if under else [(2, lambda P, s=s: (deg_(P, "pron" + s) - pron) / 8) for s in "NF"]
    common = grip_edge(hw) + feet + line + flat_spine() + neutral_neck() + square() + grip_turn + \
             [(4, lambda P, s=s: deg_(P, "w_flex" + s) / 6) for s in "NF"] + [(2, lambda P: (P.elbow("N") - P.elbow("F")) / 3)] + \
             flat_spine(3)
    bottom = solve(q0, common + [(3, lambda P, s=s: (P.elbow(s) - 174) / 5) for s in "NF"] + [(1, lambda P: P.pelvis[2] * 100)], ex)
    pins = keep(bottom, ["heelN", "heelF", "toeN", "toeF"], 30)
    tuck_t = 20 if under else 45
    side_t = 0.03 if under else 0.10
    arms = [(4, lambda P, s=s: (side_off_s(P, s) - side_t) * 100) for s in "NF"]
    q = bottom.q.copy()
    for s in "NF":
        q[PI["elbow" + s]] = math.radians(60)
    top = solve(q, pins + common + arms + [(4, lambda P: (chest_gap(P) - 0.06) * 100)] + (flat_spine(6) if under else []) + [(4, lambda P, s=s: (P.elbow(s) - 80) / 4) for s in "NF"] +
                [(2, lambda P, s=s: max(0.0, float((P["elbow" + s] - P["shoulder" + s]) @ P.ant_t()) + 0.03) * 100) for s in "NF"], ex)
    middle = solve((bottom.q + top.q) / 2, pins + common + arms + [(3, lambda P: (chest_gap(P) - (chest_gap(bottom) + chest_gap(top)) / 2) * 100)] +
                   [(3, lambda P, s=s: (P.elbow(s) - (bottom.elbow(s) + top.elbow(s)) / 2) / 4) for s in "NF"], ex)
    end_word = "heels" if kind == "feet_up" else "knees"
    checks = [chk("TR1", "bottom", "Arms straight at the bottom", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              chk("TR12", "top", "Elbows bent at the top: the arms do the pulling", lambda P: max(P.elbow("N"), P.elbow("F")), 60, 110),
              chk("TR2", "top", "Chest pulled up close to the table edge", chest_gap, 0.0, {"knees": 0.08, "feet_up": 0.10, "underhand": 0.12}[kind], " H"),
              chk("TR3", "all", f"Body straight from {end_word} to head", lambda P: body_line_row(P, end), 165, 180),
              chk("TR4", "all", "Both hands gripping the table edge", lambda P: max(float(np.linalg.norm(dumbbell(P, s)[0] - np.array([EDGE - 0.012, TOP - 0.015, hw if s == "N" else -hw]))) for s in "NF"), 0, 0.015, " H"),
              chk("TR5", "bottom", "Back hangs clear of the floor", lambda P: torso_low(P, -0.06, 0.33), 0.005, 0.2, " H"),
              chk("TR6", "top", ("Elbows close to the sides" if under else "Elbows out about 45°, not flared wide") + " (elbow out from the shoulder)", lambda P: max(side_off_s(P, s) for s in "NF"), *((-0.05, 0.06) if under else (0.04, 0.15)), " H"),
              chk("TR7", "all", "Hips not sagging or twisting (hips level)", lambda P: abs(P["hipN"][1] - P["hipF"][1]), 0, 0.015, " H"),
              chk("TR8", "all", "Wrists firm" + (" (bent back a little to hold the edge palms-up)" if under else ", straight"), lambda P: max(abs(deg_(P, "w_flex" + s)) for s in "NF"), 0, 40 if under else 15),
              chk("C10", "all", "Both arms match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5)]
    if under:
        checks += [chk("TR9", "all", "Palms face you (underhand grip)", lambda P: max(aim(P, palm(P, s), P.up_t()) for s in "NF"), 0, 50)]
    else:
        checks += [chk("TR9", "all", "Hands shoulder-width apart, overhand (hand gap / shoulder width)", lambda P: abs(dumbbell(P, "N")[0][2] - dumbbell(P, "F")[0][2]) / 0.259, 1.0, 1.4, "x"),
                   chk("TR9b", "all", "Overhand grip: palms face away from you", lambda P: max(aim(P, palm(P, s), P.up_t()) for s in "NF"), 60, 180)]
    if kind == "feet_up":
        checks += [chk("TR10", "all", "Heels resting on the chair", lambda P: max(abs(low(side_spheres(P, s, "foot")) - SEAT) for s in "NF"), 0, 0.01, " H")]
    else:
        checks += [chk("TR10", "all", "Feet flat on the floor, knees bent", lambda P: max(abs(P["heel" + s][1]) + abs(P["toe" + s][1]) for s in "NF"), 0, 0.01, " H")]
    return dict(slug=slug, name=name, camera=TABLE_CAM, extras=ex, stills=[("bottom", bottom), ("middle", middle), ("top", top)],
                pins=["heelN", "heelF"], pin_from="bottom", checks=checks, stand=False, turn_feet="",
                loop=[("bottom", 500), ("middle", 350), ("top", 650), ("middle", 400)])

def chest_gap(P):
    """Gap between the front of the chest and the underside of the table top."""
    return float((TOP - 0.03) - max(p[1] for p, _ in torso_band(P, 0.20, 0.30)))

# ---------------- bench dip ----------------
def bench_dip():
    SEAT = 0.26
    seat = slab(-0.30, 0.0, 0.0, SEAT, -0.22, 0.22, WOOD)
    back = slab(-0.30, -0.27, SEAT, SEAT + 0.40, -0.22, 0.22, WOOD_DK)
    ex = dict(grip=OPEN, boxes=[seat, back])
    hands = flat_hand_at("N", [1, 0, 0.1], SEAT) + flat_hand_at("F", [1, 0, -0.1], SEAT) + \
            [(2, lambda P, s=s: (P["wrist" + s][0] + 0.04) * 100) for s in "NF"] + [(2, lambda P: (P["wristN"][2] - 0.14) * 100), (2, lambda P: (P["wristF"][2] + 0.14) * 100)]
    feet = [y_("heel" + s, 0.0, 3) for s in "NF"] + [y_("toe" + s, 0.0, 3) for s in "NF"] + [(1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.18) * 100)]
    torso = [(3, lambda P: (lean(P) - 5) / 4)] + flat_spine() + neutral_neck() + square()
    close = [(3, lambda P: max(0.0, back_gap(P) - 0.03) * 100), (4, lambda P: max(0.0, 0.01 - back_gap(P)) * 100)]
    q0 = q_from(px=0.08, py=0.36, h_flexN=85, h_flexF=85, kneeN=85, kneeF=85, s_flexN=-40, s_flexF=-40, pronN=90, pronF=90, w_flexN=-80, w_flexF=-80)
    top = solve(q0, hands + feet + torso + close + [(3, lambda P, s=s: (P.elbow(s) - 175) / 5) for s in "NF"] + [(2, lambda P, s=s: (P.knee(s) - 90) / 5) for s in "NF"] +
                [(1, lambda P: P.pelvis[2] * 100)], ex)
    pins = keep(top, ["wristN", "wristF", "handN", "handF", "heelN", "heelF", "toeN", "toeF"], 15) + keep_hands(top, "NF", w=4)
    back_dir = [(2, lambda P, s=s: max(0.0, side_off_s(P, s) - 0.03) * 100) for s in "NF"]
    q = top.q.copy()
    for s in "NF":
        q[PI["elbow" + s]] = math.radians(40)
    bottom = solve(q, pins + torso + close + back_dir + [(3, lambda P, s=s: (P.elbow(s) - 92) / 4) for s in "NF"] + [(2, lambda P: (P.elbow("N") - P.elbow("F")) / 3)], ex)
    middle = solve((top.q + bottom.q) / 2, pins + torso + close + back_dir + [(3, lambda P, s=s: (P.elbow(s) - 133) / 4) for s in "NF"], ex)
    checks = [chk("BD1", "top", "Arms straight at the top", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              chk("BD2", "bottom", "Only a short way down: elbows about a right angle, no deeper", lambda P: min(P.elbow("N"), P.elbow("F")), 80, 110),
              chk("BD3", "bottom", "Shoulders stay above the elbows (protects the front of the shoulders)", lambda P: min(P["shoulder" + s][1] - P["elbow" + s][1] for s in "NF"), 0.0, 0.2, " H"),
              chk("BD4", "all", "Bottom off the chair, back close to it (gap to the seat edge)", back_gap, 0, 0.05, " H"),
              chk("BD5", "all", "Hands on the chair edge beside the hips, fingers forward", lambda P: max(abs(hand_gap_at(P, s, SEAT)) for s in "NF"), 0, 0.008, " H"),
              chk("BD6", "bottom", "Elbows point straight back, not out", lambda P: max(side_off_s(P, s) for s in "NF"), -0.1, 0.04, " H"),
              chk("BD7", "all", "Feet flat, knees bent", lambda P: max(abs(P["heel" + s][1]) for s in "NF"), 0, 0.008, " H"),
              chk("BD8", "all", "Torso upright", lean, 0, 15),
              chk("C10", "all", "Both arms match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5)]
    return dict(slug="bench-dip", name="Bench dip", camera=SIDE_HI, extras=ex, stills=[("top", top), ("middle", middle), ("bottom", bottom)],
                pins=["wristN", "wristF", "heelN", "heelF"], pin_from="top", planted_hands="NF", checks=checks, stand=False, turn_feet="NF",
                loop=[("top", 550), ("middle", 350), ("bottom", 550), ("middle", 350)])

def back_gap(P):
    """Distance from the back of the hips to the chair's front edge (x = 0)."""
    return float(min(p[0] for p, _ in torso_band(P, -0.06, 0.10)) - 0.0)

def side_off_s(P, s):
    return float((P["elbow" + s] - P["shoulder" + s]) @ lat_out(P, s))

# ---------------- bodyweight triceps extension ----------------
def triceps_extension():
    TT = 0.42
    tabletop = slab(0.0, 0.60, TT - 0.03, TT, -0.45, 0.45, WOOD)
    legs = [slab(x - 0.015, x + 0.015, 0.0, TT - 0.03, -0.435, -0.405, WOOD_DK) for x in (0.03, 0.57)]
    ex = dict(grip=OPEN, boxes=[tabletop] + legs)
    hands = flat_hand_at("N", [1, 0, 0], TT) + flat_hand_at("F", [1, 0, 0], TT) + [(3, lambda P, s=s: (P["wrist" + s][0] + 0.015) * 100) for s in "NF"] + \
            [(2, lambda P: (P["wristN"][2] - 0.13) * 100), (2, lambda P: (P["wristF"][2] + 0.13) * 100)]
    feet = [y_("toe" + s, 0.0, 3) for s in "NF"] + [y_("heel" + s, 0.05, 1) for s in "NF"] + [(1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.14) * 100)]
    straight = [(8, lambda P: (ang3((P["ankleN"] + P["ankleF"]) / 2, P.pelvis, P["neck"]) - 178) / 4)] + [(2, lambda P, s=s: (P.knee(s) - 177) / 5) for s in "NF"] + \
               flat_spine() + neutral_neck() + square()
    q0 = qr((0.6, -0.8, 0), (0.8, 0.6, 0), px=-0.40, py=0.40, s_flexN=70, s_flexF=70, pronN=160, pronF=160, dorsiN=-20, dorsiF=-20)
    top = solve(q0, hands + feet + straight + [(3, lambda P, s=s: (P.elbow(s) - 175) / 5) for s in "NF"] + [(3, lambda P: (lean_from_vertical(P) - 50) / 4)] +
                [(1, lambda P: P.pelvis[2] * 100)], ex)
    pins = keep(top, ["wristN", "wristF", "handN", "handF", "toeN", "toeF"], 25) + keep_hands(top, "NF", w=5)
    down = [(2, lambda P, s=s: max(0.0, side_off_s(P, s) - 0.02) * 100) for s in "NF"] + [(2, lambda P: (P.elbow("N") - P.elbow("F")) / 3)]
    q = top.q.copy()
    for s in "NF":
        q[PI["elbow" + s]] = math.radians(50); q[PI["s_flex" + s]] += math.radians(30)
    # bottom from geometry: elbows point down just in front of the table edge, below the hands; forehead comes to the hands
    el = lambda s: np.array([-0.08, TT - 0.13, 0.12 if s == "N" else -0.12])
    bottom = solve(q, pins + straight + [(4, lambda P, s=s: list((P["elbow" + s] - el(s)) * 100)) for s in "NF"] +
                   [(3, lambda P: (forehead_height(P) - TT) * 100), (3, lambda P: (forehead_x(P) + 0.08) * 100)], ex)
    middle = solve((top.q + bottom.q) / 2, pins + straight + down + [(3, lambda P: (forehead_height(P) - (forehead_height(top) + forehead_height(bottom)) / 2) * 100)], ex)
    checks = [chk("TE1", "top", "Arms straight at the top", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              chk("TE2", "bottom", "Forehead lowered to the level of the hands, just in front of the table edge", lambda P: forehead_height(P) - TT, -0.05, 0.05, " H"),
              chk("TE3", "bottom", "Elbows well bent", lambda P: max(P.elbow("N"), P.elbow("F")), 45, 100),
              chk("TE4", "all", "Body straight from heels to head", lambda P: ang3((P["ankleN"] + P["ankleF"]) / 2, P.pelvis, P["neck"]), 168, 180),
              chk("TE5", "bottom", "Elbows point down, not out to the sides", lambda P: max(side_off_s(P, s) for s in "NF"), -0.1, 0.04, " H"),
              chk("TE6", "bottom", "Bends at the elbows, not the shoulders: upper arms don't swing back toward the body like a push-up (change in upper-arm-to-body angle)", lambda P: arm_torso(P) - arm_torso(top), -10, 60),
              chk("TE7", "all", "Hands shoulder-width on the table edge", lambda P: abs(P["wristN"][2] - P["wristF"][2]) / 0.259, 0.85, 1.2, "x"),
              chk("TE8", "all", "Hands flat on the table", lambda P: max(abs(hand_gap_at(P, s, TT)) for s in "NF"), 0, 0.008, " H"),
              chk("C10", "all", "Both arms match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5)]
    return dict(slug="bodyweight-triceps-extension", name="Bodyweight triceps extension", camera=SIDE_HI, extras=ex,
                stills=[("top", top), ("middle", middle), ("bottom", bottom)], pins=["wristN", "wristF", "toeN", "toeF"], pin_from="top",
                planted_hands="NF", checks=checks, stand=False, turn_feet="NF", loop=[("top", 550), ("middle", 350), ("bottom", 550), ("middle", 350)])

def lean_from_vertical(P): return math.degrees(math.acos(max(-1, min(1, float(unit(P["neck"] - P.pelvis) @ Y)))))
def forehead(P): return P["headC"] + 0.064 * P.ant_t() * 0.6 + 0.064 * P.up_t() * 0.6
def forehead_height(P): return float(forehead(P)[1] - 0.0)
def forehead_x(P): return float(forehead(P)[0])
def arm_torso(P):
    return float(np.mean([math.degrees(math.acos(max(-1, min(1, float(unit(P["elbow" + s] - P["shoulder" + s]) @ -P.up_t()))))) for s in "NF"]))

# ---------------- sliding leg curls ----------------
def towel_under(P, sides):
    out = []
    for s in sides:
        h = P["heel" + s]
        out.append(dict(c=np.array([h[0] + 0.02, 0.006, h[2]]), ax=np.diag([0.10, 0.006, 0.07]), color=TOWEL))
    return out

def sliding_curl(slug, name, single):
    """Face up, arms on the floor; bridge with the heels on a towel; slide the heels in and out with the hips up."""
    sides = "F" if single else "NF"
    ex = dict(grip=OPEN, draw_boxes=lambda P: towel_under(P, sides))
    back = [(4, lambda P: shoulders_down(P) * 100), (2, lambda P: (P["shoulderN"][0] - P["shoulderF"][0]) * 100)]
    arms = [(2, lambda P, s=s: low(side_spheres(P, s, "hand")) * 100) for s in "NF"] + \
           [(2, lambda P, s=s: (P.elbow(s) - 172) / 6) for s in "NF"] + [(1, lambda P, s=s: (1 + float(palm(P, s) @ Y)) * 10) for s in "NF"] + \
           [(1, lambda P, s=s: max(0.0, 0.05 - abs(float((P["wrist" + s] - P.pelvis) @ Z))) * 100) for s in "NF"] + \
           [(3, lambda P, s=s: max(0.0, 0.26 - float((P["wrist" + s] - P["shoulder" + s]) @ -P.up_t())) * 100) for s in "NF"] + \
           [(2, lambda P, s=s: max(0.0, abs(float((P["wrist" + s] - P["shoulder" + s]) @ Z)) - 0.10) * 100) for s in "NF"]     # arms lie along the sides
    heels = [(3, lambda P, s=s: (low(side_spheres(P, s, "foot")[:1]) - 0.012) * 100) for s in sides] + [(1, lambda P, s=s: (deg_(P, "dorsi" + s) - 10) / 6) for s in sides]
    level = [(3, lambda P: (P["hipN"][1] - P["hipF"][1]) * 100), (2, lambda P: float(P.lat_p() @ X) * 100)]
    spine = [(3, lambda P: deg_(P, "t_flex") / 3), (3, lambda P: deg_(P, "l_flex") / 3), (1, lambda P: deg_(P, "n_flex") / 3),
             (3, lambda P: deg_(P, "n_turn") / 3), (3, lambda P: deg_(P, "n_bend") / 3)]
    free = []
    if single:
        free = [(2, lambda P: (P.knee("N") - 176) / 6), (2, lambda P: (thigh_up(P, "N") - 80) / 6)]
    else:
        free = [(2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.16) * 100), (2, lambda P: max(0.0, 0.17 - (P["kneeN"][2] - P["kneeF"][2])) * 100)]
    feet_x = lambda P: float(np.mean([P["heel" + s][0] for s in sides]))
    q0 = qr((0, 1, 0), (-1, 0, 0), px=0.0, py=0.18, h_flexN=60, h_flexF=60, kneeN=80, kneeF=80, s_flexN=0, s_flexF=0, pronN=0, pronF=0)
    base = back + arms + heels + level + spine + free + [(1, lambda P: P.pelvis[2] * 100)]
    inn = solve(q0, base + [(3, lambda P, s=s: (P.knee(s) - 80) / 4) for s in sides] + [(4, lambda P: (bridge_line(P, sides) - 178) / 4)], ex)
    shoulders = keep(inn, ["shoulderN", "shoulderF"], 8)
    track = [(3, lambda P, s=s: (P["heel" + s][2] - inn["heel" + s][2]) * 100) for s in sides]
    out = solve(inn.q, shoulders + base + track + [(3, lambda P, s=s: (P.knee(s) - 160) / 4) for s in sides] + [(4, lambda P: (hip_lift(P) - 0.13) * 100)], ex)
    middle = solve((inn.q + out.q) / 2, shoulders + base + track + [(3, lambda P, s=s: (P.knee(s) - 121) / 4) for s in sides] + [(3, lambda P: (hip_lift(P) - 0.13) * 100)], ex)
    checks = [chk("SC1", "in", "Hips high: shoulders, hips and knees in one line", lambda P: bridge_line(P, sides), 165, 180),
              chk("SC2", "in", "Heels slid in toward the bottom (knee angle)", lambda P: max(P.knee(s) for s in sides), 65, 100),
              chk("SC3", "out", "Heels slid out, legs nearly straight", lambda P: min(P.knee(s) for s in sides), 150, 175),
              chk("SC4", "all", "Hips stay up off the floor the whole time", hip_lift, 0.06, 0.4, " H"),
              chk("SC5", "all", "Shoulders and top of the back on the floor", lambda P: abs(shoulders_down(P)), 0, 0.02, " H"),
              chk("SC6", "all", "Heel on the towel, sliding along the floor", lambda P: max(abs(low(side_spheres(P, s, "foot")[:1]) - 0.012) for s in sides), 0, 0.01, " H"),
              chk("SC7", "all", "Hips level", lambda P: abs(P["hipN"][1] - P["hipF"][1]), 0, 0.015, " H"),
              chk("SC8", "all", "Arms resting on the floor along the sides", lambda P: max(abs(low(side_spheres(P, s, "hand"))) for s in "NF"), 0, 0.012, " H"),
              chk("SC8b", "all", "Hands down by the hips (arms along the body)", lambda P: min(float((P["wrist" + s] - P["shoulder" + s]) @ -P.up_t()) for s in "NF"), 0.24, 0.4, " H")]
    if single:
        checks += [chk("SC9", "all", "Other leg lifted straight up", lambda P: P.knee("N"), 160, 180),
                   chk("SC10", "all", "Hips not twisting", lambda P: math.degrees(math.asin(min(1, abs(float(P.lat_p() @ X))))), 0, 6)]
    checks += [chk("SC11", "all", "Head resting on the floor; the chin may tuck a little as the hips lift", lambda P: max(abs(low([(P["headC"], 0.064)])), max(0.0, deg_(P, "n_flex") - 25)), 0, 0.012)]
    return dict(slug=slug, name=name, camera=SIDE_HI, extras=ex, stills=[("out", out), ("middle", middle), ("in", inn)], head_rule="on_floor",
                pins=["shoulderN", "shoulderF"], pin_from="in", checks=checks, stand=False, turn_feet="",
                loop=[("out", 500), ("middle", 400), ("in", 600), ("middle", 550)])

def shoulders_down(P): return float(min(p[1] for p, _ in torso_band(P, 0.27, 0.33)))

def bridge_line(P, sides):
    k = np.mean([P["knee" + s] for s in sides], axis=0)
    sh = (P["shoulderN"] + P["shoulderF"]) / 2
    return ang3(sh, P.pelvis, k)

def hip_lift(P): return float(min(p[1] for p, _ in torso_band(P, -0.06, 0.04)))
def thigh_up(P, s): return math.degrees(math.acos(max(-1, min(1, float(unit(P["knee" + s] - P["hip" + s]) @ Y)))))

# ---------------- assisted Nordic curl ----------------
def nordic():
    """Kneeling on a mat, heels hooked under a sofa behind; lean forward with straight hips, then catch with the hands."""
    mat = slab(-0.55, 0.75, 0.0, 0.015, -0.30, 0.30, MAT)
    ex = dict(grip=OPEN, boxes=[mat])
    knees = [(3, lambda P, s=s: (low([(P["knee" + s], 0.037)]) - 0.015) * 100) for s in "NF"] + [(2, lambda P, s=s: (P["knee" + s][0]) * 100) for s in "NF"] + \
            [(1, lambda P: (P["kneeN"][2] - P["kneeF"][2] - 0.16) * 100)]
    shins = [(3, lambda P, s=s: (low(side_spheres(P, s, "sh")[2:]) - 0.015) * 100) for s in "NF"] + [(2, lambda P, s=s: (deg_(P, "dorsi" + s) + 45) / 6) for s in "NF"]
    straight_hips = [(8, lambda P: (ang3((P["kneeN"] + P["kneeF"]) / 2, P.pelvis, P["neck"]) - 178) / 4)] + flat_spine() + neutral_neck() + square()
    arms_ready = [(1, lambda P, s=s: (P.elbow(s) - 150) / 8) for s in "NF"] + [(1, lambda P, s=s: (deg_(P, "s_flex" + s) - 45) / 8) for s in "NF"] + \
                 [(1, lambda P, s=s: max(0.0, 0.06 - abs(float((P["wrist" + s] - P.pelvis) @ Z))) * 100) for s in "NF"]
    q0 = q_from(py=0.35, h_flexN=0, h_flexF=0, kneeN=90, kneeF=90, dorsiN=-45, dorsiF=-45, s_flexN=40, s_flexF=40, elbowN=100, elbowF=100)
    up = solve(q0, knees + shins + straight_hips + arms_ready + [(3, lambda P: (lean(P) - 0) / 4)], ex)
    ank = (up["ankleN"] + up["ankleF"]) / 2
    sofa = slab(-0.85, ank[0] + 0.02, 0.135, 0.32, -0.45, 0.45, SOFA)
    sofa_back = slab(-0.85, -0.70, 0.32, 0.58, -0.45, 0.45, SOFA)
    sofa_feet = [slab(x - 0.015, x + 0.015, 0.015, 0.135, z - 0.015, z + 0.015, "#3F474E") for x in (-0.82, ank[0] - 0.02) for z in (-0.42, 0.42)]
    ex["boxes"] = [mat, sofa, sofa_back] + sofa_feet
    pins = keep(up, ["kneeN", "kneeF", "ankleN", "ankleF"], 20)
    tilt = lambda deg: [(6, lambda P: (lean_fwd(P) - deg) / 3)]
    mid = solve(up.q, pins + shins + straight_hips + arms_ready + tilt(35), ex)
    low_ = solve(mid.q, pins + shins + straight_hips + arms_ready + tilt(55) +
                 [(3, lambda P, s=s: max(0.0, 0.05 - low(side_spheres(P, s, "hand"))) * 100) for s in "NF"], ex)
    hands = [(3, lambda P, s=s: (P["wrist" + s][1] - 0.045) * 100) for s in "NF"] + [(2, lambda P, s=s: (P["hand" + s][1] - 0.027) * 100) for s in "NF"] + \
            [(2, lambda P: (P["wristN"][2] - 0.17) * 100), (2, lambda P: (P["wristF"][2] + 0.17) * 100)] + [(1, lambda P, s=s: (1 + float(palm(P, s) @ Y)) * 10) for s in "NF"]
    q = low_.q.copy()
    for s in "NF":
        q[PI["s_flex" + s]] = math.radians(80); q[PI["elbow" + s]] = math.radians(60)
    catch = solve(q, pins + shins + straight_hips + hands + [(3, lambda P: (P["chest"][1] - 0.16) * 100), (3, lambda P: max(0.0, 60 - lean_fwd(P)) / 3)], ex)
    checks = [chk("NC1", "all", "Hips straight: knees, hips and shoulders in one line", lambda P: ang3((P["kneeN"] + P["kneeF"]) / 2, P.pelvis, P["neck"]), 165, 180),
              chk("NC2", "up", "Starts kneeling tall", lean, 0, 8),
              chk("NC3", "middle", "Leaning forward slowly from the knees", lean_fwd, 25, 45),
              chk("NC4", "low", "Lowered as far as you can control", lean_fwd, 45, 70),
              chk("NC5", "catch", "Hands catch on the floor", lambda P: max(abs(hand_gap_at(P, s, 0.015)) for s in "NF"), 0, 0.012, " H"),
              chk("NC6", "all", "Knees on the mat", lambda P: max(abs(low([(P["knee" + s], 0.037)]) - 0.015) for s in "NF"), 0, 0.008, " H"),
              chk("NC7", "all", "Heels hooked under the sofa", lambda P: max(abs(P["ankle" + s][0] - ank[0]) + abs(P["ankle" + s][1] - ank[1]) for s in "NF"), 0, 0.012, " H")]
    return dict(slug="assisted-nordic-curl", name="Assisted Nordic curl", camera=SIDE_CAM, extras=ex,
                stills=[("up", up), ("middle", mid), ("low", low_), ("catch", catch)], pins=["kneeN", "kneeF", "ankleN", "ankleF"], pin_from="up",
                checks=checks, stand=False, turn_feet="", loop=[("up", 500), ("middle", 600), ("low", 600), ("catch", 500)])

# ---------------- assisted sissy squat ----------------
def sissy_squat():
    """Hand on a door frame; up on the toes, knees travel forward as the body leans back in one line from knees to head."""
    POST_X, POST_Z = 0.10, -0.30
    post = slab(POST_X - 0.04, POST_X + 0.04, 0.0, 1.25, POST_Z - 0.06, POST_Z + 0.02, "#D9C29A")
    ex = dict(grip={"N": "open", "F": "fist"}, boxes=[post])
    toes = [y_("toe" + s, 0.0, 3) for s in "NF"] + [(2, lambda P, s=s: (P["toe" + s][0] - 0.10) * 100) for s in "NF"] + \
           [(1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.18) * 100), (1, lambda P: P.pelvis[2] * 100)] + \
           [(4, lambda P, s=s: max(0.0, F.foot_turn(P, s) - 8) / 3) for s in "NF"]
    hold = [(3, lambda P: list((dumbbell(P, "F")[0] - np.array([POST_X - 0.06, np.clip(P["shoulderF"][1] - 0.12, 0.3, 1.2), POST_Z + 0.02])) * np.array([100, 30, 100]))),
            (2, lambda P: (1 - abs(float(hax(P, "F") @ Y))) * 30)]
    free = [(2, lambda P: (P.elbow("N") - 172) / 6), (2, lambda P: (P["wristN"][1] - P["shoulderN"][1]) * 100), (2, lambda P: (P["wristN"][2] - P["shoulderN"][2]) * 100),
            (1, lambda P: aim(P, palm(P, "N"), -Y) / 10)]
    line = [(4, lambda P: (ang3((P["kneeN"] + P["kneeF"]) / 2, P.pelvis, P["neck"]) - 178) / 4)] + flat_spine() + neutral_neck() + square(2)
    heel_up = [(3, lambda P, s=s: max(0.0, 0.06 - P["heel" + s][1]) * 100) for s in "NF"]
    q0 = q_from(py=0.55, kneeN=10, kneeF=10, dorsiN=-20, dorsiF=-20, s_flexF=40, elbowF=60, s_flexN=40, elbowN=90)
    top = solve(q0, toes + hold + free + line + heel_up + [(2, lambda P, s=s: (P.knee(s) - 165) / 5) for s in "NF"], ex)
    pins = keep(top, ["toeN", "toeF"], 10)
    def bend(k):
        return [(3, lambda P, s=s: (P.knee(s) - k) / 4) for s in "NF"]
    q = top.q.copy()
    for s in "NF":
        q[PI["knee" + s]] = math.radians(60)
    middle = solve(q, pins + hold + free + line + heel_up + bend(120), ex)
    q = middle.q.copy()
    for s in "NF":
        q[PI["knee" + s]] = math.radians(95)
    bottom = solve(q, pins + hold + free + line + heel_up + bend(80), ex)
    checks = [chk("SS1", "all", "Straight line from knees to head (no bending at the hips)", lambda P: ang3((P["kneeN"] + P["kneeF"]) / 2, P.pelvis, P["neck"]), 165, 180),
              chk("SS2", "all", "Up on the toes, heels lifted", lambda P: min(P["heel" + s][1] for s in "NF"), 0.04, 0.2, " H"),
              chk("SS3", "bottom", "Knees bent and travelling forward past the toes", lambda P: float(np.mean([P["knee" + s][0] - P["toe" + s][0] for s in "NF"])), 0.0, 0.3, " H"),
              chk("SS4", "bottom", "Lowered as far as you can control (knee angle)", lambda P: max(P.knee(s) for s in "NF"), 65, 100),
              chk("SS5", "bottom", "Body leans back as the knees go forward", lambda P: lean_back_s(P), 10, 50),
              chk("SS6", "all", "One hand holding the door frame", lambda P: float(np.linalg.norm((dumbbell(P, "F")[0] - np.array([POST_X - 0.06, dumbbell(P, "F")[0][1], POST_Z + 0.02])))), 0, 0.02, " H"),
              chk("SS7", "top", "Starts standing tall on the toes", lambda P: min(P.knee(s) for s in "NF"), 155, 180)]
    return dict(slug="assisted-sissy-squat", name="Assisted sissy squat", camera=SIDE_HI, extras=ex,
                stills=[("top", top), ("middle", middle), ("bottom", bottom)], pins=["toeN", "toeF"], pin_from="top",
                checks=checks, stand=False, turn_feet="NF", loop=[("top", 500), ("middle", 450), ("bottom", 650), ("middle", 450)])

def lean_fwd(P):
    v = unit(P["neck"] - P.pelvis)
    return math.degrees(math.atan2(float(v[0]), float(v[1])))

def lean_back_s(P):
    v = unit(P["neck"] - P.pelvis)
    return math.degrees(math.atan2(-float(v[0]), float(v[1])))

EX = {
    "table-row": lambda: table_row("table-row", "Table row", "knees"),
    "feet-elevated-table-row": lambda: table_row("feet-elevated-table-row", "Feet-elevated table row", "feet_up"),
    "underhand-table-row": lambda: table_row("underhand-table-row", "Underhand table row", "underhand"),
    "bench-dip": bench_dip,
    "bodyweight-triceps-extension": triceps_extension,
    "towel-sliding-leg-curl": lambda: sliding_curl("towel-sliding-leg-curl", "Towel sliding leg curl", False),
    "single-leg-sliding-leg-curl": lambda: sliding_curl("single-leg-sliding-leg-curl", "Single-leg sliding leg curl", True),
    "assisted-nordic-curl": nordic,
    "assisted-sissy-squat": sissy_squat,
}

def evaluate(sp):
    rows = b4b.evaluate(sp)
    if sp.get("head_rule") == "on_floor":        # lying bridge: the head stays on the floor and the neck may bend (as batch 1 bridges)
        rows = [r for r in rows if r["id"] != "0.8"]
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
