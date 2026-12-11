"""Batch 2b: lying, inclined and rowing dumbbell work on the IK rig (benches as solid props)."""
from paths import OUT_ROOT
import os, sys, json, math, time, traceback
import numpy as np
from rig import fk, q_from, PI, dumbbell, bell_spheres, box_pen, self_collision, LO, HI, mirror_q
from model3d import unit, ang, torso_points, surface_spheres, _SL
from draw3d import Camera
from zdraw import render_z
import front as F
import b2a
from b2a import (X, Y, Z, chk, deg_, lean, side_tilt, from_down, palm, hax, aim, medial, outward, side_off,
                 palm_aim, straight_wrists, no_shrug, sym_arms, no_humeral_twist, bells2, FIST, keep, y_, toes_fwd,
                 stand_base, balance, com_b, midfoot, solve, STAND_Q, elbow_plane_deg)
from rigx import tuck

OUT = os.path.join(OUT_ROOT, "batch2b")
PAD, FRAME = "#3E4A5C", "#8E8578"

# ---------------- props ----------------
def flat_bench(x0=-0.62, x1=0.07, top=0.25, half_w=0.085):
    """Padded flat bench along x: thin pad on a narrower frame."""
    cx = (x0 + x1) / 2; hl = (x1 - x0) / 2
    pad = dict(c=np.array([cx, top - 0.025, 0.0]), ax=np.diag([hl, 0.025, half_w]), color=PAD, top=True)
    frame = dict(c=np.array([cx, (top - 0.05) / 2, 0.0]), ax=np.diag([hl - 0.04, (top - 0.05) / 2, half_w - 0.03]), color=FRAME)
    return [frame, pad]

def incline_bench(angle_deg, hinge_x=0.0, seat_top=0.25, back_len=0.46, half_w=0.085, facing=-1):
    """Seat + tilted back pad. The back pad rises from the hinge toward x = hinge_x + facing*... (facing=-1: back
    rises toward -x, so a person sitting on it faces +x)."""
    a = math.radians(angle_deg)
    seat = dict(c=np.array([hinge_x - facing * 0.13, seat_top - 0.025, 0.0]), ax=np.diag([0.13, 0.025, half_w]), color=PAD, top=True)
    seat_frame = dict(c=np.array([hinge_x - facing * 0.13, (seat_top - 0.05) / 2, 0.0]), ax=np.diag([0.10, (seat_top - 0.05) / 2, half_w - 0.03]), color=FRAME)
    along = np.array([facing * math.cos(a), math.sin(a), 0.0])        # up the back pad
    normal = np.array([-facing * math.sin(a), math.cos(a), 0.0])     # pad's top face points this way
    c = np.array([hinge_x, seat_top, 0.0]) + along * back_len / 2 - normal * 0.025
    back = dict(c=c, ax=np.column_stack([along * back_len / 2, normal * 0.025, Z * half_w]), color=PAD, top=True)
    strut_top = np.array([hinge_x, seat_top, 0.0]) + along * back_len * 0.55 - normal * 0.05
    strut = dict(c=(strut_top + np.array([strut_top[0], 0, 0])) / 2,
                 ax=np.column_stack([X * 0.03, Y * strut_top[1] / 2, Z * 0.03]), color=FRAME)
    return [seat_frame, seat, strut, back]

def box_gap(box, items):
    """Smallest gap between spheres (c, r) and the top face of a box, over the spheres above its footprint."""
    ax = box["ax"]; h = np.linalg.norm(ax, axis=0); u = ax / h
    g = []
    for c, r in items:
        q = u.T @ (c - box["c"])
        if abs(q[0]) <= h[0] and abs(q[2]) <= h[2] and q[1] > -h[1]:
            g.append(q[1] - h[1] - r)
    return min(g) if g else 1.0

def torso_band(P, lo, hi):
    pts = torso_points(P, 10)
    out = []
    for i, p in enumerate(pts):
        s = _SL[i // 10]
        if lo <= s <= hi:
            out.append((p, 0.0))
    return out

def head_items(P): return [(P["headC"], 0.064)]
def upper_back(P): return torso_band(P, 0.17, 0.33)
def glutes(P): return torso_band(P, -0.06, 0.02) + [(P["hip" + s] + 0.03 * (P["knee" + s] - P["hip" + s]) / 0.245, 0.06) for s in "NF"]

def lie_on(box, w=4, head=True):
    """Head, upper back and glutes resting on the pad (five points of contact with the feet)."""
    t = [(w, lambda P: box_gap(box, upper_back(P)) * 100), (w, lambda P: box_gap(box, glutes(P)) * 100),
         (3, lambda P: float(P.lat_p() @ Y) * 100), (3, lambda P: float(P.lat_s() @ Y) * 100),       # not rolled onto one side
         (2, lambda P: float(P.up_t() @ Z) * 100), (2, lambda P: P.pelvis[2] * 100)]                 # straight along the bench
    if head:
        t.append((w, lambda P: box_gap(box, head_items(P)) * 100))
    return t

def incline_on(boxes, w=4):
    """On an incline bench: upper back and head on the back pad, glutes on the seat, torso square."""
    back, seat = boxes[-1], boxes[1]
    along = unit(back["ax"][:, 0])
    return [(3, lambda P: list((P.up_t() - along) * 30)),                   # torso lies along the back pad
            (w, lambda P: box_gap(back, upper_back(P)) * 100), (w, lambda P: box_gap(seat, glutes(P)) * 100),
            (w, lambda P: box_gap(back, head_items(P)) * 100),
            (3, lambda P: float(P.lat_p() @ Y) * 100), (3, lambda P: float(P.lat_s() @ Y) * 100),
            (2, lambda P: float(P.up_t() @ Z) * 100), (2, lambda P: P.pelvis[2] * 100)]

def incline_checks(boxes):
    back, seat = boxes[-1], boxes[1]
    return [chk("L1", "all", "Upper back on the bench", lambda P: abs(box_gap(back, upper_back(P))), 0, 0.008, " H"),
            chk("L2", "all", "Glutes on the seat", lambda P: abs(box_gap(seat, glutes(P))), 0, 0.008, " H"),
            chk("L3", "all", "Head resting on the bench", lambda P: abs(box_gap(back, head_items(P))), 0, 0.008, " H")]

def contact_checks(box, head=True, label="bench"):
    c = [chk("L1", "all", f"Upper back on the {label}", lambda P: abs(box_gap(box, upper_back(P))), 0, 0.008, " H"),
         chk("L2", "all", f"Glutes on the {label}", lambda P: abs(box_gap(box, glutes(P))), 0, 0.008, " H")]
    if head:
        c.append(chk("L3", "all", f"Head resting on the {label}", lambda P: abs(box_gap(box, head_items(P))), 0, 0.008, " H"))
    return c

def feet_flat(width=0.32, w=2):
    return [y_("heelN", 0, w), y_("toeN", 0, w), y_("heelF", 0, w), y_("toeF", 0, w),
            (1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - width) * 100), (1, lambda P: P.pelvis[2] * 100)] + toes_fwd()

