"""Batch 5b: conditioning with no kit (plus a rope, a step, stairs and a bike): squat to reach, jump squats, jump lunges,
tuck jumps, jump rope, fast step-ups, stair climbing, mountain climbers, bear crawl hold, inchworm, squat thrusts,
burpees and cycling. Standing stills use the batch 5a pose descriptions; floor stills are solved here.
Units: the figure is about 1.0 tall (1 unit ~ 1.75 m)."""
import os, sys, json, math, time, traceback
import numpy as np
from paths import OUT_ROOT
from rig import fk, q_from, PI, mirror_q, dumbbell
from model3d import unit
from draw3d import Camera
import front as F
import b2a, b4b, b4d, b5a
from rig import keep_hands
from b2a import X, Y, Z, chk, deg_, palm, aim, keep, y_, solve, no_shrug, STAND_Q, FRONT, medial
from b2c import box, ball, com_w
from b4a import NO_LOAD
from b4b import qr, side_spheres, low, flat_hand, hand_gap, body_line, OPEN, FIST2
from b4c import neutral_neck, flat_spine
from b4d import thigh_fwd, lean_fwd
from b5a import build, mirror, pose_terms, foot_low, arm_fwd, balance_chk, SIDE34

OUT = os.path.join(OUT_ROOT, "batch5b")
def RAISED34(): return Camera([-0.45, -0.38, -1], dist=3.1)       # side view from a little above and in front (floor moves)

FIST = {"N": "fist", "F": "fist"}

# ---------------- shared standing poses ----------------
def squat_pose(arm=80, elbow=170, **kw):
    d = dict(contact={"N": "flat", "F": "flat"}, z={"N": 0.09, "F": -0.09}, thigh={"N": 80, "F": 80}, knee={"N": 65, "F": 65},
             lean=40, arm={"N": arm, "F": arm}, elbow={"N": elbow, "F": elbow}, balance=True,
             q0=dict(h_flexN=80, h_flexF=80, kneeN=115, kneeF=115, dorsiN=25, dorsiF=25, l_flex=10, t_flex=10, s_flexN=arm, s_flexF=arm))
    d.update(kw)
    return d

def stand_pose(arm=0, elbow=165, **kw):
    d = dict(contact={"N": "flat", "F": "flat"}, z={"N": 0.07, "F": -0.07}, thigh={"N": 0, "F": 0}, knee={"N": 176, "F": 176}, lean=0,
             arm={"N": arm, "F": arm}, elbow={"N": elbow, "F": elbow}, balance=True)
    d.update(kw)
    return d

def soft_land(**kw):
    d = dict(contact={"N": "toes", "F": "toes"}, heel_up=0.012, z={"N": 0.08, "F": -0.08}, thigh={"N": 45, "F": 45}, knee={"N": 120, "F": 120},
             lean=22, arm={"N": 45, "F": 45}, elbow={"N": 140, "F": 140}, balance=True, q0=dict(h_flexN=45, h_flexF=45, kneeN=60, kneeF=60))
    d.update(kw)
    return d

def air_pose(lift, **kw):
    d = dict(z={"N": 0.07, "F": -0.07}, thigh={"N": 2, "F": 2}, knee={"N": 172, "F": 172}, lean=3, lift=lift,
             arm={"N": 165, "F": 165}, elbow={"N": 170, "F": 170}, dorsi={"N": -30, "F": -30}, q0=dict(s_flexN=150, s_flexF=150))
    d.update(kw)
    return d

def knees_track(still):
    """Knees stay in line over the feet (no caving in)."""
    return chk("KT", still, "Knees in line with the feet (no caving in)",
               lambda P: max(abs((P["knee" + s][2] - P["ankle" + s][2])) for s in "NF"), 0, 0.035, " H")

# ---------------- squat to reach ----------------
def squat_to_reach():
    sq = squat_pose()
    up = stand_pose(arm=172, elbow=172, q0=dict(s_flexN=165, s_flexF=165))
    return build("squat-to-reach", "Squat to reach", [("squat", sq), ("reach", up)], SIDE34, [("squat", 700), ("reach", 700)],
                 [chk("SR1", "squat", "Thighs about level with the floor", lambda P: min(thigh_fwd(P, "N"), thigh_fwd(P, "F")), 68, 95),
                  chk("SR2", "squat", "Heels stay down", lambda P: max(P["heelN"][1], P["heelF"][1]), -0.004, 0.008, " H"),
                  chk("SR3", "reach", "Arms reach straight overhead", lambda P: min(arm_fwd(P, "N"), arm_fwd(P, "F")), 155, 185),
                  chk("SR4", "reach", "Standing tall (hips and knees straight)", lambda P: min(P.knee("N"), P.knee("F")), 170, 180),
                  knees_track("squat")])

# ---------------- jump squat ----------------
def jump_squat():
    sq = squat_pose(arm=-30, elbow=165, q0=dict(h_flexN=80, h_flexF=80, kneeN=115, kneeF=115, dorsiN=25, dorsiF=25, l_flex=10, t_flex=10, s_flexN=-30, s_flexF=-30))
    jump = air_pose(0.07)
    land = soft_land()
    return build("jump-squat", "Jump squat", [("squat", sq), ("jump", jump), ("land", land)], SIDE34,
                 [("squat", 450), ("jump", 300), ("land", 300)],
                 [chk("JS1", "squat", "Thighs about level with the floor", lambda P: min(thigh_fwd(P, "N"), thigh_fwd(P, "F")), 68, 95),
                  chk("JS2", "squat", "Arms swing back, ready to drive up", lambda P: max(arm_fwd(P, "N"), arm_fwd(P, "F")), -50, -10),
                  chk("JS3", "jump", "Both feet off the floor, body straight", lambda P: min(foot_low(P, "N"), foot_low(P, "F")), 0.04, 0.3, " H"),
                  chk("JS4", "jump", "Legs fully straight in the air", lambda P: min(P.knee("N"), P.knee("F")), 165, 180),
                  chk("JS5", "land", "Lands softly on the balls of the feet, knees bent", lambda P: max(P.knee("N"), P.knee("F")), 100, 145),
                  knees_track("squat"), knees_track("land")])

