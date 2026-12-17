"""Batch 6b: resistance bands, lower body and core (12 moves).
Reuses approved poses where the band only changes the prop: dumbbell front squat (band front squat, and band squat
with the hands moved to the shoulders), dumbbell Romanian deadlift (band RDL, and the hinge for the pull-through),
bodyweight good morning (band looped behind the neck), bird dog's table (kickback), superman's rest (lying leg curl).
New: split squat, glute bridge, side walk (loop band above the knees), seated leg extension, Pallof press."""
import os, sys, json, math, time, traceback
import numpy as np
from paths import OUT_ROOT
from rig import fk, q_from, PI, mirror_q, dumbbell, keep_hands
from model3d import unit, L
from draw3d import Camera
import b2a, b2c, b4a, b4b, b4c, b4d, b5a, b6a
from b2a import X, Y, Z, chk, deg_, palm, aim, keep, y_, solve, no_shrug, STAND_Q, medial, seat_gap
from b2c import com_w, ball
from b4a import NO_LOAD
from b4b import qr, flat_hand, hand_gap, side_spheres, low, OPEN, FIST2, SHOULDER_W
from b4c import neutral_neck, flat_spine, shoulders_down, bridge_line, hip_lift, thigh_up
from b4d import lean_fwd, hands_on_hips, on_hips_chk
from b5a import build, foot_low, arm_fwd, SIDE34
from b6a import (body_spheres, route, band_clear, rods_from, handle_rods, attach, under_foot, band_feet, door, anchor_box,
                 anchored_paths, anchored_rods, band_check, from_dumbbell, wrist_at, elbow_at, both, stance, with_extra,
                 shrug_chk, FRONT34, FRONT_LOW, BAND, BAND_R, HANDLE)

OUT = os.path.join(OUT_ROOT, "batch6b")
FIST = {"N": "fist", "F": "fist"}
BODY = ["headC", "neck", "chest", "waist", "hipN", "hipF", "kneeN", "kneeF", "ankleN", "ankleF", "heelN", "toeN", "heelF", "toeF"]
def TRUE_SIDE(): return b2a.TRUE_SIDE() if callable(b2a.TRUE_SIDE) else b2a.TRUE_SIDE

def rearm(P0, terms, ex, w=20):
    """Same body, new arm position."""
    return solve(P0.q, keep(P0, BODY, w) + terms + no_shrug(), ex)

def rack_terms():
    """Fists in front of the shoulders, elbows down along the front of the chest."""
    def wt(P, s):
        sg = 1 if s == "N" else -1
        return P["shoulder" + s] + 0.085 * P.ant_t() - 0.02 * P.up_t() - sg * 0.01 * P.lat_s()
    def et(P, s):
        return P["shoulder" + s] + 0.07 * P.ant_t() - 0.17 * P.up_t()
    return [(4, lambda P, s=s: list((P["wrist" + s] - wt(P, s)) * 100)) for s in "NF"] + \
           [(2, lambda P, s=s: list((P["elbow" + s] - et(P, s)) * 100)) for s in "NF"] + \
           [(1, lambda P, s=s: aim(P, palm(P, s), medial(P, s)) / 10) for s in "NF"], wt

def from_stills(src, slug, name, stills, checks, ex, rods, loop, **kw):
    sp = dict(src, slug=slug, name=name, stills=stills, checks=checks, extras=dict(ex, rods=rods), loop=loop)
    sp.update(kw)
    return sp

# ---------------- squats ----------------
def band_front_squat():
    return from_dumbbell("dumbbell-front-squat", "band-front-squat", "Band front squat", mod=b2c)

def band_squat():
    src = b2c.EX["dumbbell-front-squat"]()
    ex = dict(grip=FIST)
    terms, wt = rack_terms()
    stills = [(n, rearm(P, terms, ex)) for n, P in src["stills"]]
    keepids = {"FS1", "FS2", "FS3", "FS5", "FS12", "FS11", "FS6", "FS9", "FS10"}
    checks = [c for c in src["checks"] if c["id"] in keepids] + [
        chk("BS1", "all", "Hands stay at the shoulders the whole time", lambda P: max(float(np.linalg.norm(P["wrist" + s] - wt(P, s))) for s in "NF"), 0, 0.035, " H"),
        chk("BS2", "all", "Feet about shoulder-width so the band can't slip", lambda P: abs(P["ankleN"][2] - P["ankleF"][2]) / SHOULDER_W, 0.85, 1.3, "x"),
        band_check(lambda P: band_feet(P))]
    rods = lambda P: handle_rods(P) + rods_from(band_feet(P), body_spheres(P))
    return from_stills(src, "band-squat", "Band squat", stills, checks, ex, rods, src["loop"])

