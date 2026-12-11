"""Batch 2c: dumbbell legs (squat, lunges, step-up, hinges, hip thrust, calf raises) on the IK rig."""
from paths import OUT_ROOT
import os, sys, json, math, time, traceback
import numpy as np
from rig import fk, q_from, PI, dumbbell, mirror_q
from model3d import unit, torso_points, _SL
from draw3d import Camera
import front as F
import b2a, b2b
from b2a import (X, Y, Z, chk, deg_, lean, side_tilt, from_down, palm, hax, aim, medial, outward, side_off,
                 palm_aim, straight_wrists, no_shrug, sym_arms, no_humeral_twist, bells2, FIST, keep, y_, toes_fwd,
                 solve, STAND_Q, TRUE_SIDE, upright)
from b2b import box_gap, foot_items, PAD, FRAME

OUT = os.path.join(OUT_ROOT, "batch2c")

# ---------------- shared helpers ----------------
def ball(P, s):
    """Ball of the foot on the sole line."""
    return P["heel" + s] + 0.70 * (P["toe" + s] - P["heel" + s])

def com_w(P, bells):
    """Centre of mass with the dumbbells held (each ~4% of body weight)."""
    c = P.com(); n = 1.0
    for bc, _ in bells(P):
        c = c + 0.04 * bc; n += 0.04
    return c / n

def foot_frac(P, bells, s):
    """Where the centre of mass sits along one foot (0 = heel, 1 = toe)."""
    h, t = P["heel" + s], P["toe" + s]
    return float((com_w(P, bells) - h) @ (t - h) / ((t - h) @ (t - h)))

SIDE_BY_SIDE = [(3, lambda P: (P["heelN"][0] - P["heelF"][0]) * 100), (3, lambda P: (P["toeN"][0] - P["toeF"][0]) * 100)]   # feet level with each other

FACE = [(3, lambda P: float(P.lat_p() @ X) * 100), (2, lambda P: float(P.lat_p() @ Y) * 100)]     # hips square to the front (facing +x)

def fwd_lean(P):
    """Signed torso lean: positive = forward, negative = leaning back."""
    u = P.up_t()
    return math.degrees(math.atan2(float(u @ P.ant_p() * 0 + u[0]), float(u[1])))

NO_LEAN_BACK = [(3, lambda P: max(0.0, -fwd_lean(P)) / 2)]

def flat(s, y=0.0, w=2):
    return [y_("heel" + s, y, w), y_("toe" + s, y, w)]

def toes_out(deg, w=2):
    return [(w, lambda P, s=s: (F.foot_turn(P, s) - deg) / 5) for s in "NF"]

def hang_arms(w=3, sides="NF", beside=True):
    """Dumbbells hang straight down from the shoulders, arms long, palms in."""
    return [(w, lambda P, s=s: from_down(P["wrist" + s] - P["shoulder" + s]) / 4) for s in sides] + \
           [(2, lambda P, s=s: (P.elbow(s) - 170) / 6) for s in sides] + palm_aim(medial, 1, sides) + \
           ([(2, lambda P, s=s: max(0.0, 0.03 - side_off(P, P["wrist" + s], s)) * 100) for s in sides] if beside else [])   # dumbbells beside the thighs, clear of the body

HANG_CHECK = lambda still="all": chk("D1", still, "Dumbbells hang straight down (arm from vertical)", lambda P: from_down(P["wristN"] - P["shoulderN"]), 0, 10)

def knee_angle_chk(id_, still, text, lo, hi, s="N"):
    return chk(id_, still, text, lambda P: P.knee(s), lo, hi)

def back_flat_terms(w=2):
    return [(w, lambda P: (deg_(P, "l_flex") - deg_(P, "t_flex")) / 3)]

def shin_lean(P, s):
    return math.degrees(math.atan2(float(P["knee" + s][0] - P["ankle" + s][0]), float(P["knee" + s][1] - P["ankle" + s][1])))

def stepped(q_from_pose, terms_fn, ex, fracs=(0.5, 1.0)):
    """Reach a hard pose in small steps (each solve starts from the last)."""
    q = q_from_pose
    out = []
    for f in fracs:
        P = solve(q, terms_fn(f), ex); q = P.q; out.append(P)
    return out

def spec(slug, name, stills, checks, ex, loop, pins, pin_from, cam=TRUE_SIDE, **kw):
    d = dict(slug=slug, name=name, camera=cam, extras=ex, stills=stills, checks=checks, loop=loop, pins=pins, pin_from=pin_from, stand=False)
    d.update(kw)
    return d

def box(x0, x1, top, half_w=0.17, color=FRAME, pad=True):
    """A step / bench / sofa block from x0 to x1, top at `top`."""
    return dict(c=np.array([(x0 + x1) / 2, top / 2, 0.0]), ax=np.diag([(x1 - x0) / 2, top / 2, half_w]), color=PAD if pad else color)