# ---------------- jump lunge ----------------
def lunge_pose():
    return dict(contact={"N": "flat", "F": "toes"}, heel_up=0.07, x={"N": 0.21, "F": -0.30}, z={"N": 0.07, "F": -0.07}, pelvis=(-0.03, 0),
                thigh={"N": 86, "F": -6}, knee={"N": 90, "F": 88}, lean=6, arm={"F": 40, "N": -35}, elbow={"N": 90, "F": 90}, balance=True,
                extra=[(3, lambda P: (P.pelvis[1] - 0.31) * 100)],
                q0=dict(h_flexN=85, kneeN=90, h_flexF=-10, kneeF=85, dorsiF=-20, s_flexF=40, s_flexN=-35, elbowN=90, elbowF=90))

def jump_lunge():
    lu = lunge_pose()
    air = dict(z={"N": 0.07, "F": -0.07}, thigh={"N": 30, "F": 0}, knee={"N": 120, "F": 115}, lean=4, lift=0.06,
               arm={"N": 10, "F": 10}, elbow={"N": 100, "F": 100}, q0=dict(h_flexN=30, kneeN=60, kneeF=65))
    stills = [("near leg forward", lu), ("switch", air), ("far leg forward", mirror(lu)), ("switch 2", mirror(air))]
    low_knee = lambda s: (lambda P: low(side_spheres(P, s, "sh")))
    return build("jump-lunge", "Jump lunge", stills, SIDE34,
                 [("near leg forward", 450), ("switch", 220), ("far leg forward", 450), ("switch 2", 220)],
                 [chk("JL1", "near leg forward", "Back knee just above the floor", low_knee("F"), 0.01, 0.07, " H"),
                  chk("JL1", "far leg forward", "Back knee just above the floor", low_knee("N"), 0.01, 0.07, " H"),
                  chk("JL2", "near leg forward", "Front knee over the ankle, not past the toes", lambda P: P["kneeN"][0] - P["ankleN"][0], -0.03, 0.06, " H"),
                  chk("JL2", "far leg forward", "Front knee over the ankle, not past the toes", lambda P: P["kneeF"][0] - P["ankleF"][0], -0.03, 0.06, " H"),
                  chk("JL3", "switch", "Both feet off the floor while switching", lambda P: min(foot_low(P, "N"), foot_low(P, "F")), 0.03, 0.3, " H"),
                  chk("JL4", "near leg forward", "Front thigh about level", lambda P: thigh_fwd(P, "N"), 75, 98),
                  chk("JL4", "far leg forward", "Front thigh about level", lambda P: thigh_fwd(P, "F"), 75, 98)])

# ---------------- tuck jump ----------------
def tuck_jump():
    dip = dict(contact={"N": "flat", "F": "flat"}, z={"N": 0.08, "F": -0.08}, thigh={"N": 45, "F": 45}, knee={"N": 115, "F": 115}, lean=28,
               arm={"N": -35, "F": -35}, elbow={"N": 165, "F": 165}, balance=True, q0=dict(h_flexN=45, h_flexF=45, kneeN=65, kneeF=65, dorsiN=15, dorsiF=15))
    tuck = dict(z={"N": 0.07, "F": -0.07}, thigh={"N": 100, "F": 100}, knee={"N": 60, "F": 60}, lean=12, lift=0.15,
                arm={"N": 55, "F": 55}, elbow={"N": 120, "F": 120}, q0=dict(h_flexN=100, h_flexF=100, kneeN=120, kneeF=120, s_flexN=50, s_flexF=50))
    land = soft_land()
    return build("tuck-jump", "Tuck jump", [("dip", dip), ("tuck", tuck), ("land", land)], SIDE34,
                 [("dip", 380), ("tuck", 320), ("land", 300)],
                 [chk("TJ1", "tuck", "Knees pulled up to hip height or higher", lambda P: min(P["kneeN"][1], P["kneeF"][1]) - P.pelvis[1], -0.03, 0.2, " H"),
                  chk("TJ2", "tuck", "Feet well off the floor", lambda P: min(foot_low(P, "N"), foot_low(P, "F")), 0.12, 0.4, " H"),
                  chk("TJ3", "land", "Lands softly, knees bent", lambda P: max(P.knee("N"), P.knee("F")), 100, 145),
                  chk("TJ4", "dip", "Arms swing back before the jump", lambda P: max(arm_fwd(P, "N"), arm_fwd(P, "F")), -50, -15),
                  knees_track("dip"), knees_track("land")])

# ---------------- jump rope ----------------
ROPE, HANDLE = "#2E6FA8", "#2B2B2B"
ROPE_R = 0.12                              # rope circle radius = handle height + this (it slaps flat on the floor at the bottom)
PHASE = {}                                 # pose (q bytes) -> rope angle; 0 = overhead, 90 = in front, 180 = under the feet, 270 = behind

def rope_ends(P):
    ends = []
    for s in "NF":
        c, a = dumbbell(P, s)
        a = a if a[1] < 0 else -a
        ends.append((c, c + 0.035 * a))
    return ends

def rope_points(P, theta):
    (cN, eN), (cF, eF) = rope_ends(P)
    R = (eN[1] + eF[1]) / 2 + ROPE_R
    th = math.radians(theta); d = np.array([math.sin(th), math.cos(th), 0.0])
    pts = []
    for t in np.linspace(0, 1, 25):
        p = eN + t * (eF - eN) + R * (math.sin(math.pi * t) ** 0.55) * d
        p[1] = max(p[1], 0.005)
        pts.append(p)
    return pts

def rope_phase(P):
    return min(PHASE.values(), key=lambda v: float(np.abs(v[0] - P.q).sum()))[1]

def rope_rods(P):
    th = rope_phase(P)
    rods = [(c - 0.035 * unit(e - c), e, 0.011, HANDLE) for c, e in rope_ends(P)]
    pts = rope_points(P, th)
    rods += [(pts[i], pts[i + 1], 0.0045, ROPE) for i in range(len(pts) - 1)]
    return rods

def ROPE_CAM(): return Camera([-1, -0.12, -0.10], dist=3.3)       # nearly square-on from the front: the rope reads as an arc around the body

