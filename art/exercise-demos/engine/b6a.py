"""Batch 6a: resistance bands, upper body (21 moves).
Ten moves reuse the approved dumbbell poses (batch 2a/2b) with the dumbbells swapped for band handles; the band runs
from the handles to under the feet. The other eleven are new: anchored to a door (in front, behind or to the side),
across the back in a push-up, or held between the hands.
The band is drawn as a taut cord that goes around the body where it has to (it never passes through a limb)."""
import os, sys, json, math, time, copy, traceback
import numpy as np
from paths import OUT_ROOT
from rig import fk, q_from, PI, mirror_q, dumbbell, keep_hands
from model3d import unit, surface_spheres, _slices, L
from draw3d import Camera
import b2a, b2b, b4b, b4d, b5a
from b2a import X, Y, Z, chk, deg_, palm, aim, keep, y_, solve, no_shrug, STAND_Q, FRONT, medial
from b2c import com_w, ball
from b4a import NO_LOAD
from b4b import qr, flat_hand, hand_gap, body_line, straight_body, tuck, OPEN, FIST2, SHOULDER_W
from b4c import neutral_neck, flat_spine, WOOD
from b4d import lean_fwd
from b5a import build, foot_low, arm_fwd, arm_side, SIDE34

OUT = os.path.join(OUT_ROOT, "batch6a")
FIST = {"N": "fist", "F": "fist"}
BAND, HANDLE, ANCHOR = "#3FAF6C", "#2B2B2B", "#2B2B2B"
BAND_R = 0.0055
def FRONT34(): return Camera([-0.80, -0.20, -0.58], dist=3.2)
def FRONT_LOW(): return Camera([-1, -0.12, -0.25], dist=3.2)

# ---------------- band geometry ----------------
def torso_spheres(P):
    pel, ul, latp, antp = P.pelvis, P.up_l(), P.lat_p(), P.ant_p()
    wst, ut, lats, antt = P["waist"], P.up_t(), P.lat_s(), P.ant_t()
    out = []
    for s, Wd, Dp, off in _slices():
        if s <= L["lumbar"]:
            c, lat, an = pel + s * ul, latp, antp
        else:
            c, lat, an = wst + (s - L["lumbar"]) * ut, lats, antt
        c = c + off * an
        for f in (-0.62, -0.31, 0.0, 0.31, 0.62):
            out.append((c + f * Wd * lat, Dp * math.sqrt(max(0.15, 1 - (f * 1.1) ** 2)) + 0.004))
    return out

def body_spheres(P):
    return surface_spheres(P) + torso_spheres(P)

def route(pts, spheres, margin=0.010):
    """Taut band through the points, bent around any body part in the way. Body parts touching the given points
    (the hand holding it, the foot standing on it) are allowed to touch."""
    pts = [np.asarray(p, float) for p in pts]
    use = [(c, r) for c, r in spheres if all(np.linalg.norm(c - p) >= r + 0.03 for p in pts)]
    def seg(a, b, d):
        worst, wp = 0.002, None
        for t in np.linspace(0.02, 0.98, 40):
            p = a + t * (b - a)
            for c, r in use:
                v = p - c; dist = float(np.linalg.norm(v))
                pen = r + margin - dist
                if pen > worst:
                    n = v / dist if dist > 1e-6 else unit(np.cross(b - a, Y))
                    worst, wp = pen, c + (r + margin + 0.004) * n
        if wp is None or d > 7:
            return [a, b]
        return seg(a, wp, d + 1) + seg(wp, b, d + 1)[1:]
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        out += seg(a, b, 0)[1:]
    return out, use

def band_clear(routed):
    """Deepest a routed band sits inside the body (0 = clear)."""
    pts, use = routed
    worst = 0.0
    for a, b in zip(pts, pts[1:]):
        for t in np.linspace(0, 1, 12):
            p = a + t * (b - a)
            for c, r in use:
                worst = max(worst, r - float(np.linalg.norm(p - c)))
    return worst

def handle(P, s):
    c, ax = dumbbell(P, s)
    return c, ax

def handle_rods(P, sides="NF"):
    out = []
    for s in sides:
        c, ax = handle(P, s)
        out.append((c - 0.048 * ax, c + 0.048 * ax, 0.012, HANDLE))
    return out

def attach(P, s, toward):
    """Where the band leaves handle s, on the side facing `toward`."""
    c, ax = handle(P, s)
    d = toward - c; d = d - (d @ ax) * ax
    return c + 0.026 * unit(d)

def under_foot(P, s):
    """Band trapped under the ball of foot s: (exit point just in front of the sole, point under the sole)."""
    fd = unit(P["toe" + s] - P["heel" + s]); b = ball(P, s)
    return np.array([b[0] + 0.035 * fd[0], 0.010, b[2] + 0.035 * fd[2]]), np.array([b[0], 0.003, b[2]])