# ---------------- dumbbell front squat ----------------
def front_squat():
    """Dumbbells stood on end on the front of the shoulders, elbows pointing forward."""
    ex = dict(grip=FIST, bells=bells2)
    feet = flat("N", 0, 3) + flat("F", 0, 3) + SIDE_BY_SIDE + [(2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.26) * 100), (1, lambda P: P.pelvis[2] * 100)] + toes_out(18)
    shoulder_rest = lambda P, s: P["shoulder" + s] + 0.06 * P.ant_t() + 0.06 * P.up_t()
    def rack(P, s):          # back end of the dumbbell rests on the front of the shoulder, dumbbell pointing forward
        c, a = dumbbell(P, s)
        a = a if a @ P.ant_t() > 0 else -a
        return c - 0.062 * a
    hold = [(6, lambda P, s=s: list((rack(P, s) - shoulder_rest(P, s)) * 100)) for s in "NF"] + \
           [(4, lambda P, s=s: max(0.0, fs_tilt_s(P, s) - 42) / 4) for s in "NF"] + palm_aim(medial, 0.5) + \
           [(4, lambda P, s=s: side_off(P, P["elbow" + s], s) * 100) for s in "NF"] + \
           [(3, lambda P, s=s: list((P["elbow" + s] - (P["shoulder" + s] + 0.186 * (math.cos(math.radians(20)) * P.ant_t() - math.sin(math.radians(20)) * P.up_t()))) * 100)) for s in "NF"]   # elbows forward from the chest, 20° below straight out
    common = feet + hold + no_shrug() + sym_arms(2) + back_flat_terms(5) + FACE + NO_LEAN_BACK
    bal = [(3, lambda P: (max(0.0, 0.36 - foot_frac(P, bells2, "N")) + max(0.0, foot_frac(P, bells2, "N") - 0.64)) * 40)]
    q0 = q_from(**dict(STAND_Q, h_rotN=18, h_rotF=18, s_flexN=85, s_flexF=85, elbowN=130, elbowF=130, pronN=90, pronF=90, w_flexN=-40, w_flexF=-40))
    stand = solve(q0, common + bal + [(2, lambda P, s=s: (P.knee(s) - 176) / 6) for s in "NF"] + [(4, lambda P: (fwd_lean(P) - 3) / 3)], ex)
    pins = keep(stand, ["heelN", "toeN", "heelF", "toeF"], w=20)
    def down(f):
        return pins + common + bal + [(3, lambda P, s=s: (P["hip" + s][1] - (stand["hip" + s][1] + (P["knee" + s][1] - 0.01 - stand["hip" + s][1]) * f)) * 100) for s in "NF"] + \
               [(1, lambda P: max(0.0, lean(P) - 33) / 4)]
    q1 = stand.q.copy()
    for s in "NF":
        q1[PI["h_flex" + s]] = math.radians(50); q1[PI["knee" + s]] = math.radians(60); q1[PI["dorsi" + s]] = math.radians(20)
    legs_only = lambda f: [t for t in down(f) if t not in hold]           # reach depth with the legs and torso first, then add the rack
    m0 = solve(q1, legs_only(0.5), ex)
    middle = solve(m0.q, down(0.5), ex)
    b0 = stepped(middle.q, legs_only, ex, (0.8, 1.0))[-1]
    bottom = solve(b0.q, down(1.0), ex)
    checks = [
        chk("FS1", "stand", "Standing tall (knees straight)", lambda P: P.knee("N"), 170, 180),
        chk("FS2", "bottom", "Depth: thighs parallel (hip no higher than the knee)", lambda P: P["hipN"][1] - P["kneeN"][1], -0.2, 0.02, " H"),
        chk("FS3", "all", "Heels down, whole foot on the floor", lambda P: max(abs(P["heelN"][1]), abs(P["toeN"][1]), abs(P["heelF"][1]), abs(P["toeF"][1])), 0, 0.006, " H"),
        chk("FS4", "all", "Balanced over the middle of the foot", lambda P: foot_frac(P, bells2, "N"), 0.3, 0.7, " of foot"),
        chk("FS5", "all", "Tall upper back (torso lean, front squat stays more upright than a back squat)", lean, 0, 35),
        chk("FS12", "all", "Not leaning back (signed torso lean)", fwd_lean, -3, 35),
        chk("FS13", "all", "Dumbbells point forward from the shoulders, front end tilted up (not down), within 45°", lambda P: fs_tilt(P), 0, 45),
        chk("FS11", "all", "Hips square to the front", lambda P: math.degrees(math.asin(min(1, abs(float(P.lat_p() @ X))))), 0, 8),
        chk("FS6", "bottom", "Knees no more than 0.06 H past the toes", lambda P: P["kneeN"][0] - P["toeN"][0], -0.3, 0.06, " H"),
        chk("FS7", "all", "Elbows point forward from the chest (upper arm within 35° of straight out from the chest)", lambda P: aim(P, P["elbowN"] - P["shoulderN"], P.ant_t()), 0, 35),
        chk("FS7b", "all", "Elbows in front of the body, not flared out", lambda P: abs(side_off(P, P["elbowN"], "N")), 0, 0.05, " H"),
        chk("FS8", "all", "Dumbbells stay on the shoulders", lambda P: float(np.linalg.norm(rack(P, "N") - shoulder_rest(P, "N"))), 0, 0.02, " H"),
        chk("FS9", "all", "Toes turned out a little", lambda P: F.foot_turn(P, "N"), 5, 30),
        chk("FS10", "all", "Back flat (lower vs upper back)", lambda P: abs(deg_(P, "l_flex") - deg_(P, "t_flex")), 0, 6)]
    return spec("dumbbell-front-squat", "Dumbbell front squat", [("stand", stand), ("middle", middle), ("bottom", bottom)], checks, ex,
                [("stand", 500), ("middle", 350), ("bottom", 600), ("middle", 350)], ["heelN", "toeN", "heelF", "toeF"], "stand", turn_max=32)

def fs_tilt(P):
    return fs_tilt_s(P, "N")

def fs_tilt_s(P, s):
    """Angle of the dumbbell from straight forward (chest frame); 90 if the front end points down."""
    c, a = dumbbell(P, s)
    a = a if a @ P.ant_t() > 0 else -a
    if a @ P.up_t() < -0.1:
        return 90.0
    return math.degrees(math.acos(min(1, float(a @ P.ant_t()))))