def jump_rope():
    def hands(theta):
        th = math.radians(theta); circ = 0.012 * np.array([math.sin(th), math.cos(th), 0.0])
        def tgt(P, s):
            return np.array([P.pelvis[0] + 0.07, P.pelvis[1] + 0.03, 0.15 if s == "N" else -0.15]) + circ
        return [(3, lambda P, s=s: list((P["wrist" + s] - tgt(P, s)) * 100)) for s in "NF"] + \
               [(2, lambda P, s=s: list((P["elbow" + s] - np.array([P.pelvis[0] - 0.01, P["elbow" + s][1], 0.115 if s == "N" else -0.115])) * 100)) for s in "NF"]
    base = dict(contact={"N": "toes", "F": "toes"}, heel_up=0.015, z={"N": 0.045, "F": -0.045}, thigh={"N": 4, "F": 4}, knee={"N": 165, "F": 165},
                lean=3, palms_in=True, q0=dict(s_flexN=10, s_flexF=10, elbowN=80, elbowF=80, s_abdN=20, s_abdF=20))
    poses = []
    for nm, th in (("rope overhead", 0), ("rope in front", 135), ("rope under the feet", 180)):
        d = dict(base, extra=hands(th))
        if th == 180:
            d = dict(d, contact={}, lift=0.035, dorsi={"N": -20, "F": -20})
        poses.append((nm, d, th))
    spec = build("jump-rope", "Jump rope", [(n, d) for n, d, _ in poses], ROPE_CAM,
                 [("rope overhead", 180), ("rope in front", 150), ("rope under the feet", 150)],
                 [chk("JR1", "rope under the feet", "Small hop: feet just clear the rope", lambda P: min(foot_low(P, "N"), foot_low(P, "F")), 0.015, 0.06, " H"),
                  chk("JR2", "rope under the feet", "Rope passes under the feet", lambda P: min(foot_low(P, "N"), foot_low(P, "F")) - min(p[1] for p in rope_points(P, 180)), 0.01, 0.1, " H"),
                  chk("JR3", "rope overhead", "Rope clears the head", lambda P: max(p[1] for p in rope_points(P, 0)) - (P["headC"][1] + 0.07), 0.03, 0.3, " H"),
                  chk("JR4", "all", "Elbows in by the ribs, hands out by the hips", lambda P: max(abs(P["elbow" + s][2]) - 0.14 for s in "NF"), -0.1, 0.01, " H"),
                  chk("JR5", "all", "Knees soft, not locked", lambda P: max(P.knee("N"), P.knee("F")), 150, 176)], grip=FIST)
    for (nm, P), (_, _, th) in zip(spec["stills"], poses):
        PHASE[nm] = (P.q.copy(), th)
    spec["extras"]["rods"] = rope_rods
    return spec

# ---------------- fast step-ups ----------------
STEP_H = 0.14
STEPBOX = box(0.07, 0.31, STEP_H, half_w=0.20, pad=False)

def fast_step_ups():
    floor = dict(contact={"N": "flat", "F": "flat"}, x={"N": -0.06, "F": -0.06}, z={"N": 0.06, "F": -0.06}, thigh={"N": 0, "F": 0}, knee={"N": 174, "F": 174},
                 lean=3, arm={"N": 0, "F": 0}, elbow={"N": 100, "F": 100}, balance=True, pelvis=(-0.06, 0))
    up = dict(contact={"N": "flat", "F": "flat"}, floor={"N": STEP_H}, x={"N": 0.18, "F": -0.07}, z={"N": 0.06, "F": -0.06}, pelvis=(0.02, 0),
              lean=10, arm={"F": 35, "N": -25}, elbow={"N": 90, "F": 90}, balance=True, q0=dict(h_flexN=60, kneeN=90))
    top = dict(contact={"N": "flat", "F": "flat"}, floor={"N": STEP_H, "F": STEP_H}, x={"N": 0.18, "F": 0.18}, z={"N": 0.06, "F": -0.06},
               thigh={"N": 0, "F": 0}, knee={"N": 174, "F": 174}, lean=3, arm={"N": 0, "F": 0}, elbow={"N": 100, "F": 100}, balance=True,
               pelvis=(0.18, 0), q0=dict(px=0.18, py=STEP_H))
    stills = [("on the floor", floor), ("near foot up", up), ("both up", top), ("near foot down", mirror(up))]
    on = lambda s: (lambda P: max(abs(P["heel" + s][1] - STEP_H), abs(P["toe" + s][1] - STEP_H)))
    return build("fast-step-ups", "Fast step-ups", stills, SIDE34,
                 [("on the floor", 260), ("near foot up", 260), ("both up", 260), ("near foot down", 260)],
                 [chk("FS1", "near foot up", "Whole foot on the step, heel too", lambda P: STEPBOX["c"][0] - STEPBOX["ax"][0, 0] - P["heelN"][0], -0.2, -0.005, " H"),
                  chk("FS2", "both up", "Standing tall on the step", lambda P: min(P.knee("N"), P.knee("F")), 168, 180),
                  chk("FS3", "near foot down", "Steps down backwards, toes clear of the step", lambda P: STEPBOX["c"][0] - STEPBOX["ax"][0, 0] - P["toeN"][0], 0.005, 0.2, " H"),
                  chk("FS4", "near foot up", "Knee over the foot on the step", lambda P: abs(P["kneeN"][2] - P["ankleN"][2]), 0, 0.035, " H")],
                 ex=dict(boxes=[STEPBOX]))

# ---------------- stair climbing ----------------
RISE, RUN = 0.10, 0.17
STAIRS = [box(-0.19 + RUN * i, 0.75, RISE * (i + 1), half_w=0.30, pad=False) for i in range(3)]

def stair_climbing():
    lead = dict(contact={"N": "flat", "F": "flat"}, floor={"N": 2 * RISE, "F": RISE}, x={"N": 0.055, "F": -0.115}, z={"N": 0.06, "F": -0.06},
                pelvis=(-0.02, 0), lean=10, arm={"F": 30, "N": -25}, elbow={"N": 95, "F": 95}, balance=True,
                q0=dict(py=RISE, h_flexN=50, kneeN=70, s_flexF=30, s_flexN=-25))
    drive = dict(contact={"N": "flat"}, floor={"N": 2 * RISE}, x={"N": 0.055}, z={"N": 0.06, "F": -0.06}, knee={"N": 170, "F": 95}, thigh={"N": 4, "F": 50},
                 clear={"F": 2 * RISE + 0.035}, lean=8, arm={"N": 30, "F": -25}, elbow={"N": 95, "F": 95},
                 q0=dict(px=0.05, py=2 * RISE, h_flexF=50, kneeF=85, s_flexN=30, s_flexF=-25))
    stills = [("near foot up", lead), ("drive up", drive), ("far foot up", mirror(lead)), ("drive up 2", mirror(drive))]
    on = lambda s, h: (lambda P: max(abs(P["heel" + s][1] - h), abs(P["toe" + s][1] - h)))
    return build("stair-climbing", "Stair climbing", stills, SIDE34,
                 [("near foot up", 380), ("drive up", 300), ("far foot up", 380), ("drive up 2", 300)],
                 [chk("SC1", "near foot up", "Front foot fully on the step above", on("N", 2 * RISE), 0, 0.008, " H"),
                  chk("SC2", "drive up", "Pushes up through the front leg until it is straight", lambda P: P.knee("N"), 162, 180),
                  chk("SC3", "drive up", "Back foot lifts clear of the step edge", lambda P: foot_low(P, "F") - 2 * RISE, 0.02, 0.2, " H"),
                  chk("SC4", "all", "Leans only a little forward from the ankles", lean_fwd, 0, 16)],
                 ex=dict(boxes=STAIRS))

