"""Batch 3: pull-up bar and hanging work (+ spider curl, the last dumbbell move) on the IK rig."""
import os, sys, json, math, time, traceback
import numpy as np
from paths import OUT_ROOT
from rig import fk, q_from, PI, dumbbell, solve_rig
from model3d import unit, torso_points
from draw3d import Camera
import front as F
import b2a, b2b
from b2a import (X, Y, Z, chk, deg_, lean, side_tilt, from_down, palm, hax, aim, medial, outward, side_off, palm_aim,
                 no_shrug, sym_arms, FIST, keep, y_, toes_fwd, STAND_Q, TRUE_SIDE, FRONT34, palm_to_shoulder, straight_wrists)
from b2b import box_gap, PAD, FRAME

OUT = os.path.join(OUT_ROOT, "batch3")
BX, BY, BAR_R = 0.0, 1.30, 0.014           # bar along z at x=0, 1.30 H high: feet clearly off the floor in a full hang
WALL_X = -0.34
BAR_COL, TOWEL_COL, BAND_COL = "#4A4A55", "#3D8FA8", "#3E9E5B"

def bar_props():
    """Wall-mounted bar: wall plate + two arms above the bar (nothing between the camera and the body)."""
    wall = dict(c=np.array([WALL_X - 0.02, 0.85, 0.0]), ax=np.diag([0.02, 0.85, 0.60]), color="#E9CF9C")
    arms = [dict(c=np.array([(WALL_X + BX) / 2, BY + 0.06, g * 0.42]), ax=np.diag([(BX - WALL_X) / 2, 0.012, 0.012]), color=BAR_COL) for g in (1, -1)]
    drops = [dict(c=np.array([BX, BY + 0.03, g * 0.42]), ax=np.diag([0.012, 0.03, 0.012]), color=BAR_COL) for g in (1, -1)]
    bar = [((BX, BY, -0.42), (BX, BY, 0.42), BAR_R, BAR_COL)]
    return [wall], arms + drops, bar

SHOULDER_W = 0.259        # shoulder width as a share of height (same as the figure's frame)

def grip_width(P):
    return float(np.linalg.norm(dumbbell(P, "N")[0] - dumbbell(P, "F")[0]))

def chin(P):
    up = unit(P["headC"] - P["neck"]); fw = unit(P["headF"] - P["headC"])
    return P["headC"] - 0.055 * up + 0.035 * fw

def bar_dist(p):
    """Distance from a point to the bar's axis."""
    return math.hypot(p[0] - BX, p[1] - BY)

def clear_of_bar(w=4):
    """Head and torso stay off the bar (the bar passes in front of the face at the top)."""
    return [(w, lambda P: max(0.0, 0.064 + BAR_R + 0.006 - bar_dist(P["headC"])) * 100),
            (w, lambda P: max(0.0, BAR_R + 0.006 - min(bar_dist(p) for p in torso_points(P, 8))) * 100),
            (w, lambda P: max(0.0, 0.03 + BAR_R - bar_dist(P["neck"])) * 100)]

def bar_clearance(P):
    return min(bar_dist(P["headC"]) - 0.064, min(bar_dist(p) for p in torso_points(P, 8)), bar_dist(P["neck"]) - 0.03) - BAR_R

def grip_bar(half_width, w=6):
    """Fists closed round the bar (the 'handle' of the fist is the bar), hands half_width either side of centre."""
    return [(w, lambda P, s=s, g=g: list((dumbbell(P, s)[0] - np.array([BX, BY, g * half_width])) * 100)) for s, g in (("N", 1), ("F", -1))] + \
           [(3, lambda P, s=s: (1 - abs(float(hax(P, s) @ Z))) * 30) for s in "NF"]

def grip_err(P, half_width):
    return max(float(np.linalg.norm(dumbbell(P, s)[0] - np.array([BX, BY, g * half_width]))) for s, g in (("N", 1), ("F", -1)))

def com_under_bar(w=4):
    return [(w, lambda P: (P.com()[0] - BX) * 100), (2, lambda P: P.com()[2] * 100)]

def feet_clear(w=3):
    return [(w, lambda P, s=s: max(0.0, 0.05 - min(P["toe" + s][1], P["heel" + s][1])) * 100) for s in "NF"]

def foot_turn_body(P, s):
    """Foot turned out, measured against the hips (works for hanging feet too)."""
    f = P["toe" + s] - P["heel" + s]
    return math.degrees(math.asin(min(1, abs(float(unit(f) @ P.lat_p())))))

