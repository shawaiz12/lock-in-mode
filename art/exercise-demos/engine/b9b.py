"""Batch 9b: cardio machines and conditioning tools (7 moves): exercise bike, elliptical, rowing machine, stair climber,
battle ropes, sled push, kettlebell swing.
The bike and stair climber reuse the approved bodies (cycling, stair climbing) with a gym machine drawn around them; the
kettlebell swing reuses the approved Romanian deadlift hinge; the rest are built on the rig with the same rules: wrists
locked straight where the hands grip, back flat, feet planted where they should be, props placed from each still."""
import os, sys, json, math, time, traceback
import numpy as np
from paths import OUT_ROOT
from rig import fk, q_from, PI, dumbbell, self_collision, box_pen, mirror_q
from model3d import unit, surface_spheres, torso_points, LIMB_R
from draw3d import Camera
import b2a, b3, b4b, b4d, b5b, b7a, b8a, b8b
from b2a import X, Y, Z, chk, deg_, palm, aim, keep, solve, no_shrug, STAND_Q
from b4b import side_spheres, low, SHOULDER_W
from b4c import neutral_neck, flat_spine
from b4d import lean_fwd
from b7a import cached, rearm, rearm_all, wrist_lock, wrist_chk, flat_back_chk, FIST
from b8a import FRAME, PAD, LEVER, GRIPC, grip_axis, spec
from b8b import S2, SIDECAM, ball, leg_spheres, pen_of

OUT = os.path.join(OUT_ROOT, "batch9b")
DARK = "#2B2B2B"

def ang3(a, b, c):
    u, v = unit(a - b), unit(c - b)
    return math.degrees(math.acos(max(-1.0, min(1.0, float(u @ v)))))

# ---------------- exercise bike (the approved cycling body on a stationary bike) ----------------
def exercise_bike():
    sp = b5b.cycling()
    BB, CR, SEAT, BAR, BH = b5b.BB, b5b.CRANK, b5b.SEAT_TOP, b5b.BAR, b5b.BAR_HALF
    stills = sp["stills"]
    phase = {n: b5b.BIKE_PHASE[n][1] for n, _ in stills}
    def phase_of(P):
        return min(b5b.BIKE_PHASE.values(), key=lambda v: float(np.abs(v[0] - P.q).sum()))[1]
    FLY = np.array([0.24, 0.22, 0.0])
    def rods(P):
        phi = phase_of(P)
        r = []
        base_a, base_b = np.array([-0.30, 0.02, 0.0]), np.array([0.36, 0.02, 0.0])
        for x in (-0.30, 0.36):
            r.append((np.array([x, 0.02, 0.18]), np.array([x, 0.02, -0.18]), 0.022, FRAME))
        r += [(base_a, base_b, 0.024, FRAME),
              (np.array([-0.20, 0.02, 0.0]), SEAT - np.array([0.0, 0.03, 0.0]), 0.022, FRAME),        # seat post
              (np.array([0.22, 0.02, 0.0]), BAR - np.array([0.02, 0.04, 0.0]), 0.024, FRAME),          # front post
              (BAR - np.array([0.02, 0.04, 0.0]), BAR, 0.014, FRAME), (BAR + BH * Z, BAR - BH * Z, 0.011, GRIPC),
              (BB, np.array([-0.08, 0.12, 0.0]), 0.02, FRAME), (BB, FLY, 0.016, FRAME),
              (BB + 0.05 * Z, BB - 0.05 * Z, 0.02, b5b.METAL)]
        for s in "NF":
            p = b5b.pedal(phi, s); arm_end = np.array([p[0], p[1], BB[2] + (0.045 if s == "N" else -0.045)])
            r += [(BB + np.array([0, 0, 0.045 if s == "N" else -0.045]), arm_end, 0.008, b5b.METAL), (p - 0.035 * Z, p + 0.035 * Z, 0.010, DARK)]
        return r
    def ells(P):
        return [(FLY, np.column_stack([X * 0.15, Y * 0.15, Z * 0.035]), "#3E4A5C"), (FLY, np.column_stack([X * 0.05, Y * 0.05, Z * 0.04]), "#8A9099")]
    ex = dict(sp["extras"], rods=rods, ellipsoids=ells)
    checks = [c for c in sp["checks"]]
    return dict(sp, slug="exercise-bike", name="Exercise bike", extras=ex, checks=checks,
                frame_pts=[np.array([-0.30, 0.0, 0.18]), np.array([0.40, 0.0, -0.18]), FLY + 0.16 * Y])