def band_feet(P, sides="NF"):
    """Stand on the middle of the band: handle -> under the foot -> across -> under the other foot -> handle."""
    paths = []
    for s in sides:
        ex, un = under_foot(P, s)
        paths.append([attach(P, s, ex), ex, un])
    return paths

def rods_from(paths, spheres):
    rods = []
    for p in paths:
        r, _ = route(p, spheres)
        rods += [(r[i], r[i + 1], BAND_R, BAND) for i in range(len(r) - 1)]
    return rods

def door(x=None, z=None, face=None, height=1.20, half=0.24):
    """A door (box). Facing the figure from in front (x set, face -x), from behind (face +x) or from the side (z set)."""
    t = 0.0125
    if z is None:
        cx = x + t if face == "-x" else x - t
        return dict(c=np.array([cx, height / 2, 0.0]), ax=np.diag([t, height / 2, half]), color=WOOD)
    cz = z - t
    return dict(c=np.array([0.05, height / 2, cz]), ax=np.diag([half, height / 2, t]), color=WOOD)

def anchor_box(p):
    return dict(c=np.asarray(p, float), ax=np.diag([0.012, 0.018, 0.018]), color=ANCHOR)

def side_point(P, s):
    """Just outside the torso under the arm, at chest height: where a band from an anchor behind wraps past the body."""
    sg = 1 if s == "N" else -1
    c = P["waist"] + (0.22 - L["lumbar"]) * P.up_t()
    return c + sg * 0.128 * P.lat_s() - 0.02 * P.ant_t()

def anchored_paths(P, anchor, sides="NF", sp=None):
    """Straight from the handle to the anchor, or (if that would cut through the body) wrapped past the side of the chest."""
    sp = sp or body_spheres(P)
    out = []
    for s in sides:
        p = [attach(P, s, anchor), anchor]
        if band_clear(route(p, sp)) > 0.003:
            p = [p[0], side_point(P, s), anchor]
        out.append(p)
    return out

def anchored_rods(anchor, sides="NF"):
    def rods(P):
        sp = body_spheres(P)
        return handle_rods(P, sides) + rods_from(anchored_paths(P, anchor, sides, sp), sp)
    return rods

def band_check(paths_fn, still="all"):
    """The drawn band must not need to bend far around the body: it starts and ends clear of the body."""
    def worst(P):
        sp = body_spheres(P)
        return max(band_clear(route(p, sp)) for p in paths_fn(P))
    return chk("BD1", still, "Band runs clear of the body (wraps around, never through)", worst, -1, 0.004, " H")

# ---------------- reuse approved dumbbell poses ----------------
def from_dumbbell(base, slug, name, mod=b2a, feet="NF", grip=None, path=None, handles=None):
    sp = mod.EX[base]()
    sp = dict(sp, slug=slug, name=name)
    ex = {k: v for k, v in sp["extras"].items() if k not in ("bells", "bell_style")}
    if grip:
        ex["grip"] = grip
    sides = [s for s in "NF" if ex["grip"].get(s) == "fist"] if handles is None else handles
    pf = path or (lambda P: band_feet(P, sides))
    def rods(P):
        return handle_rods(P, sides) + rods_from(pf(P), body_spheres(P))
    ex["rods"] = rods
    sp["extras"] = ex
    checks = []
    for c in sp["checks"]:
        c = list(c) if isinstance(c, tuple) else c
        if isinstance(c, list):
            c[2] = c[2].replace("dumbbells", "handles").replace("dumbbell", "handle").replace("Dumbbells", "Handles").replace("Dumbbell", "Handle")
            c = tuple(c)
        elif isinstance(c, dict):
            c = dict(c, text=c["text"].replace("dumbbells", "handles").replace("dumbbell", "handle").replace("Dumbbells", "Handles").replace("Dumbbell", "Handle"))
        checks.append(c)
    sp["checks"] = checks + [band_check(pf)]
    return sp

def overhead_ext_path(P):
    """One end under the near foot (from behind the heel), up behind the back, to both hands behind the head."""
    s = "N"
    hd = unit(P["heel" + s] - P["toe" + s])
    ex = np.array([P["heel" + s][0] + 0.03 * hd[0], 0.010, P["heel" + s][2]]); un = np.array([P["heel" + s][0] + 0.02, 0.003, P["heel" + s][2]])
    hands = (dumbbell(P, "N")[0] + dumbbell(P, "F")[0]) / 2
    back = P.pelvis - 0.13 * P.ant_p() + 0.05 * P.up_l()
    return [[hands, back, ex, un]]

def conc_path(P):
    ex, un = under_foot(P, "N")
    return [[attach(P, "N", ex), ex, un]]

# ---------------- shared standing helpers ----------------
def wrist_at(s, dx, dy, dz, w=3):
    sg = 1 if s == "N" else -1
    return (w, lambda P: list((P["wrist" + s] - (P["shoulder" + s] + np.array([dx, dy, sg * dz]))) * 100))

def elbow_at(s, dx, dy, dz, w=2):
    sg = 1 if s == "N" else -1
    return (w, lambda P: list((P["elbow" + s] - (P["shoulder" + s] + np.array([dx, dy, sg * dz]))) * 100))