def shins_upright(w=1):
    return [(w, lambda P, s=s: (P["knee" + s][0] - P["ankle" + s][0]) * 40) for s in "NF"]

FEET_CHECKS = [chk("L4", "all", "Both feet flat on the floor", lambda P: max(abs(P["heelN"][1]), abs(P["toeN"][1]), abs(P["heelF"][1]), abs(P["toeF"][1])), 0, 0.006, " H")]

# supine on a flat bench: head toward -x, feet toward +x, face up
SUPINE = dict(rz=math.pi / 2, px=0.0, py=0.32, h_flexN=10, h_flexF=10, kneeN=88, kneeF=88, h_abdN=14, h_abdF=14)

def SIDE_HIGH(): return Camera([0.15, -0.55, -1], dist=3.2)
def SIDE_LOW(): return Camera([0.25, -0.2, -1], dist=3.2)
def FEET_HIGH(): return Camera([-1, -0.75, -0.35], dist=3.2)      # from beyond the feet, raised

def forearm_up(P, s):
    """Forearm angle from straight up (0 = wrist directly above the elbow)."""
    return math.degrees(math.acos(np.clip(unit(P["wrist" + s] - P["elbow" + s]) @ Y, -1, 1)))

# ---------------- presses on the back ----------------
def lying_press(slug, name, kind="bench"):
    """kind: bench (flat bench), floor (on the floor, knees bent), incline (low incline bench, 30°)."""
    ex = dict(grip=FIST, bells=bells2)
    if kind == "bench":
        boxes = flat_bench(); support = boxes[-1]
        legs = feet_flat() + shins_upright()
        q0 = q_from(**SUPINE)
        label = "bench"
    elif kind == "incline":
        boxes = incline_bench(30); support = boxes[-1]
        legs = feet_flat() + shins_upright()
        q0 = q_from(**dict(SUPINE, rz=math.radians(60), py=0.36, px=0.02))
        label = "bench"
    else:
        floor = dict(c=np.array([0.0, -0.05, 0.0]), ax=np.diag([2.0, 0.05, 2.0]), color=PAD)
        boxes = []; support = floor
        legs = feet_flat(0.30) + [(2, lambda P, s=s: (P.knee(s) - 85) / 8) for s in "NF"]
        q0 = q_from(**dict(SUPINE, py=0.075, h_flexN=55, h_flexF=55, kneeN=95, kneeF=95))
        label = "floor"
    ex["boxes"] = boxes
    on = incline_on(boxes) if kind == "incline" else lie_on(support)
    base = legs + on + straight_wrists() + no_shrug() + sym_arms(2) + palm_aim(lambda P, s: -P.up_t(), 2)
    # top: arms straight up over the shoulders, dumbbells not touching
    top_t = [(2, lambda P, s=s: (P.elbow(s) - 174) / 6) for s in "NF"] + \
            [(2, lambda P, s=s: [(dumbbell(P, s)[0][0] - P["shoulder" + s][0]) * 100, (dumbbell(P, s)[0][2] - P["shoulder" + s][2]) * 100]) for s in "NF"]
    q1 = q0.copy()
    for s in "NF":
        q1[PI["s_flex" + s]] = math.radians(88); q1[PI["s_abd" + s]] = math.radians(10)
    top = solve(q1, base + top_t, ex)
    pins = keep(top, ["heelN", "toeN", "heelF", "toeF", "pelvis"] if False else ["heelN", "toeN", "heelF", "toeF"]) + \
           [(4, lambda P, v=top.pelvis.copy(): list((P.pelvis - v) * 100)), (3, lambda P, v=top.up_t().copy(): list((P.up_t() - v) * 30))]
    tuck_t = lambda deg: [(2, lambda P, s=s: (tuck(P, s) - deg) / 6) for s in "NF"]
    upright_fore = [(3, lambda P, s=s: forearm_up(P, s) / 5) for s in "NF"]
    chest_y = lambda P: P.p("chest")[1]
    if kind == "floor":
        bot_t = tuck_t(50) + upright_fore + [(3, lambda P, s=s: (P["elbow" + s][1] - 0.035) * 100) for s in "NF"]
    else:
        bot_t = tuck_t(60) + upright_fore + [(3, lambda P, s=s: (dumbbell(P, s)[0][1] - chest_y(P) - 0.01) * 100) for s in "NF"]
    # middle first (half way down), then step on down to the bottom from there, so the elbows keep pointing toward the feet
    q2 = top.q.copy()
    for s in "NF":
        q2[PI["elbow" + s]] = math.radians(70); q2[PI["s_abd" + s]] = math.radians(50); q2[PI["s_flex" + s]] = math.radians(35)
    lowest = (lambda P, s: 0.035) if kind == "floor" else (lambda P, s: P.p("chest")[1] + 0.01)
    y_top = {s: dumbbell(top, s)[0][1] for s in "NF"}
    def at_height(f):
        if kind == "floor":
            return [(3, lambda P, s=s: (P["elbow" + s][1] - (top["elbow" + s][1] + (0.035 - top["elbow" + s][1]) * f)) * 100) for s in "NF"]
        return [(3, lambda P, s=s: (dumbbell(P, s)[0][1] - (y_top[s] + (lowest(P, s) - y_top[s]) * f)) * 100) for s in "NF"]
    middle = solve(q2, pins + base + tuck_t(55) + upright_fore + at_height(0.5), ex)
    q = middle.q
    for f in (0.75, 1.0):
        P_ = solve(q, pins + base + tuck_t(55 if f < 1 else 60) + upright_fore + at_height(f), ex); q = P_.q
    bottom = P_
    checks = (incline_checks(boxes) if kind == "incline" else contact_checks(support, label=label)) + FEET_CHECKS + [
        chk("BP2", "top", "Arms straight at the top", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
        chk("BP3", "top", "Dumbbells straight above the shoulders", lambda P: abs(dumbbell(P, "N")[0][0] - P["shoulderN"][0]), 0, 0.05, " H"),
        chk("BP7", "bottom", "Elbows out at an angle, not straight to the sides (upper arm vs body)", lambda P: tuck(P, "N"), 40, 75),
        chk("BP5", "bottom", "Forearms upright (wrists over elbows)", lambda P: forearm_up(P, "N"), 0, 15),
        chk("BP5b", "middle", "Forearms upright (wrists over elbows)", lambda P: forearm_up(P, "N"), 0, 15),
        chk("BP6", "all", "Palms face the feet", lambda P: aim(P, palm(P, "N"), -P.up_t()), 0, 30),
        chk("BP8", "all", "Wrists straight", lambda P: max(abs(deg_(P, "w_flexN")), abs(deg_(P, "w_flexF"))), 0, 15),
        chk("C10", "all", "Both arms match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5)]
    if kind == "floor":
        checks += [chk("FP1", "bottom", "Upper arms rest lightly on the floor", lambda P: min(P["elbowN"][1], P["elbowF"][1]) - 0.035, -0.006, 0.008, " H"),
                   chk("FP2", "all", "Knees bent, feet flat", lambda P: P.knee("N"), 75, 105)]
    else:
        checks += [chk("BP4", "bottom", "Dumbbells lowered level with the chest", lambda P: dumbbell(P, "N")[0][1] - P.p("chest")[1], -0.03, 0.04, " H"),
                   chk("BP9", "all", "Shins about upright, feet under the knees", lambda P: abs(P["kneeN"][0] - P["ankleN"][0]), 0, 0.07, " H")]
    if kind == "incline":
        checks += [chk("IP1", "all", "Low incline: torso 25–35° up from flat", lambda P: 90 - lean_from_vertical(P), 25, 35)]
    cam = SIDE_HIGH
    return dict(slug=slug, name=name, camera=cam, extras=ex, stills=[("top", top), ("middle", middle), ("bottom", bottom)],
                pins=["heelN", "toeN", "heelF", "toeF"], pin_from="top", checks=checks, stand=False,
                loop=[("top", 600), ("middle", 350), ("bottom", 600), ("middle", 350)])

def up_dir(P):
    return Y

def lean_from_vertical(P):
    return math.degrees(math.acos(np.clip(P.up_t() @ Y, -1, 1)))


# ---------------- flyes ----------------
def bend_offset(P, s):
    """Where the elbow sits off the straight shoulder-to-wrist line (the direction the bend points)."""
    a, e, w = P["shoulder" + s], P["elbow" + s], P["wrist" + s]
    d = unit(w - a)
    return (e - a) - ((e - a) @ d) * d

def fly_bend_target(P, s):
    """Elbows point outward: out to the sides with the arms up, turning to point down (toward the bench) as the arms open."""
    d = unit(P["wrist" + s] - P["shoulder" + s])
    b = unit(np.cross(P.up_t(), d))
    if b @ outward(P, s) - b @ P.ant_t() < 0:
        b = -b
    return b

def fly_bend_err(P, s):
    return aim(P, bend_offset(P, s), fly_bend_target(P, s))

def fly(slug, name, incline=False):
    ex = dict(grip=FIST, bells=bells2)
    if incline:
        boxes = incline_bench(30); q0 = q_from(**dict(SUPINE, rz=math.radians(60), py=0.36, px=0.02))
    else:
        boxes = flat_bench(); q0 = q_from(**SUPINE)
    support = boxes[-1]; ex["boxes"] = boxes
    bend = 160                                                     # elbows soft and the same all the way
    base = feet_flat() + shins_upright() + (incline_on(boxes) if incline else lie_on(support)) + straight_wrists() + no_shrug() + sym_arms(2) + \
           [(3, lambda P, s=s: (P.elbow(s) - bend) / 4) for s in "NF"] + [(3, lambda P, s=s: fly_bend_err(P, s) / 5) for s in "NF"]
    top_t = [(2, lambda P, s=s: [(dumbbell(P, s)[0][0] - P["shoulder" + s][0]) * 100,
                                 (side_off(P, dumbbell(P, s)[0], s) + 0.06) * 100]) for s in "NF"] + palm_aim(medial)
    q1 = q0.copy()
    for s in "NF":
        q1[PI["s_flex" + s]] = math.radians(88); q1[PI["elbow" + s]] = math.radians(20); q1[PI["pron" + s]] = math.radians(90)
    top = solve(q1, base + top_t, ex)
    pins = keep(top, ["heelN", "toeN", "heelF", "toeF"]) + [(4, lambda P, v=top.pelvis.copy(): list((P.pelvis - v) * 100)),
                                                          (3, lambda P, v=top.up_t().copy(): list((P.up_t() - v) * 30))]
    # open out to the sides in line with the chest; stop with the elbows about level with the shoulders
    def open_t(f):
        return [(3, lambda P, s=s: (P["elbow" + s][1] - (top["elbow" + s][1] + (P["shoulder" + s][1] - 0.01 - top["elbow" + s][1]) * f)) * 100) for s in "NF"] + \
               [(2, lambda P, s=s: (tuck(P, s) - 75) / 6) for s in "NF"] + \
               palm_aim(lambda P, s: unit(medial(P, s) * (1 - f) + Y * f), 2)
    q2 = top.q.copy()
    for s in "NF":
        q2[PI["s_abd" + s]] = math.radians(45)
    middle = solve(q2, pins + base + open_t(0.5), ex)
    bottom = solve(middle.q, pins + base + open_t(1.0), ex)
    checks = (incline_checks(boxes) if incline else contact_checks(support)) + FEET_CHECKS + [
        chk("FL1", "all", "Elbows softly bent and the same all the way (150–170°)", lambda P: P.elbow("N"), 150, 170),
        chk("FL7", "all", "Elbows point outward (out to the sides at the top, down toward the bench when open), never inward", lambda P: max(fly_bend_err(P, "N"), fly_bend_err(P, "F")), 0, 25),
        chk("FL2", "top", "Dumbbells together above the chest, palms facing each other", lambda P: aim(P, palm(P, "N"), medial(P, "N")), 0, 25),
        chk("FL3", "top", "Dumbbells above the shoulders (along the body)", lambda P: abs(dumbbell(P, "N")[0][0] - P["shoulderN"][0]), 0, 0.06, " H"),
        chk("FL4", "bottom", "Arms open out to the sides in line with the chest", lambda P: tuck(P, "N"), 60, 90),
        chk("FL5", "bottom", "Not lowered too far: elbows about level with the shoulders", lambda P: P["elbowN"][1] - P["shoulderN"][1], -0.04, 0.02, " H"),
        chk("FL6", "bottom", "Palms face up at the bottom", lambda P: aim(P, palm(P, "N"), Y), 0, 30),
        chk("C10", "all", "Both arms match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5)]
    if incline:
        checks += [chk("IP1", "all", "Low incline: torso 25–35° up from flat", lambda P: 90 - lean_from_vertical(P), 25, 35)]
    return dict(slug=slug, name=name, camera=FEET_HIGH, extras=ex, stills=[("top", top), ("middle", middle), ("bottom", bottom)],
                pins=["heelN", "toeN", "heelF", "toeF"], pin_from="top", checks=checks, stand=False,
                loop=[("top", 600), ("middle", 350), ("bottom", 600), ("middle", 350)])

# ---------------- lying extension and pullover ----------------
def lying_extension():
    ex = dict(grip=FIST, bells=bells2)
    boxes = flat_bench(); support = boxes[-1]; ex["boxes"] = boxes
    base = feet_flat() + shins_upright() + lie_on(support) + straight_wrists() + no_shrug() + sym_arms(2) + palm_aim(medial)
    upper_up = lambda deg: [(3, lambda P, s=s: (upper_from_up(P, s) - deg) / 4) for s in "NF"] + \
                           [(2, lambda P, s=s: (side_off(P, P["elbow" + s], s) - 0.0) * 100) for s in "NF"]
    q1 = q_from(**SUPINE)
    for s in "NF":
        q1[PI["s_flex" + s]] = math.radians(90); q1[PI["pron" + s]] = math.radians(90)
    top = solve(q1, base + upper_up(0) + [(2, lambda P, s=s: (P.elbow(s) - 172) / 6) for s in "NF"], ex)
    pins = keep(top, ["heelN", "toeN", "heelF", "toeF"]) + [(4, lambda P, v=top.pelvis.copy(): list((P.pelvis - v) * 100)),
                                                          (3, lambda P, v=top.up_t().copy(): list((P.up_t() - v) * 30))]
    q2 = top.q.copy()
    for s in "NF":
        q2[PI["elbow" + s]] = math.radians(60); q2[PI["s_flex" + s]] = math.radians(100)
    middle = solve(q2, pins + base + upper_up(10) + [(2, lambda P, s=s: (P.elbow(s) - 125) / 6) for s in "NF"], ex)
    bottom = solve(middle.q, pins + base + upper_up(12) + [(2, lambda P, s=s: (P.elbow(s) - 72) / 6) for s in "NF"] +
                   [(2, lambda P, s=s: (dumbbell(P, s)[0][0] - (P["headC"][0] + 0.02)) * 100) for s in "NF"], ex)
    checks = contact_checks(support) + FEET_CHECKS + [
        chk("LE1", "top", "Arms straight up over the shoulders", lambda P: P.elbow("N"), 162, 180),
        chk("LE2", "all", "Elbows keep pointing at the ceiling (upper arm from straight up)", lambda P: upper_from_up(P, "N"), 0, 20),
        chk("LE3", "all", "Elbows don't drift out wide", lambda P: abs(side_off(P, P["elbowN"], "N")), 0, 0.04, " H"),
        chk("LE4", "bottom", "Dumbbells lowered beside the head", lambda P: abs(dumbbell(P, "N")[0][0] - P["headC"][0]), 0, 0.08, " H"),
        chk("LE5", "bottom", "Elbows well bent at the bottom", lambda P: P.elbow("N"), 55, 95),
        chk("LE6", "all", "Palms face each other", lambda P: aim(P, palm(P, "N"), medial(P, "N")), 0, 30),
        chk("C10", "all", "Both arms match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5)]
    return dict(slug="lying-dumbbell-extension", name="Lying dumbbell extension", camera=SIDE_LOW, extras=ex,
                stills=[("top", top), ("middle", middle), ("bottom", bottom)], pins=["heelN", "toeN", "heelF", "toeF"], pin_from="top",
                checks=checks, stand=False, loop=[("top", 600), ("middle", 350), ("bottom", 600), ("middle", 350)])

def upper_from_up(P, s):
    return math.degrees(math.acos(np.clip(unit(P["elbow" + s] - P["shoulder" + s]) @ Y, -1, 1)))

def pullover():
    """One dumbbell held in both palms under the top plate, hanging straight down from the hands."""
    def palms(P): return (P.p("palmN") + P.p("palmF")) / 2
    def bell(P): return [(palms(P) - 0.045 * Y, Y.copy())]
    ex = dict(grip={"N": "open", "F": "open"}, bells=bell)
    boxes = flat_bench(x0=-0.50); support = boxes[-1]; ex["boxes"] = boxes
    cup = [(2, lambda P: (np.linalg.norm(P.p("palmN") - P.p("palmF")) - 0.05) * 100), (2, lambda P: (abs(P["wristN"][2] - P["wristF"][2]) - 0.11) * 100)]
    bend = 158
    base = feet_flat() + shins_upright() + lie_on(support) + no_shrug() + sym_arms(2) + cup + [(3, lambda P, s=s: (P.elbow(s) - bend) / 4) for s in "NF"]
    def arm_at(deg):     # upper arm angle from straight up, swinging back over the head
        return [(3, lambda P, s=s: (upper_from_up(P, s) - deg) / 4) for s in "NF"] + \
               [(2, lambda P, s=s: (P["elbow" + s][0] - P["shoulder" + s][0]) * (100 if deg < 5 else 0) + max(0.0, P["elbow" + s][0] - P["shoulder" + s][0]) * 100) for s in "NF"]
    q1 = q_from(**SUPINE)
    for s in "NF":
        q1[PI["s_flex" + s]] = math.radians(95); q1[PI["elbow" + s]] = math.radians(20); q1[PI["pron" + s]] = math.radians(90)
    top = solve(q1, base + arm_at(0), ex)
    pins = keep(top, ["heelN", "toeN", "heelF", "toeF"]) + [(4, lambda P, v=top.pelvis.copy(): list((P.pelvis - v) * 100)),
                                                          (3, lambda P, v=top.up_t().copy(): list((P.up_t() - v) * 30))]
    q2 = top.q.copy()
    for s in "NF":
        q2[PI["s_flex" + s]] = math.radians(140)
    middle = solve(q2, pins + base + arm_at(45), ex)
    bottom = solve(middle.q, pins + base + arm_at(85), ex)
    checks = contact_checks(support) + FEET_CHECKS + [
        chk("PO1", "top", "Dumbbell over the chest, arms about vertical", lambda P: upper_from_up(P, "N"), 0, 12),
        chk("PO2", "all", "Elbows slightly bent, the same all the way (145–170°)", lambda P: P.elbow("N"), 145, 170),
        chk("PO3", "bottom", "Arms back behind the head, about in line with the body", lambda P: upper_from_up(P, "N"), 75, 100),
        chk("PO4", "bottom", "Not lowered too far: hands no lower than the bench top", lambda P: min(P.p("palmN")[1], P.p("palmF")[1]) - (support["c"][1] + support["ax"][1, 1]), -0.02, 0.3, " H"),
        chk("PO5", "all", "Both palms under the top plate (hands together)", lambda P: float(np.linalg.norm(P.p("palmN") - P.p("palmF"))), 0.02, 0.08, " H")]
    return dict(slug="dumbbell-pullover", name="Dumbbell pullover", camera=SIDE_LOW, extras=ex,
                stills=[("top", top), ("middle", middle), ("bottom", bottom)], pins=["heelN", "toeN", "heelF", "toeF"], pin_from="top",
                checks=checks, stand=False, loop=[("top", 600), ("middle", 400), ("bottom", 600), ("middle", 400)])

# ---------------- rows ----------------
def row_top_terms(sides, squeeze=True):
    t = []
    for s in sides:
        t += [(2, lambda P, s=s: (P.elbow(s) - 85) / 6),
              (3, lambda P, s=s: (float((P["elbow" + s] - P["shoulder" + s]) @ -P.ant_t()) - 0.06) * 100),   # elbow up past the back
              (2, lambda P, s=s: side_off(P, P["elbow" + s], s) * 100 - 2)]                                     # close to the body
    if squeeze:
        t.append((2, lambda P: (P.q[PI["sc"]] - 0.025) * 100))
    return t

def hang_terms(sides):
    return [(3, lambda P, s=s: from_down(P["wrist" + s] - P["shoulder" + s]) / 5) for s in sides] + [(2, lambda P, s=s: (P.elbow(s) - 168) / 6) for s in sides]

ROW_CHECKS = lambda s, bottom: [
    chk("RW1", "bottom", "Arm hangs straight below the shoulder", lambda P: from_down(P["wrist" + s] - P["shoulder" + s]), 0, 12),
    chk("RW2", "top", "Elbow pulled up past the back", lambda P: float((P["elbow" + s] - P["shoulder" + s]) @ -P.ant_t()), 0.03, 0.15, " H"),
    chk("RW3", "top", "Elbow stays close to the body", lambda P: abs(side_off(P, P["elbow" + s], s)), 0, 0.06, " H"),
    chk("RW4", "all", "Back flat (lower vs upper back)", lambda P: abs(deg_(P, "l_flex") - deg_(P, "t_flex")), 0, 6),
    chk("RW5", "all", "Torso doesn't rise to help (lean change)", lambda P: abs(lean(P) - lean(bottom)), 0, 5),
    chk("RW6", "all", "Palm faces in (neutral grip)", lambda P: aim(P, palm(P, s), medial(P, s)), 0, 30)]

def bent_over_row():
    ex = dict(grip=FIST, bells=bells2)
    base = stand_base() + [(3, lambda P: (lean(P) - 55) / 4), (2, lambda P: side_tilt(P) / 3), (1, lambda P: (P.knee("N") - 155) / 10),
                           (1, lambda P: (P.knee("F") - 155) / 10)] + straight_wrists() + no_shrug() + sym_arms(2) + palm_aim(medial)
    q0 = q_from(**dict(STAND_Q, h_flexN=55, h_flexF=55, kneeN=25, kneeF=25, pronN=90, pronF=90))
    bottom = solve(q0, base + hang_terms("NF"), ex)
    pins = keep(bottom, ["heelN", "toeN", "heelF", "toeF"]) + [(3, lambda P, v=lean(bottom): (lean(P) - v) / 2)]
    q1 = bottom.q.copy()
    for s in "NF":
        q1[PI["elbow" + s]] = math.radians(90); q1[PI["s_flex" + s]] = math.radians(-20)
    top = solve(q1, pins + base + row_top_terms("NF") +
                [(2, lambda P, s=s: (float((dumbbell(P, s)[0] - P.pelvis) @ P.up_t()) - 0.12) * 100) for s in "NF"], ex)
    middle = solve((bottom.q + top.q) / 2, pins + base + [(2, lambda P, s=s: (P.elbow(s) - 125) / 6) for s in "NF"] +
                   [(2, lambda P, s=s: side_off(P, P["elbow" + s], s) * 100 - 2) for s in "NF"], ex)
    checks = ROW_CHECKS("N", bottom) + [
        chk("BR1", "all", "Hinged forward with a flat back (torso lean)", lean, 45, 65),
        chk("BR2", "all", "Knees soft", lambda P: P.knee("N"), 140, 170),
        chk("BR3", "top", "Dumbbells pulled to the stomach", lambda P: float((dumbbell(P, "N")[0] - P.pelvis) @ P.up_t()), 0.04, 0.22, " H"),
        chk("BR4", "top", "Shoulder blades squeezed together", lambda P: P.q[PI["sc"]], 0.015, 0.03, " H"),
        chk("C10", "all", "Both arms match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5)]
    return dict(slug="bent-over-dumbbell-row", name="Bent-over dumbbell row", camera=b2a.TRUE_SIDE, extras=ex,
                stills=[("bottom", bottom), ("middle", middle), ("top", top)], pins=["heelN", "toeN", "heelF", "toeF"], pin_from="bottom",
                checks=checks, loop=[("bottom", 500), ("middle", 350), ("top", 600), ("middle", 350)])

def one_arm_row():
    """Left (F) knee and left hand on the bench, right (N) foot on the floor, right arm rows."""
    ex = dict(grip={"N": "fist", "F": "open"}, bells=lambda P: [dumbbell(P, "N")])
    bench = flat_bench(x0=-0.19, x1=0.42, top=0.25)          # shin on the bench, kneeling foot hangs off the back end
    ex["boxes"] = bench; pad = bench[-1]; top_y = 0.25
    knee_on = [(3, lambda P: box_gap(pad, [(P["kneeF"] + 0.0 * Y, 0.037)]) * 100), (3, lambda P: box_gap(pad, shin_items(P, "F")) * 100),
               (2, lambda P: (P["kneeF"][2] + 0.0) * 100)]
    hand_on = [(3, lambda P: (P["wristF"][1] - (top_y + 0.017)) * 100), (3, lambda P: (P["handF"][1] - (top_y + 0.012)) * 100),   # hand flat on the pad (3, lambda P: (P["wristF"][2] - P["shoulderF"][2]) * 100),
               (3, lambda P: (P["wristF"][0] - P["shoulderF"][0]) * 100), (4, lambda P: (P.elbow("F") - 174) / 6),
               (2, lambda P: (1 + float(palm(P, "F") @ Y)) * 10)]
    foot = [y_("heelN", 0, 2), y_("toeN", 0, 2), (2, lambda P: (P["ankleN"][2] - 0.22) * 100), (1, lambda P: (P.knee("N") - 160) / 8)] + toes_fwd()
    body = [(3, lambda P: (lean(P) - 72) / 4), (3, lambda P: float(P.lat_s() @ Y) * 100), (2, lambda P: float(P.lat_p() @ Y) * 100),
            (2, lambda P: float(P.up_t() @ Z) * 100)] + no_shrug() + \
           [(2, lambda P: deg_(P, "w_flexN") / 6), (2, lambda P: deg_(P, "w_devN") / 6)] + palm_aim(medial, 2, "N")   # only the dumbbell hand: the support hand's wrist bends back to lie flat
    q0 = q_from(**dict(STAND_Q, rz=-math.radians(72), px=0.0, py=0.52, h_flexN=60, kneeN=10, h_flexF=72, kneeF=88,
                       s_flexN=72, s_flexF=72, pronN=90, pronF=170, w_flexF=-80))
    base = knee_on + hand_on + foot + body
    bottom = solve(q0, base + hang_terms("N"), ex)
    pins = keep(bottom, ["heelN", "toeN", "kneeF", "wristF", "handF"]) + [(3, lambda P, v=lean(bottom): (lean(P) - v) / 2)] + \
           [(3, lambda P, v=bottom.lat_s().copy(): list((P.lat_s() - v) * 100))]                     # shoulders stay level, no twisting open
    q1 = bottom.q.copy(); q1[PI["elbowN"]] = math.radians(90); q1[PI["s_flexN"]] = math.radians(10)
    top = solve(q1, pins + base + row_top_terms("N", squeeze=False) +
                [(2, lambda P: (float((dumbbell(P, "N")[0] - P.pelvis) @ P.up_t()) - 0.06) * 100)], ex)
    middle = solve((bottom.q + top.q) / 2, pins + base + [(2, lambda P: (P.elbow("N") - 125) / 6), (2, lambda P: side_off(P, P["elbowN"], "N") * 100 - 2)], ex)
    checks = ROW_CHECKS("N", bottom) + [
        chk("OR1", "all", "Back flat like a table (torso close to level, shoulders a little above hips)", lean, 65, 85),
        chk("OR7", "all", "Supporting hand under the shoulder", lambda P: float(np.hypot(P["wristF"][0] - P["shoulderF"][0], P["wristF"][2] - P["shoulderF"][2])), 0, 0.04, " H"),
        chk("OR2", "all", "Shoulders level, body not twisted open", lambda P: math.degrees(math.asin(min(1, abs(float(P.lat_s() @ Y))))), 0, 8),
        chk("OR3", "all", "Supporting knee and hand on the bench", lambda P: max(abs(box_gap(pad, [(P["kneeF"], 0.037)])), abs(box_gap(pad, [(P["wristF"], 0.014), (P["handF"], 0.014)]))), 0, 0.008, " H"),
        chk("OR4", "top", "Dumbbell pulled toward the hip", lambda P: float((dumbbell(P, "N")[0] - P.pelvis) @ P.up_t()), -0.02, 0.16, " H"),
        chk("OR5", "all", "Supporting arm straight", lambda P: P.elbow("F"), 160, 180)]
    checks += [chk("OR6", "all", "Kneeling shin rests along the bench", lambda P: abs(box_gap(pad, shin_items(P, "F"))), 0, 0.008, " H")]
    return dict(slug="one-arm-dumbbell-row", name="One-arm dumbbell row", camera=lambda: Camera([0.1, -0.2, -1], dist=3.2), extras=ex,
                stills=[("bottom", bottom), ("middle", middle), ("top", top)], pins=["heelN", "toeN", "kneeF", "wristF"], pin_from="bottom",
                checks=checks, stand=False, loop=[("bottom", 500), ("middle", 350), ("top", 600), ("middle", 350)])

def chest_supported_row():
    """Face down on a 40° incline bench, feet on the floor, arms hang straight down."""
    ex = dict(grip=FIST, bells=bells2)
    boxes = incline_bench(40, facing=1); pad = boxes[-1]; ex["boxes"] = boxes
    chest_on = [(4, lambda P: box_gap(pad, torso_front(P)) * 100), (3, lambda P: float(P.lat_s() @ Y) * 100), (2, lambda P: float(P.up_t() @ Z) * 100),
                (2, lambda P: P.pelvis[2] * 100)]
    feet = [y_("heelN", 0, 1), y_("toeN", 0, 2), y_("heelF", 0, 1), y_("toeF", 0, 2), (1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.34) * 100),
            (1, lambda P: (P.knee("N") - 160) / 8), (1, lambda P: (P.knee("F") - 160) / 8)] + toes_fwd()
    base = chest_on + feet + straight_wrists() + no_shrug() + sym_arms(2) + palm_aim(medial) + [(1, lambda P: deg_(P, "n_flex") / 5)]
    q0 = q_from(**dict(STAND_Q, rz=-math.radians(50), px=-0.12, py=0.50, h_flexN=30, h_flexF=30, kneeN=15, kneeF=15, h_abdN=15, h_abdF=15, pronN=90, pronF=90))
    bottom = solve(q0, base + hang_terms("NF"), ex)
    pins = keep(bottom, ["heelN", "toeN", "heelF", "toeF"]) + [(4, lambda P, v=bottom.pelvis.copy(): list((P.pelvis - v) * 100)),
                                                             (3, lambda P, v=bottom.up_t().copy(): list((P.up_t() - v) * 30))]
    q1 = bottom.q.copy()
    for s in "NF":
        q1[PI["elbow" + s]] = math.radians(90); q1[PI["s_flex" + s]] = math.radians(0)
    top = solve(q1, pins + base + row_top_terms("NF") + [(2, lambda P, s=s: (float((dumbbell(P, s)[0] - P.pelvis) @ P.up_t()) - 0.17) * 100) for s in "NF"], ex)
    middle = solve((bottom.q + top.q) / 2, pins + base + [(2, lambda P, s=s: (P.elbow(s) - 125) / 6) for s in "NF"] +
                   [(2, lambda P, s=s: side_off(P, P["elbow" + s], s) * 100 - 2) for s in "NF"], ex)
    checks = ROW_CHECKS("N", bottom) + [
        chk("CS1", "all", "Chest stays on the bench", lambda P: abs(box_gap(pad, torso_front(P))), 0, 0.008, " H"),
        chk("CS2", "top", "Dumbbells pulled toward the ribs", lambda P: float((dumbbell(P, "N")[0] - P.pelvis) @ P.up_t()), 0.08, 0.26, " H"),
        chk("CS3", "top", "Shoulder blades squeezed together", lambda P: P.q[PI["sc"]], 0.015, 0.03, " H"),
        chk("L4", "all", "Feet on the floor", lambda P: max(abs(P["toeN"][1]), abs(P["toeF"][1])), 0, 0.006, " H"),
        chk("C10", "all", "Both arms match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5)]
    return dict(slug="chest-supported-dumbbell-row", name="Chest-supported dumbbell row", camera=SIDE_LOW, extras=ex,
                stills=[("bottom", bottom), ("middle", middle), ("top", top)], pins=["toeN", "toeF"], pin_from="bottom",
                checks=checks, stand=False, loop=[("bottom", 500), ("middle", 350), ("top", 600), ("middle", 350)])

def shin_items(P, s):
    from model3d import LIMB_R
    r0, r1 = LIMB_R["sh"]
    return [(P["knee" + s] + f * (P["ankle" + s] - P["knee" + s]), r0 + (r1 - r0) * f) for f in (0.15, 0.35, 0.55)]

def foot_items(P, s):
    """The foot's surface spheres (same as the drawn shoe)."""
    n = P.foot_up(s)
    return [(P["heel" + s] + f * (P["toe" + s] - P["heel" + s]) + rr * n, rr) for f, rr in ((0.0, 0.026), (0.5, 0.028), (1.0, 0.020))]

def torso_front(P):
    pts = torso_points(P, 10)
    out = []
    for i, p in enumerate(pts):
        s = _SL[i // 10]; k = i % 10
        if 0.12 <= s <= 0.30 and k in (2, 3):          # front of the chest (sin > 0 side = anterior)
            out.append((p, 0.0))
    return out

# ---------------- incline curl ----------------
def incline_curl():
    ex = dict(grip=FIST, bells=bells2)
    boxes = incline_bench(45, back_len=0.50); support = boxes[-1]; seat = boxes[1]; ex["boxes"] = boxes
    on = [(4, lambda P: box_gap(support, upper_back(P)) * 100), (4, lambda P: box_gap(seat, glutes(P)) * 100), (3, lambda P: box_gap(support, head_items(P)) * 100),
          (3, lambda P: float(P.lat_p() @ Y) * 100), (3, lambda P: float(P.lat_s() @ Y) * 100), (2, lambda P: float(P.up_t() @ Z) * 100), (2, lambda P: P.pelvis[2] * 100)]
    base = feet_flat(0.34) + shins_upright() + on + straight_wrists() + no_shrug() + sym_arms(2) + no_humeral_twist(2)
    vertical_upper = [(6, lambda P, s=s: math.degrees(math.atan2(float(P["elbow" + s][0] - P["shoulder" + s][0]), float(P["shoulder" + s][1] - P["elbow" + s][1]))) / 4) for s in "NF"] + \
                     [(2, lambda P, s=s: from_down(P["elbow" + s] - P["shoulder" + s]) / 4) for s in "NF"]
    q0 = q_from(**dict(SUPINE, rz=math.radians(45), py=0.42, px=-0.02, h_flexN=45, h_flexF=45, kneeN=90, kneeF=90, s_flexN=-45, s_flexF=-45))
    bottom = solve(q0, base + vertical_upper + [(2, lambda P, s=s: (P.elbow(s) - 172) / 6) for s in "NF"] + palm_aim(lambda P, s: X), ex)
    pins = keep(bottom, ["heelN", "toeN", "heelF", "toeF"]) + [(4, lambda P, v=bottom.pelvis.copy(): list((P.pelvis - v) * 100)),
                                                             (3, lambda P, v=bottom.up_t().copy(): list((P.up_t() - v) * 30))] + \
           [(4, lambda P, s=s, v=bottom["elbow" + s] - bottom["shoulder" + s]: list(((P["elbow" + s] - P["shoulder" + s]) - v) * 100)) for s in "NF"]
    q1 = bottom.q.copy()
    for s in "NF":
        q1[PI["elbow" + s]] = math.radians(120)
    top = solve(q1, pins + base + [(2, lambda P, s=s: (P.elbow(s) - 48) / 6) for s in "NF"] + [(1, lambda P, s=s: b2a.palm_to_shoulder(P, s) / 10) for s in "NF"], ex)
    middle = solve((bottom.q + top.q) / 2, pins + base + [(2, lambda P, s=s: (P.elbow(s) - 105) / 6) for s in "NF"] + [(1, lambda P, s=s: b2a.palm_to_shoulder(P, s) / 10) for s in "NF"], ex)
    checks = FEET_CHECKS + [
        chk("IC1", "all", "Back, glutes and head on the bench", lambda P: max(abs(box_gap(support, upper_back(P))), abs(box_gap(seat, glutes(P)))), 0, 0.008, " H"),
        chk("IC2", "all", "Incline about 45° (torso from vertical)", lean_from_vertical, 38, 52),
        chk("IC3", "bottom", "Arms hang straight down behind the body", lambda P: from_down(P["wristN"] - P["shoulderN"]), 0, 10),
        chk("IC4", "all", "Upper arm hangs straight down, no forward or back swing (side view; it may sit just outside the backrest)", lambda P: abs(math.degrees(math.atan2(float(P["elbowN"][0] - P["shoulderN"][0]), float(P["shoulderN"][1] - P["elbowN"][1])))), 0, 6),
        chk("IC8", "all", "Elbows don't move forward during the curl (upper arm change from the bottom)", lambda P: math.degrees(math.acos(np.clip(unit(P["elbowN"] - P["shoulderN"]) @ unit(bottom["elbowN"] - bottom["shoulderN"]), -1, 1))), 0, 4),
        chk("IC5", "top", "Elbow fully bent at the top", lambda P: P.elbow("N"), 35, 65),
        chk("IC6", "bottom", "Arms fully straight at the bottom", lambda P: P.elbow("N"), 160, 180),
        chk("IC7", "middle", "Palms turned up toward the shoulders", lambda P: b2a.palm_to_shoulder(P, "N"), 0, 30),
        chk("C10", "all", "Both arms match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5)]
    return dict(slug="incline-dumbbell-curl", name="Incline dumbbell curl", camera=SIDE_LOW, extras=ex,
                stills=[("bottom", bottom), ("middle", middle), ("top", top)], pins=["heelN", "toeN", "heelF", "toeF"], pin_from="bottom",
                checks=checks, stand=False, loop=[("bottom", 500), ("middle", 350), ("top", 600), ("middle", 350)])

EX = {
    "dumbbell-bench-press": lambda: lying_press("dumbbell-bench-press", "Dumbbell bench press", "bench"),
    "dumbbell-floor-press": lambda: lying_press("dumbbell-floor-press", "Dumbbell floor press", "floor"),
    "incline-dumbbell-press": lambda: lying_press("incline-dumbbell-press", "Incline dumbbell press", "incline"),
    "dumbbell-fly": lambda: fly("dumbbell-fly", "Dumbbell fly"),
    "incline-dumbbell-fly": lambda: fly("incline-dumbbell-fly", "Incline dumbbell fly", incline=True),
    "lying-dumbbell-extension": lying_extension,
    "dumbbell-pullover": pullover,
    "bent-over-dumbbell-row": bent_over_row,
    "one-arm-dumbbell-row": one_arm_row,
    "chest-supported-dumbbell-row": chest_supported_row,
    "incline-dumbbell-curl": incline_curl,
}

def evaluate(spec):
    spec = dict(spec)
    spec.setdefault("focus", None)
    return b2a.evaluate(spec)

def render(spec):
    d = os.path.join(OUT, spec["slug"]); os.makedirs(d, exist_ok=True)
    old = b2a.OUT; b2a.OUT = OUT
    try:
        return b2a.render(spec)
    finally:
        b2a.OUT = old

if __name__ == "__main__":
    import run
    os.makedirs(OUT, exist_ok=True)
    for slug in sys.argv[1:] or list(EX):
        t = time.time()
        try:
            spec = EX[slug](); rows = evaluate(spec); files = render(spec)
        except Exception:
            print("ERROR", slug); traceback.print_exc(); continue
        bad = [x for x in rows if not x["ok"]]
        print(f"{slug:32} {len(rows)-len(bad):3}/{len(rows)}  {time.time()-t:6.1f}s  " + "; ".join(f'{b["id"]}@{b["still"]} {b["text"][:40]}={b["value"]:.3g}' for b in bad), flush=True)
        json.dump(dict(slug=slug, name=spec["name"], rows=rows, files=files), open(os.path.join(OUT, slug, "result.json"), "w"), default=float)
