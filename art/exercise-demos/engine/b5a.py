"""Batch 5a: standing cardio with no kit: marching, high knees, butt kicks, walking and running, jacks, side steps,
skater hops, shadow boxing. Every still is built from one pose description (legs, arms, contact, lean)."""
import os, sys, json, math, time, traceback
import numpy as np
from paths import OUT_ROOT
from rig import fk, q_from, PI
from model3d import unit
from draw3d import Camera
import front as F
import b2a, b4b, b4d
from b2a import X, Y, Z, chk, deg_, lean, palm, aim, keep, y_, solve, no_shrug, STAND_Q, TRUE_SIDE, FRONT34, FRONT, outward, medial, side_tilt
from b2c import flat, FACE, com_w
from b4a import NO_LOAD
from b4b import side_spheres, low, OPEN, FIST2
from b4c import neutral_neck, flat_spine
from b4d import thigh_fwd, lean_fwd

OUT = os.path.join(OUT_ROOT, "batch5a")
def SIDE34(): return Camera([-0.30, -0.12, -1], dist=3.2)          # side view turned a little toward the front

def arm_fwd(P, s):
    """Upper arm swing from hanging straight down, + forward (degrees)."""
    v = unit(P["elbow" + s] - P["shoulder" + s])
    return math.degrees(math.atan2(float(v[0]), -float(v[1])))

def arm_side(P, s):
    """Upper arm raised out to the side from hanging down (degrees, 90 = level, 180 = straight up)."""
    v = unit(P["elbow" + s] - P["shoulder" + s])
    return math.degrees(math.atan2(float(v @ outward(P, s)), -float(v[1])))

def foot_low(P, s): return low(side_spheres(P, s, "foot"))

def pose_terms(d):
    """d: dict with optional keys
       contact {s: 'flat' | 'toes' | 'heel'}  feet on the floor (others are off it by `lift`)
       thigh {s: deg forward}, knee {s: knee angle}, arm {s: deg forward}, elbow {s: elbow angle}, side {s: deg out to the side}
       lean (deg forward), z {s: ankle z}, x {s: ankle x}, pelvis (x, z), lift (min gap for feet off the floor)."""
    t = []
    con = d.get("contact", {})
    lift = d.get("lift", 0.04)
    for s in "NF":
        c = con.get(s); h = d.get("floor", {}).get(s, 0.0)
        if c == "flat":
            t += flat(s, h, 3)
        elif c == "toes":
            t += [y_("toe" + s, h, 3), (2, lambda P, s=s, h=h: (P["heel" + s][1] - h - d.get("heel_up", 0.05)) * 100)]
        elif c == "heel":
            t += [y_("heel" + s, h, 3), (2, lambda P, s=s, h=h: (P["toe" + s][1] - h - 0.05) * 100)]
        else:
            t += [(3, lambda P, s=s: max(0.0, lift - foot_low(P, s)) * 100)]
    for key, fn, w, sc in (("thigh", thigh_fwd, 3, 4), ("knee", lambda P, s: P.knee(s), 3, 5), ("arm", arm_fwd, 2, 5),
                           ("elbow", lambda P, s: P.elbow(s), 3, 4), ("side", arm_side, 3, 5)):
        for s, v in d.get(key, {}).items():
            t.append((w, lambda P, s=s, v=v, fn=fn: (fn(P, s) - v) / sc))
    for s, v in d.get("z", {"N": 0.09, "F": -0.09}).items():
        t.append((2, lambda P, s=s, v=v: (P["ankle" + s][2] - v) * 100))
    for s, v in d.get("x", {}).items():
        t.append((2, lambda P, s=s, v=v: (P["ankle" + s][0] - v) * 100))
    if d.get("wrist_neutral"):                   # hands in line with the forearms, not drooping
        t += [(3, lambda P, s=s: deg_(P, "w_flex" + s) / 5) for s in "NF"] + [(2, lambda P, s=s: deg_(P, "w_dev" + s) / 5) for s in "NF"]
    for s, v in d.get("clear", {}).items():      # swinging foot kept at least this high (over a step)
        t.append((3, lambda P, s=s, v=v: max(0.0, v - foot_low(P, s)) * 100))
    for s, v in d.get("dorsi", {}).items():      # ankle angle (negative = toes pointed)
        t.append((2, lambda P, s=s, v=v: (deg_(P, "dorsi" + s) - v) / 6))
    stance = [s for s in "NF" if con.get(s)]
    if len(stance) == 2 and d.get("balance"):     # both feet down: centre of mass over the middle of the feet
        t += [(3, lambda P: (com_w(P, NO_LOAD)[0] - sum(P[n][0] for n in ("heelN", "toeN", "heelF", "toeF")) / 4) * 100)]
    if len(stance) == 1 and not d.get("propel"):   # (a push-off still drives the body ahead of the foot)                       # standing on one foot: centre of mass over it
        s0 = stance[0]
        t += [(3, lambda P: (com_w(P, NO_LOAD)[0] - (P["heel" + s0][0] + P["toe" + s0][0]) / 2) * 100),
              (2, lambda P: (com_w(P, NO_LOAD)[2] - P["ankle" + s0][2]) * 100)]
    if d.get("frontal"):                       # arms move out to the sides, not forward
        t += [(3, lambda P, s=s: (P["elbow" + s][0] - P["shoulder" + s][0]) * 100) for s in "NF"] + \
             [(3, lambda P, s=s: (P["wrist" + s][0] - P["shoulder" + s][0]) * 100) for s in "NF"]
    if not d.get("frontal"):                   # swinging arms stay close to the body's side plane
        for s in d.get("arm", {}):
            if s not in d.get("side", {}):
                t += [(3, lambda P, s=s: max(0.0, arm_out(P, s, "elbow", "shoulder") - 12) / 4),
                      (2, lambda P, s=s: max(0.0, arm_out(P, s, "wrist", "elbow") - 12) / 4)]
    px, pz = d.get("pelvis", (0.0, 0.0))
    t += [(1, lambda P: (P.pelvis[0] - px) * 100), (2, lambda P: (P.pelvis[2] - pz) * 100)]
    t += [(3, lambda P: (lean_fwd(P) - d.get("lean", 0)) / 4), (2, lambda P: side_tilt(P) / 3), (3, lambda P: float(P.lat_p() @ Y) * 100)]
    t += [(2, lambda P: float(P.lat_p() @ X) * 100 if d.get("square", True) else 0.0)]
    t += flat_spine(3) + neutral_neck(3) + no_shrug()
    t += [(2, lambda P, s=s: max(0.0, F.foot_turn(P, s) - 12) / 4) for s in "NF"]
    t += [(1, lambda P, s=s: aim(P, palm(P, s), medial(P, s)) / 10) for s in "NF"] if d.get("palms_in", True) else []
    return t + d.get("extra", [])