# ---------------- reverse lunge ----------------
def reverse_lunge():
    """Front leg N stays planted; F steps back."""
    ex = dict(grip=FIST, bells=bells2)
    arms = hang_arms() + no_shrug() + sym_arms(2) + straight_wrists()
    body = upright(3) + back_flat_terms() + FACE + [(1, lambda P: P.pelvis[2] * 100), (2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.20) * 100)] + toes_fwd()
    q0 = q_from(**dict(STAND_Q, pronN=90, pronF=90))
    stand = solve(q0, flat("N") + flat("F") + body + arms + [(2, lambda P, s=s: (P.knee(s) - 176) / 6) for s in "NF"] +
                  [(3, lambda P: (com_w(P, bells2)[0] - (b2a.midfoot(P)[0])) * 100)], ex)
    pins = keep(stand, ["heelN", "toeN"])
    back_x = stand["heelN"][0] - 0.50                       # a big step back
    back_on_toes = [(2, lambda P: (ball(P, "F")[1]) * 100), (2, lambda P: (ball(P, "F")[0] - back_x) * 100), (1, lambda P: (P["heelF"][1] - 0.07) * 100)]
    front_weight = [(3, lambda P: (com_w(P, bells2)[0] - (P["ankleN"][0] - 0.07)) * 100)]
    q1 = stand.q.copy(); q1[PI["h_flexF"]] = math.radians(-25); q1[PI["kneeF"]] = math.radians(30); q1[PI["dorsiF"]] = math.radians(-20)
    step = solve(q1, pins + flat("N") + body + arms + back_on_toes + front_weight + [(2, lambda P: (P.knee("N") - 165) / 6)], ex)
    pins2 = pins + keep(step, ["toeF"]) + [(3, lambda P, v=ball(step, "F").copy(): list((ball(P, "F") - v) * 100))]
    # bottom built from leg lengths: front shin upright + front knee 90° -> hips at front-knee height;
    # back thigh ~20° from vertical -> back knee hovers just off the floor
    fk_x = stand["ankleN"][0]
    hip_y = stand["kneeN"][1]
    pel_x = fk_x - 0.245
    def down(f):
        return pins2 + flat("N") + body + arms + \
               [(3, lambda P: (P.pelvis[1] - (step.pelvis[1] + (hip_y + 0.02 - step.pelvis[1]) * f)) * 100),
                (3, lambda P: (P.pelvis[0] - (step.pelvis[0] + (pel_x + 0.05 - step.pelvis[0]) * f)) * 100),
                (2, lambda P: (P["kneeN"][0] - P["ankleN"][0]) * 60 * f)]
    q2 = step.q.copy(); q2[PI["h_flexN"]] = math.radians(60); q2[PI["kneeN"]] = math.radians(70); q2[PI["kneeF"]] = math.radians(80)
    bottom = stepped(q2, down, ex, (0.5, 1.0))[-1]
    checks = [
        HANG_CHECK(),
        chk("RL1", "stand", "Starts tall (knees straight)", lambda P: P.knee("N"), 170, 180),
        chk("RL2", "bottom", "Front knee about 90°", lambda P: P.knee("N"), 80, 105),
        chk("RL3", "bottom", "Back knee just above the floor", lambda P: P["kneeF"][1] - 0.037, 0.02, 0.08, " H"),
        chk("RL4", "all", "Front heel down", lambda P: abs(P["heelN"][1]), 0, 0.006, " H"),
        chk("RL5", "bottom", "Front knee not far past the toes", lambda P: P["kneeN"][0] - P["toeN"][0], -0.3, 0.05, " H"),
        chk("RL6", "all", "Torso upright, not leaning far forward", lean, 0, 15),
        chk("RL7", "step", "Big step back onto the ball of the back foot", lambda P: P["heelN"][0] - ball(P, "F")[0], 0.40, 0.62, " H"),
        chk("RL8", "bottom", "Most of the weight on the front foot", lambda P: float((com_w(P, bells2)[0] - ball(P, "F")[0]) / (P["ankleN"][0] - ball(P, "F")[0])), 0.6, 1.1, " of the way to the front ankle"),
        chk("RL9", "all", "Back flat (lower vs upper back)", lambda P: abs(deg_(P, "l_flex") - deg_(P, "t_flex")), 0, 6)]
    return spec("dumbbell-reverse-lunge", "Dumbbell reverse lunge", [("stand", stand), ("step", step), ("bottom", bottom)], checks, ex,
                [("stand", 500), ("step", 350), ("bottom", 600), ("step", 350)], ["heelN", "toeN"], "stand")

# ---------------- step-up ----------------
STEP_TOP = 0.20