# ---------------- stair climber (the approved stair climbing body on a step machine) ----------------
def stair_climber():
    sp = b5b.EX["stair-climbing"]()
    boxes = sp["extras"].get("boxes", [])
    lo = np.min([b["c"] - np.abs(b["ax"]).sum(axis=1) for b in boxes], axis=0)
    hi = np.max([b["c"] + np.abs(b["ax"]).sum(axis=1) for b in boxes], axis=0)
    P0 = sp["stills"][0][1]
    RH = P0.pelvis[1] + 0.06            # handrails at about hip height
    xr0, xr1 = lo[0] - 0.05, hi[0] + 0.05
    def rods(P):
        r = []
        for g in (0.34, -0.34):
            r += [(np.array([xr0, RH, g]), np.array([xr1, RH + 0.10, g]), 0.016, FRAME),
                  (np.array([xr0, 0.0, g]), np.array([xr0, RH, g]), 0.02, FRAME),
                  (np.array([xr1, 0.0, g]), np.array([xr1, RH + 0.10, g]), 0.02, FRAME)]
        r += [(np.array([xr1, RH + 0.10, 0.34]), np.array([xr1, RH + 0.10, -0.34]), 0.016, FRAME)]
        return r
    sides = [dict(c=np.array([(lo[0] + hi[0]) / 2, hi[1] / 2, g * (hi[2] + 0.02)]), ax=np.diag([(hi[0] - lo[0]) / 2 + 0.03, hi[1] / 2 + 0.01, 0.015]), color="#3E4A5C")
             for g in (1, -1)]
    console = dict(c=np.array([xr1 + 0.03, RH + 0.22, 0.0]), ax=np.diag([0.03, 0.10, 0.16]), color="#3E4A5C")
    ex = dict(sp["extras"], rods=rods, draw_boxes=sides[1:] + [console])
    checks = sp["checks"] + [chk("ST1", "all", "Stands tall, hands free or resting lightly (not leaning on the rails)", lean_fwd, -5, 15)]
    return dict(sp, slug="stair-climber", name="Stair climber", extras=ex, checks=checks,
                frame_pts=list(sp.get("frame_pts", [])) + [np.array([xr1, RH + 0.32, 0.34]), np.array([xr0, 0.0, -0.34])])

# ---------------- kettlebell swing (the approved Romanian deadlift hinge) ----------------
KB_R = 0.062