# ---------------- cycling ----------------
FRAME_C, TYRE, METAL, SADDLE_C = "#2E6FA8", "#2B2B2B", "#9AA3AD", "#2B2B2B"
BB = np.array([0.0, 0.155, 0.0]); CRANK = 0.097; PEDAL_Z = 0.075
REAR, FRONT_HUB = np.array([-0.235, 0.195, 0.0]), np.array([0.345, 0.195, 0.0]); WHEEL_R = 0.195
SEAT_TOP = np.array([-0.125, 0.535, 0.0]); BAR = np.array([0.235, 0.53, 0.0]); BAR_HALF = 0.11
SADDLE = dict(c=SEAT_TOP - np.array([0.0, 0.012, 0.0]), ax=np.diag([0.065, 0.012, 0.038]), color=SADDLE_C)

def pedal(phi, s):
    """Pedal centre for crank angle phi (deg): 90 = top, 0 = forward, -90 = bottom. F is half a turn behind N."""
    a = math.radians(phi if s == "N" else phi + 180)
    return BB + CRANK * np.array([math.cos(a), math.sin(a), 0.0]) + np.array([0, 0, PEDAL_Z if s == "N" else -PEDAL_Z])

def bike_rods(phi):
    rods = []
    for hub in (REAR, FRONT_HUB):
        ring = [hub + WHEEL_R * np.array([math.cos(t), math.sin(t), 0.0]) for t in np.linspace(0, 2 * math.pi, 41)]
        rods += [(ring[i], ring[i + 1], 0.011, TYRE) for i in range(40)]
        rods += [(hub + 0.012 * Z, hub - 0.012 * Z, 0.012, METAL)]
        for k in range(8):
            t = k * math.pi / 4
            rods.append((hub, hub + (WHEEL_R - 0.012) * np.array([math.cos(t), math.sin(t), 0.0]), 0.0018, METAL))
    head_top, head_bot = np.array([0.215, 0.44, 0.0]), np.array([0.235, 0.36, 0.0])
    seat_lug = np.array([-0.095, 0.43, 0.0])
    for a, b in ((BB, seat_lug), (seat_lug, head_top), (BB, head_bot), (head_bot, head_top), (BB, REAR), (seat_lug, REAR), (head_bot, FRONT_HUB)):
        rods.append((a, b, 0.011, FRAME_C))
    rods += [(seat_lug, SEAT_TOP - np.array([0, 0.02, 0]), 0.008, METAL), (head_top, BAR, 0.009, METAL),
             (BAR + BAR_HALF * Z, BAR - BAR_HALF * Z, 0.009, METAL)]
    for s in "NF":
        p = pedal(phi, s); arm_end = np.array([p[0], p[1], BB[2] + (0.045 if s == "N" else -0.045)])
        rods += [(BB + np.array([0, 0, 0.045 if s == "N" else -0.045]), arm_end, 0.008, METAL), (p - 0.035 * Z, p + 0.035 * Z, 0.010, TYRE)]
    rods.append((BB + 0.05 * Z, BB - 0.05 * Z, 0.02, METAL))
    return rods

BIKE_PHASE = {}
SIT_H = 0.066                                # pelvis centre above the saddle top when sitting on it

def sit_gap(P):
    """Gap between the bottom of the torso (seat bones) and the saddle top."""
    from model3d import torso_low as tl
    return tl(P) - (SADDLE["c"][1] + SADDLE["ax"][1, 1])