def step_up():
    """Working foot N on the step; F comes up beside it at the top."""
    ex = dict(grip=FIST, bells=bells2)
    stepbox = box(0.05, 0.40, STEP_TOP, half_w=0.32, pad=False)
    ex["boxes"] = [stepbox]
    arms = hang_arms() + no_shrug() + sym_arms(2) + straight_wrists()
    body = [(3, lambda P: (lean(P) - 10) / 4), (2, lambda P: side_tilt(P) / 3)] + back_flat_terms() + FACE + [(1, lambda P: P.pelvis[2] * 100),
            (2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.20) * 100)] + toes_fwd()
    on_step_N = [y_("heelN", STEP_TOP, 3), y_("toeN", STEP_TOP, 3), (2, lambda P: (P["heelN"][0] - 0.09) * 100)]
    q0 = q_from(**dict(STAND_Q, px=-0.12, h_flexN=70, kneeN=85, pronN=90, pronF=90))
    start = solve(q0, on_step_N + flat("F") + body + arms + [(2, lambda P: (com_w(P, bells2)[0] - P["ankleF"][0] - 0.03) * 100)], ex)
    pins = keep(start, ["heelN", "toeN"], w=20)
    q1 = start.q.copy(); q1[PI["kneeN"]] = math.radians(45); q1[PI["h_flexN"]] = math.radians(40)
    middle = solve(q1, pins + on_step_N + body + arms + [(2, lambda P: (P.knee("N") - 130) / 6), (3, lambda P: (foot_frac(P, bells2, "N") - 0.45) * 20),
                                                        (2, lambda P: (P["toeF"][1] - 0.01) * 100), (1, lambda P: (P["heelF"][1] - 0.06) * 100)], ex)
    top = solve(middle.q, pins + on_step_N + body + arms + [(2, lambda P: (P.knee("N") - 176) / 6), (4, lambda P: (P.knee("F") - 176) / 5), (2, lambda P: P.pelvis[2] * 100),
                                                          y_("heelF", STEP_TOP, 3), y_("toeF", STEP_TOP, 3), (2, lambda P: (P["heelF"][0] - P["heelN"][0]) * 100),
                                                          (3, lambda P: (com_w(P, bells2)[0] - b2a.midfoot(P)[0]) * 100)], ex)
    checks = [
        HANG_CHECK(),
        chk("SU1", "start", "Whole front foot on the step", lambda P: max(abs(P["heelN"][1] - STEP_TOP), abs(P["toeN"][1] - STEP_TOP)), 0, 0.006, " H"),
        chk("SU2", "top", "Standing tall on the step (knees straight)", lambda P: min(P.knee("N"), P.knee("F")), 170, 180),
        chk("SU3", "all", "Torso upright (lean)", lean, 0, 20),
        chk("SU4", "middle", "Weight over the step foot, not pushing off the back foot", lambda P: foot_frac(P, bells2, "N"), 0.15, 0.9, " of foot"),
        chk("SU5", "middle", "Back foot only touching (toes), not pushing", lambda P: P["heelF"][1], 0.03, 0.3, " H"),
        chk("SU6", "start", "Step not too high (front knee not above the hip)", lambda P: P["hipN"][1] - P["kneeN"][1], 0.02, 0.4, " H"),
        chk("SU7", "all", "Back flat (lower vs upper back)", lambda P: abs(deg_(P, "l_flex") - deg_(P, "t_flex")), 0, 6)]
    return spec("dumbbell-step-up", "Dumbbell step-up", [("start", start), ("middle", middle), ("top", top)], checks, ex,
                [("start", 500), ("middle", 350), ("top", 600), ("middle", 350)], ["heelN", "toeN"], "start")

# ---------------- Bulgarian split squat ----------------
BENCH_TOP = 0.25

def bulgarian():
    """Back foot F, top of the foot on a bench behind; front foot N. Bottom pose built from leg lengths, then the top."""
    ex = dict(grip=FIST, bells=bells2)
    bench = box(-0.80, -0.50, BENCH_TOP, half_w=0.20)
    ex["boxes"] = [bench]
    arms = hang_arms() + no_shrug() + sym_arms(2) + straight_wrists()
    instep = [(4, lambda P: box_gap(bench, foot_items(P, "F")) * 100), (2, lambda P: (P["toeF"][0] - (-0.62)) * 100),
              (2, lambda P: (P["toeF"][1] - P["heelF"][1] + 0.0) * 0)]
    body = [(2, lambda P: side_tilt(P) / 3)] + back_flat_terms() + FACE + NO_LEAN_BACK + [(1, lambda P: P.pelvis[2] * 100),
            (2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.20) * 100)] + [(2, lambda P: max(0.0, F.foot_turn(P, "N") - 12) / 5)]
    # geometry (side plane): back ankle sits ~0.12 in front of the back toe on the bench, back knee 0.10 off the floor
    ankF = np.array([-0.62 + 0.12, BENCH_TOP + 0.04]); kneeF = np.array([ankF[0] + math.sqrt(0.246 ** 2 - (ankF[1] - 0.10) ** 2), 0.10])
    pel = np.array([kneeF[0] + math.sqrt(0.245 ** 2 - (0.30 - 0.10) ** 2), 0.30])
    front_knee_x = pel[0] + 0.245
    bottom_t = [(3, lambda P: (P.pelvis[0] - pel[0]) * 100), (3, lambda P: (P.pelvis[1] - pel[1]) * 100),
                (3, lambda P: (P["kneeF"][0] - kneeF[0]) * 100), (3, lambda P: (P["kneeF"][1] - kneeF[1]) * 100),
                (3, lambda P: (P["kneeN"][0] - front_knee_x) * 100), (3, lambda P: (P["ankleN"][0] - front_knee_x) * 100),
                (2, lambda P: (lean(P) - 18) / 4)]
    q0 = q_from(**dict(STAND_Q, px=pel[0], py=pel[1], h_flexN=85, kneeN=90, h_flexF=-25, kneeF=125, dorsiF=-45, pronN=90, pronF=90))
    bottom = solve(q0, flat("N") + instep + body + arms + bottom_t, ex)
    pins = keep(bottom, ["heelN", "toeN"]) + [(3, lambda P, v=bottom["toeF"].copy(): list((P["toeF"] - v) * 100))]
    q1 = bottom.q.copy(); q1[PI["kneeN"]] = math.radians(25); q1[PI["h_flexN"]] = math.radians(25); q1[PI["kneeF"]] = math.radians(80)
    top = solve(q1, pins + flat("N") + instep + body + arms + [(3, lambda P: (P.knee("N") - 165) / 5), (2, lambda P: (lean(P) - 8) / 4),
                                                             (2, lambda P: (P.pelvis[0] - (pel[0] + 0.05)) * 100)], ex)
    wt = lambda P: float((com_w(P, bells2)[0] - P["ankleF"][0]) / (P["ankleN"][0] - P["ankleF"][0]))
    checks = [
        HANG_CHECK(),
        chk("BS1", "all", "Top of the back foot on the bench", lambda P: abs(box_gap(bench, foot_items(P, "F"))), 0, 0.008, " H"),
        chk("BS2", "bottom", "Front knee about 90°", lambda P: P.knee("N"), 80, 105),
        chk("BS3", "bottom", "Back knee lowered toward the floor (not bounced)", lambda P: P["kneeF"][1] - 0.037, 0.03, 0.12, " H"),
        chk("BS4", "all", "Front heel down", lambda P: abs(P["heelN"][1]), 0, 0.006, " H"),
        chk("BS5", "bottom", "Front knee not far past the toes", lambda P: P["kneeN"][0] - P["toeN"][0], -0.3, 0.05, " H"),
        chk("BS6", "all", "Most of the weight on the front leg (centre of mass from back to front foot)", wt, 0.6, 1.1, ""),
        chk("BS7", "all", "Torso tall with a slight lean", lean, 0, 30),
        chk("BS8", "top", "Front knee nearly straight at the top", lambda P: P.knee("N"), 150, 180),
        chk("BS9", "all", "Back flat (lower vs upper back)", lambda P: abs(deg_(P, "l_flex") - deg_(P, "t_flex")), 0, 6)]
    return spec("dumbbell-bulgarian-split-squat", "Dumbbell Bulgarian split squat", [("top", top), ("bottom", bottom)], checks, ex,
                [("top", 550), ("bottom", 650)], ["heelN", "toeN"], "bottom", turn_feet="N")