def band_split_squat():
    hands = rack_terms()[0]
    top = dict(contact={"N": "flat", "F": "toes"}, heel_up=0.07, x={"N": 0.21, "F": -0.30}, z={"N": 0.07, "F": -0.07}, pelvis=(-0.04, 0),
               thigh={"N": 30, "F": -22}, knee={"N": 155, "F": 150}, lean=3, balance=True, extra=hands,
               q0=dict(h_flexN=30, kneeN=25, h_flexF=-20, kneeF=30, s_flexN=60, s_flexF=60, elbowN=140, elbowF=140))
    bottom = dict(contact={"N": "flat", "F": "toes"}, heel_up=0.07, x={"N": 0.21, "F": -0.30}, z={"N": 0.07, "F": -0.07}, pelvis=(-0.03, 0),
                  thigh={"N": 86, "F": -6}, knee={"N": 90, "F": 88}, lean=6, balance=True,
                  extra=hands + [(3, lambda P: (P.pelvis[1] - 0.31) * 100)],
                  q0=dict(h_flexN=85, kneeN=90, h_flexF=-10, kneeF=85, s_flexN=60, s_flexF=60, elbowN=140, elbowF=140))
    def path(P):
        ex_, un = under_foot(P, "N")
        out = []
        for s, dz in (("N", 0.03), ("F", -0.03)):
            e = ex_ + np.array([0, 0, dz]); u = un + np.array([0, 0, dz * 0.5])
            out.append([attach(P, s, e), e, u])
        return out
    low_knee = lambda P: low(side_spheres(P, "F", "sh"))
    sp = build("band-split-squat", "Band split squat", [("top", top), ("bottom", bottom)], SIDE34, [("top", 650), ("bottom", 650)],
               [chk("SQ1", "bottom", "Back knee lowers toward the floor", low_knee, 0.01, 0.07, " H"),
                chk("SQ2", "bottom", "Front knee over the ankle", lambda P: P["kneeN"][0] - P["ankleN"][0], -0.03, 0.06, " H"),
                chk("SQ3", "all", "Stay upright", lean_fwd, -2, 12),
                chk("SQ4", "all", "Hands stay at the shoulders (the band doesn't pull them forward)",
                    lambda P: max(float(np.linalg.norm(P["wrist" + s] - (P["shoulder" + s] + 0.085 * P.ant_t() - 0.02 * P.up_t()))) for s in "NF"), 0, 0.035, " H"),
                chk("SQ5", "top", "Long split stance", lambda P: P["ankleN"][0] - P["ankleF"][0], 0.42, 0.6, " H"),
                band_check(path)], grip=FIST, one_side=True)
    sp["extras"]["rods"] = lambda P: handle_rods(P) + rods_from(path(P), body_spheres(P))
    return sp

# ---------------- hinges ----------------
def band_rdl():
    return from_dumbbell("dumbbell-romanian-deadlift", "band-romanian-deadlift", "Band Romanian deadlift", mod=b2c)

def band_good_morning():
    src = b4a.EX["bodyweight-good-morning"]()
    ex = dict(grip=FIST)
    terms, wt = rack_terms()
    stills = [(n, rearm(P, terms, ex)) for n, P in src["stills"]]
    def path(P):
        nape = P["neck"] - 0.055 * P.ant_t() + 0.01 * P.up_t()
        out = []
        for s in "NF":
            top = P["shoulder" + s] + 0.05 * P.up_t() - 0.01 * P.ant_t()
            ex_, un = under_foot(P, s)
            out.append([un, ex_, dumbbell(P, s)[0], top, nape])
        return out
    checks = [c for c in src["checks"] if c["id"] not in ("GM1", "GM2", "GM2b")] + [
        chk("BG1", "all", "Band resting across the upper back behind the neck, hands holding it at the shoulders",
            lambda P: max(float(np.linalg.norm(P["wrist" + s] - wt(P, s))) for s in "NF"), 0, 0.03, " H"),
        band_check(path)]
    rods = lambda P: handle_rods(P, "") + rods_from(path(P), body_spheres(P))
    return from_stills(src, "band-good-morning", "Band good morning", stills, checks, ex, rods, src["loop"])

