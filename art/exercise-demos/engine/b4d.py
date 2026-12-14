"""Batch 4d: warm-up and cool-down moves with no gym kit (IK rig + depth renderer)."""
import os, sys, json, math, time, traceback
import numpy as np
from paths import OUT_ROOT
from rig import fk, q_from, PI, dumbbell, keep_hands
from model3d import unit
from draw3d import Camera
import front as F
import b2a, b4b
from b2a import (X, Y, Z, chk, deg_, lean, palm, aim, keep, y_, solve, hax, upright, no_shrug, toes_fwd, STAND_Q, TRUE_SIDE,
                 FRONT34, from_down, medial, outward, side_tilt)
from b2c import flat, SIDE_BY_SIDE, FACE, back_flat_terms, foot_frac, com_w, shin_lean
from b4a import wall_at, box_gap_x, NO_LOAD, hands_on_wall, on_wall_chk, box_gap_x
from b4b import qr, side_spheres, low, torso_low, hand_gap, RAISED_SIDE, HEAD34, b2a_ang, lat_out, flat_hand, OPEN, FIST2
from b4c import slab, neutral_neck, flat_spine, square, flat_hand_at, side_off_s, WOOD, WOOD_DK, MAT, lean_fwd
from b2b import torso_band

OUT = os.path.join(OUT_ROOT, "batch4d")
L_ARM = 0.332
def FRONT_HI(): return Camera([-0.75, -0.35, -0.65], dist=3.2)
def SIDE_HI(): return Camera([-0.15, -0.30, -1], dist=3.1)
def ang3(a, b, c): return b2a_ang(a, b, c)
def stand_feet(width=0.20, w=3):
    return flat("N", 0, w) + flat("F", 0, w) + SIDE_BY_SIDE + toes_fwd(3) + \
           [(2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - width) * 100), (1, lambda P: P.pelvis[2] * 100)]
def tall(w=3): return upright(w) + back_flat_terms(3) + neutral_neck(3) + no_shrug()
def spine_bend_total(P): return deg_(P, "l_flex") + deg_(P, "t_flex")
def hands_on_hips(w=3):
    return [(w, lambda P, s=s: list((P.p("palm" + s) - (P["hip" + s] + 0.085 * outward(P, s) + 0.07 * P.up_l())) * 100)) for s in "NF"] + \
           [(1, lambda P, s=s: aim(P, palm(P, s), medial(P, s)) / 10) for s in "NF"]
def on_hips_chk(cid="HH"):
    return chk(cid, "all", "Hands on the hips", lambda P: max(float(np.linalg.norm(P.p("palm" + s) - (P["hip" + s] + 0.085 * outward(P, s) + 0.07 * P.up_l()))) for s in "NF"), 0, 0.035, " H")