# ---------------- Romanian deadlifts ----------------
def rdl():
    ex = dict(grip=FIST, bells=bells2)
    feet = flat("N") + flat("F") + SIDE_BY_SIDE + [(2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.20) * 100), (1, lambda P: P.pelvis[2] * 100)] + toes_fwd()
    close = [(2, lambda P, s=s: max(0.0, float((dumbbell(P, s)[0] - leg_line_pt(P, s, dumbbell(P, s)[0])) @ P.ant_p()) - 0.075) * 100) for s in "NF"]
    arms = hang_arms(beside=False) + no_shrug() + sym_arms(2) + straight_wrists() + palm_aim(lambda P, s: -P.ant_p(), 2)
    soft = [(3, lambda P, s=s: (P.knee(s) - 162) / 5) for s in "NF"]
    bal = [(3, lambda P: (com_w(P, bells2)[0] - b2a.midfoot(P)[0]) * 100)]
    common = feet + arms + close + soft + bal + back_flat_terms(4) + FACE
    q0 = q_from(**dict(STAND_Q, kneeN=15, kneeF=15, pronN=0, pronF=0))
    stand = solve(q0, common + upright(3), ex)
    pins = keep(stand, ["heelN", "toeN", "heelF", "toeF"]) + [(3, lambda P, s=s, v=stand.knee(s): (P.knee(s) - v) / 3) for s in "NF"]
    def hinge(deg):
        return pins + common + [(3, lambda P: (lean(P) - deg) / 4)]
    q1 = stand.q.copy()
    for s in "NF":
        q1[PI["h_flex" + s]] = math.radians(45)
    middle = solve(q1, hinge(35), ex)
    bottom = solve(middle.q, hinge(68), ex)
    checks = [
        HANG_CHECK(),
        chk("RD1", "all", "Knees slightly bent, the same all the way", lambda P: P.knee("N"), 150, 172),
        chk("RD2", "bottom", "Hips pushed back (hips behind the heels)", lambda P: P["heelN"][0] - P.pelvis[0], 0.0, 0.3, " H"),
        chk("RD3", "bottom", "Deep hinge with a flat back (torso lean)", lean, 55, 80),
        chk("RD4", "all", "Back flat (lower vs upper back)", lambda P: abs(deg_(P, "l_flex") - deg_(P, "t_flex")), 0, 6),
        chk("RD5", "all", "Dumbbells close to the legs", lambda P: float((dumbbell(P, "N")[0] - leg_line_pt(P, "N", dumbbell(P, "N")[0])) @ P.ant_p()), -0.02, 0.09, " H"),
        chk("RD6", "bottom", "Dumbbells reach about mid-shin", lambda P: dumbbell(P, "N")[0][1] - P["kneeN"][1], -0.16, 0.02, " H"),
        chk("RD7", "all", "Shins stay about vertical (hips move back, not down)", lambda P: abs(shin_lean(P, "N")), 0, 15),
        chk("RD8", "all", "Balanced over the middle of the feet", lambda P: foot_frac(P, bells2, "N"), 0.25, 0.75, " of foot"),
        chk("RD10", "all", "Feet side by side, hip-width", lambda P: abs(P["heelN"][0] - P["heelF"][0]), 0, 0.02, " H"),
        chk("RD9", "stand", "Dumbbells in front of the thighs, palms facing the body", lambda P: aim(P, palm(P, "N"), -P.ant_p()), 0, 30)]
    return spec("dumbbell-romanian-deadlift", "Dumbbell Romanian deadlift", [("stand", stand), ("middle", middle), ("bottom", bottom)], checks, ex,
                [("stand", 500), ("middle", 400), ("bottom", 600), ("middle", 400)], ["heelN", "toeN", "heelF", "toeF"], "stand")