def arm_out(P, s, a, b):
    """Degrees the segment b->a points out to the side (away from the body); negative = across the body."""
    v = P[a + s] - P[b + s]; out = 1.0 if s == "N" else -1.0
    return float(np.degrees(np.arcsin(np.clip(out * v[2] / np.linalg.norm(v), -1, 1))))

def pose_checks(name, d, tol=12):
    """Checks that come straight from the pose description."""
    c = []
    con = d.get("contact", {})
    for s in "NF":
        side = "near" if s == "N" else "far"; h = d.get("floor", {}).get(s, 0.0)
        where = "on the floor" if h == 0 else "on the step"
        if con.get(s) == "flat":
            c.append(chk("G1", name, f"{side.capitalize()} foot flat {where}", lambda P, s=s, h=h: max(abs(P["heel" + s][1] - h), abs(P["toe" + s][1] - h)), 0, 0.008, " H"))
        elif con.get(s) == "toes":
            c.append(chk("G1", name, f"{side.capitalize()} foot on the ball of the foot, heel up", lambda P, s=s, h=h: abs(P["toe" + s][1] - h) + max(0.0, 0.02 - P["heel" + s][1] + h), 0, 0.008, " H"))
        elif con.get(s) == "heel":
            c.append(chk("G1", name, f"{side.capitalize()} heel lands first, toes up", lambda P, s=s, h=h: abs(P["heel" + s][1] - h) + max(0.0, 0.02 - P["toe" + s][1] + h), 0, 0.008, " H"))
        else:
            c.append(chk("G2", name, f"{side.capitalize()} foot off the floor", lambda P, s=s: foot_low(P, s), 0.02, 0.8, " H"))
    for key, fn, txt in (("thigh", thigh_fwd, "thigh angle (+ forward)"), ("knee", lambda P, s: P.knee(s), "knee angle"),
                         ("arm", arm_fwd, "arm swing (+ forward)"), ("side", arm_side, "arm raised to the side")):
        for s, v in d.get(key, {}).items():
            c.append(chk("G3", name, f"{'Near' if s == 'N' else 'Far'} {txt}", lambda P, s=s, fn=fn: fn(P, s), v - tol, v + tol))
    if not d.get("frontal"):
        for s in d.get("arm", {}):
            if s not in d.get("side", {}):
                c.append(chk("G9", name, f"{'Near' if s == 'N' else 'Far'} arm swings forward and back, not out to the side",
                             lambda P, s=s: max(arm_out(P, s, "elbow", "shoulder"), arm_out(P, s, "wrist", "elbow")), -90, 20))
    if d.get("wrist_neutral"):
        c.append(chk("G10", name, "Wrists neutral: hands in line with the forearms", lambda P: max(abs(deg_(P, "w_flex" + s)) for s in "NF"), 0, 15))
    for s, v in d.get("clear", {}).items():
        c.append(chk("G11", name, f"{'Near' if s == 'N' else 'Far'} foot off the floor, moving across", lambda P, s=s, v=v: foot_low(P, s), v * 0.6, v + 0.10, " H"))
    if "lean" in d:
        c.append(chk("G4", name, "Body lean (+ forward)", lean_fwd, d["lean"] - 7, d["lean"] + 7))
    return c