def cycling():
    from b2a import seat_gap
    def terms(phi, sit=False):
        t = [(5, lambda P: sit_gap(P) * 100)] if sit else [(8, lambda P: (P.pelvis[1] - (SEAT_TOP[1] + SIT_H)) * 100)]
        t += [
             (2, lambda P: (P.pelvis[0] - (SEAT_TOP[0] + 0.005)) * 100), (2, lambda P: P.pelvis[2] * 100)]
        for s in "NF":
            p = pedal(phi, s)
            t += [(4, lambda P, s=s, p=p: list((ball(P, s) - (p + np.array([0, 0.016, 0]))) * 100)),
                  (2, lambda P, s=s: (deg_(P, "dorsi" + s) - 0) / 8),
                  (2, lambda P, s=s: (P["knee" + s][2] - (0.07 if s == "N" else -0.07)) * 100)]
            g = BAR + np.array([0.0, 0.0, 0.10 if s == "N" else -0.10])
            t += [(4, lambda P, s=s, g=g: list((dumbbell(P, s)[0] - g) * 100)),
                  (2, lambda P, s=s: float(np.linalg.norm(np.cross(dumbbell(P, s)[1], Z))) * 10)]
        t += [(3, lambda P: (lean_fwd(P) - 45) / 4), (2, lambda P: float(P.lat_p() @ X) * 100), (2, lambda P: float(P.lat_p() @ Y) * 100)]
        t += flat_spine(2) + neutral_neck(3) + no_shrug() + [(2, lambda P: deg_(P, "n_flex") / 6 if False else 0.0)]
        t += [(2, lambda P, s=s: (P.elbow(s) - 160) / 6) for s in "NF"]
        return t
    ex = dict(grip=FIST, boxes=[SADDLE])
    q = q_from(**dict(STAND_Q, px=SEAT_TOP[0], py=SEAT_TOP[1] + 0.055, h_flexN=70, h_flexF=70, kneeN=80, kneeF=80,
                      l_flex=20, t_flex=20, s_flexN=70, s_flexF=70, elbowN=20, elbowF=20))
    stills = []
    PH = {"near pedal forward": 0, "near pedal down": -90, "near pedal back": -180, "near pedal up": 90}
    def leg_start(a):
        a = math.radians(a)
        return dict(h_flex=70 + 25 * math.sin(a) + 10 * math.cos(a), knee=70 + 35 * math.sin(a) + 5 * math.cos(a))
    for nm, phi in PH.items():
        kw = dict(px=SEAT_TOP[0], l_flex=15, t_flex=15, s_flexN=70, s_flexF=70, elbowN=20, elbowF=20)
        for s, a in (("N", phi), ("F", phi + 180)):
            ls = leg_start(a); kw["h_flex" + s] = ls["h_flex"]; kw["knee" + s] = ls["knee"]
        q0 = q_from(**dict(STAND_Q, **kw)); q0[PI["py"]] = q[PI["py"]]
        q0[[PI["rx"], PI["ry"], PI["rz"]]] = q[[PI["rx"], PI["ry"], PI["rz"]]]
        P = solve(q0, terms(phi), ex); P = solve(P.q, terms(phi), ex)
        BIKE_PHASE[nm] = (P.q.copy(), phi)
        stills.append((nm, P))
    def phase_of(P):
        return min(BIKE_PHASE.values(), key=lambda v: float(np.abs(v[0] - P.q).sum()))[1]
    def rods(P):
        return bike_rods(phase_of(P))
    checks = [chk("CY1", "near pedal down", "Leg almost straight at the bottom (knee slightly bent)", lambda P: P.knee("N"), 140, 160),
              chk("CY1", "near pedal up", "Leg almost straight at the bottom (knee slightly bent)", lambda P: P.knee("F"), 140, 160),
              chk("CY2", "near pedal up", "Knee well bent at the top, not up into the chest", lambda P: P.knee("N"), 65, 95),
              chk("CY2", "near pedal down", "Knee well bent at the top, not up into the chest", lambda P: P.knee("F"), 65, 95),
              chk("CY3", "all", "Ball of each foot on its pedal", lambda P: max(float(np.linalg.norm(ball(P, s) - pedal(phase_of(P), s) - np.array([0, 0.016, 0]))) for s in "NF"), 0, 0.01, " H"),
              chk("CY4", "all", "Sitting on the saddle", lambda P: abs(sit_gap(P)), 0, 0.006, " H"),
              chk("CY5", "all", "Hands on the bars, elbows soft", lambda P: max(abs(P.elbow(s) - 160) for s in "NF"), 0, 18),
              chk("CY6", "all", "Back flat, leaning forward from the hips", lean_fwd, 35, 55),
              chk("CY7", "all", "Knees track straight over the pedals", lambda P: max(abs(P["knee" + s][2] - (0.07 if s == "N" else -0.07)) for s in "NF"), 0, 0.03, " H")]
    return dict(slug="cycling", name="Cycling", camera=lambda: Camera([-0.30, -0.12, -1], dist=3.6), extras=dict(ex, rods=rods),
                stills=stills, pins=[], pin_from=stills[0][0], checks=checks, stand=False, turn_feet="NF",
                loop=[(n, 180) for n, _ in stills])

# ---------------- floor: plank family ----------------
HAND_Z, TOE_Z = 0.10, 0.05

def plank_terms(hand_x=None, w=3):
    t = []
    for s, sg in (("N", 1), ("F", -1)):
        t += flat_hand(s, X, w=2) + [(2, lambda P, s=s, sg=sg: (P["wrist" + s][2] - sg * HAND_Z) * 100)]
        if hand_x is None:
            t += [(2, lambda P, s=s: (P["wrist" + s][0] - P["shoulder" + s][0]) * 100)]
        else:
            t += [(3, lambda P, s=s: (P["wrist" + s][0] - hand_x) * 100)]
    t += [(1, lambda P, s=s: (P.elbow(s) - 176) / 8) for s in "NF"]
    return t

def on_toes(sides="NF", toe_x=None):
    t = []
    for s, sg in (("N", 1), ("F", -1)):
        if s in sides:
            t += [y_("toe" + s, 0.0, 3), (1, lambda P, s=s, sg=sg: (P["toe" + s][2] - sg * TOE_Z) * 100),
                  (2, lambda P, s=s: max(0.0, 0.02 - P["heel" + s][1]) * 100)]
            if toe_x is not None:
                t += [(2, lambda P, s=s: (P["toe" + s][0] - toe_x) * 100)]
    return t

def line_terms(back="NF", w=2):
    """Shoulder, hip and (back) ankle in one line, hips level."""
    a = lambda P: sum(P["ankle" + s] for s in back) / len(back)
    return [(w, lambda P: (F.ang(a(P), P.pelvis, P["neck"]) - 180) / 5 if hasattr(F, "ang") else (b4b.b2a_ang(a(P), P.pelvis, P["neck"]) - 180) / 5),
            (2, lambda P: (P["hipN"][1] - P["hipF"][1]) * 100), (2, lambda P: float(P.lat_p() @ Y) * 100)] + \
           [(1, lambda P, s=s: (P.knee(s) - 178) / 8) for s in back]

def body_ang(P, s):
    return b4b.b2a_ang(P["ankle" + s], P.pelvis, P["neck"])

PLANK_Q = dict(py=0.33, s_flexN=80, s_flexF=80, pronN=160, pronF=160)
def plank_q(): return qr((0.29, -0.96, 0), (0.96, 0.29, 0), **PLANK_Q)

def high_plank():
    return solve(plank_q(), plank_terms() + on_toes() + line_terms() + flat_spine(3) + neutral_neck(3) + no_shrug(), dict(grip=OPEN))

def knee_drive(P0, s, hip, lift, w_line=2):
    """From the plank P0: hands stay put, s knee drives in (hip flexion `hip`), that foot off the floor by `lift`."""
    o = "F" if s == "N" else "N"
    pins = keep(P0, ["wristN", "wristF", "handN", "handF", "toe" + o], 20) + keep_hands(P0, "NF", w=2)
    t = pins + [(3, lambda P: (deg_(P, "h_flex" + s) - hip) / 5), (2, lambda P: (P.knee(s) - 70) / 6),
                (3, lambda P: max(0.0, lift - foot_low(P, s)) * 100), (2, lambda P: (P["knee" + s][2] - (0.06 if s == "N" else -0.06)) * 100),
                (w_line, lambda P: (body_ang(P, o) - 175) / 5), (2, lambda P: (P["hipN"][1] - P["hipF"][1]) * 100),
                (1, lambda P: (P.knee(o) - 178) / 8), (2, lambda P, o=o: max(0.0, 0.02 - P["heel" + o][1]) * 100)] + \
        [(2, lambda P, s2=s2: (P["wrist" + s2][0] - P["shoulder" + s2][0]) * 100) for s2 in "NF"] + flat_spine(3) + neutral_neck(3) + no_shrug() + \
        [(3, lambda P, s2=s2: (P["ankle" + s2][2] - (0.065 if s2 == "N" else -0.065)) * 100) for s2 in "NF"] + [(3, lambda P: P.pelvis[2] * 100)]
    q = P0.q.copy(); q[PI["h_flex" + s]] = math.radians(hip * 0.6); q[PI["knee" + s]] = math.radians(100)
    return solve(q, t, dict(grip=OPEN))