# ---------------- warm-up ----------------
def arm_circles():
    ex = dict(grip=OPEN)
    base = stand_feet() + tall() + [(3, lambda P: (com_w(P, NO_LOAD)[0] - (P["heelN"][0] + P["toeN"][0]) / 2) * 100), (3, lambda P: (P["wristN"][1] - P["wristF"][1]) * 100)] + [(2, lambda P, s=s: (P.elbow(s) - 176) / 5) for s in "NF"] + \
           [(1, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"]
    R = 0.09
    def ring(a):
        off = R * (math.cos(math.radians(a)) * X + math.sin(math.radians(a)) * Y)
        return [(3, lambda P, s=s: list((P["wrist" + s] - (P["shoulder" + s] + L_ARM * outward(P, s) + off)) * 100)) for s in "NF"]
    q0 = q_from(**dict(STAND_Q, s_abdN=90, s_abdF=90))
    stills = []
    prev = q0; pins = []
    for nm, a in (("forward", 0), ("up", 90), ("back", 180), ("down", 270)):
        P = solve(prev, base + pins + ring(a), ex); stills.append((nm, P)); prev = P.q
        if not pins:
            pins = keep(P, ["heelN", "toeN", "heelF", "toeF"], 10)
    centre = lambda P, s: P["shoulder" + s] + L_ARM * outward(P, s)
    checks = [chk("AC1", "all", "Arms straight out to the sides", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              chk("AC2", "all", "Hands about shoulder height", lambda P: max(abs(P["wrist" + s][1] - P["shoulder" + s][1]) for s in "NF"), 0, 0.13, " H"),
              chk("AC3", "all", "Small circles (hand distance from the circle centre)", lambda P: max(float(np.linalg.norm(P["wrist" + s] - centre(P, s))) for s in "NF"), 0.05, 0.13, " H"),
              chk("AC4", "all", "Shoulders relaxed, not shrugged", lambda P: P.q[PI["elev"]], -0.01, 0.008, " H"),
              chk("AC5", "all", "Standing tall", lean, 0, 6),
              chk("C10", "all", "Both arms do the same", lambda P: abs(P["wristN"][1] - P["wristF"][1]), 0, 0.02, " H")]
    return dict(slug="arm-circles", name="Arm circles", camera=FRONT34, extras=ex, stills=stills,
                pins=["heelN", "toeN", "heelF", "toeF"], pin_from="forward", checks=checks,
                loop=[("forward", 300), ("up", 300), ("back", 300), ("down", 300)])

def table_terms():
    hands = flat_hand("N", [1, 0, 0]) + flat_hand("F", [1, 0, 0])
    under = [(2, lambda P, s=s: (P["wrist" + s][0] - P["shoulder" + s][0]) * 100) for s in "NF"] + \
            [(2, lambda P, s=s: (P["wrist" + s][2] - P["shoulder" + s][2]) * 100) for s in "NF"]
    knees = [(3, lambda P, s=s: low([(P["knee" + s], 0.037)]) * 100) for s in "NF"] + \
            [(2, lambda P, s=s: (P["knee" + s][0] - P["hip" + s][0]) * 100) for s in "NF"] + [(1, lambda P, s=s: (P["knee" + s][2] - P["hip" + s][2]) * 100) for s in "NF"]
    toes = [y_("toe" + s, 0.0, 2) for s in "NF"] + [(1, lambda P, s=s: (deg_(P, "dorsi" + s) - 5) / 6) for s in "NF"]
    arms = [(2, lambda P, s=s: (P.elbow(s) - 175) / 6) for s in "NF"]
    level = [(3, lambda P: (P["hipN"][1] - P["hipF"][1]) * 100), (2, lambda P: (P["shoulderN"][1] - P["shoulderF"][1]) * 100)]
    return hands, under, knees, toes, arms, level

def TABLE_Q(**kw):
    return qr((0, -1, 0), (1, 0, 0), py=0.30, h_flexN=90, h_flexF=90, kneeN=90, kneeF=90, s_flexN=75, s_flexF=75, pronN=160, pronF=160, dorsiN=5, dorsiF=5, **kw)

def cat_cow():
    ex = dict(grip=OPEN)
    hands, under, knees, toes, arms, level = table_terms()
    table = solve(TABLE_Q(), hands + under + knees + toes + arms + level + flat_spine() + neutral_neck(), ex)
    pins = keep(table, ["wristN", "wristF", "handN", "handF", "kneeN", "kneeF", "toeN", "toeF"], 10) + keep_hands(table, "NF", w=3)
    body = arms + level + [(3, lambda P: deg_(P, "l_bend") / 3), (3, lambda P: deg_(P, "t_bend") / 3), (2, lambda P: deg_(P, "l_twist") / 3), (2, lambda P: deg_(P, "t_twist") / 3), (2, lambda P: deg_(P, "n_turn") / 3)]
    cat = solve(table.q, pins + body + [(5, lambda P: (deg_(P, "l_flex") - 22) / 4), (5, lambda P: (deg_(P, "t_flex") - 25) / 4), (3, lambda P: (deg_(P, "n_flex") - 30) / 5)], ex)
    cow = solve(table.q, pins + body + [(5, lambda P: (deg_(P, "l_flex") + 14) / 4), (5, lambda P: (deg_(P, "t_flex") + 12) / 4), (3, lambda P: (deg_(P, "n_flex") + 28) / 5)], ex)
    checks = [chk("CC1", "cat", "Cat: back rounded up toward the ceiling (spine bend)", spine_bend_total, 30, 75),
              chk("CC2", "cat", "Cat: chin tucked", lambda P: deg_(P, "n_flex"), 15, 45),
              chk("CC3", "cow", "Cow: stomach drops, back dips (spine bend)", spine_bend_total, -30, -15),
              chk("CC4", "cow", "Cow: chest and head lift", lambda P: -deg_(P, "n_flex"), 15, 40),
              chk("CC5", "table", "Hands under the shoulders, knees under the hips", lambda P: max([abs(P["wrist" + s][0] - P["shoulder" + s][0]) for s in "NF"] + [abs(P["knee" + s][0] - P["hip" + s][0]) for s in "NF"]), 0, 0.04, " H"),
              chk("CC6", "all", "Arms straight", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("CC7", "table", "Back flat to start (lower vs upper back)", lambda P: P.spine_bend(), 0, 6),
              chk("CC8", "table", "Head in line with the back to start", lambda P: abs(deg_(P, "n_flex")), 0, 10),
              chk("P12", "all", "Hands flat on the floor", lambda P: max(abs(hand_gap(P, s)) for s in "NF"), 0, 0.006, " H")]
    return dict(slug="cat-cow", name="Cat-cow", camera=RAISED_SIDE, extras=ex, stills=[("table", table), ("cat", cat), ("cow", cow)],
                pins=["wristN", "wristF", "kneeN", "kneeF", "toeN", "toeF"], pin_from="table", planted_hands="NF", checks=checks, stand=False, turn_feet="",
                skip=("0.7", "0.8"), loop=[("table", 400), ("cat", 900), ("table", 400), ("cow", 900)])

def chest_open(P):
    """Shoulder line tilt: + when the near (N) shoulder is higher (chest turned open toward the near side), degrees."""
    return math.degrees(math.asin(max(-1, min(1, float(P.lat_s() @ Y)))))

def thoracic_rotation():
    ex = dict(grip=OPEN)
    hands, under, knees, toes, arms, level = table_terms()
    support = flat_hand("F", [1, 0, 0]) + [(2, lambda P: (P["wristF"][0] - P["shoulderF"][0]) * 100), (2, lambda P: (P["wristF"][2] - P["shoulderF"][2]) * 100),
                                            (2, lambda P: (P.elbow("F") - 175) / 6)]
    behind = lambda P: P["headC"] - 0.090 * P.ant_t() + 0.035 * P.lat_s()
    hand_head = [(3, lambda P: list((P.p("palmN") - behind(P)) * 100)), (1, lambda P: aim(P, palm(P, "N"), P.ant_t()) / 10)]
    q0 = TABLE_Q(); q0[PI["s_abdN"]] = math.radians(100); q0[PI["elbowN"]] = math.radians(130); q0[PI["s_flexN"]] = math.radians(20)
    start = solve(q0, support + knees + toes + level + flat_spine() + neutral_neck() + hand_head +
                  [(2, lambda P: (P["shoulderN"][1] - P["shoulderF"][1]) * 100)], ex)
    pins = keep(start, ["wristF", "handF", "kneeN", "kneeF", "toeN", "toeF"], 10) + keep_hands(start, "F", w=3) + \
           [(4, lambda P, v=start.pelvis.copy(): list((P.pelvis - v) * 100)), (4, lambda P, v=start.lat_p().copy(): list((P.lat_p() - v) * 100))]
    keep_back = [(3, lambda P: deg_(P, "l_flex") / 3), (3, lambda P: deg_(P, "t_flex") / 3), (2, lambda P: deg_(P, "l_bend") / 3), (2, lambda P: deg_(P, "t_bend") / 3)]
    q = start.q.copy(); q[PI["l_twist"]] = math.radians(-12); q[PI["t_twist"]] = math.radians(-18)
    down = solve(q, pins + keep_back + hand_head + [(2, lambda P: (P.elbow("F") - 175) / 6), (3, lambda P: (chest_open(P) + 20) / 4),
                                                    (2, lambda P: (P["elbowN"][1] - (P["shoulderF"][1] - 0.05)) * 100), (1, lambda P: (deg_(P, "n_turn") + 15) / 6)], ex)
    q = start.q.copy(); q[PI["l_twist"]] = math.radians(12); q[PI["t_twist"]] = math.radians(18)
    up = solve(q, pins + keep_back + hand_head + [(2, lambda P: (P.elbow("F") - 175) / 6), (3, lambda P: (chest_open(P) - 40) / 4),
                                                  (2, lambda P: max(0.0, P["shoulderN"][1] + 0.14 - P["elbowN"][1]) * 100), (1, lambda P: (deg_(P, "n_turn") - 25) / 6)], ex)
    checks = [chk("TH1", "up", "Chest turns open toward the ceiling", chest_open, 25, 60),
              chk("TH2", "up", "Elbow points up to the ceiling", lambda P: P["elbowN"][1] - P["shoulderN"][1], 0.08, 0.3, " H"),
              chk("TH3", "down", "Elbow turns down toward the other arm", lambda P: P["elbowN"][1] - P["shoulderF"][1], -0.2, 0.02, " H"),
              chk("TH4", "all", "Hips stay still and square (turn comes from the upper back)", lambda P: math.degrees(math.asin(min(1, abs(float(P.lat_p() @ Y))))), 0, 6),
              chk("TH5", "all", "Hand behind the head", lambda P: float(np.linalg.norm(P.p("palmN") - behind(P))), 0, 0.035, " H"),
              chk("TH6", "all", "Supporting arm straight, hand under the shoulder", lambda P: P.elbow("F"), 160, 180),
              chk("TH7", "all", "Eyes follow the elbow: head turns with the chest, not past it (neck turn)", lambda P: abs(deg_(P, "n_turn")), 0, 40),
              chk("TH8", "all", "Back not arching or rounding", lambda P: abs(deg_(P, "l_flex")) + abs(deg_(P, "t_flex")), 0, 10),
              chk("P12", "all", "Supporting hand flat on the floor", lambda P: abs(hand_gap(P, "F")), 0, 0.006, " H")]
    return dict(slug="thoracic-rotation", name="Thoracic rotation", camera=lambda: Camera([-1, -0.30, -0.35], dist=3.0), extras=ex, stills=[("start", start), ("down", down), ("up", up)],
                pins=["wristF", "kneeN", "kneeF", "toeN", "toeF"], pin_from="start", planted_hands="F", checks=checks, stand=False, turn_feet="",
                skip=("0.8",), loop=[("down", 700), ("start", 400), ("up", 900), ("start", 400)])

def hip_circles():
    ex = dict(grip=OPEN)
    base = stand_feet(0.26) + [(2, lambda P, s=s: (P.knee(s) - 166) / 5) for s in "NF"] + hands_on_hips() + back_flat_terms(3) + neutral_neck(3) + no_shrug() + \
           [(3, lambda P: P["neck"][0] * 100 * 0.5), (3, lambda P: P["neck"][2] * 100 * 0.5)]
    stills = []
    q = q_from(**dict(STAND_Q, kneeN=12, kneeF=12, s_abdN=40, s_abdF=40, elbowN=100, elbowF=100))
    pins = []
    for nm, d in (("forward", X), ("near side", Z), ("back", -X), ("far side", -Z)):
        P = solve(q, base + pins + [(4, lambda P, d=d: list((P.pelvis * np.array([1, 0, 1]) - 0.055 * d) * 100))], ex); stills.append((nm, P)); q = P.q
        if not pins:
            pins = keep(P, ["heelN", "toeN", "heelF", "toeF"], 10)
    shift = lambda P: float(np.linalg.norm(P.pelvis * np.array([1, 0, 1])))
    checks = [chk("HC1", "all", "Hips move out in a big circle (shift from centre)", shift, 0.035, 0.09, " H"),
              chk("HC2", "all", "Hips move, not the shoulders (shoulders shift less than half as far)", lambda P: float(np.linalg.norm(P["neck"] * np.array([1, 0, 1]))) / max(1e-6, shift(P)), 0, 0.6, "x"),
              chk("HC3", "all", "Knees soft", lambda P: min(P.knee("N"), P.knee("F")), 155, 178),
              chk("HC4", "all", "Feet flat, shoulder-width", lambda P: max(abs(P["heel" + s][1]) + abs(P["toe" + s][1]) for s in "NF"), 0, 0.01, " H"),
              on_hips_chk()]
    return dict(slug="hip-circles", name="Hip circles", camera=FRONT34, extras=ex, stills=stills, pins=["heelN", "toeN", "heelF", "toeF"], pin_from="forward",
                checks=checks, stand=False, loop=[(n, 350) for n, _ in stills])

def leg_swings():
    """Side-on to a wall (far side), far hand on it; the near leg swings forward and back."""
    WZ = -0.36
    wall = dict(c=np.array([0.0, 0.70, WZ - 0.02]), ax=np.diag([0.55, 0.70, 0.02]), color="#E9CF9C")
    ex = dict(grip=OPEN, boxes=[wall])
    stand = flat("F", 0, 3) + [(2, lambda P: (P.knee("F") - 175) / 5), (2, lambda P: max(0.0, F.foot_turn(P, "F") - 10) / 4)]
    hand = [(3, lambda P: (P.p("palmF")[2] - (WZ + 0.012)) * 100), (2, lambda P: (P.p("palmF")[1] - P["shoulderF"][1] + 0.05) * 100),
            (2, lambda P: (P["wristF"][0] - P["shoulderF"][0] - 0.05) * 100), (2, lambda P: aim(P, palm(P, "F"), -Z) / 10)]
    body = tall(3) + FACE + [(3, lambda P: (com_w(P, NO_LOAD)[0] - (P["heelF"][0] + P["toeF"][0]) / 2) * 100),
                             (2, lambda P: (com_w(P, NO_LOAD)[2] - P["ankleF"][2]) * 100)] + \
           [(1, lambda P: (P.elbow("N") - 165) / 6), (1, lambda P: from_down(P["wristN"] - P["shoulderN"]) / 6)]
    swing = lambda deg, knee: [(3, lambda P: (thigh_fwd(P) - deg) / 4), (2, lambda P: (P.knee("N") - knee) / 5), (2, lambda P: max(0.0, 0.03 - low(side_spheres(P, "N", "foot"))) * 100),
                               (1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.16) * 100)]
    q0 = q_from(**dict(STAND_Q, h_flexN=40, s_abdF=60, s_flexF=30, elbowF=40, pz=0.02))
    fwd = solve(q0, stand + hand + body + swing(50, 172), ex)
    pins = keep(fwd, ["heelF", "toeF"], 8)
    back = solve(fwd.q, pins + hand + body + swing(-20, 165), ex)
    middle = solve((fwd.q + back.q) / 2, pins + hand + body + swing(15, 170), ex)
    checks = [chk("LS1", "forward", "Leg swings forward", thigh_fwd, 35, 70),
              chk("LS2", "back", "Leg swings back behind the body", lambda P: -thigh_fwd(P), 10, 30),
              chk("LS3", "all", "Swinging leg loose and long, knee soft", lambda P: P.knee("N"), 150, 180),
              chk("LS4", "all", "Standing tall", lean, 0, 8),
              chk("LS5", "all", "Standing leg straight, foot flat", lambda P: P.knee("F"), 165, 180),
              chk("LS6", "all", "Hand resting on the wall", lambda P: abs(P.p("palmF")[2] - (WZ + 0.012)), 0, 0.01, " H"),
              chk("LS7", "all", "Swinging foot clear of the floor", lambda P: low(side_spheres(P, "N", "foot")), 0.015, 0.4, " H"),
              chk("LS8", "all", "Balanced over the standing foot", lambda P: abs(com_w(P, NO_LOAD)[0] - (P["heelF"][0] + P["toeF"][0]) / 2), 0, 0.05, " H")]
    return dict(slug="leg-swings", name="Leg swings", camera=TRUE_SIDE, extras=ex, stills=[("forward", fwd), ("middle", middle), ("back", back)],
                pins=["heelF", "toeF"], pin_from="forward", checks=checks, stand=False, turn_feet="F",
                loop=[("forward", 400), ("middle", 250), ("back", 400), ("middle", 250)])

def thigh_fwd(P, s="N"):
    """Thigh angle from hanging straight down, + forward (degrees)."""
    v = unit(P["knee" + s] - P["hip" + s])
    return math.degrees(math.atan2(float(v[0]), -float(v[1])))

def half_kneel_terms(front_knee=90):
    """Near (N) foot flat in front, far (F) knee on the floor behind, toes tucked; hips square."""
    return flat("N", 0, 3) + [(3, lambda P: low([(P["kneeF"], 0.037)]) * 100), (2, lambda P: y_("toeF", 0.0)[1](P)),
                             (2, lambda P: (P["ankleN"][2] - P["kneeF"][2] - 0.16) * 100), (1, lambda P: P.pelvis[2] * 100),
                             (2, lambda P: max(0.0, F.foot_turn(P, "N") - 8) / 4), (1, lambda P: (deg_(P, "dorsiF") - 0) / 6)] + FACE

def ankle_rocks():
    ex = dict(grip=OPEN)
    on_knee = [(3, lambda P: list((P.p("palmN") - (P["kneeN"] + 0.05 * Y + 0.035 * Z)) * 100)), (3, lambda P: list((P.p("palmF") - (P["kneeN"] + 0.05 * Y - 0.035 * Z + 0.01 * X)) * 100))] + \
              [(1, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"]
    body = half_kneel_terms() + tall(3) + on_knee + [(3, lambda P: (P["kneeN"][2] - P["ankleN"][2]) * 100)]
    q0 = q_from(py=0.40, h_flexN=90, kneeN=90, h_flexF=-10, kneeF=90, dorsiF=0, s_flexN=40, s_flexF=40, elbowN=60, elbowF=60)
    back = solve(q0, body + [(3, lambda P: (deg_(P, "dorsiN") - 8) / 4)], ex)
    pins = keep(back, ["heelN", "toeN", "kneeF", "toeF"], 20)
    fwd = solve(back.q, pins + body + [(6, lambda P: (deg_(P, "dorsiN") - 33) / 4)], ex)
    checks = [chk("AK1", "all", "Front heel stays down", lambda P: abs(P["heelN"][1]), 0, 0.006, " H"),
              chk("AK2", "forward", "Front knee rocks forward over the toes (ankle bend)", lambda P: deg_(P, "dorsiN"), 20, 40),
              chk("AK2b", "forward", "Knee travels out past the toes", lambda P: P["kneeN"][0] - P["toeN"][0], -0.03, 0.1, " H"),
              chk("AK3", "back", "Rocks back to an upright shin", lambda P: deg_(P, "dorsiN"), 0, 15),
              chk("AK4", "all", "Torso tall", lean, 0, 18),
              chk("AK5", "all", "Back knee on the floor", lambda P: abs(low([(P["kneeF"], 0.037)])), 0, 0.008, " H"),
              chk("AK6", "all", "Front knee points over the toes, not in or out", lambda P: abs(P["kneeN"][2] - P["ankleN"][2]), 0, 0.04, " H")]
    return dict(slug="ankle-rocks", name="Ankle rocks", camera=TRUE_SIDE, extras=ex, stills=[("back", back), ("forward", fwd)],
                pins=["heelN", "toeN", "kneeF"], pin_from="back", checks=checks, stand=False, turn_feet="N", loop=[("back", 600), ("forward", 800)])

def worlds_greatest():
    """Long lunge, near (N) foot forward; both hands on the floor inside the front foot; drop the near elbow, then turn open and reach up."""
    ex = dict(grip=OPEN)
    legs = flat("N", 0, 3) + [y_("toeF", 0.0, 3), (2, lambda P: (P["heelF"][1] - 0.06) * 100), (3, lambda P: (P.knee("F") - 172) / 4),
                              (3, lambda P: shin_lean(P, "N") / 3), (2, lambda P: (P["ankleN"][2] - 0.12) * 100), (2, lambda P: (P["ankleF"][2] + 0.10) * 100),
                              (2, lambda P: max(0.0, F.foot_turn(P, "N") - 10) / 4), (2, lambda P: max(0.0, F.foot_turn(P, "F") - 15) / 4),
                              (2, lambda P: (P["toeN"][0] - P["toeF"][0] - 0.95) * 100)]
    in_front = lambda P: P["toeN"][0] - 0.08
    handF = flat_hand("F", [1, 0, 0]) + [(3, lambda P: (P["wristF"][0] - in_front(P)) * 100), (3, lambda P: (P["wristF"][2] + 0.17) * 100), (2, lambda P: (P.elbow("F") - 172) / 6)]
    handN = flat_hand("N", [1, 0, 0]) + [(3, lambda P: (P["wristN"][0] - in_front(P)) * 100), (3, lambda P: (P["wristN"][2] + 0.01) * 100), (2, lambda P: (P.elbow("N") - 172) / 6)]
    spine = [(3, lambda P: deg_(P, "l_flex") / 3), (3, lambda P: deg_(P, "t_flex") / 3), (2, lambda P: deg_(P, "l_bend") / 3), (2, lambda P: deg_(P, "t_bend") / 3)] + \
            [(2, lambda P: deg_(P, "n_flex") / 3), (2, lambda P: deg_(P, "n_bend") / 3)]
    q0 = qr((0.3, -0.95, 0), (0.95, 0.3, 0), px=0.0, py=0.42, h_flexN=125, kneeN=110, h_flexF=-15, kneeF=10, dorsiN=20, s_flexN=75, s_flexF=75, pronN=160, pronF=160)
    hands = solve(q0, legs + handF + handN + spine + [(2, lambda P: (P["shoulderN"][1] - P["shoulderF"][1]) * 100)], ex)
    pins = keep(hands, ["heelN", "toeN", "toeF", "wristF", "handF"], 10) + keep_hands(hands, "F", w=3) + [(4, lambda P, v=hands.pelvis.copy(): list((P.pelvis - v) * 100))]
    support = [(2, lambda P: (P.elbow("F") - 172) / 6), (4, lambda P: (P.knee("F") - 172) / 4)] + spine + [(5, lambda P: deg_(P, "t_flex") / 3), (5, lambda P: deg_(P, "t_bend") / 3)]
    elbow = solve(hands.q, pins + support + [(3, lambda P: (P["elbowN"][1] - 0.10) * 100), (2, lambda P: (P["elbowN"][0] - (P["toeN"][0] - 0.12)) * 100),
                                             (2, lambda P: (P["elbowN"][2] - 0.0) * 100), (1, lambda P: (P.elbow("N") - 70) / 8)], ex)
    q = hands.q.copy(); q[PI["l_twist"]] = math.radians(14); q[PI["t_twist"]] = math.radians(19); q[PI["s_abdN"]] = math.radians(90)
    reach = solve(q, pins + support + [(3, lambda P: (chest_open(P) - 45) / 4), (3, lambda P: (P.elbow("N") - 175) / 5),
                                       (3, lambda P: list((unit(P["wristN"] - P["shoulderN"]) - Y) * 30)), (1, lambda P: (deg_(P, "n_turn") - 20) / 6)], ex)
    checks = [chk("WG1", "all", "Back leg straight", lambda P: P.knee("F"), 160, 180),
              chk("WG2", "all", "Front foot flat, shin about upright", lambda P: abs(shin_lean(P, "N")), 0, 15),
              chk("WG3", "hands", "Both hands on the floor inside the front foot", lambda P: max(abs(hand_gap(P, s)) for s in "NF"), 0, 0.008, " H"),
              chk("WG3b", "hands", "Hands inside the front foot", lambda P: P["ankleN"][2] - P["wristN"][2], 0.04, 0.3, " H"),
              chk("WG4", "elbow", "Inside elbow drops toward the floor by the front foot", lambda P: P["elbowN"][1], 0.03, 0.16, " H"),
              chk("WG5", "reach", "Chest turns open, arm reaches to the ceiling", chest_open, 30, 70),
              chk("WG5b", "reach", "Reaching arm straight up", lambda P: math.degrees(math.acos(max(-1, min(1, float(unit(P["wristN"] - P["shoulderN"]) @ Y))))), 0, 20),
              chk("WG6", "all", "Supporting hand stays flat on the floor", lambda P: abs(hand_gap(P, "F")), 0, 0.006, " H"),
              chk("WG7", "all", "Long lunge (feet apart, front-back)", lambda P: P["toeN"][0] - P["toeF"][0], 0.8, 1.1, " H")]
    return dict(slug="world-s-greatest-stretch", name="World's greatest stretch", camera=FRONT_HI, extras=ex,
                stills=[("hands", hands), ("elbow", elbow), ("reach", reach)], pins=["heelN", "toeN", "toeF", "wristF"], pin_from="hands",
                planted_hands="F", checks=checks, stand=False, turn_feet="", skip=("0.8",), loop=[("hands", 600), ("elbow", 900), ("hands", 400), ("reach", 1100)])

# ---------------- cool-down ----------------
def hamstring_stretch():
    """Sitting, near (N) leg straight, far (F) foot against the near inner thigh; lean forward from the hips."""
    ex = dict(grip=OPEN)
    sit = [(7, lambda P: torso_low(P, -0.06, 0.04) * 100)] + [(3, lambda P: low(side_spheres(P, "N", "sh") + side_spheres(P, "N", "foot")[:1]) * 100),
                                                              (3, lambda P: (P.knee("N") - 176) / 4), (2, lambda P: (deg_(P, "dorsiN") - 5) / 6),
                                                              (2, lambda P: (P["ankleN"][2] - P["hipN"][2]) * 100)]
    foot = [(3, lambda P: list((P["ankleF"] - inner_thigh(P)) * np.array([100, 60, 100]))),
            (2, lambda P: (P.knee("F") - 45) / 6), (2, lambda P: max(0.0, 0.02 - low(side_spheres(P, "F", "th") + side_spheres(P, "F", "sh"))) * 100),
            (2, lambda P: (low(side_spheres(P, "F", "sh")) - 0.01) * 100)]
    hips_sq = [(3, lambda P: float(P.lat_p() @ X) * 100), (2, lambda P: float(P.lat_p() @ Y) * 100), (2, lambda P: float(P.lat_s() @ X) * 100)]
    body = sit + foot + hips_sq + flat_spine(6) + neutral_neck(3) + no_shrug()
    hands_on = lambda frac: [(2, lambda P, s=s: list((P["wrist" + s] - (P["hipN"] + frac * (P["ankleN"] - P["hipN"]) + 0.06 * Y + (0.03 if s == "N" else -0.03) * Z)) * 100)) for s in "NF"]
    q0 = q_from(py=0.12, h_flexN=90, h_flexF=90, h_abdF=45, h_rotF=40, kneeF=130, s_flexN=50, s_flexF=50)
    tall_ = solve(q0, body + [(3, lambda P: (lean_fwd(P) - 5) / 4)] + hands_on(0.45), ex)
    pins = keep(tall_, ["heelN", "ankleN", "toeF"], 8)
    stretch = solve(tall_.q, pins + body + [(5, lambda P: (lean_fwd(P) - 32) / 4)] + hands_on(0.75), ex)
    checks = [chk("HM1", "stretch", "Leaning forward over the straight leg from the hips", lean_fwd, 22, 50),
              chk("HM2", "all", "Back long, not rounded (lower vs upper back)", lambda P: abs(spine_bend_total(P)), 0, 8),
              chk("HM3", "all", "Front leg straight", lambda P: P.knee("N"), 168, 180),
              chk("HM4", "all", "Other foot against the inner thigh", lambda P: float(np.linalg.norm((P["ankleF"] - inner_thigh(P)) * np.array([1, 0.6, 1]))), 0, 0.06, " H"),
              chk("HM5", "all", "Sitting on the floor", lambda P: abs(torso_low(P, -0.06, 0.04)), 0, 0.02, " H"),
              chk("HM6", "stretch", "Hands reach along the shin", lambda P: max(float(np.linalg.norm(P["wrist" + s] - (P["hipN"] + 0.75 * (P["ankleN"] - P["hipN"]) + 0.06 * Y))) for s in "NF"), 0, 0.08, " H")]
    return dict(slug="hamstring-stretch", name="Hamstring stretch", camera=SIDE_HI, extras=ex, stills=[("tall", tall_), ("stretch", stretch)],
                pins=["heelN", "toeF"], pin_from="tall", checks=checks, stand=False, turn_feet="", loop=[("tall", 600), ("stretch", 2200)])

def inner_thigh(P):
    """On the inner side of the near thigh, a third of the way from hip to knee (where the other foot's sole rests)."""
    return P["hipN"] + 0.40 * (P["kneeN"] - P["hipN"]) - 0.075 * Z

def foot_grip(P):
    """Front of the ankle where the hand holds it (between the ankle and the top of the foot)."""
    return P["ankleN"] + 0.35 * (P["toeN"] - P["ankleN"]) + 0.02 * P.foot_up("N")

def quad_stretch():
    WZ = -0.36
    wall = dict(c=np.array([0.0, 0.70, WZ - 0.02]), ax=np.diag([0.55, 0.70, 0.02]), color="#E9CF9C")
    ex = dict(grip={"N": "fist", "F": "open"}, boxes=[wall])
    hand = [(3, lambda P: (P.p("palmF")[2] - (WZ + 0.012)) * 100), (2, lambda P: (P.p("palmF")[1] - P["shoulderF"][1] + 0.05) * 100),
            (2, lambda P: (P["wristF"][0] - P["shoulderF"][0] - 0.05) * 100), (2, lambda P: aim(P, palm(P, "F"), -Z) / 10)]
    stand = flat("F", 0, 3) + [(2, lambda P: (P.knee("F") - 175) / 5), (2, lambda P: max(0.0, F.foot_turn(P, "F") - 10) / 4)]
    body = tall(3) + FACE + hand + [(3, lambda P: (com_w(P, NO_LOAD)[0] - (P["heelF"][0] + P["toeF"][0]) / 2) * 100), (2, lambda P: (com_w(P, NO_LOAD)[2] - P["ankleF"][2]) * 100)]
    q0 = q_from(**dict(STAND_Q, s_abdF=60, s_flexF=30, elbowF=40))
    start = solve(q0, stand + flat("N", 0, 3) + body + [(2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.16) * 100), (1, lambda P: (P.elbow("N") - 170) / 6),
                                                        (1, lambda P: from_down(P["wristN"] - P["shoulderN"]) / 6)], ex)
    pins = keep(start, ["heelF", "toeF"], 8)
    grab = [(5, lambda P: list((dumbbell(P, "N")[0] - foot_grip(P)) * 100)), (5, lambda P: (P.knee("N") - 40) / 4),
            (3, lambda P: thigh_fwd(P) / 3), (2, lambda P: (P["kneeN"][2] - P["kneeF"][2] - 0.13) * 100),
            (5, lambda P: (P["ankleN"][2] - P["kneeN"][2]) * 100), (3, lambda P: max(0.0, -deg_(P, "l_flex")) / 2), (2, lambda P: (deg_(P, "dorsiN") + 30) / 6)]
    q = start.q.copy(); q[PI["kneeN"]] = math.radians(140); q[PI["h_flexN"]] = math.radians(5); q[PI["s_flexN"]] = math.radians(-45); q[PI["elbowN"]] = math.radians(10)
    soft_body = [t for t in body if t not in tall(3)] + [(3, lambda P: max(0.0, lean(P) - 8) / 3), (2, lambda P: side_tilt(P) / 3)] + back_flat_terms(3) + neutral_neck(3)
    stretch = solve(q, pins + soft_body + grab, ex)
    checks = [chk("QS1", "stretch", "Heel pulled up toward the bottom (knee bend)", lambda P: P.knee("N"), 30, 60),
              chk("QS1b", "stretch", "Foot stays behind the knee, not swinging out to the side", lambda P: abs(P["ankleN"][2] - P["kneeN"][2]), 0, 0.04, " H"),
              chk("QS2", "stretch", "Knees close together: bent thigh points straight down", lambda P: abs(thigh_fwd(P)), 0, 12),
              chk("QS3", "stretch", "Hand holding the ankle", lambda P: float(np.linalg.norm(dumbbell(P, "N")[0] - foot_grip(P))), 0, 0.03, " H"),
              chk("QS4", "all", "Standing tall, lower back not arched", lambda P: max(lean(P), max(0.0, -deg_(P, "l_flex"))), 0, 10),
              chk("QS5", "all", "Standing leg straight, foot flat", lambda P: P.knee("F"), 165, 180),
              chk("QS6", "all", "Hand on the wall", lambda P: abs(P.p("palmF")[2] - (WZ + 0.012)), 0, 0.01, " H"),
              chk("QS7", "stretch", "Balanced over the standing foot", lambda P: abs(com_w(P, NO_LOAD)[0] - (P["heelF"][0] + P["toeF"][0]) / 2), 0, 0.05, " H")]
    return dict(slug="quad-stretch", name="Quad stretch", camera=TRUE_SIDE, extras=ex, stills=[("start", start), ("stretch", stretch)],
                pins=["heelF", "toeF"], pin_from="start", checks=checks, stand=False, turn_feet="F", loop=[("start", 600), ("stretch", 2200)])

def hip_flexor_stretch():
    ex = dict(grip=OPEN)
    body = half_kneel_terms() + upright(3) + neutral_neck(3) + no_shrug() + hands_on_hips() + \
           [(3, lambda P: max(0.0, -deg_(P, "l_flex")) / 2), (3, lambda P: deg_(P, "t_flex") / 3), (2, lambda P: deg_(P, "l_bend") / 3)]
    q0 = q_from(py=0.40, h_flexN=90, kneeN=90, h_flexF=-5, kneeF=90, s_abdN=40, s_abdF=40, elbowN=100, elbowF=100)
    start = solve(q0, body + [(3, lambda P: shin_lean(P, "N") / 3), (2, lambda P: (thigh_fwd(P, "F") + 2) / 4)], ex)
    pins = keep(start, ["heelN", "toeN", "kneeF", "toeF"], 10)
    stretch = solve(start.q, pins + body + [(3, lambda P: (thigh_fwd(P, "F") + 20) / 4), (2, lambda P: (deg_(P, "l_flex") - 5) / 4)], ex)
    checks = [chk("HF1", "all", "Torso tall", lean, 0, 10),
              chk("HF2", "all", "Hips tucked under, lower back not arched", lambda P: -deg_(P, "l_flex"), -15, 3),
              chk("HF3", "stretch", "Hips shift forward a little: back thigh angled behind (stretch at the front of the hip)", lambda P: -thigh_fwd(P, "F"), 12, 30),
              chk("HF4", "all", "Front foot flat, knee above the ankle or a little ahead", lambda P: shin_lean(P, "N"), -5, 20),
              chk("HF5", "all", "Back knee on the floor", lambda P: abs(low([(P["kneeF"], 0.037)])), 0, 0.008, " H"),
              on_hips_chk()]
    return dict(slug="hip-flexor-stretch", name="Hip flexor stretch", camera=TRUE_SIDE, extras=ex, stills=[("start", start), ("stretch", stretch)],
                pins=["heelN", "toeN", "kneeF"], pin_from="start", checks=checks, stand=False, turn_feet="N", loop=[("start", 600), ("stretch", 2200)])

def figure_four():
    """Face up, head toward -x; near (N) ankle crossed over the far (F) knee; pull the far thigh toward the chest."""
    ex = dict(grip=OPEN)
    floor_back = [(4, lambda P: torso_low(P, 0.0, 0.33) * 100), (3, lambda P: low([(P["headC"], 0.064)]) * 100)]
    spine = flat_spine(3) + [(1, lambda P: deg_(P, "n_flex") / 3), (3, lambda P: deg_(P, "n_turn") / 3), (3, lambda P: deg_(P, "n_bend") / 3)] + \
            [(4, lambda P: float(P.lat_p() @ X) * 100), (4, lambda P: float(P.lat_p() @ Y) * 100), (3, lambda P: float(P.lat_s() @ Y) * 100), (2, lambda P: P.pelvis[2] * 100)]
    cross = [(4, lambda P: list((P["ankleN"] - rest_point(P)) * 100)), (3, lambda P: max(0.0, P["toeN"][2] - (P["kneeF"][2] - 0.07)) * 100),
             (2, lambda P: (P.knee("N") - 95) / 6), (2, lambda P: (P["kneeN"][2] - P["hipN"][2] - 0.18) * 100)] + leg_clear()
    q0 = qr((0, 1, 0), (-1, 0, 0), py=0.11, h_flexN=90, h_flexF=60, kneeN=90, kneeF=100, h_abdN=40, h_rotN=40)
    setup = solve(q0, floor_back + spine + cross + flat("F", 0, 3) + [(2, lambda P: (P.knee("F") - 95) / 6)] +
                  [(2, lambda P, s=s: low(side_spheres(P, s, "hand")) * 100) for s in "NF"] + [(1, lambda P, s=s: (P.elbow(s) - 170) / 6) for s in "NF"], ex)
    behind = lambda P, s: P["hipF"] + 0.78 * (P["kneeF"] - P["hipF"]) - 0.06 * unit(np.cross(P["kneeF"] - P["hipF"], Z)) * 0 + (0.05 if s == "N" else -0.05) * Z - 0.05 * Y
    hold = [(3, lambda P, s=s: list((P.p("palm" + s) - behind(P, s)) * 100)) for s in "NF"]
    hold_on = [(8, lambda P: list((P["ankleN"] - rest_point(P)) * 100))]
    q = setup.q.copy()
    for t, h in ((0.5, None), (1.0, hold)):            # lift the bottom leg in two steps, the crossed ankle riding on the thigh
        P = solve(q, floor_back + spine + cross + hold_on + (h or []) + [(3, lambda P, t=t: (thigh_up(P, "F") - (60 - 28 * t)) / 4), (2, lambda P: (P.knee("F") - 95) / 6),
                                                                      (2, lambda P: max(0.0, 0.05 - low(side_spheres(P, "F", "foot"))) * 100)], ex); q = P.q
    stretch = P
    checks = [chk("FF1", "all", "Ankle resting on top of the other thigh, just above the knee", lambda P: float(np.linalg.norm(P["ankleN"] - rest_point(P))), 0, 0.03, " H"),
              chk("FF1b", "all", "Crossed foot never goes through the other leg", leg_pen, 0, 0.004, " H"),
              chk("FF1c", "all", "Crossed foot hangs past the outside of the other thigh", lambda P: P["kneeF"][2] - P["toeN"][2], 0.05, 0.3, " H"),
              chk("FF2", "all", "Top knee points out to the side", lambda P: P["kneeN"][2] - P["hipN"][2], 0.10, 0.35, " H"),
              chk("FF3", "stretch", "Bottom leg pulled toward the chest (thigh from vertical)", lambda P: thigh_up(P, "F"), 10, 45),
              chk("FF4", "stretch", "Hands holding behind the bottom thigh", lambda P: max(float(np.linalg.norm(P.p("palm" + s) - behind(P, s))) for s in "NF"), 0, 0.05, " H"),
              chk("FF5", "all", "Head and shoulders stay on the floor", lambda P: max(abs(low([(P["headC"], 0.064)])), abs(torso_low(P, 0.25, 0.33))), 0, 0.015, " H"),
              chk("FF6", "setup", "Starts with the bottom foot flat on the floor", lambda P: max(abs(P["heelF"][1]), abs(P["toeF"][1])), 0, 0.008, " H")]
    return dict(slug="figure-four-glute-stretch", name="Figure-four glute stretch", camera=SIDE_HI, extras=ex, stills=[("setup", setup), ("stretch", stretch)],
                pins=[], pin_from="setup", checks=checks, stand=False, turn_feet="", skip=("0.8",), loop=[("setup", 700), ("stretch", 2200)])

def ant_thigh(P):
    """Front surface direction of the far thigh (away from the bent shin, square to the thigh)."""
    t = unit(P["hipF"] - P["kneeF"]); sh = P["ankleF"] - P["kneeF"]
    return -unit(sh - (sh @ t) * t)

def rest_point(P):
    """Where the crossed ankle rests: on the front of the far thigh, just above the knee."""
    return P["kneeF"] + 0.07 * unit(P["hipF"] - P["kneeF"]) + 0.075 * ant_thigh(P)

def _leg_pairs(P):
    a = side_spheres(P, "N", "sh") + side_spheres(P, "N", "foot")
    b = side_spheres(P, "F", "th") + side_spheres(P, "F", "sh")
    return [(ca, ra, cb, rb) for ca, ra in a for cb, rb in b]

def leg_pen(P):
    return max(0.0, max(ra + rb - float(np.linalg.norm(ca - cb)) for ca, ra, cb, rb in _leg_pairs(P)))

def leg_clear(w=30):
    return [(w, lambda P: [max(0.0, ra + rb - float(np.linalg.norm(ca - cb)) - 0.001) * 100 for ca, ra, cb, rb in _leg_pairs(P)])]

def thigh_up(P, s): return math.degrees(math.acos(max(-1, min(1, float(unit(P["knee" + s] - P["hip" + s]) @ Y)))))

def calf_stretch():
    WALL = 0.42
    ex = dict(grip=OPEN, boxes=[wall_at(WALL)])
    feet = flat("N", 0, 3) + flat("F", 0, 3) + [(2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.18) * 100), (1, lambda P: P.pelvis[2] * 100)] + toes_fwd(3) + \
           [(2, lambda P: (P["heelN"][0] - P["heelF"][0] - 0.42) * 100)]
    common = feet + back_flat_terms(3) + neutral_neck(3) + no_shrug() + hands_on_wall(WALL, drop=0.03) + FACE + [(3, lambda P: (P.knee("F") - 177) / 4),
             (5, lambda P: (ang3(P["ankleF"], P["hipF"], P["neck"]) - 178) / 4), (3, lambda P: F.foot_turn(P, "F") / 3)]
    q0 = q_from(**dict(STAND_Q, px=0.05, h_flexN=25, kneeN=25, h_flexF=-15, s_flexN=80, s_flexF=80, elbowN=30, elbowF=30, pronN=90, pronF=90))
    start = solve(q0, common + [(2, lambda P: (P.knee("N") - 160) / 5), (2, lambda P: (body_tilt(P) - 8) / 4)], ex)
    pins = keep(start, ["heelN", "toeN", "heelF", "toeF"], 10)
    lean_in = solve(start.q, pins + common + [(2, lambda P: (P.knee("N") - 125) / 5), (3, lambda P: (body_tilt(P) - 24) / 4)], ex)
    checks = [chk("CS1", "all", "Back heel down", lambda P: abs(P["heelF"][1]), 0, 0.006, " H"),
              chk("CS2", "all", "Back leg straight", lambda P: P.knee("F"), 168, 180),
              chk("CS3", "all", "Back toes point forward", lambda P: F.foot_turn(P, "F"), 0, 10),
              chk("CS4", "lean", "Leaning into the wall in one line from the back heel to the head", lambda P: ang3(P["ankleF"], P["hipF"], P["neck"]), 165, 180),
              chk("CS5", "lean", "Body leans in (stretch in the back calf)", body_tilt, 15, 35),
              chk("CS6", "lean", "Front knee bent", lambda P: P.knee("N"), 100, 150),
              on_wall_chk(WALL, cid="CS7")]
    return dict(slug="calf-stretch", name="Calf stretch", camera=TRUE_SIDE, extras=ex, stills=[("start", start), ("lean", lean_in)],
                pins=["heelN", "toeN", "heelF", "toeF"], pin_from="start", checks=checks, stand=False, loop=[("start", 600), ("lean", 2200)])

def body_tilt(P):
    """Line from the back ankle to the neck, from vertical (degrees, + leaning forward)."""
    v = unit(P["neck"] - P["ankleF"])
    return math.degrees(math.atan2(float(v[0]), float(v[1])))

def doorway_chest():
    """Far (F) forearm upright on a door frame at shoulder height; step forward and turn the body away (toward the near side)."""
    FX, FZ = 0.02, -0.30
    frame = dict(c=np.array([FX + 0.04, 0.95, FZ - 0.03]), ax=np.diag([0.04, 0.95, 0.06]), color="#D9C29A")
    ex = dict(grip={"N": "open", "F": "open"}, boxes=[frame])
    arm = [(3, lambda P: (P["elbowF"][0] - (FX - 0.03)) * 100), (3, lambda P: (P["wristF"][0] - (FX - 0.025)) * 100),
           (3, lambda P: (P["elbowF"][2] - FZ) * 100), (2, lambda P: (P["wristF"][2] - FZ) * 100),
           (3, lambda P: (P["elbowF"][1] - P["shoulderF"][1]) * 100), (2, lambda P: (P["wristF"][1] - P["elbowF"][1] - 0.14) * 100),
           (2, lambda P: aim(P, palm(P, "F"), X) / 10)]
    feet = flat("N", 0, 3) + flat("F", 0, 3) + [(2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.18) * 100), (2, lambda P: (P["toeN"][0] - P["toeF"][0] - 0.30) * 100)] + toes_fwd(2)
    free = [(1, lambda P: (P.elbow("N") - 165) / 6), (1, lambda P: from_down(P["wristN"] - P["shoulderN"]) / 6)]
    body = feet + back_flat_terms(3) + neutral_neck(3) + no_shrug(4) + arm + free + upright(2)
    q0 = q_from(**dict(STAND_Q, px=-0.08, pz=0.05, s_abdF=90, elbowF=90, s_rotF=-60, h_flexN=15, h_flexF=-10))
    start = solve(q0, body + [(3, lambda P: float(P.lat_s() @ X) * 100), (3, lambda P: (P["shoulderF"][0] - P["elbowF"][0]) * 100)], ex)
    pins = keep(start, ["heelN", "toeN", "heelF", "toeF", "elbowF", "wristF"], 10)
    stretch = solve(start.q, pins + body + [(3, lambda P: (turn_away(P) - 20) / 4), (3, lambda P: (P["shoulderF"][0] - P["elbowF"][0] - 0.08) * 100)], ex)
    checks = [chk("DC1", "all", "Elbow at shoulder height", lambda P: abs(P["elbowF"][1] - P["shoulderF"][1]), 0, 0.04, " H"),
              chk("DC2", "all", "Forearm upright against the frame", lambda P: math.degrees(math.acos(max(-1, min(1, float(unit(P["wristF"] - P["elbowF"]) @ Y))))), 0, 15),
              chk("DC3", "stretch", "Chest steps forward past the frame (shoulder ahead of the elbow)", lambda P: P["shoulderF"][0] - P["elbowF"][0], 0.04, 0.14, " H"),
              chk("DC4", "stretch", "Body turned away from the arm", turn_away, 10, 35),
              chk("DC5", "all", "Shoulder down, not shrugged", lambda P: P.q[PI["elev"]], -0.01, 0.005, " H"),
              chk("DC6", "all", "Standing tall", lean, 0, 10)]
    return dict(slug="doorway-chest-stretch", name="Doorway chest stretch", camera=lambda: Camera([-1, -0.22, -0.40], dist=3.1), extras=ex,
                stills=[("start", start), ("stretch", stretch)], pins=["heelN", "toeN", "heelF", "toeF"], pin_from="start", checks=checks, stand=False,
                loop=[("start", 600), ("stretch", 2200)])

def turn_away(P):
    """Chest turned toward the near side, away from the far arm (degrees)."""
    a = P.lat_s() * np.array([1, 0, 1])
    return math.degrees(math.atan2(float(a[0]), float(a[2])))

def lat_stretch():
    TT = 0.42
    top = slab(0.0, 0.60, TT - 0.03, TT, -0.45, 0.45, WOOD)
    legs = [slab(x - 0.015, x + 0.015, 0.0, TT - 0.03, -0.435, -0.405, WOOD_DK) for x in (0.03, 0.57)]
    ex = dict(grip=FIST2, boxes=[top] + legs)
    g = lambda s: np.array([0.012, TT - 0.015, 0.14 if s == "N" else -0.14])
    grip = [(8, lambda P, s=s: list((dumbbell(P, s)[0] - g(s)) * 100)) for s in "NF"] + [(3, lambda P, s=s: (1 - abs(float(hax(P, s) @ Z))) * 30) for s in "NF"] + \
           [(2, lambda P, s=s: (P.elbow(s) - 176) / 5) for s in "NF"] + [(2, lambda P, s=s: (deg_(P, "pron" + s) - 165) / 8) for s in "NF"]
    feet = flat("N", 0, 3) + flat("F", 0, 3) + SIDE_BY_SIDE + toes_fwd(2) + [(2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.20) * 100), (1, lambda P: P.pelvis[2] * 100)]
    body = grip + feet + back_flat_terms(4) + neutral_neck(3) + FACE
    q0 = q_from(**dict(STAND_Q, px=-0.35, s_flexN=70, s_flexF=70, pronN=160, pronF=160, h_flexN=20, h_flexF=20))
    start = solve(q0, body + [(2, lambda P: (lean(P) - 20) / 4)] + [(1, lambda P, s=s: (P.knee(s) - 172) / 5) for s in "NF"], ex)
    q = start.q.copy(); q[PI["px"]] -= 0.25
    for s in "NF":
        q[PI["h_flex" + s]] = math.radians(85); q[PI["s_flex" + s]] = math.radians(160)
    stretch = solve(q, body + [(3, lambda P: (lean(P) - 85) / 4), (2, lambda P: (arm_torso_s(P) - 165) / 5)] + [(2, lambda P, s=s: (P.knee(s) - 162) / 5) for s in "NF"] +
                    [(2, lambda P: (P["heelN"][0] - P.pelvis[0] + 0.0) * 100 * 0 + max(0.0, P.pelvis[0] - P["heelN"][0] + 0.02) * 100)], ex)
    checks = [chk("LT1", "all", "Arms straight, hands holding the table edge", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              chk("LT1b", "all", "Hands on the table edge", lambda P: max(float(np.linalg.norm(dumbbell(P, s)[0] - g(s))) for s in "NF"), 0, 0.015, " H"),
              chk("LT2", "stretch", "Arms in line with the back (reaching through the arms)", arm_torso_s, 150, 180),
              chk("LT3", "stretch", "Hips sit back, chest sinks toward the floor (torso from vertical)", lean, 70, 100),
              chk("LT4", "all", "Back flat, not rounded (lower vs upper back)", lambda P: P.spine_bend(), 0, 6),
              chk("LT5", "stretch", "Hips back over or behind the heels", lambda P: P["heelN"][0] - P.pelvis[0], -0.02, 0.3, " H"),
              chk("LT6", "stretch", "Knees soft", lambda P: min(P.knee("N"), P.knee("F")), 145, 178)]
    return dict(slug="lat-stretch", name="Lat stretch", camera=SIDE_HI, extras=ex, stills=[("start", start), ("stretch", stretch)],
                pins=[], pin_from="start", checks=checks, stand=False, loop=[("start", 600), ("stretch", 2200)])

def arm_torso_s(P):
    return float(np.mean([math.degrees(math.acos(max(-1, min(1, float(unit(P["elbow" + s] - P["shoulder" + s]) @ P.up_t()))))) for s in "NF"])) * -1 + 180

def childs_pose():
    """Kneeling, knees apart and big toes together, sitting back on the heels; then fold forward, arms long on the floor, forehead down."""
    ex = dict(grip=OPEN)
    KX, KZ = 0.20, 0.15
    legs = [(4, lambda P, s=s: list((P["knee" + s] - np.array([KX, 0.037, KZ if s == "N" else -KZ])) * 100)) for s in "NF"] + \
           [(3, lambda P, s=s: (P["toe" + s][2] - (0.035 if s == "N" else -0.035)) * 100) for s in "NF"] + [y_("toe" + s, 0.0, 2) for s in "NF"] + \
           [(3, lambda P, s=s: low(side_spheres(P, s, "sh")[1:]) * 100) for s in "NF"] + [(2, lambda P, s=s: (deg_(P, "dorsi" + s) + 45) / 6) for s in "NF"] + \
           [(2, lambda P: (P.pelvis[0] - (P["heelN"][0] + P["heelF"][0]) / 2 - 0.03) * 100), (1, lambda P: P.pelvis[2] * 100)] + \
           [(3, lambda P: float(P.lat_p() @ X) * 100), (2, lambda P: float(P.lat_p() @ Y) * 100)]
    seat = [(4, lambda P: (torso_low(P, -0.06, 0.04) - max(P["heelN"][1], P["heelF"][1]) - 0.025) * 100)]
    q0 = q_from(px=0.0, py=0.22, h_flexN=90, h_flexF=90, h_abdN=20, h_abdF=20, h_rotN=-20, h_rotF=-20, kneeN=145, kneeF=145, dorsiN=-45, dorsiF=-45)
    kneel = solve(q0, legs + seat + [(3, lambda P: lean(P) / 4)] + flat_spine(3) + neutral_neck(3) + [(2, lambda P, s=s: (P.elbow(s) - 165) / 6) for s in "NF"] +
                  [(1, lambda P, s=s: list((P.p("palm" + s) - (P["knee" + s] * 0.6 + P["hip" + s] * 0.4 + 0.05 * Y)) * 100)) for s in "NF"], ex)
    pins = keep(kneel, ["kneeN", "kneeF", "toeN", "toeF"], 10)
    q = kneel.q.copy()
    for s in "NF":
        q[PI["h_flex" + s]] = math.radians(125); q[PI["s_flex" + s]] = math.radians(170)
    q[PI["l_flex"]] = math.radians(35); q[PI["t_flex"]] = math.radians(30)
    rest = solve(q, pins + legs + [(6, lambda P: (torso_low(P, -0.06, 0.04) - max(P["heelN"][1], P["heelF"][1]) - 0.04) * 100),
                                   (4, lambda P: (P.pelvis[0] - (P["heelN"][0] + P["heelF"][0]) / 2 - 0.05) * 100)] +
                 [(3, lambda P: low([(P["headC"], 0.064)]) * 100)] + [(2, lambda P, s=s: (P.elbow(s) - 170) / 6) for s in "NF"] +
                 [(3, lambda P, s=s: low(side_spheres(P, s, "hand")) * 100) for s in "NF"] + [(2, lambda P, s=s: low(side_spheres(P, s, "fa")[2:]) * 100) for s in "NF"] +
                 [(2, lambda P: deg_(P, "n_turn") / 3), (2, lambda P: deg_(P, "l_bend") / 3), (2, lambda P: deg_(P, "t_bend") / 3), (2, lambda P: deg_(P, "n_flex") / 4)] +
                 [(2, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"], ex)
    checks = [chk("CP1", "kneel", "Sitting back on the heels", lambda P: torso_low(P, -0.06, 0.04) - max(P["heelN"][1], P["heelF"][1]), 0.0, 0.05, " H"),
              chk("CP1b", "rest", "Bottom stays back on the heels", lambda P: torso_low(P, -0.06, 0.04) - max(P["heelN"][1], P["heelF"][1]), 0.0, 0.07, " H"),
              chk("CP2", "all", "Knees apart, big toes together", lambda P: (P["kneeN"][2] - P["kneeF"][2]) - (P["toeN"][2] - P["toeF"][2]), 0.15, 0.5, " H"),
              chk("CP3", "rest", "Forehead resting on the floor", lambda P: abs(low([(P["headC"], 0.064)])), 0, 0.012, " H"),
              chk("CP4", "rest", "Arms reaching forward on the floor", lambda P: max(abs(low(side_spheres(P, s, "hand"))) for s in "NF"), 0, 0.012, " H"),
              chk("CP4b", "rest", "Arms long", lambda P: min(P.elbow("N"), P.elbow("F")), 150, 180),
              chk("CP5", "all", "Shins and tops of the feet on the floor", lambda P: max(abs(low(side_spheres(P, s, "sh")[1:])) for s in "NF"), 0, 0.012, " H"),
              chk("CP6", "kneel", "Starts kneeling tall on the heels", lean, 0, 12),
              chk("CP7", "rest", "Back relaxed and rounded over the thighs (spine bend)", spine_bend_total, 10, 75)]
    return dict(slug="child-s-pose", name="Child's pose", camera=SIDE_HI, extras=ex, stills=[("kneel", kneel), ("rest", rest)],
                pins=["kneeN", "kneeF", "toeN", "toeF"], pin_from="kneel", checks=checks, stand=False, turn_feet="", skip=("0.7",),
                loop=[("kneel", 700), ("rest", 2500)])

EX = {
    "arm-circles": arm_circles, "cat-cow": cat_cow, "thoracic-rotation": thoracic_rotation, "hip-circles": hip_circles,
    "leg-swings": leg_swings, "ankle-rocks": ankle_rocks, "world-s-greatest-stretch": worlds_greatest,
    "hamstring-stretch": hamstring_stretch, "quad-stretch": quad_stretch, "hip-flexor-stretch": hip_flexor_stretch,
    "figure-four-glute-stretch": figure_four, "calf-stretch": calf_stretch, "doorway-chest-stretch": doorway_chest,
    "lat-stretch": lat_stretch, "child-s-pose": childs_pose,
}

def evaluate(sp):
    rows = b4b.evaluate(sp)
    if not sp["extras"].get("bells"):          # 0.10 must not count dumbbells that aren't there
        st = dict(sp["stills"])
        for r in rows:
            if r["id"] == "0.10":
                P = st[r["still"]]
                mid = (P["heelN"] + P["toeN"] + P["heelF"] + P["toeF"]) / 4
                v = abs(float(com_w(P, NO_LOAD)[0] - mid[0])); r.update(value=v, ok=v <= 0.04)
    skip = sp.get("skip", ())
    return [r for r in rows if r["id"] not in skip]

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
        print(f"{slug:28} {len(rows)-len(bad):3}/{len(rows)}  {time.time()-t:6.1f}s  " + "; ".join(f'{b["id"]}@{b["still"]} {b["text"][:34]}={b["value"]:.3g}' for b in bad), flush=True)
        json.dump(dict(slug=slug, name=sp["name"], rows=rows, files=files), open(os.path.join(OUT, slug, "result.json"), "w"), default=float)