def both(fn, *a, **k):
    return [fn(s, *a, **k) for s in "NF"]

def stance(split=False, **kw):
    d = dict(contact={"N": "flat", "F": "flat"}, z={"N": 0.07, "F": -0.07}, knee={"N": 172, "F": 172}, lean=0, balance=True)
    if split:
        d.update(x={"N": 0.11, "F": -0.11}, z={"N": 0.06, "F": -0.06}, knee={"N": 165, "F": 172})
    d.update(kw)
    return d

def with_extra(d, terms):
    return dict(d, extra=d.get("extra", []) + terms)

def shrug_chk(still="all"):
    return chk("SD1", still, "Shoulders stay down, away from the ears", lambda P: deg_(P, "elev"), -30, 6)

def finish(sp, rods, ex_boxes=(), one_side=False):
    sp["extras"]["rods"] = rods
    if ex_boxes:
        sp["extras"]["boxes"] = list(sp["extras"].get("boxes", [])) + list(ex_boxes)
    return sp

# ---------------- new: anchored behind (chest press, fly, low-to-high fly) ----------------
BEHIND_X = -0.40

def band_chest_press():
    A = np.array([BEHIND_X + 0.012, 0.74, 0.0])
    st = stance(split=True, palms_in=False)
    start = with_extra(st, both(wrist_at, 0.07, -0.13, 0.07) + both(elbow_at, -0.12, -0.12, 0.10) +
                       [(1, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"] + no_shrug())
    press = with_extra(st, both(wrist_at, 0.32, -0.05, -0.02) + [(2, lambda P, s=s: (P.elbow(s) - 172) / 5) for s in "NF"] +
                       [(1, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"] + no_shrug())
    sp = build("band-chest-press", "Band chest press", [("start", start), ("press", press)], SIDE34, [("start", 700), ("press", 600)],
               [chk("CP1", "press", "Arms straight at the front", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
                chk("CP2", "press", "Hands push straight forward at chest height", lambda P: max(abs(P["wrist" + s][1] - P["shoulder" + s][1] + 0.05) for s in "NF"), 0, 0.05, " H"),
                chk("CP3", "start", "Hands start beside the chest, elbows bent", lambda P: max(P.elbow("N"), P.elbow("F")), 50, 100),
                chk("CP4", "all", "Split stance so the band doesn't pull you back", lambda P: P["ankleN"][0] - P["ankleF"][0], 0.15, 0.35, " H"),
                shrug_chk(), band_check(lambda P: anchored_paths(P, A))], grip=FIST)
    return finish(sp, lambda P: anchored_rods(A)(P), [door(x=BEHIND_X, face="+x"), anchor_box(A)])

def fly_pose(open_):
    st = stance(split=True, palms_in=True)
    w = both(wrist_at, 0.05, -0.07, 0.31) if open_ else both(wrist_at, 0.33, -0.07, -0.085)
    return with_extra(st, w + [(3, lambda P, s=s: (P.elbow(s) - 155) / 4) for s in "NF"] + no_shrug())

def band_chest_fly():
    A = np.array([BEHIND_X + 0.012, 0.74, 0.0])
    sp = build("band-chest-fly", "Band chest fly", [("open", fly_pose(True)), ("hug", fly_pose(False))], FRONT34, [("open", 700), ("hug", 600)],
               [chk("CF1", "all", "Same slight elbow bend the whole time", lambda P: max(abs(P.elbow(s) - 155) for s in "NF"), 0, 12),
                chk("CF2", "hug", "Hands meet in front of the chest", lambda P: abs(P["wristN"][2] - P["wristF"][2]), 0.04, 0.2, " H"),
                chk("CF3", "open", "Arms open wide at chest height", lambda P: min(abs(P["wrist" + s][2] - P["shoulder" + s][2]) for s in "NF"), 0.22, 0.4, " H"),
                chk("CF4", "all", "Hands at chest height", lambda P: max(abs(P["wrist" + s][1] - P["shoulder" + s][1] + 0.07) for s in "NF"), 0, 0.05, " H"),
                shrug_chk(), band_check(lambda P: anchored_paths(P, A))], grip=FIST)
    return finish(sp, lambda P: anchored_rods(A)(P), [door(x=BEHIND_X, face="+x"), anchor_box(A)])

def low_to_high_fly():
    A = np.array([BEHIND_X + 0.012, 0.10, 0.0])
    st = stance(split=True, palms_in=False)
    low = with_extra(st, both(wrist_at, 0.07, -0.37, 0.12) + [(3, lambda P, s=s: (P.elbow(s) - 160) / 4) for s in "NF"] +
                     [(1, lambda P, s=s: aim(P, palm(P, s), X) / 10) for s in "NF"] + no_shrug(3))
    high = with_extra(st, both(wrist_at, 0.29, 0.02, -0.085) + [(3, lambda P, s=s: (P.elbow(s) - 160) / 4) for s in "NF"] +
                      [(1, lambda P, s=s: aim(P, palm(P, s), Y) / 10) for s in "NF"] + no_shrug(3))
    sp = build("low-to-high-band-fly", "Low-to-high band fly", [("low", low), ("high", high)], FRONT34, [("low", 700), ("high", 600)],
               [chk("LH1", "all", "Same slight elbow bend the whole time", lambda P: max(abs(P.elbow(s) - 160) for s in "NF"), 0, 12),
                chk("LH2", "high", "Hands sweep up and together to chin height", lambda P: max(abs(P["wrist" + s][1] - P["shoulder" + s][1] - 0.02) for s in "NF"), 0, 0.05, " H"),
                chk("LH3", "low", "Starts with the hands low by the sides", lambda P: max(P["wrist" + s][1] - P["hip" + s][1] for s in "NF"), -0.2, 0.08, " H"),
                shrug_chk(), band_check(lambda P: anchored_paths(P, A))], grip=FIST)
    return finish(sp, lambda P: anchored_rods(A)(P), [door(x=BEHIND_X, face="+x"), anchor_box(A)])

# ---------------- new: anchored in front (pushdown, straight-arm pulldown, face pull) ----------------
def band_pushdown():
    DX = 0.40; A = np.array([DX - 0.012, 1.18, 0.0])
    st = stance(lean=10, palms_in=True, knee={"N": 165, "F": 165})
    pin = [elbow_at(s, 0.03, -0.25, 0.035, w=3) for s in "NF"]
    top = with_extra(st, pin + [(3, lambda P, s=s: (P.elbow(s) - 80) / 4) for s in "NF"] + no_shrug())
    bot = with_extra(st, pin + [(3, lambda P, s=s: (P.elbow(s) - 172) / 4) for s in "NF"] + no_shrug())
    ua = lambda P, s: unit(P["elbow" + s] - P["shoulder" + s])
    sp = build("band-pushdown", "Band pushdown", [("top", top), ("bottom", bot)], SIDE34, [("top", 650), ("bottom", 650)],
               [chk("PD1", "top", "Hands start at chest height, elbows bent", lambda P: max(P.elbow("N"), P.elbow("F")), 65, 100),
                chk("PD2", "bottom", "Arms straight at the bottom", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
                chk("PD3", "all", "Elbows tucked against the sides, not drifting forward", lambda P: max(P["elbow" + s][0] - P["shoulder" + s][0] for s in "NF"), -0.05, 0.06, " H"),
                shrug_chk(), band_check(lambda P: anchored_paths(P, A))], grip=FIST, ex=dict(boxes=[door(x=DX, face="-x")]))
    return finish(sp, anchored_rods(A), [anchor_box(A)])

def straight_arm_pulldown():
    DX = 0.58; A = np.array([DX - 0.012, 1.10, 0.0])
    st = stance(lean=18, palms_in=False, knee={"N": 162, "F": 162})
    up = dict(st, arm={"N": 105, "F": 105}, elbow={"N": 172, "F": 172}, extra=[(1, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"] + no_shrug(),
              q0=dict(s_flexN=100, s_flexF=100))
    down = dict(st, arm={"N": 8, "F": 8}, elbow={"N": 172, "F": 172}, extra=[(1, lambda P, s=s: aim(P, palm(P, s), -X) / 10) for s in "NF"] + no_shrug())
    sp = build("band-straight-arm-pulldown", "Band straight-arm pulldown", [("arms up", up), ("hands to thighs", down)], SIDE34,
               [("arms up", 650), ("hands to thighs", 650)],
               [chk("SA1", "all", "Arms stay straight the whole time", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
                chk("SA2", "hands to thighs", "Hands come down to the thighs", lambda P: max(arm_fwd(P, s) for s in "NF"), -10, 22),
                chk("SA3", "arms up", "Starts with straight arms up in front", lambda P: min(arm_fwd(P, s) for s in "NF"), 90, 125),
                chk("SA4", "all", "Slight lean from the hips, back flat", lean_fwd, 8, 28),
                shrug_chk(), band_check(lambda P: anchored_paths(P, A))], grip=FIST)
    return finish(sp, anchored_rods(A), [door(x=DX, face="-x"), anchor_box(A)])

def face_pull():
    DX = 0.78; A = np.array([DX - 0.012, 0.93, 0.0])
    st = stance(split=True, palms_in=False)
    straight = with_extra(st, both(wrist_at, 0.31, 0.06, -0.075) + [(2, lambda P, s=s: (P.elbow(s) - 170) / 5) for s in "NF"] +
                          [(1, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"] + no_shrug())
    pull = with_extra(st, both(elbow_at, -0.02, 0.0, 0.21) + both(wrist_at, 0.06, 0.17, 0.10) +
                      [(1, lambda P, s=s: aim(P, palm(P, s), X) / 10) for s in "NF"] + no_shrug(),)
    sp = build("band-face-pull", "Band face pull", [("arms straight", straight), ("pull", pull)], FRONT34, [("arms straight", 650), ("pull", 650)],
               [chk("FP1", "pull", "Elbows high, level with the shoulders", lambda P: max(abs(P["elbow" + s][1] - P["shoulder" + s][1]) for s in "NF"), 0, 0.05, " H"),
                chk("FP2", "pull", "Hands finish beside the ears", lambda P: min(P["wrist" + s][1] - P["shoulder" + s][1] for s in "NF"), 0.08, 0.25, " H"),
                chk("FP3", "pull", "Elbows out wide to the sides", lambda P: min(abs(P["elbow" + s][2] - P["shoulder" + s][2]) for s in "NF"), 0.15, 0.3, " H"),
                chk("FP4", "arms straight", "Starts with straight arms toward the anchor", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
                shrug_chk(), band_check(lambda P: anchored_paths(P, A))], grip=FIST)
    return finish(sp, anchored_rods(A), [door(x=DX, face="-x"), anchor_box(A)])

# ---------------- new: kneeling lat pulldown ----------------
def kneel_terms(lean=-6):
    t = []
    for s, sg in (("N", 1), ("F", -1)):
        t += [(3, lambda P, s=s: (min(float(c[1] - r) for c, r in [(P["knee" + s] - 0.0 * Y, 0.032)]) - 0.0) * 100),
              (4, lambda P, s=s: (P["toe" + s][1] - 0.0) * 100), (2, lambda P, s=s: (P.knee(s) - 82) / 5),
              (2, lambda P, s=s, sg=sg: (P["knee" + s][2] - sg * 0.08) * 100), (2, lambda P, s=s, sg=sg: (P["ankle" + s][2] - sg * 0.08) * 100)]
    t += [(3, lambda P: (P.pelvis[0] - (P["kneeN"][0] + P["kneeF"][0]) / 2) * 100), (2, lambda P: (lean_fwd(P) - lean) / 4),
          (2, lambda P: P.pelvis[2] * 100), (2, lambda P: float(P.lat_p() @ Y) * 100), (2, lambda P: float(P.lat_p() @ X) * 100)]
    return t + flat_spine(2) + neutral_neck(2)

def band_lat_pulldown():
    DX = 0.40; A = np.array([DX - 0.012, 1.18, 0.0])
    q0 = q_from(**dict(STAND_Q, py=0.30, kneeN=95, kneeF=95, dorsiN=0, dorsiF=0, s_flexN=160, s_flexF=160))
    ex = dict(grip=FIST, boxes=[door(x=DX, face="-x")])
    up_t = kneel_terms() + both(wrist_at, 0.08, 0.31, 0.04) + [(2, lambda P, s=s: (P.elbow(s) - 170) / 5) for s in "NF"] + \
        [(1, lambda P, s=s: aim(P, palm(P, s), X) / 10) for s in "NF"]
    up = solve(q0, up_t, ex); up = solve(up.q, up_t, ex)
    pull_t = kneel_terms() + both(elbow_at, -0.03, -0.20, 0.07) + both(wrist_at, 0.04, 0.0, 0.08) + no_shrug(3) + \
        [(1, lambda P, s=s: aim(P, palm(P, s), X) / 10) for s in "NF"]
    pull = solve(up.q, pull_t, ex); pull = solve(pull.q, pull_t, ex)
    kn = lambda P: max(abs(P["knee" + s][1] - 0.032) for s in "NF")
    checks = [chk("LP1", "arms up", "Starts with straight arms reaching up", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("LP2", "pull", "Elbows pull down toward the ribs", lambda P: max(P["elbow" + s][1] - P["shoulder" + s][1] for s in "NF"), -0.3, -0.13, " H"),
              chk("LP3", "all", "Kneeling tall, leaning back only a little", lambda P: -lean_fwd(P), 0, 14),
              chk("LP4", "all", "Knees on the floor", kn, 0, 0.008, " H"),
              chk("LP5", "all", "Toes tucked under on the floor (no toe joint: within 1.3 cm)", lambda P: max(abs(P["toe" + s][1]) for s in "NF"), 0, 0.013, " H"),
              shrug_chk("pull"), band_check(lambda P: anchored_paths(P, A))]
    return dict(slug="band-lat-pulldown", name="Band lat pulldown", camera=SIDE34, extras=dict(ex, rods=anchored_rods(A), boxes=[door(x=DX, face="-x"), anchor_box(A)]),
                stills=[("arms up", up), ("pull", pull)], pins=["kneeN", "kneeF"], pin_from="arms up", checks=checks, stand=False, turn_feet="",
                loop=[("arms up", 650), ("pull", 650)])

# ---------------- new: pull-apart (band held between the hands) ----------------
def pull_apart():
    st = stance(palms_in=False)
    tog = with_extra(st, both(wrist_at, 0.33, -0.02, 0.03) + [(2, lambda P, s=s: (P.elbow(s) - 172) / 5) for s in "NF"] +
                     [(1, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"] + no_shrug(3))
    apart = with_extra(st, both(wrist_at, 0.07, -0.02, 0.33) + [(2, lambda P, s=s: (P.elbow(s) - 172) / 5) for s in "NF"] +
                       [(1, lambda P, s=s: aim(P, palm(P, s), -Y) / 10) for s in "NF"] + no_shrug(3))
    def path(P):
        a, b = dumbbell(P, "N")[0], dumbbell(P, "F")[0]
        return [[a, b]]
    def rods(P):
        a, b = dumbbell(P, "N")[0], dumbbell(P, "F")[0]
        d = unit(a - b)
        r, _ = route([a + 0.03 * d, b - 0.03 * d], body_spheres(P))
        return [(r[i], r[i + 1], 0.009, BAND) for i in range(len(r) - 1)]
    sp = build("band-pull-apart", "Band pull-apart", [("together", tog), ("apart", apart)], FRONT34, [("together", 600), ("apart", 650)],
               [chk("PA1", "all", "Arms straight", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
                chk("PA2", "all", "Hands at shoulder height", lambda P: max(abs(P["wrist" + s][1] - P["shoulder" + s][1]) for s in "NF"), 0, 0.06, " H"),
                chk("PA3", "together", "Hands start about shoulder-width apart", lambda P: abs(P["wristN"][2] - P["wristF"][2]) / SHOULDER_W, 0.8, 1.3, "x"),
                chk("PA4", "apart", "Band pulled apart until it reaches the chest", lambda P: max(P["wrist" + s][0] for s in "NF") - P["chest"][0], -0.05, 0.12, " H"),
                shrug_chk()], grip=FIST)
    sp["extras"]["rods"] = rods
    return sp

# ---------------- new: external rotation (side anchor) ----------------
def external_rotation():
    DZ = -0.58; A = np.array([0.10, 0.60, DZ + 0.012])
    st = stance(palms_in=True)
    pin = [elbow_at("N", 0.02, -0.25, 0.03, w=4), (2, lambda P: (P.elbow("N") - 90) / 4)]
    rest = [(2, lambda P: (P.elbow("F") - 165) / 5), (2, lambda P: (arm_fwd(P, "F") - 5) / 5)]
    fa = lambda P: unit(P["wristN"] - P["elbowN"])
    inside = with_extra(st, pin + rest + [(3, lambda P: list((fa(P) * np.array([1, 0, 1]) - np.array([0.68, 0, -0.73])) * 20))] + no_shrug())
    out = with_extra(st, pin + rest + [(3, lambda P: list((fa(P) * np.array([1, 0, 1]) - np.array([0.62, 0, 0.78])) * 20))] + no_shrug())
    turn = lambda P: math.degrees(math.atan2(fa(P)[2], fa(P)[0]))
    sp = build("band-external-rotation", "Band external rotation", [("hand across", inside), ("rotate out", out)], FRONT_LOW,
               [("hand across", 650), ("rotate out", 650)],
               [chk("ER1", "all", "Elbow pinned to the side", lambda P: float(np.linalg.norm((P["elbowN"] - P["shoulderN"])[[0, 2]] - np.array([0.02, 0.03]))), 0, 0.04, " H"),
                chk("ER2", "all", "Elbow bent at a right angle", lambda P: P.elbow("N"), 78, 102),
                chk("ER3", "hand across", "Hand starts in front of the stomach", turn, -62, -35),
                chk("ER4", "rotate out", "Forearm turns out away from the body", turn, 35, 65),
                shrug_chk(), band_check(lambda P: anchored_paths(P, A, "N"))], grip=dict(N="fist", F="open"), one_side=True)
    return finish(sp, anchored_rods(A, "N"), [door(z=DZ), anchor_box(A)])

# ---------------- new: band-resisted push-up ----------------
def back_points(P):
    """Two points on the upper back, either side of the spine, for a band wrapped across it."""
    s = 0.24
    c = P["waist"] + (s - L["lumbar"]) * P.up_t()
    Wd = 0.094; Dp = 0.06
    out = []
    for sg in (1, -1):
        out.append(c + sg * 0.80 * Wd * P.lat_s() - 0.80 * Dp * P.ant_t())
    return out

def spine_point(P):
    c = P["waist"] + (0.24 - L["lumbar"]) * P.up_t()
    return c - 0.075 * P.ant_t()

def banded_push_up():
    on_toes = [y_("toeN", 0.0), y_("toeF", 0.0), (1, lambda P: (P["toeN"][2] - 0.07) * 100), (1, lambda P: (P["toeF"][2] + 0.07) * 100)]
    yaw = math.radians(10)
    hands = flat_hand("N", np.array([math.cos(yaw), 0, math.sin(yaw)])) + flat_hand("F", np.array([math.cos(yaw), 0, -math.sin(yaw)]))
    place = [(2, lambda P: (P["wristN"][2] - 0.155) * 100), (2, lambda P: (P["wristF"][2] + 0.155) * 100),
             (2, lambda P: (P["wristN"][0] - P["shoulderN"][0] - 0.01) * 100), (2, lambda P: (P["wristF"][0] - P["shoulderF"][0] - 0.01) * 100)]
    arms = [(1, lambda P, s=s: (P.elbow(s) - 176) / 8) for s in "NF"]
    neck = [(2, lambda P: deg_(P, "n_flex") / 4), (2, lambda P: deg_(P, "n_turn") / 4)]
    q0 = qr((0.29, -0.96, 0), (0.96, 0.29, 0), py=0.33, s_flexN=80, s_flexF=80, s_abdN=15, s_abdF=15, pronN=160, pronF=160)
    top = solve(q0, on_toes + hands + place + straight_body() + arms + neck, {})
    pins = keep(top, ["wristN", "wristF", "handN", "handF", "toeN", "toeF"], 30) + keep_hands(top, "NF", w=2)
    sym = [(2, lambda P: (P.elbow("N") - P.elbow("F")) / 4), (2, lambda P: (P["chest"][2]) * 100)] + \
          [(2, lambda P, s=s: (tuck(P, s) - 40) / 5) for s in "NF"] + \
          [(3, lambda P, s=s: (P["elbow" + s][0] - P["wrist" + s][0]) * 100) for s in "NF"]
    q = top.q.copy()
    for s in "NF":
        q[PI["elbow" + s]] = max(q[PI["elbow" + s]], math.radians(20))
    for t in np.linspace(1 / 6, 1.0, 6):
        d = top["chest"][1] + (0.065 - top["chest"][1]) * t
        P = solve(q, pins + straight_body() + sym + neck + [(4, lambda P, d=d: (P["chest"][1] - d) * 100)], {}); q = P.q
    bottom = P
    def path(P):
        bN, bF = back_points(P)
        hN = P.p("palmN") * np.array([1, 0, 1]) + np.array([0, 0.004, 0]); hF = P.p("palmF") * np.array([1, 0, 1]) + np.array([0, 0.004, 0])
        return [[hN, bN, spine_point(P), bF, hF]]
    def rods(P):
        sp_ = [(c, r) for c, r in body_spheres(P)]
        return rods_from(path(P), sp_)
    checks = [chk("BP1", "top", "Hands a little wider than the shoulders", lambda P: abs(P["wristN"][2] - P["wristF"][2]) / SHOULDER_W, 1.0, 1.4, "x"),
              chk("BP2", "top", "Arms straight, pushing all the way up", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              chk("BP3", "bottom", "Chest about a fist from the floor", lambda P: P["chest"][1], 0.03, 0.08, " H"),
              chk("BP4", "bottom", "Elbows tucked in, not flared (20-50° from the body)", lambda P: min(tuck(P, s) for s in "NF"), 20, 50),
              chk("BP5", "all", "Body in one straight line (hips don't sag)", body_line, 168, 180),
              chk("BP6", "all", "Hands flat on the floor, holding the band ends", lambda P: max(abs(hand_gap(P, "N")), abs(hand_gap(P, "F"))), 0, 0.006, " H"),
              chk("BP7", "all", "Band runs across the upper back", lambda P: min(float((p - P["chest"]) @ (-P.ant_t())) for p in back_points(P)), 0.08, 0.18, " H"),
              chk("BP8", "bottom", "Forearms close to upright under the elbows", lambda P: max(abs(P["elbow" + s][0] - P["wrist" + s][0]) for s in "NF"), 0, 0.06, " H")]
    return dict(slug="band-resisted-push-up", name="Band-resisted push-up", camera=lambda: Camera([-0.40, -0.50, -1], dist=3.1), extras=dict(grip=OPEN, rods=rods),
                stills=[("top", top), ("bottom", bottom)], pins=["wristN", "wristF", "toeN", "toeF"], pin_from="top",
                planted_hands="NF", checks=checks, stand=False, turn_feet="", loop=[("top", 650), ("bottom", 650)])

# ---------------- new: seated row (sitting on the floor, band round the feet) ----------------
def seated_row():
    ex = dict(grip=FIST)
    def sit_terms():
        t = []
        for s, sg in (("N", 1), ("F", -1)):
            t += [(3, lambda P, s=s: (P["heel" + s][1] - 0.02) * 100), (2, lambda P, s=s: (P.knee(s) - 175) / 5),
                  (2, lambda P, s=s, sg=sg: (P["ankle" + s][2] - sg * 0.07) * 100), (2, lambda P, s=s: (deg_(P, "dorsi" + s) - 5) / 6)]
        from model3d import torso_low as tl
        t += [(4, lambda P: tl(P) * 100), (2, lambda P: (lean_fwd(P) - 4) / 3), (2, lambda P: P.pelvis[2] * 100),
              (2, lambda P: float(P.lat_p() @ Y) * 100)]
        return t + flat_spine(3) + neutral_neck(2)
    q0 = q_from(**dict(STAND_Q, py=0.10, h_flexN=88, h_flexF=88, s_flexN=70, s_flexF=70))
    reach_t = sit_terms() + both(wrist_at, 0.30, -0.10, -0.02) + [(2, lambda P, s=s: (P.elbow(s) - 168) / 5) for s in "NF"] + \
        [(1, lambda P, s=s: aim(P, palm(P, s), medial(P, s)) / 10) for s in "NF"]
    reach = solve(q0, reach_t, ex); reach = solve(reach.q, reach_t, ex)
    pull_t = sit_terms() + both(elbow_at, -0.12, -0.20, 0.09) + both(wrist_at, 0.08, -0.22, 0.03) + no_shrug() + \
        [(1, lambda P, s=s: aim(P, palm(P, s), medial(P, s)) / 10) for s in "NF"]
    pull_t += keep(reach, ["heelN", "heelF"], 20)
    pull = solve(reach.q, pull_t, ex); pull = solve(pull.q, pull_t, ex)
    def path(P):
        out = []
        for s in "NF":
            n = P.foot_up(s); mid = (P["heel" + s] + 2 * P["toe" + s]) / 3
            sole = mid - 0.03 * n
            out.append([attach(P, s, sole), sole])
        return out
    from model3d import torso_low as tl
    checks = [chk("SR1", "all", "Sitting tall, not leaning back", lean_fwd, -4, 14),
              chk("SR2", "arms long", "Arms straight toward the feet", lambda P: min(P.elbow("N"), P.elbow("F")), 155, 180),
              chk("SR3", "pull", "Hands pulled to the stomach, elbows back past the body", lambda P: max(P["elbow" + s][0] - P["shoulder" + s][0] for s in "NF"), -0.3, -0.06, " H"),
              chk("SR4", "pull", "Elbows close to the body", lambda P: max(abs(P["elbow" + s][2]) for s in "NF"), 0, 0.19, " H"),
              chk("SR5", "all", "Legs straight", lambda P: min(P.knee("N"), P.knee("F")), 165, 180),
              chk("SR6", "all", "Sitting on the floor", lambda P: abs(tl(P)), 0, 0.008, " H"),
              band_check(path)]
    def rods(P):
        return handle_rods(P) + rods_from(path(P), body_spheres(P))
    return dict(slug="seated-band-row", name="Seated band row", camera=SIDE34, extras=dict(ex, rods=rods),
                stills=[("arms long", reach), ("pull", pull)], pins=["heelN", "heelF"], pin_from="arms long", checks=checks, stand=False, turn_feet="",
                loop=[("arms long", 650), ("pull", 650)])

EX = {
    "band-chest-press": band_chest_press,
    "band-resisted-push-up": banded_push_up,
    "band-overhead-press": lambda: from_dumbbell("standing-dumbbell-press", "band-overhead-press", "Band overhead press"),
    "band-chest-fly": band_chest_fly,
    "low-to-high-band-fly": low_to_high_fly,
    "band-lateral-raise": lambda: from_dumbbell("dumbbell-lateral-raise", "band-lateral-raise", "Band lateral raise"),
    "band-pushdown": band_pushdown,
    "band-overhead-extension": lambda: from_dumbbell("overhead-dumbbell-extension", "band-overhead-extension", "Band overhead extension", grip=FIST, path=overhead_ext_path, handles=""),
    "band-front-raise": lambda: from_dumbbell("dumbbell-front-raise", "band-front-raise", "Band front raise"),
    "seated-band-row": seated_row,
    "bent-over-band-row": lambda: from_dumbbell("bent-over-dumbbell-row", "bent-over-band-row", "Bent-over band row", mod=b2b),
    "band-lat-pulldown": band_lat_pulldown,
    "band-straight-arm-pulldown": straight_arm_pulldown,
    "band-pull-apart": pull_apart,
    "band-face-pull": face_pull,
    "band-external-rotation": external_rotation,
    "band-curl": lambda: from_dumbbell("dumbbell-curl", "band-curl", "Band curl"),
    "band-hammer-curl": lambda: from_dumbbell("hammer-curl", "band-hammer-curl", "Band hammer curl"),
    "band-drag-curl": lambda: from_dumbbell("dumbbell-drag-curl", "band-drag-curl", "Band drag curl"),
    "band-concentration-curl": lambda: from_dumbbell("concentration-curl", "band-concentration-curl", "Band concentration curl", path=conc_path),
    "band-shrug": lambda: from_dumbbell("dumbbell-shrug", "band-shrug", "Band shrug"),
}
ONE_SIDE = ["band-external-rotation", "band-concentration-curl"]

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
        print(f"{slug:28} {len(rows)-len(bad):3}/{len(rows)}  {time.time()-t:6.1f}s  " + "; ".join(f'{b["id"]}@{b["still"]} {b["text"][:30]}={b["value"]:.3g}' for b in bad), flush=True)
        json.dump(dict(slug=slug, name=sp["name"], rows=rows, files=files), open(os.path.join(OUT, slug, "result.json"), "w"), default=float)