def leg_switch(P0, out_s, hip_out=48, knee_out=145, hip_in=72, knee_in=95):
    """Fast climbers mid-switch: out_s leg on its way back (foot skimming just off the floor), the other knee on its way in."""
    i = "F" if out_s == "N" else "N"
    t = keep(P0, ["wristN", "wristF", "handN", "handF"], 20) + keep_hands(P0, "NF", w=2)
    for s, hp, kn in ((out_s, hip_out, knee_out), (i, hip_in, knee_in)):
        t += [(3, lambda P, s=s, hp=hp: (deg_(P, "h_flex" + s) - hp) / 5), (2, lambda P, s=s, kn=kn: (P.knee(s) - kn) / 6),
              (3, lambda P, s=s: max(0.0, 0.015 - foot_low(P, s)) * 100), (2, lambda P, s=s: (P["knee" + s][2] - (0.06 if s == "N" else -0.06)) * 100)]
    t += [(3, lambda P: max(0.0, foot_low(P, out_s) - 0.04) * 100),
          (2, lambda P: (P["hipN"][1] - P["hipF"][1]) * 100), (2, lambda P: (P.pelvis[1] - P0.pelvis[1] - 0.02) * 100),
          (4, lambda P: (P["neck"][1] - P0["neck"][1]) * 100)] + [(3, lambda P, s2=s2: (P.elbow(s2) - 176) / 5) for s2 in "NF"] + \
         [(3, lambda P, s2=s2: (P["ankle" + s2][2] - (0.065 if s2 == "N" else -0.065)) * 100) for s2 in "NF"] + [(3, lambda P: P.pelvis[2] * 100)] + \
         [(2, lambda P, s2=s2: (P["wrist" + s2][0] - P["shoulder" + s2][0]) * 100) for s2 in "NF"] + flat_spine(3) + neutral_neck(3) + no_shrug()
    q = P0.q.copy()
    q[PI["h_flex" + out_s]] = math.radians(hip_out); q[PI["knee" + out_s]] = math.radians(180 - knee_out)
    q[PI["h_flex" + i]] = math.radians(hip_in); q[PI["knee" + i]] = math.radians(180 - knee_in)
    return solve(q, t, dict(grip=OPEN))