def straight_hang_legs(w=2):
    return [(w, lambda P, s=s: (P.knee(s) - 174) / 6) for s in "NF"] + [(1, lambda P, s=s: (deg_(P, "h_flex" + s) - 5) / 6) for s in "NF"] + \
           [(1, lambda P: (abs(P["ankleN"][2] - P["ankleF"][2]) - 0.10) * 100)] + \
           [(2, lambda P, s=s: max(0.0, foot_turn_body(P, s) - 12) / 5) for s in "NF"]

def body_square(w=2):
    return [(w, lambda P: float(P.lat_p() @ X) * 100), (w, lambda P: float(P.lat_p() @ Y) * 100), (w, lambda P: float(P.lat_s() @ X) * 100)]

def hip_line(P):
    from model3d import ang
    k = (P["kneeN"] + P["kneeF"]) / 2; sh = (P["shoulderN"] + P["shoulderF"]) / 2
    return ang(sh, P.pelvis, k)

def solve(q0, terms, ex, flat_back=True):
    return solve_rig(q0, terms, flat_back=flat_back, boxes=ex.get("boxes", ()), bells=ex.get("bells"), guard2=3000.0)

HANG_Q = dict(px=0.0, py=0.62, s_flexN=172, s_flexF=172, s_abdN=8, s_abdF=8, pronN=90, pronF=90)

def hang_checks(half_width, feet=True):
    c = [chk("H1", "all", "Hands stay on the bar", lambda P: grip_err(P, half_width), 0, 0.008, " H"),
         chk("H2", "all", "Hanging still: centre of mass straight under the bar (no swinging)", lambda P: abs(P.com()[0] - BX), 0, 0.03, " H"),
         chk("H3", "all", "Head and body clear of the bar", bar_clearance, 0.0, 1.0, " H"),
         chk("H4", "all", "Feet don't turn out (against the hips)", lambda P: max(foot_turn_body(P, "N"), foot_turn_body(P, "F")), 0, 25)]
    if feet:
        c.append(chk("H5", "all", "Feet clear of the floor", lambda P: min(P["toeN"][1], P["toeF"][1], P["heelN"][1], P["heelF"][1]), 0.03, 2, " H"))
    return c

def ex_hang(grip="fist", extra_rods=None):
    wall, draw, bar = bar_props()
    ex = dict(grip={"N": grip, "F": grip}, boxes=wall, draw_boxes=draw)
    if extra_rods:
        ex["rods"] = lambda P: bar + extra_rods(P)
    else:
        ex["rods"] = bar
    return ex

def spec(slug, name, stills, checks, ex, loop, cam, **kw):
    d = dict(slug=slug, name=name, camera=cam, extras=ex, stills=stills, checks=checks, loop=loop, pins=[], pin_from=stills[0][0],
             stand=False, turn_feet="", frame_pts=[(BX, BY + 0.08, 0.42), (BX, BY + 0.08, -0.42), (BX, BY + 0.03, 0.0)])
    d.update(kw)
    return d

def HANG_CAM(): return Camera([-0.75, -0.08, -0.65], dist=3.4)      # front three-quarter, about chest height

# ---------------- dead hang and scapular pulls ----------------
def dead_hang():
    hw = 0.13                                    # shoulder width
    ex = ex_hang()
    base = grip_bar(hw) + com_under_bar() + feet_clear() + straight_hang_legs() + body_square() + clear_of_bar() + \
           [(2, lambda P, s=s: (P.elbow(s) - 176) / 5) for s in "NF"] + sym_arms(2) + palm_aim(lambda P, s: X, 2)
    hang = solve(q_from(**HANG_Q), base + [(2, lambda P: (P.q[PI["elev"]] - 0.025) * 100)], ex)
    checks = hang_checks(hw) + [
        chk("DH1", "hang", "Arms straight", lambda P: min(P.elbow("N"), P.elbow("F")), 170, 180),
        chk("DH2", "hang", "Hands about shoulder-width apart", lambda P: grip_width(P) / SHOULDER_W, 0.9, 1.3, "x shoulder width"),
        chk("DH3", "hang", "Body hangs long (shoulder-hip-knee line)", hip_line, 165, 180)]
    return spec("dead-hang", "Dead hang", [("hang", hang)], checks, ex, [("hang", 1000)], HANG_CAM)