def leg_line_pt(P, s, p):
    """Closest point on the leg (hip-knee-ankle) to p, used to measure how close the dumbbell stays."""
    best, bd = None, 9
    for a, b in ((P["hip" + s], P["knee" + s]), (P["knee" + s], P["ankle" + s])):
        t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
        q = a + t * (b - a); d = np.linalg.norm(p - q)
        if d < bd:
            best, bd = q, d
    return best

def sl_rdl():
    """Stand on F (far leg); dumbbell in the N hand (opposite); N leg lifts straight behind."""
    bells = lambda P: [dumbbell(P, "N")]
    ex = dict(grip={"N": "fist", "F": "open"}, bells=bells)
    stand_F = flat("F", 0, 3) + [(2, lambda P: (P.knee("F") - 165) / 5)] + [(2, lambda P: max(0.0, F.foot_turn(P, "F") - 10) / 5)]
    level_hips = [(4, lambda P: float(P.lat_p() @ Y) * 100), (2, lambda P: float(P.lat_s() @ Y) * 100), (2, lambda P: float(P.up_t() @ Z) * 100)]
    arms = hang_arms(3, "N") + [(2, lambda P: from_down(P["wristF"] - P["shoulderF"]) / 6)] + no_shrug() + \
           [(2, lambda P: deg_(P, "w_flexN") / 6), (2, lambda P: deg_(P, "w_devN") / 6)]
    bal = [(4, lambda P: (foot_frac(P, bells, "F") - 0.5) * 20), (3, lambda P: (com_w(P, bells)[2] - (P["heelF"][2] + P["toeF"][2]) / 2) * 100)]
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
        chk("SR1", "all", "Hips level, not twisted open (side tilt of the hips)", lambda P: math.degrees(math.asin(min(1, abs(float(P.lat_p() @ Y))))), 0, 6),
        chk("SR2", "bottom", "Body and back leg form one line (torso vs leg, from straight)", lambda P: abs(lean(P) - leg_from_down(P)), 0, 15),
        chk("SR3", "bottom", "Deep tilt with a flat back (torso lean)", lean, 65, 90),
        chk("SR4", "all", "Back leg straight", lambda P: P.knee("N"), 165, 180),
        chk("SR5", "all", "Standing knee soft", lambda P: P.knee("F"), 150, 175),
        chk("SR6", "all", "Balanced over the standing foot", lambda P: foot_frac(P, bells, "F"), 0.25, 0.75, " of foot"),
        chk("SR7", "all", "Standing foot flat", lambda P: max(abs(P["heelF"][1]), abs(P["toeF"][1])), 0, 0.006, " H"),
        chk("SR8", "all", "Dumbbell hangs straight down", lambda P: from_down(P["wristN"] - P["shoulderN"]), 0, 10),
        chk("SR9", "all", "Back flat (lower vs upper back)", lambda P: abs(deg_(P, "l_flex") - deg_(P, "t_flex")), 0, 6),
        chk("SR10", "middle", "Back foot off the floor", lambda P: P["toeN"][1], 0.02, 1, " H")]
    return spec("single-leg-dumbbell-romanian-deadlift", "Single-leg dumbbell Romanian deadlift", [("top", top), ("middle", middle), ("bottom", bottom)],
                checks, ex, [("top", 500), ("middle", 400), ("bottom", 650), ("middle", 400)], ["heelF", "toeF"], "top", turn_feet="F")

def leg_from_down(P):
    """How far the lifted leg (N) has swung back from straight down, degrees."""
    return from_down(P["ankleN"] - P["hipN"])

# ---------------- hip thrust ----------------
SOFA_TOP = 0.23