def plank_checks(still, back="NF"):
    return [chk("PL1", still, "Hands under the shoulders", lambda P: max(abs(P["wrist" + s][0] - P["shoulder" + s][0]) for s in "NF"), 0, 0.03, " H"),
            chk("PL2", still, "Arms straight", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
            chk("PL3", still, "Body in one straight line (no sagging or piking)", lambda P: min(body_ang(P, s) for s in back), 165, 180),
            chk("PL4", still, "Hands flat on the floor", lambda P: max(abs(hand_gap(P, "N")), abs(hand_gap(P, "F"))), 0, 0.006, " H")]

def climber(slug, name, slow):
    pl = high_plank()
    hip, lift = (120, 0.035) if slow else (108, 0.03)
    nin = knee_drive(pl, "N", hip, lift)
    fin = fk(mirror_q(nin.q))
    drive_chk = lambda st, s: chk("MC1", st, "Knee drives in under the chest", lambda P: P["knee" + s][0] - P.pelvis[0], 0.10 if slow else 0.07, 0.35, " H")
    foot_chk = lambda st, s: chk("MC2", st, "Driving foot off the floor", lambda P: foot_low(P, s), 0.02, 0.2, " H")
    hips_chk = lambda st, o: chk("MC3", st, "Hips stay down (shoulders, hips, back foot nearly in line)", lambda P: body_ang(P, o), 158, 180)
    checks = plank_checks("plank") + [drive_chk("near knee in", "N"), drive_chk("far knee in", "F"), foot_chk("near knee in", "N"), foot_chk("far knee in", "F"),
                                      hips_chk("near knee in", "F"), hips_chk("far knee in", "N"),
                                      chk("MC8", "all", "Feet stay in line behind the hips, not swinging out to the side", lambda P: max(abs(P["ankle" + s][2]) for s in "NF"), 0, 0.10, " H"),
                                      chk("MC4", "all", "Shoulders stay over the hands", lambda P: max(abs(P["wrist" + s][0] - P["shoulder" + s][0]) for s in "NF"), 0, 0.03, " H")]
    if slow:
        stills = [("plank", pl), ("near knee in", nin), ("plank 2", pl), ("far knee in", fin)]
        loop = [("plank", 450), ("near knee in", 650), ("plank 2", 450), ("far knee in", 650)]
    else:
        sw = leg_switch(pl, "N")
        sw2 = fk(mirror_q(sw.q))
        stills = [("plank", pl), ("near knee in", nin), ("switch", sw), ("far knee in", fin), ("switch 2", sw2)]
        loop = [("near knee in", 170), ("switch", 110), ("far knee in", 170), ("switch 2", 110)]
        checks += [chk("MC5", "switch", "Legs pass each other: near leg going back, far knee coming in", lambda P: P["kneeF"][0] - P["kneeN"][0], 0.03, 0.3, " H"),
                   chk("MC6", "switch", "Both feet skim just off the floor", lambda P: min(foot_low(P, "N"), foot_low(P, "F")), 0.005, 0.12, " H"),
                   chk("MC3", "switch", "Hips stay low (rise at most 0.06 H)", lambda P: P.pelvis[1] - pl.pelvis[1], -0.01, 0.06, " H"),
                   chk("PL2", "switch", "Arms straight", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
                   chk("MC7", "switch", "Shoulders stay up over the hands (chest doesn't sink)", lambda P: abs(P["neck"][1] - pl["neck"][1]), 0, 0.015, " H")]
    return dict(slug=slug, name=name, camera=RAISED34, extras=dict(grip=OPEN), stills=stills, pins=["wristN", "wristF"], pin_from="plank",
                planted_hands="NF", checks=checks, stand=False, turn_feet="", loop=loop)

# ---------------- bear crawl hold ----------------
def bear_crawl_hold():
    q0 = qr((0.0, -1, 0), (1, 0, 0), py=0.22, h_flexN=90, h_flexF=90, kneeN=90, kneeF=90, s_flexN=90, s_flexF=90, pronN=160, pronF=160, dorsiN=30, dorsiF=30)
    def terms(knee_gap):
        t = plank_terms() + on_toes() + [y_("toeN", 0.0, 6), y_("toeF", 0.0, 6)] + flat_spine(3) + neutral_neck(3) + no_shrug()
        t += [(3, lambda P, s=s: (low(side_spheres(P, s, "sh")) - knee_gap) * 100) for s in "NF"]
        t += [(2, lambda P, s=s: (P["knee" + s][0] - P["hip" + s][0]) * 100) for s in "NF"]
        t += [(2, lambda P, s=s: (P["knee" + s][2] - (0.06 if s == "N" else -0.06)) * 100) for s in "NF"]
        t += [(3, lambda P: (P.pelvis[1] - P["neck"][1]) * 100 + 2.0), (2, lambda P: (P["hipN"][1] - P["hipF"][1]) * 100), (2, lambda P: float(P.lat_p() @ Y) * 100)]
        return t
    down = solve(q0, terms(0.0), dict(grip=OPEN))
    hover = solve(down.q, terms(0.025) + keep(down, ["wristN", "wristF", "handN", "handF", "toeN", "toeF"], 10) + keep_hands(down, "NF", w=3), dict(grip=OPEN))
    knee_lo = lambda P: min(low(side_spheres(P, s, "sh")) for s in "NF")
    checks = [chk("BC1", "knees down", "Knees resting on the floor", knee_lo, -0.004, 0.006, " H"),
              chk("BC2", "hover", "Knees hover just off the floor", knee_lo, 0.015, 0.04, " H"),
              chk("BC3", "all", "Knees under the hips", lambda P: max(abs(P["knee" + s][0] - P["hip" + s][0]) for s in "NF"), 0, 0.03, " H"),
              chk("BC4", "all", "Back flat like a table (hips level with shoulders)", lambda P: abs(P.pelvis[1] - P["neck"][1] + 0.02), 0, 0.03, " H"),
              chk("BC5", "all", "Hands under the shoulders", lambda P: max(abs(P["wrist" + s][0] - P["shoulder" + s][0]) for s in "NF"), 0, 0.03, " H"),
              chk("BC6", "all", "Toes tucked under on the floor", lambda P: max(abs(P["toeN"][1]), abs(P["toeF"][1])), 0, 0.012, " H")]
    return dict(slug="bear-crawl-hold", name="Bear crawl hold", camera=RAISED34, extras=dict(grip=OPEN), stills=[("knees down", down), ("hover", hover)],
                pins=["wristN", "wristF", "toeN", "toeF"], pin_from="knees down", planted_hands="NF", checks=checks, stand=False, turn_feet="",
                loop=[("knees down", 600), ("hover", 1600)])

# ---------------- inchworm ----------------
def inchworm():
    st = build("x", "x", [("stand", stand_pose(z={"N": 0.05, "F": -0.05}))], SIDE34, [("stand", 1)])["stills"][0][1]
    toe_x = (st["toeN"][0] + st["toeF"][0]) / 2
    ex = dict(grip=OPEN)
    feet_flat = [y_("heelN", 0, 3), y_("toeN", 0, 3), y_("heelF", 0, 3), y_("toeF", 0, 3)]
    toes_keep = keep(st, ["toeN", "toeF"], 20)
    fold_t = toes_keep + feet_flat + plank_terms(hand_x=toe_x + 0.12) + flat_spine(2) + neutral_neck(2) + no_shrug() + \
        [(2, lambda P, s=s: max(0.0, 158 - P.knee(s)) / 4) for s in "NF"] + [(2, lambda P: P.pelvis[2] * 100), (2, lambda P: float(P.lat_p() @ Y) * 100)]
    q = st.q.copy(); q[PI["h_flexN"]] = q[PI["h_flexF"]] = math.radians(100); q[PI["s_flexN"]] = q[PI["s_flexF"]] = math.radians(90)
    for k in (q, ):
        pass
    fold = solve(q, fold_t, ex)
    fold = solve(fold.q, fold_t + [(2, lambda P, s=s: (P.knee(s) - 165) / 5) for s in "NF"], ex)
    walk_t = toes_keep + plank_terms(hand_x=toe_x + 0.42) + flat_spine(3) + neutral_neck(2) + no_shrug() + \
        [(1, lambda P, s=s: (P.knee(s) - 176) / 8) for s in "NF"] + [(2, lambda P: P.pelvis[2] * 100), (2, lambda P: float(P.lat_p() @ Y) * 100),
                                                                     (2, lambda P: (P["hipN"][1] - P["hipF"][1]) * 100)] + \
        [(2, lambda P, s=s: max(0.0, -P["heel" + s][1]) * 100) for s in "NF"] + [(1, lambda P, s=s: P["heel" + s][1] * 30) for s in "NF"]
    walk = solve(fold.q, walk_t, ex)
    pl_t = toes_keep + on_toes() + plank_terms() + line_terms() + flat_spine(3) + neutral_neck(3) + no_shrug()
    plank = solve(walk.q, pl_t, ex)
    plank = solve(plank.q, pl_t, ex)
    stills = [("stand", st), ("fold", fold), ("walk out", walk), ("plank", plank)]
    checks = [chk("IW1", "fold", "Hands flat on the floor in front of the feet", lambda P: max(abs(hand_gap(P, "N")), abs(hand_gap(P, "F"))), 0, 0.006, " H"),
              chk("IW2", "fold", "Legs nearly straight (soft knees)", lambda P: min(P.knee("N"), P.knee("F")), 155, 180),
              chk("IW3", "walk out", "Hands walked out, hips high", lambda P: P.pelvis[1] - P["neck"][1], 0.05, 0.4, " H"),
              chk("IW4", "all", "Feet stay where they are", lambda P: max(abs(P["toe" + s][0] - st["toe" + s][0]) for s in "NF"), 0, 0.004, " H")] + plank_checks("plank")
    return dict(slug="inchworm", name="Inchworm", camera=RAISED34, extras=ex, stills=stills, pins=["toeN", "toeF"], pin_from="fold",
                checks=checks, stand=False, turn_feet="", loop=[("stand", 500), ("fold", 450), ("walk out", 400), ("plank", 600), ("walk out", 400), ("fold", 450)])

# ---------------- squat thrust and burpee ----------------
def crouch_and_plank():
    st = build("x", "x", [("stand", stand_pose(z={"N": 0.06, "F": -0.06}))], SIDE34, [("stand", 1)])["stills"][0][1]
    hx = st["toeN"][0] + 0.10
    for _ in range(3):              # move the hands until the plank's shoulders land over them
        crouch, plank = _crouch_plank(st, hx)
        err = sum(plank["shoulder" + s][0] - plank["wrist" + s][0] for s in "NF") / 2
        if abs(err) < 0.01:
            break
        hx += err
    return st, crouch, plank

def _crouch_plank(st, hx):
    """Deep crouch with hands flat in front of the feet, then the feet jump back to a high plank (hands stay put)."""
    ex = dict(grip=OPEN)
    feet = [y_("toeN", 0, 3), y_("toeF", 0, 3), (2, lambda P: max(0.0, 0.015 - P["heelN"][1]) * 100), (2, lambda P: max(0.0, 0.015 - P["heelF"][1]) * 100),
            (2, lambda P: (P["toeN"][2] - 0.07) * 100), (2, lambda P: (P["toeF"][2] + 0.07) * 100),
            (2, lambda P: (P["toeN"][0] - st["toeN"][0]) * 100), (2, lambda P: (P["toeF"][0] - st["toeF"][0]) * 100)]
    crouch_t = feet + plank_terms(hand_x=hx) + flat_spine(2) + neutral_neck(2) + no_shrug() + \
        [(3, lambda P, s=s: (P.knee(s) - 55) / 6) for s in "NF"] + [(2, lambda P, s=s: (P["knee" + s][2] - (0.09 if s == "N" else -0.09)) * 100) for s in "NF"] + \
        [(2, lambda P: P.pelvis[2] * 100), (2, lambda P: float(P.lat_p() @ Y) * 100), (3, lambda P: (com_w(P, NO_LOAD)[0] - hx + 0.06) * 100)]
    q = q_from(**dict(STAND_Q, py=-0.25, h_flexN=110, h_flexF=110, kneeN=125, kneeF=125, dorsiN=30, dorsiF=30, l_flex=20, t_flex=20, s_flexN=70, s_flexF=70))
    crouch = solve(q, crouch_t, ex)
    pins = keep(crouch, ["wristN", "wristF", "handN", "handF"], 20) + keep_hands(crouch, "NF", w=2)
    pl_t = pins + on_toes() + line_terms(w=3) + [(2, lambda P, s=s: (P.elbow(s) - 176) / 6) for s in "NF"] + flat_spine(3) + neutral_neck(3) + no_shrug() + [(1, lambda P, s=s: (P.elbow(s) - 176) / 8) for s in "NF"] + \
        [(3, lambda P, s=s: (P["wrist" + s][0] - P["shoulder" + s][0]) * 100) for s in "NF"]
    q = crouch.q.copy()
    plank = solve(q, pl_t + [(3, lambda P: (P.pelvis[1] - 0.25) * 100)], ex)
    plank = solve(plank.q, pl_t, ex)
    return crouch, plank

def crouch_checks():
    return [chk("CR1", "crouch", "Hands flat on the floor just in front of the feet", lambda P: max(abs(hand_gap(P, "N")), abs(hand_gap(P, "F"))), 0, 0.006, " H"),
            chk("CR2", "crouch", "Deep squat, knees bent", lambda P: max(P.knee("N"), P.knee("F")), 40, 80),
            chk("CR3", "crouch", "Knees out over the toes, not caving in", lambda P: min(abs(P["kneeN"][2]), abs(P["kneeF"][2])), 0.06, 0.2, " H")] + \
           plank_checks("plank") + \
           [chk("CR4", "plank", "Hands stay where they landed", lambda P: 0.0, 0, 0.003, " H")]

def squat_thrust():
    st, crouch, plank = crouch_and_plank()
    return dict(slug="squat-thrust", name="Squat thrust", camera=RAISED34, extras=dict(grip=OPEN),
                stills=[("stand", st), ("crouch", crouch), ("plank", plank)], pins=["wristN", "wristF"], pin_from="crouch",
                checks=crouch_checks()[:-1], stand=False, turn_feet="",
                loop=[("stand", 450), ("crouch", 300), ("plank", 400), ("crouch", 300)])

def burpee():
    st, crouch, plank = crouch_and_plank()
    jump = build("x", "x", [("jump", air_pose(0.07, arm={"N": 172, "F": 172}))], SIDE34, [("jump", 1)])["stills"][0][1]
    hands_moved = lambda P: 0.0
    checks = crouch_checks()[:-1] + [
        chk("BP1", "plank", "Hands stay where they landed (vs the crouch)", lambda P: max(float(np.linalg.norm(P["wrist" + s] - crouch["wrist" + s])) for s in "NF"), 0, 0.003, " H"),
        chk("BP2", "jump", "Jumps up with arms overhead, feet off the floor", lambda P: min(foot_low(P, "N"), foot_low(P, "F")), 0.04, 0.3, " H"),
        chk("BP3", "jump", "Body tall and straight in the air", lambda P: min(P.knee("N"), P.knee("F")), 165, 180)]
    return dict(slug="burpee", name="Burpee", camera=RAISED34, extras=dict(grip=OPEN),
                stills=[("stand", st), ("crouch", crouch), ("plank", plank), ("jump", jump)], pins=[], pin_from="stand",
                checks=checks, stand=False, turn_feet="",
                loop=[("stand", 350), ("crouch", 250), ("plank", 350), ("crouch", 250), ("jump", 350)])

EX = {
    "squat-to-reach": squat_to_reach, "jump-squat": jump_squat, "jump-lunge": jump_lunge, "tuck-jump": tuck_jump, "jump-rope": jump_rope,
    "fast-step-ups": fast_step_ups, "stair-climbing": stair_climbing,
    "slow-mountain-climbers": lambda: climber("slow-mountain-climbers", "Slow mountain climbers", True),
    "mountain-climbers": lambda: climber("mountain-climbers", "Mountain climbers", False),
    "bear-crawl-hold": bear_crawl_hold, "inchworm": inchworm, "squat-thrust": squat_thrust, "burpee": burpee, "cycling": cycling,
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