def scapular_pull():
    hw = 0.13
    ex = ex_hang()
    base = grip_bar(hw) + com_under_bar() + feet_clear() + straight_hang_legs() + body_square() + clear_of_bar() + \
           [(3, lambda P, s=s: (P.elbow(s) - 176) / 5) for s in "NF"] + sym_arms(2) + palm_aim(lambda P, s: X, 2)
    hang = solve(q_from(**HANG_Q), base + [(3, lambda P: (P.q[PI["elev"]] - 0.045) * 100)], ex)
    pull = solve(hang.q, base + [(3, lambda P: (P.q[PI["elev"]] + 0.01) * 100)], ex)
    checks = hang_checks(hw) + [
        chk("SC1", "all", "Arms stay straight (no bending into a pull-up)", lambda P: min(P.elbow("N"), P.elbow("F")), 170, 180),
        chk("SC2", "hang", "Start: shoulders up by the ears (full hang)", lambda P: P.q[PI["elev"]], 0.035, 0.05, " H"),
        chk("SC3", "pull", "Shoulders pulled down away from the ears", lambda P: P.q[PI["elev"]], -0.012, 0.0, " H"),
        chk("SC4", "pull", "Body rises a little (small movement)", lambda P: P.pelvis[1] - hang.pelvis[1], 0.03, 0.08, " H")]
    return spec("scapular-pull", "Scapular pull", [("hang", hang), ("pull", pull)], checks, ex, [("hang", 700), ("pull", 800)], HANG_CAM)