def hip_thrust():
    """Upper back on the bench edge (bench toward -x), feet flat toward +x, dumbbell across the hips held by both hands."""
    bench = box(-0.45, 0.0, SOFA_TOP, half_w=0.22)
    edge = np.array([0.0, SOFA_TOP, 0.0])
    def bell(P):
        c = P.pelvis + 0.135 * P.ant_p() + 0.03 * P.up_l()
        return [(c, P.lat_p())]
    ex = dict(grip={"N": "open", "F": "open"}, bells=bell, boxes=[bench])
    def edge_dist(P):
        best = 9
        for i, p in enumerate(torso_points(P, 10)):
            s = _SL[i // 10]
            if 0.18 <= s <= 0.31:
                best = min(best, math.hypot(p[0] - edge[0], p[1] - edge[1]))
        return best
    hands = [(3, lambda P, s=s, g=g: list((P.p("palm" + s) - (bell(P)[0][0] + g * 0.062 * P.lat_p() + 0.045 * P.ant_p())) * 100)) for s, g in (("N", 1), ("F", -1))] + \
            palm_aim(lambda P, s: -P.ant_p(), 1)
    feet = flat("N") + flat("F") + [(2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.24) * 100), (1, lambda P: P.pelvis[2] * 100)] + toes_fwd()
    on_edge = [(4, lambda P: edge_dist(P) * 100), (3, lambda P: float(P.lat_p() @ Y) * 100), (2, lambda P: float(P.up_t() @ Z) * 100)]
    chin = [(2, lambda P: (deg_(P, "n_flex") - 30) / 6)]
    common = feet + on_edge + hands + chin + back_flat_terms(3)
    q0 = q_from(**dict(STAND_Q, rz=math.radians(90), px=0.25, py=SOFA_TOP + 0.02, h_flexN=10, h_flexF=10, kneeN=90, kneeF=90, n_flex=30,
                       s_flexN=40, s_flexF=40, elbowN=60, elbowF=60))
    top = solve(q0, common + [(3, lambda P: (ang_line(P) - 180) / 4)] + [(3, lambda P, s=s: shin_lean(P, s) / 5) for s in "NF"], ex)
    pins = keep(top, ["heelN", "toeN", "heelF", "toeF"])
    q1 = top.q.copy()
    for s in "NF":
        q1[PI["h_flex" + s]] = math.radians(70)
    start = solve(q1, pins + common + [(3, lambda P: (P.pelvis[1] - 0.12) * 100)], ex)
    checks = [
        chk("HT1", "top", "Hips up, body flat like a table (shoulder-hip-knee line)", ang_line, 168, 180),
        chk("HT2", "top", "Shins about vertical", lambda P: abs(shin_lean(P, "N")), 0, 20),
        chk("HT3", "all", "Upper back resting on the bench edge", edge_dist, 0, 0.01, " H"),
        chk("HT4", "start", "Hips lowered near the floor", lambda P: P.pelvis[1], 0.06, 0.16, " H"),
        chk("HT5", "all", "Feet flat", lambda P: max(abs(P["heelN"][1]), abs(P["toeN"][1]), abs(P["heelF"][1]), abs(P["toeF"][1])), 0, 0.006, " H"),
        chk("HT6", "all", "Both hands on the dumbbell", lambda P: max(float(np.linalg.norm(P.p("palm" + s) - (bell(P)[0][0] + g * 0.062 * P.lat_p() + 0.045 * P.ant_p()))) for s, g in (("N", 1), ("F", -1))), 0, 0.025, " H"),
        chk("HT7", "top", "Chin tucked, looking forward", lambda P: deg_(P, "n_flex"), 15, 45)]
    return spec("dumbbell-hip-thrust", "Dumbbell hip thrust", [("start", start), ("top", top)], checks, ex,
                [("start", 500), ("top", 700)], ["heelN", "toeN", "heelF", "toeF"], "start", head_rule="chin_tucked")

def ang_line(P):
    from model3d import ang
    k = (P["kneeN"] + P["kneeF"]) / 2
    sh = (P["shoulderN"] + P["shoulderF"]) / 2
    return ang(sh, P.pelvis, k)

# ---------------- calf raises ----------------
def calf_raise():
    """Feet on a step edge, heels hanging; dumbbell in the N hand, F hand on a wall in front.
    The figure's foot is rigid (no toe joint), so at the top it stands on the toe tips, like any tiptoe drawing."""
    STEP = 0.10
    bells = lambda P: [dumbbell(P, "N")]
    ex = dict(grip={"N": "fist", "F": "open"}, bells=bells)
    EDGE = 0.04
    step = box(EDGE, 0.30, STEP, half_w=0.22, pad=False)
    WALL = 0.36
    wall = dict(c=np.array([WALL + 0.02, 0.55, 0.0]), ax=np.diag([0.02, 0.55, 0.45]), color=FRAME)
    ex["boxes"] = [step, wall]
    feet = [(2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.18) * 100), (1, lambda P: P.pelvis[2] * 100)] + toes_fwd() + SIDE_BY_SIDE
    legs = [(3, lambda P, s=s: (P.knee(s) - 177) / 4) for s in "NF"]
    body = upright(3) + back_flat_terms() + FACE + no_shrug() + hang_arms(3, "N") + [(2, lambda P: deg_(P, "w_flexN") / 6)]
    hand_wall = [(3, lambda P: (P.p("palmF")[0] - (WALL - 0.012)) * 100), (2, lambda P: (P.p("palmF")[1] - P["shoulderF"][1] + 0.05) * 100),
                 (2, lambda P: (P["wristF"][2] - P["shoulderF"][2]) * 100), (2, lambda P: aim(P, palm(P, "F"), X) / 10)]
    common = feet + legs + body + hand_wall
    # bottom: balls of the feet on the step edge, heels dropped below the step
    bot_t = [(3, lambda P, s=s: (ball(P, s)[1] - STEP) * 100) for s in "NF"] + [(3, lambda P, s=s: (ball(P, s)[0] - (EDGE + 0.005)) * 100) for s in "NF"] + \
            [(3, lambda P, s=s: (deg_(P, "dorsi" + s) - 15) / 4) for s in "NF"] + [(3, lambda P: (com_w(P, bells)[0] - EDGE) * 100)]
    q0 = q_from(**dict(STAND_Q, py=0.535 + STEP, px=-0.08, pronN=90, s_flexF=70, elbowF=30, dorsiN=15, dorsiF=15))
    bottom = solve(q0, common + bot_t, ex)
    # top: up on the toes, ankles fully extended; toe tips stay on the step where the balls were
    top_t = [(3, lambda P, s=s: (P["toe" + s][1] - STEP) * 100) for s in "NF"] + [(3, lambda P, s=s: (P["toe" + s][0] - (ball(bottom, s)[0] + 0.03)) * 100) for s in "NF"] + \
            [(3, lambda P, s=s: (deg_(P, "dorsi" + s) + 32) / 4) for s in "NF"] + [(3, lambda P: (com_w(P, bells)[0] - P["toeN"][0] + 0.02) * 100)]
    q1 = bottom.q.copy()
    for s in "NF":
        q1[PI["dorsi" + s]] = math.radians(-30)
    q1[PI["py"]] += 0.08
    top = solve(q1, common + top_t, ex)
    checks = [
        chk("CR1", "bottom", "Balls of the feet on the step edge", lambda P: max(abs(ball(P, "N")[1] - STEP), abs(ball(P, "F")[1] - STEP)), 0, 0.006, " H"),
        chk("CR1b", "top", "Up on the toes on the step", lambda P: max(abs(P["toeN"][1] - STEP), abs(P["toeF"][1] - STEP)), 0, 0.006, " H"),
        chk("CR2", "bottom", "Heels drop below the step (ankle bent up at least 10°)", lambda P: deg_(P, "dorsiN"), 10, 40),
        chk("CR3", "top", "Up on the toes as high as possible (ankle extended at least 25°)", lambda P: -deg_(P, "dorsiN"), 25, 50),
        chk("CR4", "all", "Knees straight (no bouncing)", lambda P: min(P.knee("N"), P.knee("F")), 170, 180),
        chk("CR5", "all", "Body tall", lean, 0, 8),
        chk("CR6", "all", "Free hand on the wall", lambda P: abs(P.p("palmF")[0] - (WALL - 0.012)), 0, 0.01, " H"),
        chk("CR7", "all", "Dumbbell hangs at the side", lambda P: from_down(P["wristN"] - P["shoulderN"]), 0, 10)]
    return spec("dumbbell-calf-raise", "Dumbbell calf raise", [("bottom", bottom), ("top", top)], checks, ex,
                [("bottom", 550), ("top", 700)], [], "bottom")

