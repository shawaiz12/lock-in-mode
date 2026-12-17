"""Batch 7a: barbell lifts (15 moves).
Most reuse an approved dumbbell pose (the body exactly as approved) and re-solve only the arms so both hands hold one
straight bar: curl, shrug, row, Romanian deadlift, overhead press, front and back squat, lunge, hip thrust, bench,
incline and close-grip bench, skull crusher. The deadlift and trap-bar deadlift are new.
The bar is a straight rod with plates (flat discs); it must stay level, run through both fists, and clear the body."""
import os, sys, json, math, time, traceback
import numpy as np
from paths import OUT_ROOT
from rig import fk, q_from, PI, dumbbell
from model3d import unit, surface_spheres
from draw3d import Camera
import b2a, b2b, b2c, b4b, b4c, b4d, b5a, b6a
from b2a import X, Y, Z, chk, deg_, palm, aim, keep, y_, solve, STAND_Q
from b2c import com_w, foot_frac, box, SOFA_TOP
from b4a import NO_LOAD
from b4b import side_spheres, low, tuck, SHOULDER_W
from b4c import neutral_neck, flat_spine, bridge_line
from b4d import lean_fwd
from b5a import SIDE34
from b6a import torso_spheres, FRONT34

OUT = os.path.join(OUT_ROOT, "batch7a")
import rig as _rig
for _s in "NF":            # a bar on the back with straight wrists needs ~100° of shoulder external rotation (normal range 90-110°)
    _rig.HI[_rig.PI["s_rot" + _s]] = math.radians(100)
def OBL(): return Camera([-0.55, -0.18, -0.85], dist=3.3)          # a third of the way round from the side: plates don't hide the body
def BENCH_CAM(): return Camera([-0.30, -0.80, -0.60], dist=3.3)    # from above the bench, a little toward the feet
FIST = {"N": "fist", "F": "fist"}
BAR_COL, PLATE_COL, RIM_COL, COLLAR_COL = "#9AA3AD", "#2F3238", "#4A4E57", "#6B717B"
BAR_R, BAR_HALF, SLEEVE_IN = 0.0085, 0.63, 0.374
BODY = ["headC", "neck", "chest", "waist", "hipN", "hipF", "kneeN", "kneeF", "ankleN", "ankleF", "heelN", "toeN", "heelF", "toeF"]
ROOT = "/home/claude/demo/out"

def cached(batch, slug):
    """An approved move's stills, exactly as rendered then."""
    r = json.load(open(os.path.join(ROOT, batch, slug, "result.json")))
    Q = np.load(os.path.join(ROOT, batch, slug, "q.npy"))
    return [(n, fk(q)) for n, q in zip(r["files"].keys(), Q)]

# ---------------- the bar ----------------
def grips(P):
    return dumbbell(P, "N")[0], dumbbell(P, "F")[0]

def bar_line(P):
    a, b = grips(P)
    return (a + b) / 2, unit(a - b)

def bar_draw(plate_r=0.129, plates=True):
    def rods(P):
        c, ax = bar_line(P)
        out = [(c - BAR_HALF * ax, c + BAR_HALF * ax, BAR_R, BAR_COL)]
        if plates:
            for sg in (1, -1):
                out.append((c + sg * (SLEEVE_IN - 0.004) * ax, c + sg * (SLEEVE_IN + 0.006) * ax, 0.02, COLLAR_COL))
                out.append((c + sg * (SLEEVE_IN + 0.006) * ax, c + sg * BAR_HALF * ax, 0.013, BAR_COL))
        return out
    def ells(P):
        if not plates:
            return []
        c, ax = bar_line(P)
        u = unit(np.cross(ax, np.array([0.3, 1.0, 0.2]))); v = np.cross(ax, u)
        out = []
        for sg in (1, -1):
            pc = c + sg * (SLEEVE_IN + 0.03) * ax
            out.append((pc, np.column_stack([ax * 0.022, u * plate_r, v * plate_r]), PLATE_COL))
            out.append((pc + sg * 0.012 * ax, np.column_stack([ax * 0.014, u * plate_r * 0.55, v * plate_r * 0.55]), RIM_COL))
        return out
    return rods, ells

def wrist_lock(w=4.0):
    """Wrists locked straight: hand in line with the forearm (no bending back, forward or sideways)."""
    return [(w, lambda P, s=s: deg_(P, "w_flex" + s) / 3) for s in "NF"] + [(w * 0.75, lambda P, s=s: deg_(P, "w_dev" + s) / 3) for s in "NF"]

def wrist_chk(lim=12):
    return chk("WR1", "all", "Wrists locked straight (no bend at the wrist)", lambda P: max(max(abs(deg_(P, "w_flex" + s)), abs(deg_(P, "w_dev" + s)) * 0.8) for s in "NF"), 0, lim)

def bar_terms(T, w, palm_dir=None, wt=4, lock=4.0):
    """Both fists on one bar centred at T(P), hands w out each side, bar along Z. lock: how hard the wrists are held straight."""
    t = wrist_lock(lock) if lock else []
    for s, sg in (("N", 1), ("F", -1)):
        t += [(wt, lambda P, s=s, sg=sg: list((dumbbell(P, s)[0] - (T(P) + sg * w * Z)) * 100)),
              (3, lambda P, s=s: float(np.linalg.norm(np.cross(dumbbell(P, s)[1], Z))) * 10)]
        if palm_dir is not None:
            t.append((0.5, lambda P, s=s: aim(P, palm(P, s), palm_dir(P, s)) / 10))
    return t