def build(slug, name, stills, camera, loop, extra_checks=(), grip=FIST2, one_side=False, ex=None):
    """stills: list of (name, pose dict). Each still starts from the previous one."""
    ex = dict(grip=grip, **(ex or {}))
    out, checks, done = [], [], {}
    for nm, d in stills:
        if not isinstance(d, dict):             # a pose solved elsewhere (floor moves)
            out.append((nm, d)); continue
        if id(d) in done:                       # same pose again in the loop: reuse it
            out.append((nm, done[id(d)])); checks += pose_checks(nm, d); continue
        q = d["start"] if "start" in d else q_from(**dict(STAND_Q, **d.get("q0", {})))
        P = solve(q, pose_terms(d), ex)
        for q2 in d.get("then", []):            # optional extra solves (e.g. more terms once close)
            P = solve(P.q, pose_terms(d) + q2, ex)
        out.append((nm, P)); done[id(d)] = P
        checks += pose_checks(nm, d)
        for s, v in d.get("elbow", {}).items():
            checks.append(chk("G8", nm, f"{'Near' if s == 'N' else 'Far'} elbow angle", lambda P, s=s: P.elbow(s), v - 15, min(180, v + 15)))
    checks += [chk("G5", "all", "Back flat, chest up (lower vs upper back)", lambda P: P.spine_bend(), 0, 6),
               chk("G6", "all", "Hips level", lambda P: abs(P["hipN"][1] - P["hipF"][1]), 0, 0.03, " H")] + list(extra_checks)
    return dict(slug=slug, name=name, camera=camera, extras=ex, stills=out, pins=[], pin_from=out[0][0], checks=checks,
                stand=False, turn_feet="NF", loop=loop, one_side=one_side)

def mirror(d):
    """Same pose with near and far swapped (ankle z flips sign)."""
    m = {}
    for k, v in d.items():
        if isinstance(v, dict) and set(v) <= {"N", "F"}:
            m[k] = {("F" if s == "N" else "N"): (-val if k == "z" else val) for s, val in v.items()}
        elif k == "pelvis":
            m[k] = (v[0], -v[1])
        elif k == "start":
            from rig import mirror_q
            m[k] = mirror_q(v)
        elif k == "q0":
            m[k] = {(n[:-1] + ("F" if n[-1] == "N" else "N")) if n[-1] in "NF" else n: val for n, val in v.items()}
        else:
            m[k] = v
    return m

def balance_chk(still, s):
    return chk("G7", still, f"Balanced over the {'near' if s == 'N' else 'far'} foot (front-back)", lambda P: abs(float(com_w(P, NO_LOAD)[0] - (P["heel" + s][0] + P["toe" + s][0]) / 2)), 0, 0.06, " H")

# ---------------- marching and knee drives ----------------
def march():
    up = dict(contact={"F": "flat"}, thigh={"N": 70, "F": 0}, knee={"N": 95, "F": 176}, arm={"F": 35, "N": -20}, elbow={"N": 95, "F": 95}, lean=0)
    mid = dict(contact={"N": "flat", "F": "toes"}, heel_up=0.04, thigh={"N": 0, "F": 10}, knee={"N": 176, "F": 158}, arm={"N": 8, "F": 4},
               elbow={"N": 110, "F": 110}, lean=0, balance=True)
    stills = [("near knee up", up), ("near foot down", mid), ("far knee up", mirror(up)), ("far foot down", mirror(mid))]
    return build("march-in-place", "March in place", stills, SIDE34,
                 [("near knee up", 420), ("near foot down", 250), ("far knee up", 420), ("far foot down", 250)],
                 [balance_chk("near knee up", "F"), balance_chk("far knee up", "N"),
                  chk("MA1", "near foot down", "Weight moves onto the landing foot as the other heel peels up", lambda P: P["heelF"][1] - P["heelN"][1], 0.02, 0.1, " H")])