def band_pull_through():
    DX = -0.62; A = np.array([DX + 0.012, 0.10, 0.0])
    src = b2c.EX["dumbbell-romanian-deadlift"]()
    S = dict(src["stills"])
    ex = dict(grip=FIST, boxes=[door(x=DX, face="+x")])
    def hands(target):
        return [(4, lambda P, s=s: list((P["wrist" + s] - (target(P) + np.array([0, 0, 0.03 if s == "N" else -0.03]))) * 100)) for s in "NF"] + \
               [(3, lambda P, s=s: (P.elbow(s) - 172) / 4) for s in "NF"] + [(1, lambda P, s=s: aim(P, palm(P, s), medial(P, s)) / 10) for s in "NF"]
    between = lambda P: (P["kneeN"] + P["kneeF"]) / 2 + np.array([-0.03, 0.03, 0.0])
    front = lambda P: P.pelvis + 0.15 * P.ant_p() - 0.11 * P.up_l()
    def body(P0, n):
        return rearm(P0, hands(between if n == "bottom" else front) + flat_spine(5), ex, w=14)
    stand = body(S["stand"], "stand"); bottom = body(S["bottom"], "bottom")
    grip = lambda P: (dumbbell(P, "N")[0] + dumbbell(P, "F")[0]) / 2
    path = lambda P: [[grip(P), A]]
    checks = [chk("PT1", "bottom", "Hips pushed back (not squatting down)", lambda P: P["heelN"][0] - P.pelvis[0], 0.0, 0.3, " H"),
              chk("PT2", "bottom", "Knees only slightly bent", lambda P: min(P.knee("N"), P.knee("F")), 145, 175),
              chk("PT3", "bottom", "Hands go back between the legs", lambda P: max(abs(P["wrist" + s][2]) for s in "NF"), 0, 0.05, " H"),
              chk("PT4", "all", "Arms stay straight; the hips do the work", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("PT5", "stand", "Stands tall at the top, knees nearly straight", lambda P: min(P.knee("N"), P.knee("F")), 158, 180),
              chk("PT6", "stand", "Hips all the way forward, torso upright", lean_fwd, -3, 8),
              chk("PT7", "all", "Back flat (lower vs upper back)", lambda P: abs(deg_(P, "l_flex") - deg_(P, "t_flex")), 0, 6),
              band_check(path)]
    def rods(P):
        g = grip(P)
        return [(dumbbell(P, "N")[0] + 0.02 * Z, dumbbell(P, "F")[0] - 0.02 * Z, 0.012, HANDLE)] + rods_from(path(P), body_spheres(P))
    return dict(slug="band-pull-through", name="Band pull-through", camera=TRUE_SIDE, extras=dict(ex, rods=rods, boxes=[door(x=DX, face="+x"), anchor_box(A)]),
                stills=[("stand", stand), ("bottom", bottom)], pins=["heelN", "toeN", "heelF", "toeF"], pin_from="stand", checks=checks,
                loop=[("stand", 600), ("bottom", 650)])

# ---------------- glute bridge (band across the hips, ends held to the floor) ----------------
def banded_glute_bridge():
    ex = dict(grip=OPEN)
    back = [(4, lambda P: shoulders_down(P) * 100), (2, lambda P: (P["shoulderN"][0] - P["shoulderF"][0]) * 100)]
    arms = [(2, lambda P, s=s: low(side_spheres(P, s, "hand")) * 100) for s in "NF"] + \
           [(2, lambda P, s=s: (P.elbow(s) - 172) / 6) for s in "NF"] + [(1, lambda P, s=s: (1 + float(palm(P, s) @ Y)) * 10) for s in "NF"] + \
           [(3, lambda P, s=s: max(0.0, 0.26 - float((P["wrist" + s] - P["shoulder" + s]) @ -P.up_t())) * 100) for s in "NF"] + \
           [(2, lambda P, s=s: (abs(float((P["wrist" + s] - P.pelvis) @ Z)) - 0.15) * 100) for s in "NF"]
    feet = [(3, lambda P, s=s: P["heel" + s][1] * 100) for s in "NF"] + [(3, lambda P, s=s: P["toe" + s][1] * 100) for s in "NF"] + \
           [(2, lambda P, s=s: (P["ankle" + s][2] - (0.08 if s == "N" else -0.08)) * 100) for s in "NF"]
    level = [(3, lambda P: (P["hipN"][1] - P["hipF"][1]) * 100), (2, lambda P: float(P.lat_p() @ X) * 100), (1, lambda P: P.pelvis[2] * 100)]
    spine = [(3, lambda P: deg_(P, "t_flex") / 3), (3, lambda P: deg_(P, "l_flex") / 3), (1, lambda P: deg_(P, "n_flex") / 3),
             (3, lambda P: deg_(P, "n_turn") / 3), (3, lambda P: deg_(P, "n_bend") / 3)]
    base = back + arms + feet + level + spine
    q0 = qr((0, 1, 0), (-1, 0, 0), px=0.0, py=0.18, h_flexN=60, h_flexF=60, kneeN=80, kneeF=80, s_flexN=0, s_flexF=0, pronN=0, pronF=0)
    up_t = base + [(3, lambda P, s=s: (P.knee(s) - 80) / 4) for s in "NF"] + [(4, lambda P: (bridge_line(P, "NF") - 177) / 4), (4, lambda P: (hip_lift(P) - 0.13) * 100)]
    up = solve(q0, up_t, ex); up = solve(up.q, up_t, ex)
    pins = keep(up, ["shoulderN", "shoulderF", "heelN", "heelF", "toeN", "toeF", "wristN", "wristF", "handN", "handF"], 10)
    q = up.q.copy(); q[PI["h_flexN"]] = q[PI["h_flexF"]] = math.radians(95)
    down = solve(q, pins + base + [(4, lambda P: hip_lift(P) * 100)], ex)
    def hip_pts(P):
        c = P.pelvis + 0.075 * P.ant_p() + 0.01 * P.up_l()
        return [c + 0.09 * P.lat_p(), c - 0.09 * P.lat_p()]
    def path(P):
        a, b = hip_pts(P)
        hN = P.p("palmN") * np.array([1, 0, 1]) + np.array([0, 0.005, 0]); hF = P.p("palmF") * np.array([1, 0, 1]) + np.array([0, 0.005, 0])
        sgn = 1 if a[2] > b[2] else -1
        return [[hN, a if sgn > 0 else b, b if sgn > 0 else a, hF]]
    checks = [chk("GB1", "up", "Hips high: shoulders, hips and knees in one line", lambda P: bridge_line(P, "NF"), 168, 180),
              chk("GB2", "down", "Starts with the hips on the floor", hip_lift, -0.004, 0.012, " H"),
              chk("GB3", "all", "Feet flat, pushing through the heels", lambda P: max(abs(P[n][1]) for n in ("heelN", "heelF", "toeN", "toeF")), 0, 0.01, " H"),
              chk("GB4", "up", "No lower-back arch: the bottom does the lifting", lambda P: abs(deg_(P, "l_flex")), 0, 8),
              chk("GB5", "all", "Shoulders and head stay on the floor", lambda P: abs(shoulders_down(P)), 0, 0.02, " H"),
              chk("GB6", "all", "Hands pin the band ends to the floor beside the hips", lambda P: max(abs(low(side_spheres(P, s, "hand"))) for s in "NF"), 0, 0.012, " H"),
              chk("GB9", "up", "Hips lifted well off the floor", hip_lift, 0.10, 0.2, " H"),
              chk("GB7", "up", "Knees bent about 80-100°", lambda P: P.knee("N"), 70, 105),
              chk("GB8", "all", "Hips level", lambda P: abs(P["hipN"][1] - P["hipF"][1]), 0, 0.015, " H"),
              chk("GB10", "all", "Head resting on the floor; the chin may tuck a little as the hips lift",
                  lambda P: max(abs(low([(P["headC"], 0.064)])), max(0.0, deg_(P, "n_flex") - 25)), 0, 0.012),
              band_check(path)]
    return dict(slug="banded-glute-bridge", skip=["0.8"], name="Banded glute bridge", camera=b4c.SIDE_HI, extras=dict(ex, rods=lambda P: rods_from(path(P), body_spheres(P))),
                stills=[("down", down), ("up", up)], pins=["heelN", "heelF", "shoulderN", "shoulderF"], pin_from="down", head_rule="on_floor",
                checks=checks, stand=False, turn_feet="", loop=[("down", 600), ("up", 750)])

# ---------------- side walk (loop band just above the knees) ----------------
def loop_band(P, f=0.78):
    """A loop band around both thighs just above the knees."""
    c = {s: P["hip" + s] + f * (P["knee" + s] - P["hip" + s]) for s in "NF"}
    r = 0.047 + (0.032 - 0.047) * f + 0.007
    pts = []
    ant = P.ant_p()
    for s, sg in (("N", 1), ("F", -1)):
        lat = sg * P.lat_p()
        angs = np.linspace(-90, 90, 9) if s == "N" else np.linspace(90, 270, 9)
        for a in angs:
            t = math.radians(a)
            pts.append(c[s] + r * (math.cos(t) * P.lat_p() + math.sin(t) * ant))
    pts.append(pts[0])
    return [(pts[i], pts[i + 1], 0.009, BAND) for i in range(len(pts) - 1)]

def banded_side_walk():
    base = dict(knee={"N": 145, "F": 145}, lean=16, extra=hands_on_hips(), palms_in=True)
    two = dict(base, contact={"N": "flat", "F": "flat"}, balance=True)
    ready = dict(two, z={"N": 0.12, "F": -0.12}, pelvis=(0, 0.0))
    wide = dict(two, z={"N": 0.32, "F": -0.12}, pelvis=(0, 0.10))
    trail = dict(base, knee={"N": 150, "F": 145}, contact={"N": "flat"}, z={"N": 0.32, "F": 0.06}, pelvis=(0, 0.17), clear={"F": 0.025}, thigh={"N": 28, "F": 28}, x={"F": 0.0})
    close = dict(two, z={"N": 0.32, "F": 0.08}, pelvis=(0, 0.20))
    back = dict(base, knee={"N": 145, "F": 150}, contact={"F": "flat"}, z={"N": 0.14, "F": -0.12}, pelvis=(0, 0.03), clear={"N": 0.025}, thigh={"N": 28, "F": 28}, x={"N": 0.0})
    stills = [("ready", ready), ("step out", wide), ("trail foot follows", trail), ("stance again", close), ("lead foot comes back", back)]
    sp = build("banded-side-walk", "Banded side walk", stills, b2a.FRONT,
               [("ready", 300), ("step out", 300), ("trail foot follows", 220), ("stance again", 300), ("step out", 300), ("lead foot comes back", 220)],
               [chk("SW1", "all", "Stays low: knees bent, hips back", lambda P: max(P.knee("N"), P.knee("F")), 130, 160),
                chk("SW2", "all", "Feet never come together (band stays tight)", lambda P: abs(P["ankleN"][2] - P["ankleF"][2]), 0.20, 0.6, " H"),
                chk("SW3", "step out", "Small step sideways", lambda P: abs(P["ankleN"][2] - P["ankleF"][2]), 0.36, 0.5, " H"),
                chk("SW4", "all", "Toes point forward", lambda P: max(abs(math.degrees(math.atan2((P["toe" + s] - P["heel" + s])[2], (P["toe" + s] - P["heel" + s])[0]))) for s in "NF"), 0, 15),
                on_hips_chk()], grip=OPEN)
    sp["extras"]["rods"] = loop_band
    return sp

# ---------------- kickback (on all fours, band from the hand to the foot) ----------------
def band_kickback():
    bd = b4b.EX["bird-dog"]()
    table = dict(bd["stills"])["table"]
    ex = dict(grip=OPEN)
    pins = keep(table, ["wristN", "wristF", "handN", "handF", "kneeF", "toeF"], 8) + keep_hands(table, "NF", w=2)
    tilt = lambda P: math.degrees(math.asin(max(-1, min(1, float(P.up_t() @ Y)))))
    hold = [(3, lambda P, v=tilt(table): (tilt(P) - v) / 3), (3, lambda P: deg_(P, "t_flex") / 3), (3, lambda P: deg_(P, "l_flex") / 3),
            (3, lambda P: (P["hipN"][1] - P["hipF"][1]) * 100), (2, lambda P: deg_(P, "n_flex") / 4), (2, lambda P: deg_(P, "n_turn") / 4)]
    kick = [(3, lambda P: (P["kneeN"][1] - P["hipN"][1]) * 100), (2, lambda P: (P["kneeN"][2] - P["hipN"][2]) * 100),
            (3, lambda P: (P.knee("N") - 90) / 4), (2, lambda P: (deg_(P, "dorsiN") - 0) / 6)]
    q = table.q.copy(); q[PI["h_flexN"]] = math.radians(-10)
    top = solve(q, pins + hold + kick + [(2, lambda P, s=s: (P.elbow(s) - 175) / 6) for s in "NF"], ex)
    def path(P):
        h = P.p("palmN") * np.array([1, 0, 1]) + np.array([0, 0.005, 0])
        fd = unit(P["toeN"] - P["heelN"])
        ank = P["ankleN"] + 0.03 * fd          # front of the ankle (the band loops round it)
        return [[h, ank]]
    ang_h = lambda a, b: math.degrees(math.atan2(float(b[1] - a[1]), float(np.hypot(b[0] - a[0], b[2] - a[2]))))
    checks = [chk("KB1", "kick", "Thigh lifts back to level with the back, not higher (no arch)", lambda P: ang_h(P["hipN"], P["kneeN"]), -10, 8),
              chk("KB2", "kick", "Knee stays bent about 90°", lambda P: P.knee("N"), 75, 105),
              chk("KB3", "all", "Back flat, the same tilt as on all fours", lambda P: abs(tilt(P) - tilt(table)), 0, 5),
              chk("KB4", "all", "Hips level (only the leg moves)", lambda P: abs(P["hipN"][1] - P["hipF"][1]), 0, 0.02, " H"),
              chk("KB5", "kick", "Lower back doesn't arch", lambda P: abs(deg_(P, "l_flex")), 0, 6),
              chk("KB6", "all", "Arms straight, hands flat (holding the band)", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              band_check(path)]
    return dict(slug="band-kickback", name="Band kickback", camera=b4b.RAISED_SIDE, extras=dict(ex, rods=lambda P: rods_from(path(P), body_spheres(P))),
                stills=[("table", table), ("kick", top)], pins=["wristN", "wristF", "kneeF", "toeF"], pin_from="table", planted_hands="NF",
                checks=checks, stand=False, turn_feet="", loop=[("table", 600), ("kick", 800)])

# ---------------- lying leg curl (face down, band from a low anchor round the ankles) ----------------
def lying_leg_curl():
    sm = b4b.EX["superman"]()
    rest = dict(sm["stills"])["rest"]
    ex = dict(grip=OPEN)
    upper = keep(rest, ["headC", "neck", "chest", "wristN", "wristF", "handN", "handF", "shoulderN", "shoulderF"], 10)
    hipsdown = [(4, lambda P: b4b.torso_low(P, -0.06, 0.12) * 100), (3, lambda P: (P["hipN"][1] - P["hipF"][1]) * 100)]
    thighs = [(3, lambda P, s=s: low(side_spheres(P, s, "th")) * 100) for s in "NF"] + \
             [(2, lambda P, s=s: (P["knee" + s][2] - (0.06 if s == "N" else -0.06)) * 100) for s in "NF"] + \
             [(1, lambda P, s=s: (deg_(P, "dorsi" + s) + 10) / 6) for s in "NF"]
    def curl(k):
        q = rest.q.copy()
        for s in "NF":
            q[PI["knee" + s]] = math.radians(180 - k)
        return solve(q, upper + hipsdown + thighs + [(3, lambda P, s=s: (P.knee(s) - k) / 4) for s in "NF"], ex)
    straight = curl(170); mid = curl(120); top = curl(68)
    toe_x = min(straight["toeN"][0], straight["toeF"][0])
    DX = toe_x - 0.30; A = np.array([DX + 0.012, 0.06, 0.0])
    def path(P):
        out = []
        for s in "NF":
            d = unit(P["heel" + s] - P["toe" + s])
            out.append(P["ankle" + s] + 0.035 * d)
        m = (out[0] + out[1]) / 2
        return [[m, A]]
    def rods(P):
        pts = []
        for s in "NF":
            d = unit(P["heel" + s] - P["toe" + s])
            pts.append(P["ankle" + s] + 0.035 * d)
        loop = [(pts[0], pts[1], BAND_R, BAND)]
        return loop + rods_from(path(P), body_spheres(P))
    checks = [chk("LC1", "straight", "Starts with the legs straight", lambda P: min(P.knee("N"), P.knee("F")), 160, 180),
              chk("LC2", "curl", "Heels pulled toward the bottom", lambda P: max(P.knee("N"), P.knee("F")), 55, 80),
              chk("LC3", "all", "Hips pressed into the floor", lambda P: b4b.torso_low(P, -0.06, 0.12), -0.004, 0.012, " H"),
              chk("LC4", "all", "Thighs stay on the floor", lambda P: max(low(side_spheres(P, s, "th")) for s in "NF"), -0.004, 0.015, " H"),
              chk("LC5", "all", "Legs together, knees in line", lambda P: abs(P["kneeN"][2] - P["kneeF"][2]), 0.08, 0.16, " H"),
              band_check(path)]
    return dict(slug="lying-band-leg-curl", name="Lying band leg curl", camera=b4b.RAISED_SIDE,
                extras=dict(ex, rods=rods, boxes=[door(x=DX, face="+x"), anchor_box(A)]),
                stills=[("straight", straight), ("middle", mid), ("curl", top)], pins=["hipN", "hipF"], pin_from="straight",
                checks=checks, stand=False, turn_feet="", loop=[("straight", 600), ("middle", 350), ("curl", 700), ("middle", 350)])

# ---------------- seated leg extension (chair, band from the chair leg to the ankle) ----------------
SEAT = dict(c=np.array([-0.06, 0.13, 0.0]), ax=np.diag([0.15, 0.13, 0.15]), color="#8E8578")

def band_leg_extension():
    ex = dict(grip=OPEN, boxes=[SEAT])
    top = SEAT["c"][1] + SEAT["ax"][1, 1]; front = SEAT["c"][0] + SEAT["ax"][0, 0]
    def base():
        t = [(5, lambda P: seat_gap(P, SEAT) * 100), (2, lambda P: (lean_fwd(P) - 3) / 3), (2, lambda P: P.pelvis[2] * 100),
             (2, lambda P: (P.pelvis[0] - (SEAT["c"][0] - 0.06)) * 100), (2, lambda P: float(P.lat_p() @ Y) * 100), (2, lambda P: float(P.lat_p() @ X) * 100)]
        t += [(2, lambda P, s=s: (P["knee" + s][1] - P["hip" + s][1] + 0.01) * 100) for s in "NF"]          # thighs level on the seat
        t += [(2, lambda P, s=s: (P["knee" + s][2] - (0.08 if s == "N" else -0.08)) * 100) for s in "NF"]
        t += [(3, lambda P: P["heelF"][1] * 100), (3, lambda P: P["toeF"][1] * 100)]                       # other foot flat
        hand_at = lambda P, s: np.array([P.pelvis[0] + 0.02, top + 0.01, (0.17 if s == "N" else -0.17)])
        t += [(3, lambda P, s=s: list((P.p("palm" + s) - hand_at(P, s)) * 100)) for s in "NF"] + [(1, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"]
        return t + flat_spine(3) + neutral_neck(3) + no_shrug()
    q0 = q_from(**dict(STAND_Q, px=-0.12, py=top + 0.06, h_flexN=88, h_flexF=88, kneeN=90, kneeF=90))
    bent = solve(q0, base() + [(3, lambda P: (P.knee("N") - 95) / 4), (2, lambda P: (P["heelN"][1] - 0.02) * 100)], ex)
    bent = solve(bent.q, base() + [(3, lambda P: (P.knee("N") - 95) / 4), (2, lambda P: (P["heelN"][1] - 0.02) * 100)], ex)
    pins = keep(bent, ["hipN", "hipF", "kneeN", "kneeF", "heelF", "toeF"], 12)
    straight = solve(bent.q, pins + base() + [(3, lambda P: (P.knee("N") - 172) / 4), (1, lambda P: (deg_(P, "dorsiN") - 10) / 6)], ex)
    A = np.array([front - 0.005, 0.03, 0.08])
    def path(P):
        d = unit(P["heelN"] - P["toeN"])
        return [[P["ankleN"] + 0.03 * d, A]]
    def rods(P):
        return rods_from(path(P), body_spheres(P))
    checks = [chk("LE1", "straight", "Knee straightens to lift the foot forward", lambda P: P.knee("N"), 160, 180),
              chk("LE2", "bent", "Starts with the knee bent about 90°", lambda P: P.knee("N"), 80, 110),
              chk("LE3", "all", "Sitting tall", lean_fwd, -3, 12),
              chk("LE4", "all", "Thigh stays on the seat", lambda P: abs(seat_gap(P, SEAT)), 0, 0.01, " H"),
              chk("LE5", "all", "Other foot flat on the floor", lambda P: max(abs(P["heelF"][1]), abs(P["toeF"][1])), 0, 0.008, " H"),
              band_check(path)]
    return dict(slug="band-leg-extension", name="Band leg extension", camera=SIDE34, extras=dict(ex, rods=rods, boxes=[SEAT, anchor_box(A)]),
                stills=[("bent", bent), ("straight", straight)], pins=["hipN", "hipF", "heelF", "toeF"], pin_from="bent",
                checks=checks, stand=False, turn_feet="", loop=[("bent", 650), ("straight", 750)])

# ---------------- Pallof press (side anchor, press straight out, don't turn) ----------------
def pallof_press():
    DZ = -0.62; A = np.array([0.12, 0.70, DZ + 0.012])
    st = stance(palms_in=True, knee={"N": 165, "F": 165}, z={"N": 0.09, "F": -0.09})
    square = [(3, lambda P: float(P.lat_s() @ X) * 100), (3, lambda P: float(P.lat_p() @ X) * 100)]
    chest_front = lambda P: P["chest"] + 0.07 * P.ant_t()
    tuck_ = with_extra(st, square + [(4, lambda P, s=s: list((P["wrist" + s] - (chest_front(P) + np.array([0.0, -0.02, 0.028 if s == "N" else -0.028]))) * 100)) for s in "NF"] +
                       [(2, lambda P, s=s: (P["elbow" + s][1] - P["wrist" + s][1] + 0.08) * 100) for s in "NF"] + no_shrug())
    press = with_extra(st, square + [(4, lambda P, s=s: list((P["wrist" + s] - np.array([P["shoulder" + s][0] + 0.31, P["chest"][1] - 0.02, 0.028 if s == "N" else -0.028])) * 100)) for s in "NF"] +
                       [(2, lambda P, s=s: (P.elbow(s) - 172) / 5) for s in "NF"] + no_shrug())
    grip = lambda P: (dumbbell(P, "N")[0] + dumbbell(P, "F")[0]) / 2
    path = lambda P: [[grip(P), A]]
    turn = lambda P: math.degrees(math.asin(min(1, abs(float(P.lat_s() @ X)))))
    sp = build("band-pallof-press", "Band Pallof press", [("at chest", tuck_), ("press out", press)], FRONT34, [("at chest", 650), ("press out", 1400)],
               [chk("PP1", "all", "Shoulders square: the band doesn't turn you", turn, 0, 5),
                chk("PP2", "all", "Hips square", lambda P: math.degrees(math.asin(min(1, abs(float(P.lat_p() @ X))))), 0, 5),
                chk("PP3", "press out", "Arms pushed straight out in front", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
                chk("PP4", "all", "Hands stay in the middle, in line with the chest", lambda P: abs(grip(P)[2]), 0, 0.03, " H"),
                chk("PP5", "at chest", "Hands start at the chest", lambda P: float(np.linalg.norm(grip(P) - chest_front(P))), 0, 0.08, " H"),
                chk("PP6", "all", "Stand tall, knees soft", lean_fwd, -3, 8),
                band_check(path)], grip=FIST, ex=dict(boxes=[door(z=DZ)]))
    sp["extras"]["rods"] = lambda P: [(dumbbell(P, "N")[0], dumbbell(P, "F")[0], 0.012, HANDLE)] + rods_from(path(P), body_spheres(P))
    sp["extras"]["boxes"] = sp["extras"]["boxes"] + [anchor_box(A)]
    return sp

EX = {
    "band-squat": band_squat, "band-front-squat": band_front_squat, "band-split-squat": band_split_squat,
    "band-pull-through": band_pull_through, "band-romanian-deadlift": band_rdl, "band-good-morning": band_good_morning,
    "banded-glute-bridge": banded_glute_bridge, "banded-side-walk": banded_side_walk, "band-kickback": band_kickback,
    "lying-band-leg-curl": lying_leg_curl, "band-leg-extension": band_leg_extension, "band-pallof-press": pallof_press,
}
ONE_SIDE = ["band-split-squat", "band-kickback", "band-leg-extension", "band-pallof-press"]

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
        print(f"{slug:26} {len(rows)-len(bad):3}/{len(rows)}  {time.time()-t:6.1f}s  " + "; ".join(f'{b["id"]}@{b["still"]} {b["text"][:30]}={b["value"]:.3g}' for b in bad), flush=True)
        json.dump(dict(slug=slug, name=sp["name"], rows=rows, files=files), open(os.path.join(OUT, slug, "result.json"), "w"), default=float)