def rearm(P0, terms, ex, w=20, seed=None, body=None):
    """Same body as the approved still; shoulders keep their shrug state; only the arms move.
    body: a different list of points to hold (lets the hips and torso rebalance under a bar on the back)."""
    e0 = P0.q[PI["elev"]]
    q = P0.q.copy()
    for k, v in (seed or {}).items():
        q[PI[k]] = math.radians(v)
    return solve(q, keep(P0, body or BODY, w) + terms + [(5, lambda P: (P.q[PI["elev"]] - e0) * 200)], ex)

ARM = [b + s for s in "NF" for b in ("s_flex", "s_abd", "s_rot", "elbow", "pron", "w_flex", "w_dev")]

def cost(P, terms):
    return sum(float(w * w * np.sum(np.atleast_1d(np.array(fn(P), float)) ** 2)) for w, fn in terms)

BACK_SEED = {k + s: v for s in "NF" for k, v in (("s_flex", -25), ("s_abd", 20), ("s_rot", 90), ("elbow", 127), ("pron", 65), ("w_flex", 0), ("w_dev", 15))}

def rearm_all(base, terms_for, ex, w=20, seed=None, body=None):
    """Re-solve the arms of every still; then retry each still starting from the arms of the others and keep the best
    (a hand reaching round to a bar behind the neck can get stuck when it starts from hanging by the side)."""
    out = {}
    for n, P0 in base:
        out[n] = rearm(P0, terms_for(n, P0), ex, w, seed, body)
    B = dict(base)
    for n, P0 in base:
        e0 = P0.q[PI["elev"]]
        full = lambda t, P0=P0, e0=e0: keep(P0, body or BODY, w) + t + [(5, lambda P: (P.q[PI["elev"]] - e0) * 200)]
        t = terms_for(n, P0)
        best, bc = out[n], cost(out[n], full(t))
        for m, Pm in list(out.items()):
            if m == n:
                continue
            q = P0.q.copy()
            for k in ARM:
                q[PI[k]] = Pm.q[PI[k]]
            P = solve(q, full(t), ex)
            c = cost(P, full(t))
            if c < bc - 1e-6:
                best, bc = P, c
        out[n] = best
    return [(n, out[n]) for n, _ in base]

def bar_load(k):
    """The bar as extra mass at its centre (k x 4% of body weight), for balance."""
    return lambda P: [(bar_line(P)[0], None)] * k

def plates_clear(plate_r):
    def f(P):
        c, ax = bar_line(P)
        u_floor = 9.0; worst = 0.0
        sph = surface_spheres(P) + torso_spheres(P)
        for sg in (1, -1):
            pc = c + sg * (SLEEVE_IN + 0.03) * ax
            n = ax
            for cc, r in sph:
                d = cc - pc; along = abs(float(d @ n)); rad = float(np.linalg.norm(d - (d @ n) * n))
                if along < 0.022 + r and rad < plate_r + r:
                    worst = max(worst, min(0.022 + r - along, plate_r + r - rad))
            # lowest point of the plate rim above the floor
            rimlow = pc[1] - plate_r * math.sqrt(max(0.0, 1 - n[1] ** 2))
            worst = max(worst, -rimlow)
        return worst
    return f

def bar_clear(P):
    """How far the bar sinks into the body (not counting the hands holding it)."""
    c, ax = bar_line(P)
    a, b = grips(P)
    sph = [(cc, r) for cc, r in surface_spheres(P) + torso_spheres(P) if np.linalg.norm(cc - a) > r + 0.05 and np.linalg.norm(cc - b) > r + 0.05]
    worst = 0.0
    for t in np.linspace(-BAR_HALF, BAR_HALF, 60):
        p = c + t * ax
        for cc, r in sph:
            worst = max(worst, r + BAR_R - float(np.linalg.norm(p - cc)))
    return worst

def bar_checks(plate_r=0.129, plates=True, width=None, wrists=True, bb1=7, bb2=0.006):
    out = [wrist_chk(wrists if wrists is not True else 12)] if wrists else []
    out += [chk("BB1", "all", "Bar level and straight through both fists", lambda P: max(abs(math.degrees(math.asin(min(1, abs(bar_line(P)[1][1]))))),
                                                                                  max(math.degrees(math.acos(min(1, abs(float(dumbbell(P, s)[1] @ bar_line(P)[1]))))) for s in "NF") / 3), 0, bb1),
           chk("BB2", "all", "Bar clear of the body (touching at most)" if bb2 <= 0.006 else "Bar resting on the upper back, not sunk into it", bar_clear, -1, bb2, " H")]
    if plates:
        out.append(chk("BB3", "all", "Plates clear of the body and the floor", plates_clear(plate_r), -1, 0.003, " H"))
    if width:
        out.append(chk("BB4", "all", "Grip width (hand gap / shoulder width)", lambda P: float(np.linalg.norm(grips(P)[0] - grips(P)[1])) / SHOULDER_W, width[0], width[1], "x"))
    return out

def spec(slug, name, stills, checks, cam, loop, ex, plate_r=0.129, plates=True, **kw):
    rods, ells = bar_draw(plate_r, plates)
    ex = dict(ex, rods=rods, ellipsoids=ells)
    fp = []
    for _, P in stills:                    # keep the whole bar and plates in the picture
        c, ax = bar_line(P)
        for sg in (1, -1):
            e = c + sg * (SLEEVE_IN + 0.03 if plates else BAR_HALF) * ax
            fp += [c + sg * BAR_HALF * ax] + ([e + plate_r * v for v in (X, -X, Y, -Y)] if plates else [])
    d = dict(slug=slug, name=name, camera=cam, extras=ex, stills=stills, checks=checks, loop=loop,
             pins=["heelN", "toeN", "heelF", "toeF"], pin_from=stills[0][0], stand=False, frame_pts=fp)
    d.update(kw)
    return d