def high_knees():
    up = dict(contact={"F": "toes"}, thigh={"N": 85, "F": -2}, knee={"N": 80, "F": 168}, arm={"F": 45, "N": -35}, elbow={"N": 85, "F": 85}, lean=0)
    sw = dict(contact={"N": "toes"}, heel_up=0.02, thigh={"N": 8, "F": 38}, knee={"N": 160, "F": 105}, clear={"F": 0.03}, arm={"N": 15, "F": -10},
              elbow={"N": 85, "F": 85}, lean=0, q0=dict(h_flexF=38, kneeF=75))
    stills = [("near knee up", up), ("switch", sw), ("far knee up", mirror(up)), ("switch 2", mirror(sw))]
    return build("high-knees", "High knees", stills, SIDE34, [("near knee up", 230), ("switch", 130), ("far knee up", 230), ("switch 2", 130)],
                 [balance_chk("near knee up", "F"), balance_chk("far knee up", "N"),
                  chk("HK1", "near knee up", "Knee up to hip height", lambda P: max(P["kneeN"][1], P["kneeF"][1]) - (P["hipN"][1] + P["hipF"][1]) / 2, -0.04, 0.1, " H"),
                  chk("HK1", "far knee up", "Knee up to hip height", lambda P: max(P["kneeN"][1], P["kneeF"][1]) - (P["hipN"][1] + P["hipF"][1]) / 2, -0.04, 0.1, " H")])