def seated_calf_raise():
    CH = b2a.CHAIR
    ex = dict(grip=FIST, bells=bells2, boxes=[CH])
    on_knee = lambda P, s: P["knee" + s] + 0.08 * Y
    hold = [(3, lambda P, s=s: list((dumbbell(P, s)[0] - on_knee(P, s)) * 100)) for s in "NF"] + \
           [(2, lambda P, s=s: (1 - abs(float(hax(P, s) @ P.lat_p()))) * 30) for s in "NF"] + sym_arms(1)
    seat = [(6, lambda P: b2a.seat_gap(P, CH) * 100), (2, lambda P: (P.pelvis[0] - (CH["c"][0] + 0.02)) * 100), upright(2)[0], upright(2)[1],
            (2, lambda P: float(P.lat_p() @ X) * 100), (1, lambda P: P.pelvis[2] * 100), (1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.24) * 100)] + toes_fwd()
    shins = [(2, lambda P, s=s: shin_lean(P, s) / 5) for s in "NF"]
    common = seat + hold + no_shrug() + back_flat_terms()
    q0 = q_from(px=-0.03, py=0.32, h_flexN=88, h_flexF=88, kneeN=88, kneeF=88, s_flexN=50, s_flexF=50, elbowN=70, elbowF=70, pronN=150, pronF=150)
    down = solve(q0, common + shins + flat("N") + flat("F"), ex)
    pins = [(4, lambda P, s=s, v=down["toe" + s].copy(): list((P["toe" + s] - v) * 100)) for s in "NF"]     # rigid foot: rises onto the toe tips
    up = solve(down.q, pins + common + [(3, lambda P, s=s: (P["heel" + s][1] - 0.07) * 100) for s in "NF"], ex)
    checks = [
        chk("SC1", "down", "Feet flat at the bottom", lambda P: max(abs(P["heelN"][1]), abs(P["toeN"][1])), 0, 0.006, " H"),
        chk("SC2", "up", "Heels raised high, up on the toes", lambda P: P["heelN"][1], 0.05, 0.12, " H"),
        chk("SC3", "all", "Toes stay on the floor", lambda P: max(abs(P["toeN"][1]), abs(P["toeF"][1])), 0, 0.006, " H"),
        chk("SC4", "all", "Dumbbells resting still on the knees", lambda P: float(np.linalg.norm(dumbbell(P, "N")[0] - on_knee(P, "N"))), 0, 0.02, " H"),
        chk("SC5", "all", "Sitting tall on the chair", lambda P: abs(b2a.seat_gap(P, CH)), 0, 0.008, " H"),
        chk("SC6", "down", "Shins about vertical", lambda P: abs(shin_lean(P, "N")), 0, 12)]
    return spec("seated-dumbbell-calf-raise", "Seated dumbbell calf raise", [("down", down), ("up", up)], checks, ex,
                [("down", 550), ("up", 700)], [], "down")

EX = {
    "dumbbell-front-squat": front_squat,
    "dumbbell-reverse-lunge": reverse_lunge,
    "dumbbell-step-up": step_up,
    "dumbbell-bulgarian-split-squat": bulgarian,
    "dumbbell-romanian-deadlift": rdl,
    "single-leg-dumbbell-romanian-deadlift": sl_rdl,
    "dumbbell-hip-thrust": hip_thrust,
    "dumbbell-calf-raise": calf_raise,
    "seated-dumbbell-calf-raise": seated_calf_raise,
}

def evaluate(spec):
    rows = b2a.evaluate(dict(spec))
    if spec.get("head_rule") == "chin_tucked":       # the app's own cue (tuck the chin) replaces the default head-neutral rule
        rows = [r for r in rows if r["id"] != "0.8"]
    return rows

def render(spec):
    os.makedirs(os.path.join(OUT, spec["slug"]), exist_ok=True)
    old = b2a.OUT; b2a.OUT = OUT
    try:
        return b2a.render(spec)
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