def mid(a, b):
    return lambda P: (a(P) + b(P)) / 2

def fixed(p):
    p = np.asarray(p, float)
    return lambda P: p

def base_grip(P0):
    a, b = grips(P0)
    c = (a + b) / 2
    return np.array([c[0], c[1], 0.0])

def balance(k, lo=0.25, hi=0.75):
    return chk("BL1", "all", "Body and bar balanced over the middle of the feet", lambda P: foot_frac(P, bar_load(k), "N"), lo, hi, " of foot")

def flat_back_chk():
    return chk("FB1", "all", "Back flat (lower vs upper back)", lambda P: abs(deg_(P, "l_flex") - deg_(P, "t_flex")), 0, 6)

def keep_palm(P0):
    return lambda P, s: palm(P0, s)

# ---------------- standing arm lifts ----------------
def barbell_curl():
    base = cached("batch2", "dumbbell-curl")
    ex = dict(grip=FIST)
    stills = [(n, rearm(P0, bar_terms(fixed(base_grip(P0)), 0.135, keep_palm(P0)) +
                        [(2, lambda P, s=s, e=P0["elbow" + s]: list((P["elbow" + s] - e) * 100)) for s in "NF"], ex)) for n, P0 in base]
    ua = lambda P, s: math.degrees(math.acos(max(-1, min(1, float(unit(P["elbow" + s] - P["shoulder" + s]) @ -Y)))))
    checks = [chk("BC1", "bottom", "Arms long at the bottom", lambda P: min(P.elbow("N"), P.elbow("F")), 155, 180),
              chk("BC2", "top", "Elbows fully bent at the top", lambda P: max(P.elbow("N"), P.elbow("F")), 25, 65),
              chk("BC3", "all", "Elbows stay by the sides", lambda P: max(ua(P, s) for s in "NF"), 0, 25),
              chk("BC4", "all", "No body swing", lean_fwd, -3, 5),
              balance(8, 0.25, 0.8)] + bar_checks(0.09, width=(0.85, 1.35))
    return spec("barbell-curl", "Barbell curl", stills, checks, SIDE34, [("bottom", 500), ("middle", 350), ("top", 600), ("middle", 350)], ex, plate_r=0.09)