def kettlebell_swing():
    base = dict(cached("batch7a", "barbell-romanian-deadlift"))
    ex = dict(grip=FIST)
    def handle(P):
        return (dumbbell(P, "N")[0] + dumbbell(P, "F")[0]) / 2
    def hands_together(extra):
        return [(5, lambda P: (dumbbell(P, "N")[0][2] - dumbbell(P, "F")[0][2] - 0.085) * 100),
                (5, lambda P: list((dumbbell(P, "N")[0] - dumbbell(P, "F")[0])[:2] * 100)), (4, lambda P: handle(P)[2] * 100)] + \
               grip_axis(Z) + wrist_lock(4) + [(3, lambda P, s=s: (P.elbow(s) - 174) / 4) for s in "NF"] + \
               [(1, lambda P, s=s: aim(P, palm(P, s), -P.up_t() if False else -Y) / 10) for s in "NF"] + list(extra)
    sh = lambda P: (P["shoulderN"] + P["shoulderF"]) / 2
    # bottom: hiked back between the thighs; top: arms float out to chest height
    bottom = rearm(base["bottom"], hands_together([(4, lambda P: (handle(P)[0] - (P.pelvis[0] + 0.03)) * 100),
                                                   (3, lambda P: (handle(P)[1] - (P["kneeN"][1] + 0.03)) * 100)]), ex)
    mid = rearm(base["middle"], hands_together([(4, lambda P: aim(P, unit(handle(P) - sh(P)), -Y) / 6)]), ex)
    S0 = base["stand"]
    top_t = keep(S0, ["heelN", "toeN", "heelF", "toeF", "ankleN", "ankleF"], 20) + [(4, lambda P, s=s: (P.knee(s) - 176) / 4) for s in "NF"] + \
            [(4, lambda P: lean_fwd(P) / 2), (3, lambda P: (P.com()[0] - (S0["heelN"][0] + S0["toeN"][0]) / 2 - 0.02) * 100),
             (2, lambda P: P.pelvis[2] * 100), (2, lambda P: float(P.lat_p() @ Y) * 100)] + flat_spine(5) + neutral_neck(3) + no_shrug(3) + \
            hands_together([(5, lambda P: (handle(P)[1] - (sh(P)[1] - 0.03)) * 100)])
    top = solve(S0.q, top_t, ex); top = solve(top.q, top_t, ex)
    stills = [("bottom", bottom), ("middle", mid), ("top", top)]
    def bell(P):
        h = handle(P)
        d = unit(h - sh(P))
        return h + (KB_R + 0.035) * d, d
    def rods(P):
        c = handle(P)
        b, d = bell(P)
        return [(c - 0.06 * Z, c + 0.06 * Z, 0.009, DARK), (c - 0.06 * Z, b - 0.03 * Z, 0.009, DARK), (c + 0.06 * Z, b + 0.03 * Z, 0.009, DARK)]
    def ells(P):
        b, d = bell(P)
        return [(b, np.diag([KB_R, KB_R, KB_R]), DARK)]
    bell_clear = lambda P: max(0.0, max(KB_R + r - float(np.linalg.norm(bell(P)[0] - c)) for c, r in leg_spheres(P)))
    checks = [chk("KB1", "bottom", "Hinges at the hips (not a squat): torso well forward, shins near upright", lean_fwd, 45, 80),
              chk("KB2", "bottom", "Bell hiked back between the thighs", lambda P: handle(P)[0] - P.pelvis[0], -0.15, 0.08, " H"),
              chk("KB3", "top", "Stands tall at the top: hips and knees straight, no leaning back", lambda P: abs(lean_fwd(P)) + max(0.0, 172 - min(P.knee("N"), P.knee("F"))), 0, 8),
              chk("KB4", "top", "Arms float out to about chest height (the hips drive the bell, not the arms)", lambda P: handle(P)[1] - sh(P)[1], -0.10, 0.02, " H"),
              chk("KB5", "all", "Arms straight, both hands on the handle", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("KB6", "all", "Bell clear of the legs", bell_clear, 0, 0.004, " H"),
              flat_back_chk(), wrist_chk()]
    ex = dict(ex, rods=rods, ellipsoids=ells)
    return spec("kettlebell-swing", "Kettlebell swing", stills, checks, SIDECAM, [("bottom", 450), ("middle", 300), ("top", 500), ("middle", 300)], ex,
                pins=["heelN", "toeN", "heelF", "toeF"], pin_from="bottom", stand=True)

# ---------------- battle ropes ----------------
def elbow_tip(P, s):
    from b7b import bend_dir
    return bend_dir(P, s)

def natural_elbows(w=4):
    """Arms working in front of the body: elbows stay below the shoulders and near the sides, the elbow tip points down
    and back (the arm never lifts out sideways with the hand hanging below the elbow)."""
    return [(w, lambda P, s=s: max(0.0, P["elbow" + s][1] - (P["shoulder" + s][1] - 0.10)) * 100) for s in "NF"] + \
           [(w, lambda P, s=s: max(0.0, abs(P["elbow" + s][2]) - (abs(P["shoulder" + s][2]) + 0.05)) * 100) for s in "NF"] + \
           [(w, lambda P, s=s: max(0.0, float(elbow_tip(P, s) @ Y) + 0.3) * 30) for s in "NF"] + \
           [(w, lambda P, s=s: max(0.0, float(elbow_tip(P, s) @ ((1 if s == "N" else -1) * Z)) - 0.45) * 30) for s in "NF"] + \
           [(w, lambda P, s=s: max(0.0, float(elbow_tip(P, s) @ P.ant_t()) - 0.1) * 30) for s in "NF"] + \
           [(2, lambda P, s=s: max(0.0, 95 - P.elbow(s)) / 4) for s in "NF"]

def natural_elbow_chk():
    return chk("EB1", "all", "Elbows natural: below the shoulders, near the sides, elbow tip pointing down/back (not out or forward)",
               lambda P: max(max(0.0, P["elbow" + s][1] - (P["shoulder" + s][1] - 0.08)) + max(0.0, abs(P["elbow" + s][2]) - (abs(P["shoulder" + s][2]) + 0.06))
                             + 0.1 * (max(0.0, float(elbow_tip(P, s) @ Y) + 0.2) + max(0.0, float(elbow_tip(P, s) @ ((1 if s == "N" else -1) * Z)) - 0.55)
                                      + max(0.0, float(elbow_tip(P, s) @ P.ant_t()) - 0.2)) for s in "NF"), 0, 0.005, " H")

ANCHOR = np.array([1.35, 0.06, 0.0])

def battle_ropes():
    base = dict(cached("batch2c", "dumbbell-front-squat"))
    body = base["middle"]
    ex = dict(grip=FIST)
    sh = lambda P: (P["shoulderN"] + P["shoulderF"]) / 2
    def arms(up):
        t = []
        for s in "NF":
            hi = (s == "N") == up
            y = (lambda P: sh(P)[1] - 0.10) if hi else (lambda P: P.pelvis[1] - 0.01)
            t += [(4, lambda P, s=s, y=y: (dumbbell(P, s)[0][1] - y(P)) * 100), (3, lambda P, s=s, hi=hi: (P.elbow(s) - (105 if hi else 150)) / 4),
                  (3, lambda P, s=s: (dumbbell(P, s)[0][0] - (P.pelvis[0] + 0.30)) * 100),
                  (3, lambda P, s=s: (dumbbell(P, s)[0][2] - (0.13 if s == "N" else -0.13)) * 100)]
        return t + grip_axis(Y) + wrist_lock(4) + [(1, lambda P, s=s: aim(P, palm(P, s), (-Z if s == "N" else Z)) / 10) for s in "NF"] + \
               [(2, lambda P: self_collision(P))] + natural_elbows()
    legs = keep(body, ["heelN", "toeN", "heelF", "toeF", "ankleN", "ankleF"], 20) + [(4, lambda P, s=s: (P.knee(s) - 128) / 4) for s in "NF"] + \
           [(3, lambda P: (lean_fwd(P) - 22) / 3), (3, lambda P: (P.com()[0] - (body["heelN"][0] + body["toeN"][0]) / 2) * 100),
            (2, lambda P: P.pelvis[2] * 100), (2, lambda P: float(P.lat_p() @ Y) * 100)] + flat_spine(7) + neutral_neck(3) + no_shrug(3)
    a = solve(body.q, legs + arms(True), ex); a = solve(a.q, legs + arms(True), ex)
    b = solve(a.q, legs + arms(False) + keep(a, ["pelvis" if False else "hipN", "hipF", "kneeN", "kneeF", "neck"], 10), ex)
    stills = [("near arm up", a), ("near arm down", b)]
    def rope(P, s):
        h = dumbbell(P, s)[0]
        end = ANCHOR + np.array([0, 0, 0.03 if s == "N" else -0.03])
        up = h[1] > P.pelvis[1] + 0.1
        pts = []
        for i in range(25):
            t = i / 24
            p = h + t * (end - h)
            amp = 0.09 * math.sin(math.pi * t) * (1 - t * 0.6)
            p = p + amp * math.sin(2 * math.pi * 1.5 * t + (0 if up else math.pi)) * Y
            pts.append(p)
        return pts
    def rods(P):
        r = []
        for s in "NF":
            pts = rope(P, s)
            r += [(pts[i], pts[i + 1], 0.013, "#2B2B2B") for i in range(len(pts) - 1)]
        r += [(ANCHOR + np.array([0, -0.05, 0]), ANCHOR + np.array([0, 0.04, 0]), 0.03, FRAME)]
        return r
    checks = [chk("BR1", "all", "Athletic half squat: knees bent, hips back, chest up", lambda P: min(P.knee("N"), P.knee("F")), 110, 150),
              chk("BR2", "all", "Arms take turns: one hand up at chest height, the other down at the hips", lambda P: abs(dumbbell(P, "N")[0][1] - dumbbell(P, "F")[0][1]), 0.12, 0.40, " H"),
              chk("BR3", "all", "Hands in front of the body, arms working from the shoulders", lambda P: min(dumbbell(P, s)[0][0] - P.pelvis[0] for s in "NF"), 0.2, 0.45, " H"),
              chk("BR4", "all", "Back flat, chest up (torso lean)", lean_fwd, 5, 40),
              chk("BR5", "all", "Elbows bent but not cramped (90-160°)", lambda P: min(P.elbow("N"), P.elbow("F")), 90, 160) if False else
              chk("BR5", "all", "Elbows bent but not cramped (90-165°)", lambda P: max(abs(P.elbow(s) - 127.5) for s in "NF"), 0, 37.5),
              natural_elbow_chk(), flat_back_chk(), wrist_chk()]
    ex = dict(ex, rods=rods)
    return spec("battle-ropes", "Battle ropes", stills, checks, SIDECAM, [("near arm up", 260), ("near arm down", 260)], ex,
                pins=["heelN", "toeN", "heelF", "toeF"], pin_from="near arm up", stand=True, frame_pts=[ANCHOR + 0.05 * Y])

# ---------------- sled push ----------------
SLED_X = 0.70

def sled_push():
    ex = dict(grip=FIST)
    POLE_Y = 0.56
    G = lambda s: np.array([SLED_X - 0.03, POLE_Y, 0.15 if s == "N" else -0.15])
    t = [(5, lambda P, s=s: list((dumbbell(P, s)[0] - G(s)) * 100)) for s in "NF"] + grip_axis(Y) + wrist_lock(4) + \
        [(2, lambda P, s=s: aim(P, palm(P, s), X) / 10) for s in "NF"] + \
        [(4, lambda P: (lean_fwd(P) - 48) / 3), (2, lambda P: P.pelvis[2] * 100), (2, lambda P: float(P.lat_p() @ Y) * 100), (2, lambda P: float(P.lat_p() @ X) * 100)] + \
        flat_spine(4) + neutral_neck(3) + no_shrug(3) + [(2, lambda P: self_collision(P))] + [(3, lambda P, s=s: (P.elbow(s) - 160) / 4) for s in "NF"]
    # driving leg: near foot planted under the hips, far leg pushing back on its toes
    legs = [(5, lambda P: P["heelN"][1] * 100), (5, lambda P: P["toeN"][1] * 100),
            (4, lambda P: (P["ankleN"][0] - (P.pelvis[0] + 0.12)) * 100),
            (5, lambda P: P["toeF"][1] * 100), (3, lambda P: (P["toeF"][0] - (P.pelvis[0] - 0.36)) * 100),
            (2, lambda P: (deg_(P, "dorsiF") + 25) / 5),
            (2, lambda P: (P["ankleN"][2] - 0.09) * 100), (2, lambda P: (P["ankleF"][2] + 0.09) * 100),
            (3, lambda P: (P.knee("N") - 105) / 4), (3, lambda P: (P.knee("F") - 160) / 4)] + \
           [(3, lambda P, s=s: float(unit(P["toe" + s] - P["heel" + s]) @ Z) * 60) for s in "NF"]
    q = q_from(**dict(STAND_Q, px=0.0, py=0.48, h_flexN=70, kneeN=80, h_flexF=-10, kneeF=20, s_flexN=80, s_flexF=80))
    A = solve(q, t + legs, ex); A = solve(A.q, t + legs, ex)
    B = solve(mirror_q(A.q), t + [(5, lambda P: P["heelF"][1] * 100), (5, lambda P: P["toeF"][1] * 100),
                                  (4, lambda P: (P["ankleF"][0] - (P.pelvis[0] + 0.12)) * 100),
                                  (5, lambda P: P["toeN"][1] * 100), (3, lambda P: (P["toeN"][0] - (P.pelvis[0] - 0.36)) * 100),
                                  (2, lambda P: (deg_(P, "dorsiN") + 25) / 5),
                                  (2, lambda P: (P["ankleN"][2] - 0.09) * 100), (2, lambda P: (P["ankleF"][2] + 0.09) * 100),
                                  (3, lambda P: (P.knee("F") - 105) / 4), (3, lambda P: (P.knee("N") - 160) / 4)] +
                                 [(3, lambda P, s=s: float(unit(P["toe" + s] - P["heel" + s]) @ Z) * 60) for s in "NF"], ex)
    stills = [("near leg drives", A), ("far leg drives", B)]
    sled = dict(c=np.array([SLED_X + 0.10, 0.03, 0.0]), ax=np.diag([0.22, 0.03, 0.24]), color="#3E4A5C")
    def rods(P):
        r = []
        for g in (0.15, -0.15):
            r += [(np.array([SLED_X - 0.03, 0.06, g]), np.array([SLED_X - 0.03, POLE_Y + 0.12, g]), 0.016, FRAME)]
        r += [(np.array([SLED_X - 0.12, 0.012, g]), np.array([SLED_X + 0.34, 0.012, g]), 0.016, FRAME) for g in (0.25, -0.25)]
        r += [(np.array([SLED_X + 0.12, 0.06, 0.0]), np.array([SLED_X + 0.12, 0.20, 0.0]), 0.02, FRAME)]
        return r
    def ells(P):
        return [(np.array([SLED_X + 0.12, 0.08 + 0.02 * k, 0.0]), np.column_stack([X * 0.13, Y * 0.012, Z * 0.13]), "#2B2B2B") for k in range(3)]
    checks = [chk("SP1", "all", "Leans into the sled about 45°, back flat", lean_fwd, 38, 58),
              chk("SP2", "all", "Arms long, hands on the poles at chest height", lambda P: min(P.elbow("N"), P.elbow("F")), 140, 178),
              chk("SP3", "near leg drives", "Front foot flat under the hips", lambda P: max(abs(P["heelN"][1]), abs(P["toeN"][1])), 0, 0.008, " H"),
              chk("SP3", "far leg drives", "Front foot flat under the hips", lambda P: max(abs(P["heelF"][1]), abs(P["toeF"][1])), 0, 0.008, " H"),
              chk("SP4", "near leg drives", "Back leg pushes off the ball of the foot, almost straight", lambda P: P.knee("F"), 145, 178),
              chk("SP4", "far leg drives", "Back leg pushes off the ball of the foot, almost straight", lambda P: P.knee("N"), 145, 178),
              flat_back_chk(), wrist_chk()]
    ex = dict(ex, boxes=[sled], rods=rods, ellipsoids=ells)
    return spec("sled-push", "Sled push", stills, checks, SIDECAM, [("near leg drives", 380), ("far leg drives", 380)], ex,
                pins=[], skip=("0.10",), frame_pts=[np.array([SLED_X + 0.34, 0.0, 0.25]), np.array([SLED_X, POLE_Y + 0.14, 0.15])])

# ---------------- rowing machine ----------------
ROW_SEAT_Y = 0.20
FOOT_X = 0.62
FOOT_DIR = S2(60)            # the footplate tilts: toes up and forward

def rowing_machine():
    ex = dict(grip=FIST)
    SEAT_TOPY = ROW_SEAT_Y
    def handle(P):
        return (dumbbell(P, "N")[0] + dumbbell(P, "F")[0]) / 2
    feet = []
    for s in "NF":
        z = 0.09 if s == "N" else -0.09
        feet += [(25, lambda P, s=s, z=z: list((P["heel" + s] - np.array([FOOT_X, 0.13, z])) * 100)),
                 (4, lambda P, s=s: aim(P, unit(P["toe" + s] - P["heel" + s]), FOOT_DIR) / 4),
                 (2, lambda P, s=s, z=z: (P["knee" + s][2] - z) * 100)]
    sit = [(14, lambda P: (low([(c, 0.0) for c in torso_points(P, 10)]) - SEAT_TOPY) * 100), (2, lambda P: P.pelvis[2] * 100),
           (2, lambda P: float(P.lat_p() @ Y) * 100), (2, lambda P: float(P.lat_p() @ X) * 100)] + flat_spine(9) + neutral_neck(3) + no_shrug(3)
    grip = [(5, lambda P: (dumbbell(P, "N")[0][2] - dumbbell(P, "F")[0][2] - 0.20) * 100),
            (3, lambda P: (dumbbell(P, "N")[0][1] - dumbbell(P, "F")[0][1]) * 200)] + \
           [(3, lambda P, k=k: (deg_(P, k + "N") - deg_(P, k + "F")) / 4) for k in ("s_flex", "s_abd", "s_rot", "pron", "elbow")] + [
            (5, lambda P: list((dumbbell(P, "N")[0] - dumbbell(P, "F")[0])[:2] * 100)), (3, lambda P: handle(P)[2] * 100)] + \
           grip_axis(Z) + wrist_lock(4) + [(1, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"] + [(2, lambda P: self_collision(P))]
    def pose(knee, lean, arm, q):
        t = feet + sit + grip + [(4, lambda P, s=s: (P.knee(s) - knee) / 4) for s in "NF"] + [(8, lambda P: (lean_fwd(P) - lean) / 3)] + arm
        return solve(q, t, ex)
    straight_arms = [(3, lambda P, s=s: (P.elbow(s) - 172) / 4) for s in "NF"] + [(3, lambda P: (handle(P)[1] - 0.36) * 100)]
    q = q_from(**dict(STAND_Q, px=0.25, py=0.27, h_flexN=110, h_flexF=110, kneeN=110, kneeF=110, s_flexN=80, s_flexF=80))
    shins = [(3, lambda P, s=s: max(0.0, aim(P, unit(P["knee" + s] - P["ankle" + s]), Y) - 20) / 3) for s in "NF"]
    catch = pose(70, 24, straight_arms + shins, q); catch = pose(70, 24, straight_arms + shins, catch.q)
    drive = pose(125, 12, straight_arms, catch.q)
    rib = lambda P: P["chest"] + 0.06 * P.ant_t() - 0.07 * P.up_t()
    qf = drive.q.copy()
    for s_ in "NF":       # start the finish with the elbows already bent back along the ribs
        qf[PI["elbow" + s_]] = math.radians(110); qf[PI["s_flex" + s_]] = math.radians(-15)
    finish = pose(172, -18, [(8, lambda P: list((handle(P) - rib(P)) * 100))], qf)
    finish = pose(172, -18, [(8, lambda P: list((handle(P) - rib(P)) * 100))], finish.q)
    stills = [("catch", catch), ("drive", drive), ("finish", finish)]
    FLY = np.array([FOOT_X + 0.30, 0.30, 0.0])
    def seat(P):
        x = P.pelvis[0]
        return dict(c=np.array([x, SEAT_TOPY - 0.02, 0.0]), ax=np.diag([0.09, 0.02, 0.10]), color=PAD)
    rail = dict(c=np.array([(FOOT_X - 0.55 + FOOT_X + 0.10) / 2 - 0.25, 0.10, 0.0]), ax=np.diag([0.72, 0.012, 0.04]), color=FRAME)
    def plates(P):          # footplates under the soles (the feet are strapped in, so they're the same in every still)
        out = []
        for s in "NF":
            f = unit(catch["toe" + s] - catch["heel" + s]); dn = np.array([f[1], -f[0], 0.0])
            c = (catch["heel" + s] + catch["toe" + s]) / 2 + 0.016 * dn; c[2] = catch["heel" + s][2]
            out.append(dict(c=c, ax=np.column_stack([f * 0.11, dn * 0.012, Z * 0.055]), color="#4A515C"))
        return out
    def rods(P):
        h = handle(P)
        r = [(h - 0.13 * Z, h + 0.13 * Z, 0.011, GRIPC), (h, FLY - np.array([0.1, 0.0, 0.0]), 0.004, DARK),
             (np.array([rail["c"][0] - 0.72, 0.0, 0.0]), np.array([rail["c"][0] - 0.72, 0.10, 0.0]), 0.02, FRAME),
             (np.array([rail["c"][0] - 0.72, 0.012, 0.18]), np.array([rail["c"][0] - 0.72, 0.012, -0.18]), 0.02, FRAME),
             (np.array([FOOT_X + 0.10, 0.10, 0.0]), FLY, 0.025, FRAME), (np.array([FLY[0] + 0.08, 0.012, 0.2]), np.array([FLY[0] + 0.08, 0.012, -0.2]), 0.02, FRAME),
             (np.array([FLY[0] + 0.08, 0.012, 0.0]), FLY + np.array([0.06, -0.1, 0]), 0.02, FRAME)]
        return r
    def ells(P):
        return [(FLY, np.column_stack([X * 0.13, Y * 0.13, Z * 0.08]), "#3E4A5C")]
    shin_up = lambda P: max(aim(P, unit(P["knee" + s] - P["ankle" + s]), Y) for s in "NF")
    checks = [chk("RW1", "catch", "Catch: knees bent, shins near upright, arms long, leaning slightly forward", shin_up, 0, 28),
              chk("RW2", "catch", "Leaning forward from the hips at the catch", lean_fwd, 12, 35),
              chk("RW3", "drive", "Legs push first while the arms stay straight", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("RW4", "finish", "Finish: legs straight, leaning back a little, handle to the lower ribs", lambda P: min(P.knee("N"), P.knee("F")), 162, 180),
              chk("RW5", "finish", "Leans back only about 10-25°", lean_fwd, -25, -8),
              chk("RW6", "finish", "Handle pulled in to the lower ribs, elbows close to the body", lambda P: float(np.linalg.norm(handle(P) - rib(P))), 0, 0.03, " H"),
              chk("RW7", "all", "Sitting on the seat, feet on the footplates", lambda P: abs(low([(c, 0.0) for c in torso_points(P, 10)]) - SEAT_TOPY) + max(float(np.linalg.norm(P["heel" + s] - catch["heel" + s])) for s in "NF"), 0, 0.012, " H"),
              chk("RW8", "all", "Handle level (both hands the same height)", lambda P: abs(dumbbell(P, "N")[0][1] - dumbbell(P, "F")[0][1]), 0, 0.008, " H"),
              flat_back_chk(), wrist_chk()]
    ex = dict(ex, boxes=[rail], draw_boxes=lambda P: [seat(P)] + plates(P), rods=rods, ellipsoids=ells)
    return spec("rowing-machine", "Rowing machine", stills, checks, SIDECAM, [("catch", 450), ("drive", 350), ("finish", 500), ("drive", 350)], ex,
                pins=["heelN", "heelF"], pin_from="catch", skip=("0.10", "0.11"), frame_pts=[np.array([rail["c"][0] - 0.75, 0.0, 0.18]), FLY + 0.14 * Y])

# ---------------- elliptical ----------------
def elliptical():
    ex = dict(grip=FIST)
    CX, CY, AX, AY = 0.0, 0.16, 0.17, 0.045            # foot path: an ellipse
    HBAR = lambda s, phi: np.array([0.24 - 0.08 * math.cos(math.radians(phi if s == "N" else phi + 180)), 0.88, 0.20 if s == "N" else -0.20])
    def foot_at(s, phi):
        a = math.radians(phi if s == "N" else phi + 180)
        return np.array([CX + AX * math.cos(a), CY + AY * math.sin(a), 0.09 if s == "N" else -0.09])
    def pose(phi, q):
        t = [(2, lambda P: P.pelvis[2] * 100), (3, lambda P: lean_fwd(P) / 3), (2, lambda P: float(P.lat_p() @ Y) * 100), (2, lambda P: float(P.lat_p() @ X) * 100),
             (3, lambda P: (P.pelvis[0] - (CX - 0.05)) * 100)] + flat_spine(3) + neutral_neck(3) + no_shrug(3) + \
            [(3, lambda P, s=s: (P.knee(s) - 166) / 4) for s in "NF"]
        for s in "NF":
            f = foot_at(s, phi)
            t += [(5, lambda P, s=s, f=f: list(((P["heel" + s] + P["toe" + s]) / 2 - f) * 100)),
                  (8, lambda P, s=s, f=f: (P["heel" + s][1] - P["toe" + s][1]) * 100),
                  (2, lambda P, s=s: float(unit(P["toe" + s] - P["heel" + s]) @ Z) * 50)]
            hb = HBAR(s, phi)
            t += [(4, lambda P, s=s, hb=hb: list((dumbbell(P, s)[0] - hb) * 100))]
        t += grip_axis(Y) + wrist_lock(4) + [(2, lambda P: self_collision(P))]
        return solve(q, t, ex)
    q = q_from(**dict(STAND_Q, py=0.535 + CY, s_flexN=30, s_flexF=30, elbowN=60, elbowF=60))
    stills = []
    for nm, phi in (("near foot forward", 0), ("near foot down", -90), ("near foot back", 180), ("near foot up", 90)):
        P = pose(phi, q); P = pose(phi, P.q); q = P.q
        stills.append((nm, P))
    PH = {n: phi for n, phi in (("near foot forward", 0), ("near foot down", -90), ("near foot back", 180), ("near foot up", 90))}
    def phi_of(P):
        return min(PH.items(), key=lambda kv: float(np.linalg.norm(((P["heelN"] + P["toeN"]) / 2) - foot_at("N", kv[1]))))[1]
    def pedals(P):
        out = []
        for s in "NF":
            c = (P["heel" + s] + P["toe" + s]) / 2
            out.append(dict(c=c - np.array([0.0, 0.016, 0.0]), ax=np.diag([0.13, 0.008, 0.055]), color="#4A515C"))
        return out
    def rods(P):
        phi = phi_of(P)
        r = [(np.array([-0.55, 0.02, 0.0]), np.array([0.55, 0.02, 0.0]), 0.03, FRAME), (np.array([0.45, 0.02, 0.0]), np.array([0.42, 0.95, 0.0]), 0.03, FRAME),
             (np.array([-0.55, 0.02, 0.2]), np.array([-0.55, 0.02, -0.2]), 0.025, FRAME), (np.array([0.5, 0.02, 0.2]), np.array([0.5, 0.02, -0.2]), 0.025, FRAME)]
        for s in "NF":
            c = (P["heel" + s] + P["toe" + s]) / 2 - np.array([0, 0.02, 0])
            hb = HBAR(s, phi)
            piv = np.array([0.42, 0.62, hb[2] * 0.9])
            r += [(c + np.array([0.12, 0, 0]), np.array([0.42, 0.25, c[2]]), 0.014, LEVER),
                  (hb - 0.06 * Y, hb + 0.06 * Y, 0.013, GRIPC), (hb - 0.06 * Y, piv, 0.016, LEVER), (piv, np.array([0.42, 0.62, 0.0]), 0.016, FRAME)]
        return r
    console = dict(c=np.array([0.44, 1.0, 0.0]), ax=np.diag([0.03, 0.07, 0.12]), color="#3E4A5C")
    checks = [chk("EL1", "all", "Stands tall, chest up", lean_fwd, -5, 10),
              chk("EL2", "all", "Feet flat on the pedals the whole time", lambda P: max(abs(P["heel" + s][1] - P["toe" + s][1]) for s in "NF"), 0, 0.01, " H"),
              chk("EL3", "all", "Knees soft, never locked or deeply bent", lambda P: min(P.knee("N"), P.knee("F")), 145, 178),
              chk("EL4", "all", "Opposite arm and leg move together (near hand back when the near foot is forward)",
                  lambda P: 0.0 if (dumbbell(P, "N")[0][0] - dumbbell(P, "F")[0][0]) * ((P["heelN"][0] - P["heelF"][0])) <= 0.0005 else 1.0, 0, 0.5),
              wrist_chk()]
    ex = dict(ex, boxes=[console], draw_boxes=pedals, rods=rods)
    return spec("elliptical", "Elliptical", stills, checks, SIDECAM, [(n, 260) for n, _ in stills], ex, pins=[], stand=False, skip=("0.10",),
                frame_pts=[np.array([-0.55, 0.0, 0.2]), np.array([0.5, 1.08, -0.2])])

EX = {
    "exercise-bike": exercise_bike, "elliptical": elliptical, "rowing-machine": rowing_machine, "stair-climber": stair_climber,
    "battle-ropes": battle_ropes, "sled-push": sled_push, "kettlebell-swing": kettlebell_swing,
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
        print(f"{slug:20} {len(rows)-len(bad):3}/{len(rows)}  {time.time()-t:6.1f}s  " + "; ".join(f'{b["id"]}@{b["still"]} {b["text"][:30]}={b["value"]:.3g}' for b in bad), flush=True)
        json.dump(dict(slug=slug, name=sp["name"], rows=rows, files=files), open(os.path.join(OUT, slug, "result.json"), "w"), default=float)