def low_impact_high_knees():
    hands = [(3, lambda P, s=s: list((P.p("palm" + s) - hand_spot(P, s)) * 100)) for s in "NF"] + [(2, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"]
    up = dict(contact={"F": "toes"}, heel_up=0.03, thigh={"N": 85, "F": 0}, knee={"N": 85, "F": 170}, lean=0, palms_in=False, extra=hands)
    sw = dict(contact={"N": "toes", "F": "toes"}, heel_up=0.03, thigh={"N": 3, "F": 22}, knee={"N": 172, "F": 145}, lean=0, palms_in=False,
              balance=True, extra=hands)
    stills = [("near knee up", up), ("switch", sw), ("far knee up", mirror(up)), ("switch 2", mirror(sw))]
    return build("low-impact-high-knees", "Low-impact high knees", stills, SIDE34,
                 [("near knee up", 340), ("switch", 200), ("far knee up", 340), ("switch 2", 200)],
                 [balance_chk("near knee up", "F"), balance_chk("far knee up", "N"),
                  chk("LK1", "all", "Hands out in front at hip height", lambda P: max(float(np.linalg.norm(P.p("palm" + s) - hand_spot(P, s))) for s in "NF"), 0, 0.03, " H"),
                  chk("LK2", "near knee up", "Knee comes up to the hand", lambda P: float(np.linalg.norm(P["kneeN"] + 0.05 * Y - P.p("palmN"))), 0, 0.09, " H"),
                  chk("LK2", "far knee up", "Knee comes up to the hand", lambda P: float(np.linalg.norm(P["kneeF"] + 0.05 * Y - P.p("palmF"))), 0, 0.09, " H"),
                  chk("LK3", "all", "One foot always on the floor", lambda P: min(foot_low(P, "N"), foot_low(P, "F")), -0.004, 0.008, " H")], grip=OPEN)

def hand_spot(P, s):
    """Palm held out in front at hip height, over the knee."""
    return np.array([P.pelvis[0] + 0.26, (P["hipN"][1] + P["hipF"][1]) / 2 + 0.045, P["hip" + s][2]])

def butt_kicks():
    kick = dict(contact={"F": "toes"}, thigh={"N": 0, "F": 0}, knee={"N": 45, "F": 168}, arm={"F": 35, "N": -30}, elbow={"N": 85, "F": 85}, lean=2,
                q0=dict(kneeN=130, s_flexF=35, s_flexN=-30, elbowN=95, elbowF=95))
    sw = dict(contact={"N": "toes"}, heel_up=0.02, thigh={"N": 2, "F": 0}, knee={"N": 165, "F": 105}, clear={"F": 0.04}, arm={"N": 10, "F": -8},
              elbow={"N": 85, "F": 85}, lean=2, q0=dict(kneeF=75))
    stills = [("near heel up", kick), ("switch", sw), ("far heel up", mirror(kick)), ("switch 2", mirror(sw))]
    return build("butt-kicks", "Butt kicks", stills, SIDE34, [("near heel up", 230), ("switch", 130), ("far heel up", 230), ("switch 2", 130)],
                 [balance_chk("near heel up", "F"), balance_chk("far heel up", "N"),
                  chk("BK1", "near heel up", "Heel kicks up toward the bottom", lambda P: float(np.linalg.norm(P["heelN"] - P["hipN"])), 0, 0.24, " H"),
                  chk("BK1", "far heel up", "Heel kicks up toward the bottom", lambda P: float(np.linalg.norm(P["heelF"] - P["hipF"])), 0, 0.24, " H")])

# ---------------- walking and running (on the spot, like a treadmill) ----------------
def walk():
    strike = dict(contact={"N": "heel", "F": "toes"}, heel_up=0.06, thigh={"N": 24, "F": -16}, knee={"N": 174, "F": 155}, arm={"F": 22, "N": -18},
                  elbow={"N": 150, "F": 150}, lean=3, x={"N": 0.22, "F": -0.22})
    passing = dict(contact={"N": "flat"}, thigh={"N": 0, "F": 14}, knee={"N": 174, "F": 125}, arm={"N": 2, "F": 2}, elbow={"N": 155, "F": 155}, lean=3, lift=0.03)
    stills = [("near heel down", strike), ("passing", passing), ("far heel down", mirror(strike)), ("passing 2", mirror(passing))]
    return build("brisk-walk", "Brisk walk", stills, SIDE34,
                 [("near heel down", 300), ("passing", 250), ("far heel down", 300), ("passing 2", 250)],
                 [chk("BW1", "near heel down", "Opposite arm swings forward with the front leg", lambda P: arm_fwd(P, "F") - arm_fwd(P, "N"), 20, 60),
                  chk("BW2", "all", "Standing tall", lean_fwd, -2, 8)], grip=OPEN)

def run(slug, name, drive, lean_, arm_amp, times):
    """drive = front thigh angle in flight; the contact still puts the foot under the hip."""
    contact = dict(contact={"N": "toes"}, heel_up=0.03, thigh={"N": 8, "F": -22}, knee={"N": 150, "F": 85},
                   arm={"F": arm_amp, "N": -arm_amp * 0.8}, elbow={"N": 85, "F": 85}, lean=lean_)
    flight = dict(thigh={"N": drive, "F": -18}, knee={"N": 105 - (drive - 35), "F": 115}, arm={"F": arm_amp, "N": -arm_amp * 0.8},
                  elbow={"N": 85, "F": 85}, lean=lean_, lift=0.04)
    push = dict(contact={"N": "toes"}, heel_up=0.06, thigh={"N": -16, "F": drive * 0.7}, knee={"N": 160, "F": 75}, clear={"F": 0.09},
                arm={"N": arm_amp * 0.8, "F": -arm_amp * 0.6}, elbow={"N": 85, "F": 85}, lean=lean_, propel=True,
                q0=dict(h_flexF=drive * 0.7, kneeF=85, h_flexN=-10, kneeN=20))
    # one stride: near foot lands -> pushes off behind -> flight with the far knee forward -> far foot lands -> ...
    stills = [("near foot lands", contact), ("near push-off", push), ("flight", mirror(flight)),
              ("far foot lands", mirror(contact)), ("far push-off", mirror(push)), ("flight 2", flight)]
    t_land, t_fly = times[0], times[1]
    t_push = max(110, int(t_land * 0.7))
    return build(slug, name, stills, SIDE34, [("near foot lands", t_land), ("near push-off", t_push), ("flight", t_fly),
                                              ("far foot lands", t_land), ("far push-off", t_push), ("flight 2", t_fly)],
                 [balance_chk("near foot lands", "N"), balance_chk("far foot lands", "F"),
                  chk("RN1", "flight", "Both feet off the floor for a moment", lambda P: min(foot_low(P, "N"), foot_low(P, "F")), 0.02, 0.3, " H"),
                  chk("RN2", "near foot lands", "Foot lands under the hips, not far out in front", lambda P: abs(P["ankleN"][0] - P.pelvis[0]), 0, 0.10, " H"),
                  chk("RN4", "near push-off", "Pushes off the toes behind the hips", lambda P: P.pelvis[0] - P["ankleN"][0], 0.03, 0.3, " H"),
                  chk("RN5", "flight", "Opposite arm and leg swing forward together", lambda P: arm_fwd(P, "N") - arm_fwd(P, "F"), 20, 120),
                  chk("RN3", "all", "Elbows bent about 90°", lambda P: max(abs(P.elbow(s) - 85) for s in "NF"), 0, 15)])

# ---------------- jacks and side steps (filmed from the front) ----------------
def step_jacks():
    together = dict(contact={"N": "flat", "F": "flat"}, z={"N": 0.06, "F": -0.06}, side={"N": 6, "F": 6}, elbow={"N": 170, "F": 170}, lean=0, palms_in=True)
    out = dict(contact={"N": "toes", "F": "flat"}, heel_up=0.03, z={"N": 0.36, "F": -0.06}, pelvis=(0, 0.06), side={"N": 165, "F": 165}, elbow={"N": 170, "F": 170}, frontal=True,
               knee={"N": 170, "F": 170}, lean=0, palms_in=False, extra=[(1, lambda P, s=s: aim(P, palm(P, s), medial(P, s)) / 10) for s in "NF"])
    half = dict(contact={"F": "flat"}, z={"N": 0.20, "F": -0.06}, pelvis=(0, 0.01), clear={"N": 0.025}, thigh={"N": 8}, knee={"N": 160, "F": 174},
                side={"N": 90, "F": 90}, elbow={"N": 170, "F": 170}, frontal=True, wrist_neutral=True, lean=0, palms_in=False,
                extra=[(1, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"])
    stills = [("together", together), ("near foot out", half), ("near step out", out), ("far foot out", mirror(half)), ("far step out", mirror(out))]
    return build("step-jacks", "Step jacks", stills, FRONT,
                 [("together", 280), ("near foot out", 180), ("near step out", 380), ("near foot out", 180),
                  ("together", 280), ("far foot out", 180), ("far step out", 380), ("far foot out", 180)],
                 [chk("SJ1", "near step out", "Arms up overhead as the foot steps out", lambda P: min(arm_side(P, "N"), arm_side(P, "F")), 150, 180),
                  chk("SJ2", "together", "Feet together, arms by the sides", lambda P: abs(P["ankleN"][2] - P["ankleF"][2]), 0.08, 0.16, " H"),
                  chk("SJ4", "near foot out", "Arms pass shoulder height on the way up", lambda P: min(arm_side(P, "N"), arm_side(P, "F")), 75, 105),
                  chk("SJ3", "all", "No jump: one foot always on the floor", lambda P: min(foot_low(P, "N"), foot_low(P, "F")), -0.004, 0.008, " H")], grip=OPEN)

def jumping_jacks():
    closed = dict(contact={"N": "toes", "F": "toes"}, heel_up=0.02, z={"N": 0.06, "F": -0.06}, side={"N": 6, "F": 6}, elbow={"N": 170, "F": 170},
                  knee={"N": 168, "F": 168}, lean=0)
    mid = dict(z={"N": 0.17, "F": -0.17}, side={"N": 90, "F": 90}, elbow={"N": 170, "F": 170}, knee={"N": 170, "F": 170}, lean=0, lift=0.04, frontal=True,
               wrist_neutral=True, palms_in=False, extra=[(1, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"])
    opened = dict(contact={"N": "toes", "F": "toes"}, heel_up=0.03, z={"N": 0.30, "F": -0.30}, side={"N": 165, "F": 165}, elbow={"N": 170, "F": 170}, frontal=True,
                  knee={"N": 160, "F": 160}, lean=0, palms_in=False)
    stills = [("closed", closed), ("jump", mid), ("open", opened)]
    return build("jumping-jacks", "Jumping jacks", stills, FRONT, [("closed", 280), ("jump", 180), ("open", 280), ("jump", 180)],
                 [chk("JJ1", "jump", "Both feet off the floor mid-jump", lambda P: min(foot_low(P, "N"), foot_low(P, "F")), 0.02, 0.2, " H"),
                  chk("JJ2", "open", "Feet wide, arms overhead", lambda P: min(arm_side(P, "N"), arm_side(P, "F")), 150, 180),
                  chk("JJ3", "open", "Land softly on the balls of the feet, knees bent a little", lambda P: min(P.knee("N"), P.knee("F")), 145, 172),
                  chk("JJ4", "all", "Both sides match", lambda P: abs(arm_side(P, "N") - arm_side(P, "F")), 0, 8)], grip=OPEN)

def side_steps():
    fore = [(3, lambda P, s=s: (P["wrist" + s][2] - P["elbow" + s][2]) * 100) for s in "NF"]     # forearms point forward, never across the body
    base = dict(knee={"N": 148, "F": 148}, lean=14, arm={"N": 15, "F": 15}, elbow={"N": 95, "F": 95}, extra=fore)
    two = dict(base, contact={"N": "toes", "F": "toes"}, heel_up=0.03, balance=True)
    ready = dict(two, z={"N": 0.08, "F": -0.08}, pelvis=(0, 0.0))
    wide = dict(two, z={"N": 0.38, "F": -0.08}, pelvis=(0, 0.15))
    trail = dict(base, contact={"N": "toes"}, heel_up=0.03, z={"N": 0.38, "F": 0.15}, pelvis=(0, 0.26), clear={"F": 0.025}, thigh={"N": 5, "F": 5}, x={"F": 0.0})
    close = dict(two, z={"N": 0.38, "F": 0.22}, pelvis=(0, 0.30))
    back = dict(base, contact={"F": "toes"}, heel_up=0.03, z={"N": 0.15, "F": -0.08}, pelvis=(0, 0.04), clear={"N": 0.025}, thigh={"N": 5, "F": 5}, x={"N": 0.0})
    stills = [("ready", ready), ("step out", wide), ("trail foot follows", trail), ("feet together", close), ("lead foot comes back", back)]
    return build("side-steps", "Side steps", stills, FRONT,
                 [("ready", 260), ("step out", 260), ("trail foot follows", 170), ("feet together", 260), ("step out", 260), ("lead foot comes back", 170)],
                 [chk("SS1", "all", "Knees slightly bent, light on the feet", lambda P: max(P.knee("N"), P.knee("F")), 135, 165),
                  chk("SS2", "step out", "Quick wide step to the side", lambda P: abs(P["ankleN"][2] - P["ankleF"][2]), 0.42, 0.6, " H"),
                  chk("SS3", "feet together", "Feet come back together", lambda P: abs(P["ankleN"][2] - P["ankleF"][2]), 0.1, 0.18, " H"),
                  chk("SS3", "ready", "Feet come back together", lambda P: abs(P["ankleN"][2] - P["ankleF"][2]), 0.1, 0.18, " H"),
                  chk("SS5", "all", "Hands out in front, not crossing the body", lambda P: max(abs(P["wrist" + s][2] - P["elbow" + s][2]) for s in "NF"), 0, 0.03, " H"),
                  chk("SS4", "trail foot follows", "Hips travel between the feet with the step", lambda P: P.pelvis[2], 0.18, 0.34, " H")])

def SKATE_CAM(): return Camera([-1, -0.22, -0.08], dist=3.3)     # nearly square-on from the front, a little raised

def skater_hops():
    land = dict(contact={"N": "flat"}, z={"N": 0.30, "F": 0.44}, x={"F": -0.20}, pelvis=(0, 0.26), thigh={"N": 35, "F": -25}, knee={"N": 130, "F": 115},
                lean=30, arm={"F": 45, "N": -35}, elbow={"N": 150, "F": 150}, lift=0.05, square=False)
    flight = dict(z={"N": 0.10, "F": -0.10}, thigh={"N": 25, "F": 25}, knee={"N": 110, "F": 110}, lean=20, arm={"N": 0, "F": 0},
                  elbow={"N": 150, "F": 150}, lift=0.14)
    push = dict(contact={"N": "toes"}, heel_up=0.05, z={"N": 0.25, "F": 0.06}, pelvis=(0, 0.15), thigh={"N": 2, "F": 18}, knee={"N": 158, "F": 125},
                clear={"F": 0.03}, lean=24, arm={"N": 25, "F": -15}, elbow={"N": 150, "F": 150}, square=False, q0=dict(h_flexF=18, kneeF=55))
    stills = [("land near", land), ("push off near", push), ("hop", flight), ("land far", mirror(land)), ("push off far", mirror(push))]
    return build("skater-hops", "Skater hops", stills, SKATE_CAM,
                 [("land near", 400), ("push off near", 170), ("hop", 200), ("land far", 400), ("push off far", 170), ("hop", 200)],
                 [chk("SK1", "land near", "Land softly on one leg, knee bent", lambda P: P.knee("N"), 115, 150),
                  chk("SK1", "land far", "Land softly on one leg, knee bent", lambda P: P.knee("F"), 115, 150),
                  chk("SK2", "land near", "Other leg swings behind the landing leg", lambda P: P["ankleN"][0] - P["ankleF"][0], 0.08, 0.4, " H"),
                  chk("SK2", "land far", "Other leg swings behind the landing leg", lambda P: P["ankleF"][0] - P["ankleN"][0], 0.08, 0.4, " H"),
                  chk("SK3", "hop", "Both feet off the floor mid-hop", lambda P: min(foot_low(P, "N"), foot_low(P, "F")), 0.07, 0.3, " H"),
                  chk("SK6", "push off near", "Pushes off the landing leg, hips moving across", lambda P: P["ankleN"][2] - P.pelvis[2], 0.03, 0.2, " H"),
                  chk("SK5", "land near", "Back leg sweeps behind and across the landing leg", lambda P: P["ankleF"][2] - P["ankleN"][2], 0.05, 0.3, " H"),
                  chk("SK5", "land far", "Back leg sweeps behind and across the landing leg", lambda P: P["ankleF"][2] - P["ankleN"][2], 0.05, 0.3, " H"),
                  chk("SK4", "land near", "Balanced over the landing foot (sideways)", lambda P: abs(float(com_w(P, NO_LOAD)[2] - P["ankleN"][2])), 0, 0.06, " H"),
                  chk("SK4", "land far", "Balanced over the landing foot (sideways)", lambda P: abs(float(com_w(P, NO_LOAD)[2] - P["ankleF"][2])), 0, 0.06, " H")], grip=OPEN)

# ---------------- shadow boxing ----------------
def shadow_boxing():
    """Far foot forward (lead), near foot back; fists by the chin; jab with the lead (far) hand, cross with the rear (near) hand."""
    def guard(s):
        return [(3, lambda P, s=s: list((P["wrist" + s] - (P["headC"] + 0.15 * P.ant_t() - 0.12 * P.up_t() + (0.06 if s == "N" else -0.06) * P.lat_s())) * 100)),
                (2, lambda P, s=s: aim(P, palm(P, s), medial(P, s)) / 10)]
    def punch(s):
        return [(3, lambda P, s=s: (P.elbow(s) - 172) / 4), (3, lambda P, s=s: (P["wrist" + s][1] - P["shoulder" + s][1] + 0.02) * 100),
                (3, lambda P, s=s: list((unit(P["wrist" + s] - P["shoulder" + s]) * np.array([1, 0, 1]) - unit(np.array([1.0, 0, -0.25 if s == "N" else 0.25]))) * 20)),
                (2, lambda P, s=s: aim(P, palm(P, s), -Y) / 10)]
    stance = dict(contact={"N": "flat", "F": "flat"}, z={"N": 0.14, "F": -0.12}, x={"N": -0.14, "F": 0.14}, knee={"N": 162, "F": 162}, lean=5, palms_in=False, square=False)
    g = dict(stance, extra=guard("N") + guard("F") + [(2, lambda P: (shoulder_turn(P) - 15) / 4)])
    jab = dict(stance, extra=guard("N") + punch("F") + [(2, lambda P: (shoulder_turn(P) - 25) / 4)])
    cross = dict(stance, contact={"N": "toes", "F": "flat"}, heel_up=0.05, extra=guard("F") + punch("N") + [(3, lambda P: (shoulder_turn(P) + 25) / 4)])
    stills = [("guard", g), ("jab", jab), ("guard 2", g), ("cross", cross)]
    return build("shadow-boxing", "Shadow boxing", stills, SIDE34, [("guard", 350), ("jab", 300), ("guard 2", 350), ("cross", 300)],
                 [chk("SB1", "guard", "Fists up by the chin", lambda P: max(float(np.linalg.norm(P["wrist" + s] - (P["headC"] + 0.15 * P.ant_t() - 0.12 * P.up_t()))) for s in "NF"), 0, 0.10, " H"),
                  chk("SB2", "jab", "Lead arm punches straight out at shoulder height", lambda P: P.elbow("F"), 160, 180),
                  chk("SB2", "cross", "Rear arm punches straight out at shoulder height", lambda P: P.elbow("N"), 160, 180),
                  chk("SB3", "cross", "Body turns into the punch, rear heel lifts", lambda P: -shoulder_turn(P), 10, 45),
                  chk("SB4", "jab", "Other fist stays back by the chin", lambda P: float(np.linalg.norm(P["wristN"] - (P["headC"] + 0.15 * P.ant_t() - 0.12 * P.up_t() + 0.06 * P.lat_s()))), 0, 0.05, " H"),
                  chk("SB4", "cross", "Other fist stays back by the chin", lambda P: float(np.linalg.norm(P["wristF"] - (P["headC"] + 0.15 * P.ant_t() - 0.12 * P.up_t() - 0.06 * P.lat_s()))), 0, 0.05, " H"),
                  chk("SB5", "all", "Knees soft, feet staggered", lambda P: P["ankleF"][0] - P["ankleN"][0], 0.18, 0.4, " H")])

def shoulder_turn(P):
    """Shoulders turned from square to the front (+ = far shoulder forward, as in a jab stance)."""
    a = P.lat_s() * np.array([1, 0, 1])
    return math.degrees(math.atan2(float(a[0]), float(a[2])))

EX = {
    "march-in-place": march, "high-knees": high_knees, "low-impact-high-knees": low_impact_high_knees, "butt-kicks": butt_kicks,
    "brisk-walk": walk,
    "jog": lambda: run("jog", "Jog", 32, 6, 32, [280, 180, 280, 180]),
    "run-intervals": lambda: run("run-intervals", "Run intervals", 48, 10, 45, [230, 170, 230, 170]),
    "sprints": lambda: run("sprints", "Sprints", 62, 14, 58, [200, 160, 200, 160]),
    "step-jacks": step_jacks, "jumping-jacks": jumping_jacks, "side-steps": side_steps, "skater-hops": skater_hops,
    "shadow-boxing": shadow_boxing,
}
ONE_SIDE = ["shadow-boxing"]          # orthodox stance shown; the app's "switch sides" note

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