def barbell_shrug():
    base = cached("batch2", "dumbbell-shrug")
    ex = dict(grip=FIST)
    def T(P0):
        g = base_grip(P0)
        return lambda P: np.array([P.pelvis[0] + 0.115, g[1] + 0.01, 0.0])
    stills = [(n, rearm(P0, bar_terms(T(P0), 0.15, lambda P, s: -X) + [(2, lambda P, s=s: (P.elbow(s) - 174) / 5) for s in "NF"], ex)) for n, P0 in base]
    y_bot = dict(base)["bottom"]["shoulderN"][1]
    checks = [chk("BS1", "top", "Shoulders lift straight up toward the ears", lambda P: P["shoulderN"][1] - y_bot, 0.012, 0.06, " H"),
              chk("BS2", "all", "Arms stay straight (no curling)", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("BS3", "all", "Bar hangs in front of the thighs", lambda P: bar_line(P)[0][0] - P.pelvis[0], 0.07, 0.16, " H"),
              chk("BS4", "all", "Standing tall", lean_fwd, -3, 5), balance(10, 0.25, 0.9)] + bar_checks(width=(1.0, 1.4))
    return spec("barbell-shrug", "Barbell shrug", stills, checks, FRONT34, [("bottom", 500), ("top", 700)], ex)

def barbell_row():
    base = cached("batch2b", "bent-over-dumbbell-row")
    B = dict(base)
    ex = dict(grip=FIST)
    belly = lambda P: P["waist"] + 0.108 * P.ant_t() + 0.03 * P.up_t()
    bot = fixed(base_grip(B["bottom"]))
    T = {"bottom": bot, "top": belly, "middle": mid(bot, belly)}
    stills = []
    for n, P0 in base:
        t = bar_terms(T[n], 0.19, lambda P, s: -X)
        if n == "bottom":
            t += [(2, lambda P, s=s: (P.elbow(s) - 172) / 5) for s in "NF"]
        else:
            t += [(2, lambda P, s=s: max(0.0, abs(float((P["elbow" + s] - P["shoulder" + s]) @ P.lat_s())) - 0.11) * 100) for s in "NF"]
        stills.append((n, rearm(P0, t, ex)))
    checks = [chk("BR1", "all", "Hinged forward with a flat back", lean_fwd, 35, 75), flat_back_chk(),
              chk("BR2", "all", "Knees soft", lambda P: min(P.knee("N"), P.knee("F")), 145, 175),
              chk("BR3", "bottom", "Arms hang straight", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("BR4", "top", "Bar pulled to the stomach", lambda P: float(np.linalg.norm(bar_line(P)[0] - belly(P))), 0, 0.03, " H"),
              chk("BR5", "top", "Elbows go back past the body", lambda P: max(float((P["elbow" + s] - P["shoulder" + s]) @ P.up_t()) for s in "NF"), -0.2, 0.02, " H"),
              balance(14)] + bar_checks(width=(1.2, 1.7))
    return spec("barbell-row", "Barbell row", stills, checks, OBL, [("bottom", 500), ("middle", 350), ("top", 600), ("middle", 350)], ex)

def barbell_rdl():
    base = cached("batch2c", "dumbbell-romanian-deadlift")
    ex = dict(grip=FIST)
    def leg_front(P0):
        g = base_grip(P0)
        best = -9.0
        for s in "NF":
            for a, b, r0, r1 in (("hip", "knee", 0.047, 0.032), ("knee", "ankle", 0.037, 0.020)):
                for f in np.linspace(0, 1, 21):
                    c = P0[a + s] + f * (P0[b + s] - P0[a + s]); r = r0 + (r1 - r0) * f
                    if abs(c[1] - g[1]) < r:
                        best = max(best, c[0] + math.sqrt(max(0.0, r * r - (c[1] - g[1]) ** 2)))
        return np.array([best + BAR_R + 0.006, g[1], 0.0])
    stills = [(n, rearm(P0, bar_terms(fixed(leg_front(P0)), 0.15, lambda P, s: -X) +
                        [(2, lambda P, s=s: (P.elbow(s) - 174) / 5) for s in "NF"], ex)) for n, P0 in base]
    def legs(P):
        c, ax = bar_line(P)
        caps = [(P["hip" + s] + f * (P["knee" + s] - P["hip" + s]), 0.045) for s in "NF" for f in np.linspace(0, 1, 6)] + \
               [(P["knee" + s] + f * (P["ankle" + s] - P["knee" + s]), 0.035) for s in "NF" for f in np.linspace(0, 1, 6)]
        return min(float(np.linalg.norm(c + t * ax - cc)) - r - BAR_R for t in np.linspace(-0.12, 0.12, 9) for cc, r in caps)
    checks = [chk("RL1", "all", "Bar stays close to the legs", legs, -0.006, 0.05, " H"),
              chk("RL2", "all", "Arms straight", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("RL3", "bottom", "Hips pushed back, torso tipped well forward", lean_fwd, 45, 85),
              chk("RL4", "all", "Knees only slightly bent", lambda P: min(P.knee("N"), P.knee("F")), 145, 178), flat_back_chk(),
              balance(16)] + bar_checks(width=(1.0, 1.45))
    return spec("barbell-romanian-deadlift", "Barbell Romanian deadlift", stills, checks, OBL,
                [("stand", 500), ("middle", 400), ("bottom", 650), ("middle", 400)], ex)

def barbell_ohp():
    base = cached("batch2", "standing-dumbbell-press")
    ex = dict(grip=FIST)
    sh = lambda P: (P["shoulderN"] + P["shoulderF"]) / 2
    start = lambda P: sh(P) + 0.10 * P.ant_t() + 0.03 * P.up_t()
    face = lambda P: np.array([P["headC"][0] + 0.095, P["headC"][1] + 0.0, 0.0])
    top = lambda P: np.array([sh(P)[0] - 0.005, sh(P)[1] + 0.355, 0.0])
    T = {"start": start, "middle": face, "top": top}
    stills = []
    for n, P0 in base:
        t = bar_terms(T[n], 0.165, lambda P, s: X)
        if n == "start":
            t += [(2, lambda P, s=s: list((P["elbow" + s] - (P["shoulder" + s] + 0.10 * P.ant_t() - 0.12 * P.up_t())) * 100)) for s in "NF"]
        if n == "top":
            t += [(3, lambda P, s=s: (P.elbow(s) - 175) / 4) for s in "NF"]
        stills.append((n, rearm(P0, t, ex)))
    head_gap = lambda P: min(float(np.linalg.norm(bar_line(P)[0] + t * Z - P["headC"])) - 0.064 - BAR_R for t in np.linspace(-0.1, 0.1, 9))
    checks = [chk("OP1", "start", "Bar starts on the front of the shoulders", lambda P: float(np.linalg.norm(bar_line(P)[0] - start(P))), 0, 0.03, " H"),
              chk("OP2", "start", "Forearms upright under the bar", lambda P: max(math.degrees(math.acos(min(1, abs(float(unit(P["wrist" + s] - P["elbow" + s]) @ Y))))) for s in "NF"), 0, 30),
              chk("OP3", "top", "Arms locked out overhead", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              chk("OP4", "top", "Bar over the shoulders (front-back)", lambda P: abs(bar_line(P)[0][0] - sh(P)[0]), 0, 0.04, " H"),
              chk("OP5", "middle", "Bar passes just in front of the face", head_gap, 0.0, 0.06, " H"),
              chk("OP6", "all", "No leaning back", lean_fwd, -4, 6), balance(10, 0.25, 0.78)] + bar_checks(width=(1.1, 1.5))
    return spec("barbell-overhead-press", "Barbell overhead press", stills, checks, OBL,
                [("start", 500), ("middle", 350), ("top", 600), ("middle", 350)], ex)

# ---------------- squats and lunge ----------------
def back_pos(P):
    return P["neck"] - 0.11 * P.ant_t() - 0.035 * P.up_t()

def back_bar_terms():
    return bar_terms(back_pos, 0.28, lambda P, s: P.ant_t(), lock=2.5) + \
           [(1, lambda P, s=s: list((P["elbow" + s] - (P["shoulder" + s] - 0.07 * P.ant_t() - 0.13 * P.up_t() + (0.08 if s == "N" else -0.08) * P.lat_s())) * 100)) for s in "NF"]

def front_pos(P):
    sh = (P["shoulderN"] + P["shoulderF"]) / 2
    return sh + 0.085 * P.ant_t() + 0.055 * P.up_t()

def front_bar_terms():
    c20, s20 = math.cos(math.radians(15)), math.sin(math.radians(15))
    return bar_terms(front_pos, 0.17, lambda P, s: P.up_t(), lock=False) + \
           [(3, lambda P, s=s: list((P["elbow" + s] - (P["shoulder" + s] + 0.17 * (c20 * P.ant_t() - s20 * P.up_t()))) * 100)) for s in "NF"]

def squat_checks(on, pos):
    return [chk("SQ1", "stand", "Standing tall", lambda P: min(P.knee("N"), P.knee("F")), 168, 180),
            chk("SQ2", "bottom", "Depth: thighs at least parallel", lambda P: P["hipN"][1] - P["kneeN"][1], -0.2, 0.02, " H"),
            chk("SQ3", "all", "Heels down, whole foot on the floor", lambda P: max(abs(P[n][1]) for n in ("heelN", "toeN", "heelF", "toeF")), 0, 0.006, " H"),
            chk("SQ4", "all", on, lambda P: float(np.linalg.norm(bar_line(P)[0] - pos(P))), 0, 0.03, " H"),
            chk("SQ5", "bottom", "Knees no more than 0.06 H past the toes", lambda P: P["kneeN"][0] - P["toeN"][0], -0.3, 0.06, " H"),
            flat_back_chk(), balance(18, 0.3, 0.7)]

def front_squat():
    base = cached("batch2c", "dumbbell-front-squat")
    ex = dict(grip=FIST)
    stills = rearm_all(base, lambda n, P0: front_bar_terms(), ex)
    up = lambda P, s: math.degrees(math.asin(max(-1, min(1, float(unit(P["elbow" + s] - P["shoulder" + s]) @ -P.up_t())))))
    checks = squat_checks("Bar rests on the front of the shoulders", front_pos) + [
        chk("FS1", "all", "Elbows high, upper arms near level", lambda P: max(up(P, s) for s in "NF"), -10, 35),
        chk("FS2", "all", "Chest tall (torso lean)", lean_fwd, -3, 35)] + bar_checks(width=(1.1, 1.5), wrists=False)
    return spec("front-squat", "Front squat", stills, checks, OBL, [("stand", 500), ("middle", 350), ("bottom", 600), ("middle", 350)], ex)

def back_squat():
    base = cached("batch2c", "dumbbell-front-squat")
    ex = dict(grip=FIST)
    LEGS = ["heelN", "toeN", "heelF", "toeF", "ankleN", "ankleF", "kneeN", "kneeF"]
    def terms(n, P0):
        return back_bar_terms() + flat_spine(4) + neutral_neck(3) + \
            [(3, lambda P: (foot_frac(P, bar_load(18), "N") - 0.5) * 20), (3, lambda P, y=P0.pelvis[1]: (P.pelvis[1] - y) * 100),
             (2, lambda P: float(P.lat_p() @ Y) * 100), (2, lambda P: P.pelvis[2] * 100), (2, lambda P: max(0.0, lean_fwd(P) - 47) / 3)] + \
            ([(4, lambda P: max(0.0, lean_fwd(P) - 8) / 2)] + [(3, lambda P, s=s: max(0.0, 174 - P.knee(s)) / 3) for s in "NF"] if n == "stand" else [])
    stills = rearm_all(base, lambda n, P0: terms(n, P0), ex, seed=BACK_SEED, body=["heelN", "toeN", "heelF", "toeF"])
    checks = squat_checks("Bar sits on the upper back, below the neck", back_pos) + [
        chk("BQ1", "all", "Chest up (torso lean)", lean_fwd, -3, 52),
        chk("BQ2", "all", "Elbows down under the bar, not flared up", lambda P: max(float((P["elbow" + s] - P["shoulder" + s]) @ P.up_t()) for s in "NF"), -0.2, -0.05, " H")] + \
        bar_checks(width=(1.6, 2.3), wrists=15, bb1=17, bb2=0.015)
    return spec("barbell-back-squat", "Barbell back squat", stills, checks, OBL, [("stand", 500), ("middle", 350), ("bottom", 600), ("middle", 350)], ex)

def barbell_lunge():
    base = cached("batch2c", "dumbbell-reverse-lunge")
    ex = dict(grip=FIST)
    stills = rearm_all(base, lambda n, P0: back_bar_terms(), ex, seed=BACK_SEED)
    B = dict(base)
    names = [n for n, _ in base]
    checks = [chk("LU1", "all", "Bar sits on the upper back, below the neck", lambda P: float(np.linalg.norm(bar_line(P)[0] - back_pos(P))), 0, 0.03, " H"),
              chk("LU2", "all", "Torso upright", lean_fwd, -3, 15), flat_back_chk()] + bar_checks(width=(1.6, 2.3), wrists=15, bb1=17, bb2=0.015)
    if "bottom" in names:
        checks += [chk("LU3", "bottom", "Back knee lowers to just above the floor", lambda P: min(low(side_spheres(P, s, "sh")) for s in "NF"), 0.005, 0.07, " H")]
    loop = [(n, 450) for n in names] + [(n, 450) for n in names[-2:0:-1]]
    return spec("barbell-lunge", "Barbell lunge", stills, checks, OBL, loop, ex, pins=[], one_side=True)

# ---------------- floor pulls ----------------
def deadlift(trap=False):
    ex = dict(grip=FIST)
    PR = 0.129
    feet = [y_("heelN", 0, 5), y_("toeN", 0, 5), y_("heelF", 0, 5), y_("toeF", 0, 5),
            (2, lambda P: (P["ankleN"][2] - 0.075) * 100), (2, lambda P: (P["ankleF"][2] + 0.075) * 100),
            (3, lambda P: (P["ankleN"][0] - 0.0) * 100), (3, lambda P: (P["ankleF"][0] - 0.0) * 100),
            (2, lambda P: (P["heelN"][0] - P["heelF"][0]) * 100), (2, lambda P: P.pelvis[2] * 100),
            (2, lambda P: float(P.lat_p() @ Y) * 100), (2, lambda P: float(P.lat_p() @ X) * 100),
            (3, lambda P: (P["toeN"][2] - P["heelN"][2] - 0.02) * 100), (3, lambda P: (P["toeF"][2] - P["heelF"][2] + 0.02) * 100)]
    st = b2a.STAND_Q
    mid_foot = lambda P: (P["heelN"][0] + P["toeN"][0]) / 2
    W = 0.28 if trap else 0.19
    def hold(T, w):
        if trap:     # neutral handles, palms in, handle along x
            return [(4, lambda P, s=s, sg=sg: list((dumbbell(P, s)[0] - (T(P) + sg * w * Z)) * 100)) for s, sg in (("N", 1), ("F", -1))] + \
                   [(3, lambda P, s=s: float(np.linalg.norm(np.cross(dumbbell(P, s)[1], X))) * 10) for s in "NF"] + wrist_lock()
        return bar_terms(T, w, lambda P, s: -X)
    arms = [(3, lambda P, s=s: (P.elbow(s) - 175) / 4) for s in "NF"]
    def legs_clear(P):
        if trap:
            return 0.0
        c, ax = bar_line(P)
        caps = [(P["knee" + s] + f * (P["ankle" + s] - P["knee" + s]), 0.037 - 0.017 * f) for s in "NF" for f in np.linspace(0, 1, 8)] + \
               [(P["hip" + s] + f * (P["knee" + s] - P["hip" + s]), 0.047 - 0.015 * f) for s in "NF" for f in np.linspace(0, 1, 8)]
        return sum(max(0.0, r + BAR_R + 0.004 - float(np.linalg.norm(np.cross(cc - c, ax)))) for cc, r in caps)
    arms = arms + [(4, lambda P: legs_clear(P) * 100)]
    common = feet + flat_spine(5) + neutral_neck(3) + arms + [(3, lambda P: (foot_frac(P, bar_load(22), "N") - 0.5) * 20)]
    bx = 0.025 if not trap else 0.0
    floor_T = lambda P: np.array([mid_foot(P) + bx - (0.0 if trap else 0.0), PR, 0.0])
    q0 = q_from(**dict(st, h_flexN=75, h_flexF=75, kneeN=60, kneeF=60, dorsiN=18, dorsiF=18, s_flexN=40, s_flexF=40))
    if trap:
        posture = [(3, lambda P: (lean_fwd(P) - 42) / 4), (2, lambda P: ((P["hipN"][1] - P["kneeN"][1]) - 0.05) * 100)]
    else:
        posture = [(2, lambda P: (lean_fwd(P) - 55) / 4), (2, lambda P: ((P["hipN"][1] - P["kneeN"][1]) - 0.08) * 100),
                   (4, lambda P: (P["shoulderN"][0] - floor_T(P)[0] - 0.03) * 100)]
    bottom = solve(q0, common + hold(floor_T, W) + posture, ex)
    bottom = solve(bottom.q, common + hold(floor_T, W) + posture, ex)
    pins = keep(bottom, ["heelN", "toeN", "heelF", "toeF"], 20)
    bar_x = floor_T(bottom)[0]
    knee_T = lambda P: np.array([bar_x, (P["kneeN"][1] + P["kneeF"][1]) / 2 + (0.0 if trap else 0.01), 0.0])
    q1 = bottom.q.copy()
    for s in "NF":
        q1[PI["h_flex" + s]] = math.radians(55); q1[PI["knee" + s]] = math.radians(25)
    middle = solve(q1, pins + common + hold(knee_T, W) + [(2, lambda P: (lean_fwd(P) - (25 if trap else 38)) / 4)] +
                   ([] if trap else [(3, lambda P: (P["kneeN"][0] - bar_x + 0.03) * 100)]), ex)
    q2 = middle.q.copy()
    for s in "NF":
        q2[PI["h_flex" + s]] = math.radians(3); q2[PI["knee" + s]] = math.radians(4)
    top_T = lambda P: np.array([bar_x if not trap else P.pelvis[0] + 0.0, P["hipN"][1] - (0.09 if not trap else 0.13), 0.0])
    top = solve(q2, pins + common + [(3, lambda P, s=s: (P.knee(s) - 176) / 4) for s in "NF"] + [(3, lambda P: (lean_fwd(P) - 1) / 3)] +
                [(3, lambda P, s=s: (P["wrist" + s][0] - P["shoulder" + s][0] - (0.04 if not trap else 0.0)) * 100) for s in "NF"] +
                hold(lambda P: np.array([bar_line(P)[0][0] if not trap else P.pelvis[0], bar_line(P)[0][1], 0.0]), W), ex)
    if not trap:
        top = solve(top.q, pins + common + [(3, lambda P, s=s: (P.knee(s) - 176) / 4) for s in "NF"] + [(3, lambda P: (lean_fwd(P) - 1) / 3)] +
                    hold(lambda P: np.array([P.pelvis[0] + 0.105, P["shoulderN"][1] - 0.345, 0.0]), W), ex)
    stills = [("bottom", bottom), ("middle", middle), ("top", top)]
    cx = lambda P: bar_line(P)[0][0] if not trap else (dumbbell(P, "N")[0][0] + dumbbell(P, "F")[0][0]) / 2
    checks = [chk("DL1", "bottom", "Bar on the floor over the middle of the foot" if not trap else "Handles level with the middle of the feet",
                  lambda P: abs(cx(P) - mid_foot(P) - bx), 0, 0.03, " H"),
              chk("DL2", "bottom", "Hips above the knees, below the shoulders", lambda P: P["hipN"][1] - P["kneeN"][1], 0.0 if trap else 0.03, 0.16, " H"),
              chk("DL3", "all", "Arms straight, hanging from the shoulders", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              flat_back_chk(),
              chk("DL4", "top", "Stands tall: hips and knees locked, not leaning back", lean_fwd, -3, 5),
              chk("DL5", "top", "Knees straight at the top", lambda P: min(P.knee("N"), P.knee("F")), 168, 180),
              chk("DL6", "all", "Heels and toes on the floor", lambda P: max(abs(P[n][1]) for n in ("heelN", "toeN", "heelF", "toeF")), 0, 0.006, " H"),
              balance(22, 0.25, 0.75)]
    if not trap:
        checks += [chk("DL7", "bottom", "Shoulders just in front of the bar", lambda P: P["shoulderN"][0] - bar_line(P)[0][0], -0.01, 0.07, " H"),
                   chk("DL8", "all", "Bar travels straight up, close to the legs", lambda P: abs(bar_line(P)[0][0] - bar_x), 0, 0.12, " H")] + \
                  bar_checks(width=(1.25, 1.65))
        return spec("barbell-deadlift", "Barbell deadlift", stills, checks, OBL, [("bottom", 550), ("middle", 400), ("top", 600), ("middle", 400)], ex)
    ex2 = dict(ex)
    def rods(P):
        hN, hF = dumbbell(P, "N")[0], dumbbell(P, "F")[0]
        c = (hN + hF) / 2; y = c[1]; cxx = c[0]
        V = [(0.21, 0.0), (0.10, 0.31), (-0.10, 0.31), (-0.21, 0.0), (-0.10, -0.31), (0.10, -0.31)]
        pts = [np.array([cxx + a, y, b]) for a, b in V] + [np.array([cxx + V[0][0], y, V[0][1]])]
        out = [(pts[i], pts[i + 1], 0.011, BAR_COL) for i in range(6)]
        for sg, h in ((1, hN), (-1, hF)):
            a, b = np.array([cxx - 0.06, y, sg * W]), np.array([cxx + 0.06, y, sg * W])
            out += [(a, b, 0.0105, "#3A3D44"), (a, np.array([cxx - 0.06, y, sg * 0.31]), 0.009, BAR_COL), (b, np.array([cxx + 0.06, y, sg * 0.31]), 0.009, BAR_COL),
                    (np.array([cxx, y, sg * 0.31]), np.array([cxx, y, sg * 0.62]), 0.013, BAR_COL)]
        return out
    def ells(P):
        hN, hF = dumbbell(P, "N")[0], dumbbell(P, "F")[0]
        c = (hN + hF) / 2
        out = []
        for sg in (1, -1):
            pc = np.array([c[0], c[1], sg * 0.45])
            out.append((pc, np.column_stack([Z * 0.022, X * PR, Y * PR]), PLATE_COL))
            out.append((pc + sg * 0.012 * Z, np.column_stack([Z * 0.014, X * PR * 0.55, Y * PR * 0.55]), RIM_COL))
        return out
    def plates_ok(P):
        hN, hF = dumbbell(P, "N")[0], dumbbell(P, "F")[0]
        return -((hN[1] + hF[1]) / 2 - PR)
    checks += [chk("TB1", "all", "Hands hold the handles at the sides, palms in", lambda P: max(math.degrees(math.acos(min(1, abs(float(dumbbell(P, s)[1] @ X))))) for s in "NF"), 0, 15),
               chk("TB2", "all", "Handles level", lambda P: abs(dumbbell(P, "N")[0][1] - dumbbell(P, "F")[0][1]), 0, 0.01, " H"),
               chk("TB3", "bottom", "Chest up, more upright than a straight-bar deadlift", lean_fwd, 30, 55),
               chk("TB4", "all", "Plates stay on or above the floor", plates_ok, -1, 0.003, " H"), wrist_chk()]
    return dict(slug="trap-bar-deadlift", name="Trap bar deadlift", camera=OBL, extras=dict(ex2, rods=rods, ellipsoids=ells), stills=stills,
                checks=checks, loop=[("bottom", 550), ("middle", 400), ("top", 600), ("middle", 400)],
                pins=["heelN", "toeN", "heelF", "toeF"], pin_from="bottom", stand=False)

# ---------------- hip thrust ----------------
def hip_thrust():
    base = cached("batch2c", "dumbbell-hip-thrust")
    ex = dict(grip=FIST, boxes=[box(-0.45, 0.0, SOFA_TOP, half_w=0.22)])
    hips = lambda P: P.pelvis + 0.12 * P.ant_p() + 0.015 * P.up_l()
    stills = [(n, rearm(P0, bar_terms(hips, 0.22, lambda P, s: -P.ant_p()), ex)) for n, P0 in base]
    names = [n for n, _ in base]
    checks = [chk("HT1", "all", "Bar sits across the hips", lambda P: float(np.linalg.norm(bar_line(P)[0] - hips(P))), 0, 0.025, " H"),
              chk("HT2", names[-1], "Top: shoulders, hips and knees in one line", lambda P: bridge_line(P, "NF"), 165, 180),
              chk("HT4", "all", "Chin may tuck a little; head in line", lambda P: max(0.0, abs(deg_(P, "n_flex")) - 25), 0, 0.001),
              chk("HT3", "all", "Feet flat", lambda P: max(abs(P[n][1]) for n in ("heelN", "toeN", "heelF", "toeF")), 0, 0.008, " H")] + bar_checks(width=(1.4, 2.0))
    return spec("barbell-hip-thrust", "Barbell hip thrust", stills, checks, lambda: Camera([-0.20, -0.45, -1], dist=3.3), [(names[0], 600), (names[-1], 750)], ex, skip=["0.8"])

# ---------------- bench presses and skull crusher ----------------
def press(slug, name, base_slug, bench_boxes, w, incline=False, close=False):
    base = cached("batch2b", base_slug)
    ex = dict(grip=FIST, boxes=bench_boxes)
    B = dict(base)
    sh = lambda P: (P["shoulderN"] + P["shoulderF"]) / 2
    if incline:
        chest = lambda P: P.p("chest") + 0.035 * P.up_t() + 0.024 * P.ant_t()
    else:
        chest = lambda P: P.p("chest") - 0.015 * P.up_t() + 0.024 * P.ant_t()
    top = lambda P: np.array([sh(P)[0], sh(P)[1] + 0.315, 0.0])
    T = {"bottom": chest, "top": top, "middle": mid(chest, top)}
    stills = []
    for n, P0 in base:
        t = bar_terms(T[n], w, keep_palm(P0))
        if n == "bottom":
            t += [(2, lambda P, s=s: (P["elbow" + s][0] - P["wrist" + s][0]) * 100) for s in "NF"]
            if close:
                t += [(2, lambda P, s=s: (tuck(P, s) - 25) / 5) for s in "NF"]
        if n == "top":
            t += [(3, lambda P, s=s: (P.elbow(s) - 174) / 4) for s in "NF"]
        stills.append((n, rearm(P0, t, ex)))
    checks = [chk("BP1", "bottom", "Bar lowered to touch the chest", lambda P: float(np.linalg.norm(bar_line(P)[0] - chest(P))), 0, 0.025, " H"),
              chk("BP2", "top", "Arms straight at the top", lambda P: min(P.elbow("N"), P.elbow("F")), 163, 180),
              chk("BP3", "top", "Bar over the shoulders", lambda P: abs(bar_line(P)[0][0] - sh(P)[0]), 0, 0.04, " H"),
              chk("BP4", "bottom", "Forearms upright under the bar", lambda P: max(abs(P["elbow" + s][0] - P["wrist" + s][0]) for s in "NF"), 0, 0.055, " H"),
              chk("BP5", "bottom", "Elbows tucked in" if close else "Elbows about 45-75° from the body", lambda P: max(tuck(P, s) for s in "NF"), *((5, 40) if close else (35, 78))),
              chk("BP6", "all", "Feet flat on the floor", lambda P: max(abs(P[n][1]) for n in ("heelN", "toeN", "heelF", "toeF")), 0, 0.01, " H")] + \
        bar_checks(width=(0.8, 1.15) if close else (1.4, 1.8))
    return spec(slug, name, stills, checks, BENCH_CAM, [("top", 600), ("middle", 350), ("bottom", 600), ("middle", 350)], ex)

def skull_crusher():
    base = cached("batch2b", "lying-dumbbell-extension")
    ex = dict(grip=FIST, boxes=b2b.flat_bench())
    B = dict(base)
    sh = lambda P: (P["shoulderN"] + P["shoulderF"]) / 2
    top = fixed(base_grip(B["top"]))
    head_top = lambda P: unit(P["headC"] - P["neck"])
    forehead = lambda P: P["headC"] + 0.115 * Y + 0.035 * head_top(P)
    T = {"top": top, "bottom": forehead, "middle": mid(top, forehead)}
    stills = []
    for n, P0 in base:
        t = bar_terms(T[n], 0.075, keep_palm(P0)) + [(3, lambda P, s=s, e=B["top"]["elbow" + s]: list((P["elbow" + s][:2] - e[:2]) * 100)) for s in "NF"]
        stills.append((n, rearm(P0, t, ex)))
    ua = lambda P, s: math.degrees(math.acos(max(-1, min(1, float(unit(P["elbow" + s] - P["shoulder" + s]) @ Y)))))
    checks = [chk("SC1", "top", "Arms straight up over the shoulders", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("SC2", "bottom", "Bar lowered to just above the forehead", lambda P: float(np.linalg.norm(bar_line(P)[0] - forehead(P))), 0, 0.03, " H"),
              chk("SC3", "bottom", "Elbows well bent", lambda P: max(P.elbow("N"), P.elbow("F")), 55, 100),
              chk("SC4", "all", "Upper arms stay still, close to upright", lambda P: max(ua(P, s) for s in "NF"), 0, 30),
              chk("SC5", "all", "Elbows in, not flared", lambda P: max(abs(P["elbow" + s][2]) for s in "NF"), 0, 0.15, " H")] + \
        bar_checks(plates=False, width=(0.45, 0.75))
    return spec("skull-crusher", "Skull crusher", stills, checks, b2b.SIDE_LOW, [("top", 600), ("middle", 350), ("bottom", 600), ("middle", 350)], ex, plates=False)

EX = {
    "barbell-bench-press": lambda: press("barbell-bench-press", "Barbell bench press", "dumbbell-bench-press", b2b.flat_bench(), 0.205),
    "incline-bench-press": lambda: press("incline-bench-press", "Incline bench press", "incline-dumbbell-press", b2b.incline_bench(30), 0.205, incline=True),
    "close-grip-bench-press": lambda: press("close-grip-bench-press", "Close-grip bench press", "dumbbell-bench-press", b2b.flat_bench(), 0.125, close=True),
    "skull-crusher": skull_crusher,
    "barbell-overhead-press": barbell_ohp,
    "barbell-row": barbell_row,
    "barbell-curl": barbell_curl,
    "barbell-shrug": barbell_shrug,
    "barbell-back-squat": back_squat,
    "front-squat": front_squat,
    "barbell-lunge": barbell_lunge,
    "barbell-romanian-deadlift": barbell_rdl,
    "barbell-deadlift": lambda: deadlift(False),
    "trap-bar-deadlift": lambda: deadlift(True),
    "barbell-hip-thrust": hip_thrust,
}
ONE_SIDE = ["barbell-lunge"]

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