# ---------------- pull-ups ----------------
def pull_family(slug, name, palms="away", hw=0.17, band=False, negative=False):
    """palms away = pull-up (overhand, a little wider than shoulders); palms toward you = chin-up (shoulder width)."""
    face = (lambda P, s: X) if palms == "away" else (lambda P, s: -X)
    def band_rods(P):          # loop over the bar, N knee in the bottom of the loop
        bot = P["kneeN"] - 0.035 * Y + 0.01 * X
        return [((BX + 0.012, BY, 0.012), bot + np.array([0.0, 0, 0.012]), 0.008, BAND_COL),
                ((BX - 0.012, BY, -0.012), bot + np.array([0.0, 0, -0.012]), 0.008, BAND_COL)]
    ex = ex_hang(extra_rods=band_rods if band else None)
    legs = straight_hang_legs()
    if band:      # N knee bent in the band (shin back), F leg hangs straight
        legs = [(2, lambda P: (P.knee("N") - 95) / 6), (1, lambda P: (deg_(P, "h_flexN") - 15) / 6), (2, lambda P: (P.knee("F") - 174) / 6),
                (1, lambda P: (deg_(P, "h_flexF") - 5) / 6), (1, lambda P: (abs(P["ankleN"][2] - P["ankleF"][2]) - 0.10) * 100)] + \
               [(2, lambda P, s=s: max(0.0, foot_turn_body(P, s) - 12) / 5) for s in "NF"]
    # pull-up: elbows toward the back pockets (never in front of the body); chin-up: elbows down toward the ribs (may sit a little in front)
    elbows_back = (lambda f: [(2, lambda P, s=s: max(0.0, float((P["elbow" + s] - P["shoulder" + s]) @ X)) * 100 * f) for s in "NF"]) if palms == "away" else (lambda f: [])
    base = grip_bar(hw) + com_under_bar() + feet_clear() + legs + body_square() + clear_of_bar() + sym_arms(2) + palm_aim(face, 2) + \
           [(1, lambda P: deg_(P, "n_flex") / 6), (3, lambda P: max(0.0, lean(P) - 13) / 3)]
    pr = 170 if palms == "away" else 0           # forearm turn that gives the grip with the arms overhead
    q0 = q_from(**dict(HANG_Q, kneeN=90 if band else 0, h_flexN=15 if band else 0, pronN=pr, pronF=pr))
    bottom = solve(q0, base + [(3, lambda P, s=s: (P.elbow(s) - 175) / 5) for s in "NF"] + [(2, lambda P: (P.q[PI["elev"]] - 0.015) * 100)], ex)
    # elbows drive down and back (toward the back pockets / ribs); chest comes to the bar
    def up(f):
        return base + [(3, lambda P: (chin(P)[1] - (chin(bottom)[1] + (BY + BAR_R + 0.02 - chin(bottom)[1]) * f)) * 100),
                       (3, lambda P: max(0.0, bar_dist(P.p("chest")) - BAR_R - 0.08) * 100 * (f >= 0.99)),
                       (3, lambda P: sum(max(0.0, 0.06 - (P["shoulder" + s][1] - P["elbow" + s][1])) for s in "NF") * 100 * (f >= 0.99)),
                       (2, lambda P: (P.q[PI["elev"]] - 0.015 * (1 - f)) * 100)] + elbows_back(f)
    q1 = bottom.q.copy()
    for s in "NF":
        q1[PI["elbow" + s]] = math.radians(90); q1[PI["s_flex" + s]] = math.radians(110)
    middle = solve(q1, base + [(3, lambda P, s=s: (P.elbow(s) - 95) / 5) for s in "NF"] + [(2, lambda P: (P.q[PI["elev"]] - 0.008) * 100)] + elbows_back(1.0), ex)
    q2 = middle.q.copy()
    for s in "NF":
        q2[PI["elbow" + s]] = math.radians(130); q2[PI["s_flex" + s]] = math.radians(40)
    top = solve(q2, up(1.0), ex)
    checks = hang_checks(hw) + [
        chk("U1", "bottom", "Bottom: arms fully straight", lambda P: min(P.elbow("N"), P.elbow("F")), 170, 180),
        chk("U2", "bottom", "Shoulders set, not shrugged up to the ears", lambda P: P.q[PI["elev"]], -0.012, 0.02, " H"),
        chk("U4", "middle", "Middle: elbows bent and driving down", lambda P: P.elbow("N"), 80, 115),
        chk("U5", "top", "Chin over the bar", lambda P: chin(P)[1] - (BY + BAR_R), 0.0, 0.08, " H"),
        chk("U6", "all", "Neck neutral, no craning to reach", lambda P: abs(deg_(P, "n_flex")), 0, 15),
        chk("U7", "top", "Elbows down by the sides (below the shoulders)", lambda P: P["shoulderN"][1] - P["elbowN"][1], 0.03, 0.3, " H"),
        chk("U7b", "top", "Chest close to the bar", lambda P: bar_dist(P.p("chest")) - BAR_R, 0.0, 0.12, " H"),
        chk("U10", "all", "Palms face " + ("away (overhand)" if palms == "away" else "you (underhand)"), lambda P: aim(P, palm(P, "N"), face(P, "N")), 0, 35),
        chk("U11", "all", "Hands " + ("a little wider than the shoulders" if palms == "away" else "about shoulder-width"),
            lambda P: grip_width(P) / SHOULDER_W, *((1.15, 1.6) if palms == "away" else (0.9, 1.3)), "x shoulder width"),
        chk("C10", "all", "Both arms match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5),
        chk("H6", "all", "Body stays upright under the bar, no swinging (torso lean)", lean, 0, 15)]
    if band:
        checks.append(chk("BA1", "all", "Knee stays in the band loop (knee bent)", lambda P: P.knee("N"), 80, 110))
    else:
        checks.append(chk("U8", "all", "Legs still and long, no kicking (shoulder-hip-knee)", hip_line, 155, 180))
    if negative:
        # step off the chair at the top, lower as slowly as possible; the loop cuts back to the top (chair) instead of pulling up
        lower = solve(top.q, up(0.75), ex)
        lower2 = solve(middle.q, up(0.3), ex)
        stills = [("top", top), ("lowering", lower), ("middle", middle), ("lowering 2", lower2), ("bottom", bottom)]
        loop = [("top", 800), ("lowering", 900), ("middle", 900), ("lowering 2", 900), ("bottom", 700)]
    else:
        stills = [("bottom", bottom), ("middle", middle), ("top", top)]
        loop = [("bottom", 550), ("middle", 350), ("top", 600), ("middle", 450)]
    return spec(slug, name, stills, checks, ex, loop, HANG_CAM)

# ---------------- towel hang ----------------
def towel_hang():
    hw = 0.12
    drop = 0.12                                            # hands this far below the bar on the towels
    def towels(P):
        """Each towel: over the bar, two strands down to the fist, a short tail hanging out below it."""
        out = []
        for s, g in (("N", 1), ("F", -1)):
            c, a = dumbbell(P, s)
            a = a if a @ Y < 0 else -a                       # tail points down out of the fist
            for dx in (0.016, -0.016):
                out.append(((BX + dx, BY, g * hw), c + np.array([dx * 0.5, 0, 0]), 0.011, TOWEL_COL))
            out.append(((BX - 0.016, BY + 0.016, g * hw), (BX + 0.016, BY + 0.016, g * hw), 0.011, TOWEL_COL))
            out.append((c, c + 0.08 * a, 0.012, TOWEL_COL))
        return out
    ex = ex_hang(extra_rods=towels)
    grip = [(4, lambda P, s=s, g=g: list((dumbbell(P, s)[0] - np.array([BX, BY - drop, g * hw])) * 100)) for s, g in (("N", 1), ("F", -1))] + \
           []   # a towel is flexible: it can leave the fist at any angle, so no rule on the grip axis
    # the towels hold the hands below the bar, so the knees bend (shins back) to keep the feet off the floor
    bent_legs = [(2, lambda P, s=s: (P.knee(s) - 95) / 6) for s in "NF"] + [(1, lambda P, s=s: (deg_(P, "h_flex" + s) - 5) / 6) for s in "NF"] + \
                [(1, lambda P: (abs(P["ankleN"][2] - P["ankleF"][2]) - 0.10) * 100)] + [(2, lambda P, s=s: max(0.0, foot_turn_body(P, s) - 12) / 5) for s in "NF"]
    base = grip + com_under_bar() + [(3, lambda P, s=s: max(0.0, 0.14 - min(P["toe" + s][1], P["heel" + s][1])) * 100) for s in "NF"] + \
           bent_legs + body_square() + clear_of_bar() + [(3, lambda P: lean(P) / 3)] + \
           [(2, lambda P, s=s: (P.elbow(s) - 176) / 5) for s in "NF"] + sym_arms(2) + palm_aim(medial, 2)
    hang = solve(q_from(**dict(HANG_Q, py=0.62 - drop, kneeN=95, kneeF=95)), base + [(2, lambda P: (P.q[PI["elev"]] - 0.025) * 100)], ex)
    gerr = lambda P: max(float(np.linalg.norm(dumbbell(P, s)[0] - np.array([BX, BY - drop, g * hw]))) for s, g in (("N", 1), ("F", -1)))
    checks = [c for c in hang_checks(hw) if c["id"] != "H1"] + [
        chk("TH1", "hang", "Both hands squeezing a towel", gerr, 0, 0.008, " H"),
        chk("TH2", "hang", "Arms straight", lambda P: min(P.elbow("N"), P.elbow("F")), 170, 180),
        chk("TH3", "hang", "Body hangs upright (torso lean)", lean, 0, 10),
        chk("TH4", "hang", "Knees bent so the feet stay off the floor", lambda P: P.knee("N"), 80, 110),
        chk("TH5", "hang", "Feet clearly off the floor", lambda P: min(P["toeN"][1], P["toeF"][1], P["heelN"][1], P["heelF"][1]), 0.10, 2, " H")]
    return spec("towel-hang", "Towel hang", [("hang", hang)], checks, ex, [("hang", 1000)], HANG_CAM)

# ---------------- hanging knee and leg raises ----------------
def hanging_raise(slug, name, straight_legs):
    hw = 0.13
    ex = ex_hang()
    arms = grip_bar(hw) + [(3, lambda P, s=s: (P.elbow(s) - 176) / 5) for s in "NF"] + sym_arms(2) + palm_aim(lambda P, s: X, 2) + \
           [(2, lambda P: (P.q[PI["elev"]] - 0.015) * 100)]
    common = arms + com_under_bar(5) + feet_clear() + body_square() + clear_of_bar() + [(1, lambda P: deg_(P, "n_flex") / 6)] + \
             [(2, lambda P, s=s: max(0.0, foot_turn_body(P, s) - 12) / 5) for s in "NF"] + [(1, lambda P: (abs(P["ankleN"][2] - P["ankleF"][2]) - 0.10) * 100)] + \
             [(2, lambda P: (P.knee("N") - P.knee("F")) / 4), (2, lambda P: (deg_(P, "h_flexN") - deg_(P, "h_flexF")) / 4)]
    bottom = solve(q_from(**HANG_Q), common + straight_hang_legs(), ex)
    def lift(f):
        t = common + [(3, lambda P: (thigh_up(P) - (5 + (100 if not straight_legs else 95) * f)) / 5)]
        if straight_legs:
            t += [(3, lambda P, s=s: (P.knee(s) - 172) / 5) for s in "NF"]
        else:
            t += [(3, lambda P, s=s: (P.knee(s) - (174 - 84 * f)) / 5) for s in "NF"]
        t += [(2, lambda P: (deg_(P, "l_flex") - 15 * max(0.0, f - 0.5) * 2) / 4)]          # curl the hips up at the top
        return t
    q1 = bottom.q.copy()
    for s in "NF":
        q1[PI["h_flex" + s]] = math.radians(50); q1[PI["knee" + s]] = math.radians(0 if straight_legs else 45)
    middle = solve(q1, lift(0.5), ex, flat_back=False)
    q2 = middle.q.copy()
    for s in "NF":
        q2[PI["h_flex" + s]] = math.radians(95); q2[PI["knee" + s]] = math.radians(0 if straight_legs else 90)
    top = solve(q2, lift(1.0), ex, flat_back=False)
    checks = hang_checks(hw) + [
        chk("HR1", "all", "Arms straight, hanging from the bar", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
        chk("HR2", "bottom", "Start from a still, long hang", hip_line, 165, 180),
        chk("HR4", "top", "Hips curl up at the top (lower back rounds a little)", lambda P: deg_(P, "l_flex"), 8, 25),
        chk("HR5", "all", "Legs move together", lambda P: abs(P.knee("N") - P.knee("F")) + abs(deg_(P, "h_flexN") - deg_(P, "h_flexF")), 0, 6)]
    if straight_legs:
        checks += [chk("LR1", "all", "Legs straight", lambda P: min(P.knee("N"), P.knee("F")), 165, 180),
                   chk("LR2", "top", "Legs lifted to hip height or higher", lambda P: min(P["ankleN"][1], P["ankleF"][1]) - P.pelvis[1], -0.02, 0.5, " H")]
    else:
        checks += [chk("KR1", "top", "Knees up toward the chest (above hip height)", lambda P: min(P["kneeN"][1], P["kneeF"][1]) - P.pelvis[1], 0.03, 0.4, " H"),
                   chk("KR2", "top", "Knees bent", lambda P: P.knee("N"), 70, 110)]
    return spec(slug, name, [("bottom", bottom), ("middle", middle), ("top", top)], checks, ex,
                [("bottom", 550), ("middle", 400), ("top", 650), ("middle", 500)], TRUE_SIDE)

def thigh_up(P):
    """How far the thighs have lifted from hanging straight down, degrees (from the world, not the torso)."""
    return float(np.mean([from_down(P["knee" + s] - P["hip" + s]) for s in "NF"]))

# ---------------- spider curl ----------------
def spider_curl():
    """Chest on a 45° incline bench, arms hanging straight down over the top of the pad, curl without moving the elbows."""
    ex = dict(grip=FIST, bells=b2a.bells2)
    boxes = b2b.incline_bench(45, facing=1, back_len=0.42); pad = boxes[-1]; ex["boxes"] = boxes
    chest_on = [(4, lambda P: box_gap(pad, b2b.torso_front(P)) * 100), (3, lambda P: float(P.lat_s() @ Y) * 100), (2, lambda P: float(P.up_t() @ Z) * 100),
                (2, lambda P: P.pelvis[2] * 100), (2, lambda P: (lean(P) - 45) / 4)]
    feet = [y_("heelN", 0, 1), y_("toeN", 0, 2), y_("heelF", 0, 1), y_("toeF", 0, 2), (1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.34) * 100),
            (1, lambda P: (P.knee("N") - 160) / 8), (1, lambda P: (P.knee("F") - 160) / 8)] + toes_fwd()
    upper_vertical = [(6, lambda P, s=s: math.degrees(math.atan2(float(P["elbow" + s][0] - P["shoulder" + s][0]), float(P["shoulder" + s][1] - P["elbow" + s][1]))) / 4) for s in "NF"] + \
                     [(2, lambda P, s=s: from_down(P["elbow" + s] - P["shoulder" + s]) / 4) for s in "NF"]
    base = chest_on + feet + straight_wrists() + no_shrug() + sym_arms(2) + b2a.no_humeral_twist(2) + upper_vertical + [(1, lambda P: deg_(P, "n_flex") / 5)]
    q0 = q_from(**dict(STAND_Q, rz=-math.radians(45), px=-0.02, py=0.50, h_flexN=30, h_flexF=30, kneeN=15, kneeF=15, h_abdN=15, h_abdF=15,
                       s_flexN=45, s_flexF=45, pronN=0, pronF=0))
    bottom = solve(q0, base + [(2, lambda P, s=s: (P.elbow(s) - 172) / 6) for s in "NF"] + palm_aim(lambda P, s: P.ant_p() * np.array([1, 0, 1]), 1), ex)
    pins = keep(bottom, ["heelN", "toeN", "heelF", "toeF"]) + [(4, lambda P, v=bottom.pelvis.copy(): list((P.pelvis - v) * 100)),
                                                             (3, lambda P, v=bottom.up_t().copy(): list((P.up_t() - v) * 30))] + \
           [(4, lambda P, s=s, v=bottom["elbow" + s] - bottom["shoulder" + s]: list(((P["elbow" + s] - P["shoulder" + s]) - v) * 100)) for s in "NF"]
    q1 = bottom.q.copy()
    for s in "NF":
        q1[PI["elbow" + s]] = math.radians(120)
    sup = [(1, lambda P, s=s: palm_to_shoulder(P, s) / 10) for s in "NF"]
    top = solve(q1, pins + base + sup + [(2, lambda P, s=s: (P.elbow(s) - 45) / 6) for s in "NF"], ex)
    middle = solve((bottom.q + top.q) / 2, pins + base + sup + [(2, lambda P, s=s: (P.elbow(s) - 105) / 6) for s in "NF"], ex)
    side_ang = lambda P: abs(math.degrees(math.atan2(float(P["elbowN"][0] - P["shoulderN"][0]), float(P["shoulderN"][1] - P["elbowN"][1]))))
    checks = [
        chk("SP1", "all", "Chest stays on the bench", lambda P: abs(box_gap(pad, b2b.torso_front(P))), 0, 0.008, " H"),
        chk("SP2", "all", "Upper arms hang straight down (side view)", side_ang, 0, 6),
        chk("SP3", "all", "Elbows don't move forward during the curl", lambda P: math.degrees(math.acos(np.clip(unit(P["elbowN"] - P["shoulderN"]) @ unit(bottom["elbowN"] - bottom["shoulderN"]), -1, 1))), 0, 4),
        chk("SP4", "bottom", "Arms fully straight at the bottom", lambda P: P.elbow("N"), 160, 180),
        chk("SP5", "top", "Elbow fully bent at the top", lambda P: P.elbow("N"), 35, 65),
        chk("SP6", "middle", "Palms turned up toward the shoulders", lambda P: palm_to_shoulder(P, "N"), 0, 30),
        chk("SP7", "all", "Feet on the floor", lambda P: max(abs(P["toeN"][1]), abs(P["toeF"][1])), 0, 0.006, " H"),
        chk("SP8", "all", "Bench at about 45° (torso lean)", lean, 38, 52),
        chk("C10", "all", "Both arms match", lambda P: abs(P.elbow("N") - P.elbow("F")), 0, 5)]
    return dict(slug="spider-curl", name="Spider curl", camera=TRUE_SIDE, extras=ex, stills=[("bottom", bottom), ("middle", middle), ("top", top)],
                pins=["toeN", "toeF"], pin_from="bottom", checks=checks, stand=False,
                loop=[("bottom", 500), ("middle", 350), ("top", 600), ("middle", 350)])

# ---------------- goblet squat (the last dumbbell move) ----------------
def goblet_squat():
    """One dumbbell held upright against the chest, both palms under the top plate; elbows down, inside the knees at the bottom."""
    import b2c
    def palms(P): return (P.p("palmN") + P.p("palmF")) / 2
    def bell(P): return [(palms(P) - 0.045 * Y, Y.copy())]
    ex = dict(grip={"N": "open", "F": "open"}, bells=bell)
    feet = b2c.flat("N", 0, 3) + b2c.flat("F", 0, 3) + b2c.SIDE_BY_SIDE + [(2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.31) * 100),
            (1, lambda P: P.pelvis[2] * 100)] + b2c.toes_out(20)
    against_chest = lambda P: P.p("chest") + 0.05 * P.ant_t() + 0.03 * P.up_t()
    hold = [(4, lambda P: list((bell(P)[0][0] - against_chest(P)) * 100)),
            (2, lambda P: (np.linalg.norm(P.p("palmN") - P.p("palmF")) - 0.05) * 100)] + \
           [(2, lambda P, s=s: from_down(P["elbow" + s] - P["shoulder" + s]) / 8) for s in "NF"] + \
           [(2, lambda P, s=s: max(0.0, side_off(P, P["elbow" + s], s)) * 100) for s in "NF"]
    bells_fn = bell
    bal = [(3, lambda P: (max(0.0, 0.36 - b2c.foot_frac(P, bells_fn, "N")) + max(0.0, b2c.foot_frac(P, bells_fn, "N") - 0.64)) * 40)]
    common = feet + hold + no_shrug() + sym_arms(2) + b2c.back_flat_terms(5) + b2c.FACE + b2c.NO_LEAN_BACK
    q0 = q_from(**dict(STAND_Q, h_rotN=20, h_rotF=20, h_abdN=8, h_abdF=8, s_flexN=30, s_flexF=30, elbowN=120, elbowF=120, pronN=0, pronF=0))
    stand = solve(q0, common + bal + [(2, lambda P, s=s: (P.knee(s) - 176) / 6) for s in "NF"] + [(4, lambda P: (b2c.fwd_lean(P) - 3) / 3)], ex)
    pins = keep(stand, ["heelN", "toeN", "heelF", "toeF"], w=20)
    inside = [(3, lambda P, s=s: max(0.0, abs(P["elbow" + s][2]) - (abs(P["knee" + s][2]) - 0.03)) * 100) for s in "NF"]
    inside += [(3, lambda P, s=s: max(0.0, P["knee" + s][0] - P["toe" + s][0] - 0.05) * 100) for s in "NF"]   # knees not far past the toes
    def down(f):
        return pins + common + bal + [(3, lambda P, s=s: (P["hip" + s][1] - (stand["hip" + s][1] + (P["knee" + s][1] - 0.01 - stand["hip" + s][1]) * f)) * 100) for s in "NF"] + \
               [(1, lambda P: max(0.0, lean(P) - 33) / 4)] + (inside if f >= 0.99 else [])
    legs_only = lambda f: [t for t in down(f) if t not in hold]
    q1 = stand.q.copy()
    for s in "NF":
        q1[PI["h_flex" + s]] = math.radians(50); q1[PI["knee" + s]] = math.radians(60); q1[PI["dorsi" + s]] = math.radians(20)
    m0 = solve(q1, legs_only(0.5), ex)
    middle = solve(m0.q, down(0.5), ex)
    b0 = solve(middle.q, legs_only(1.0), ex)
    bottom = solve(b0.q, down(1.0), ex)
    checks = [
        chk("GS1", "stand", "Standing tall (knees straight)", lambda P: P.knee("N"), 170, 180),
        chk("GS2", "bottom", "Depth: squat down between the legs (hip no higher than the knee)", lambda P: P["hipN"][1] - P["kneeN"][1], -0.2, 0.02, " H"),
        chk("GS3", "all", "Whole foot on the floor", lambda P: max(abs(P["heelN"][1]), abs(P["toeN"][1]), abs(P["heelF"][1]), abs(P["toeF"][1])), 0, 0.006, " H"),
        chk("GS4", "all", "Balanced over the middle of the foot", lambda P: b2c.foot_frac(P, bells_fn, "N"), 0.3, 0.7, " of foot"),
        chk("GS5", "all", "Chest up (torso lean), never leaning back", b2c.fwd_lean, -3, 35),
        chk("GS6", "all", "Dumbbell upright, held against the chest", lambda P: float(np.linalg.norm(bell(P)[0][0] - against_chest(P))), 0, 0.02, " H"),
        chk("GS7", "all", "Elbows point down (upper arm within 40° of straight down)", lambda P: max(from_down(P["elbowN"] - P["shoulderN"]), from_down(P["elbowF"] - P["shoulderF"])), 0, 40),
        chk("GS8", "bottom", "Elbows inside the knees at the bottom", lambda P: min(abs(P["kneeN"][2]) - abs(P["elbowN"][2]), abs(P["kneeF"][2]) - abs(P["elbowF"][2])), 0.0, 0.3, " H"),
        chk("GS9", "all", "Feet a little wider than the shoulders", lambda P: abs(P["ankleN"][2] - P["ankleF"][2]) / SHOULDER_W, 1.0, 1.5, "x shoulder width"),
        chk("GS10", "all", "Toes turned out a little", lambda P: F.foot_turn(P, "N"), 5, 30),
        chk("GS11", "all", "Back flat (lower vs upper back)", lambda P: abs(deg_(P, "l_flex") - deg_(P, "t_flex")), 0, 6),
        chk("GS12", "bottom", "Knees no more than 0.06 H past the toes", lambda P: P["kneeN"][0] - P["toeN"][0], -0.3, 0.06, " H")]
    return dict(slug="goblet-squat", name="Goblet squat", camera=FRONT34, extras=ex, stills=[("stand", stand), ("middle", middle), ("bottom", bottom)],
                pins=["heelN", "toeN", "heelF", "toeF"], pin_from="stand", checks=checks, stand=False, turn_max=32,
                loop=[("stand", 500), ("middle", 350), ("bottom", 600), ("middle", 350)])

EX = {
    "goblet-squat": goblet_squat,
    "dead-hang": dead_hang,
    "scapular-pull": scapular_pull,
    "negative-pull-up": lambda: pull_family("negative-pull-up", "Negative pull-up", "away", 0.17, negative=True),
    "band-assisted-pull-up": lambda: pull_family("band-assisted-pull-up", "Band-assisted pull-up", "away", 0.17, band=True),
    "chin-up": lambda: pull_family("chin-up", "Chin-up", "toward", 0.13),
    "pull-up": lambda: pull_family("pull-up", "Pull-up", "away", 0.17),
    "towel-hang": towel_hang,
    "hanging-knee-raise": lambda: hanging_raise("hanging-knee-raise", "Hanging knee raise", False),
    "hanging-leg-raise": lambda: hanging_raise("hanging-leg-raise", "Hanging leg raise", True),
    "spider-curl": spider_curl,
}

def evaluate(sp):
    return b2a.evaluate(dict(sp))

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
