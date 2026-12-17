"""Batch 7b: cable moves (15).
A cable tower (column + pulley at the height the move needs) with a thin cable to the attachment: a short straight
bar, a rope (two strands to the hands), or a single handle. Where a band move or barbell move was approved, its body is
reused exactly and only the hands/attachment change; the rest are new. Wrists are locked straight (WR1).
The cable never passes through the body (CB1)."""
import os, sys, json, math, time, traceback
import numpy as np
from paths import OUT_ROOT
from rig import fk, q_from, PI, dumbbell
from model3d import unit
from draw3d import Camera
import b2a, b4b, b4c, b4d, b5a, b6a, b7a
from b2a import X, Y, Z, chk, deg_, palm, aim, keep, y_, solve, no_shrug, STAND_Q, medial
from b4b import side_spheres, low, SHOULDER_W
from b4c import neutral_neck, flat_spine
from b4d import lean_fwd
from b5a import build, arm_fwd, arm_side, SIDE34
from b6a import body_spheres, route, band_clear, stance, with_extra, wrist_at, elbow_at, both, shrug_chk, FRONT34, kneel_terms
from b7a import cached, rearm, bar_terms, wrist_lock, wrist_chk, grips, bar_line, OBL, FIST

OUT = os.path.join(OUT_ROOT, "batch7b")
CABLE, TOWER, PULLEY, ATTACH = "#2B2B2B", "#6B717B", "#3A3D44", "#2B2B2B"
ROPE = "#C8B98F"

def tower(x, z, height=1.25):
    return dict(c=np.array([x, height / 2, z]), ax=np.diag([0.045, height / 2, 0.045]), color=TOWER)

def pulley_disc(p, toward_z=False):
    a = Z if toward_z else X
    u = unit(np.cross(a, Y)) if not toward_z else X
    return (np.asarray(p, float), np.column_stack([a * 0.012, Y * 0.032, u * 0.032]), PULLEY)

def cable_rods(paths, P):
    sp = body_spheres(P)
    out = []
    for p in paths:
        r, _ = route(p, sp)
        out += [(r[i], r[i + 1], 0.0045, CABLE) for i in range(len(r) - 1)]
    return out

def cable_chk(paths_fn):
    def worst(P):
        sp = body_spheres(P)
        return max(band_clear(route(p, sp)) for p in paths_fn(P))
    return chk("CB1", "all", "Cable runs clear of the body (may press on it, never through)", worst, -1, 0.004, " H")

def short_bar(P, half=0.15):
    c, ax = bar_line(P)
    return [(c - half * ax, c + half * ax, 0.0075, ATTACH)]

def handle(P, s):
    c, ax = dumbbell(P, s)
    return [(c - 0.048 * ax, c + 0.048 * ax, 0.011, ATTACH)]

def rope_from(P, knot):
    out = []
    for s in "NF":
        c = dumbbell(P, s)[0]
        out += [(knot, c, 0.009, ROPE), (c - 0.012 * unit(c - knot), c + 0.02 * unit(c - knot), 0.014, ROPE)]
    return out

def make(slug, name, stills, checks, cam, loop, ex, rods, ells, boxes, **kw):
    ex = dict(ex, rods=rods, ellipsoids=ells, boxes=list(ex.get("boxes", [])) + boxes)
    d = dict(slug=slug, name=name, camera=cam, extras=ex, stills=stills, checks=checks, loop=loop,
             pins=["heelN", "toeN", "heelF", "toeF"], pin_from=stills[0][0], stand=False)
    d.update(kw)
    return d

FEET = ["heelN", "toeN", "heelF", "toeF"]
BODY_NOFEET = ["headC", "neck", "chest", "waist", "hipN", "hipF", "kneeN", "kneeF"]

def rearm_planted(base, terms_for, ex):
    """Re-solve each still with the feet held where they were in the first still (no shuffling between frames)."""
    first = base[0][1]
    return [(n, rearm(P0, terms_for(n, P0) + keep(first, FEET, 20), ex, body=BODY_NOFEET)) for n, P0 in base]

def base_grip(P0):
    a, b = grips(P0)
    c = (a + b) / 2
    return np.array([c[0], c[1], 0.0])

def fixedp(p):
    p = np.asarray(p, float)
    return lambda P: p

# ---------------- pushdowns ----------------
def pushdown(slug, name, under=False):
    base = cached("batch6a", "band-pushdown")
    TX = 0.40; PU = np.array([TX - 0.05, 1.15, 0.0])
    ex = dict(grip=FIST)
    pd = (lambda P, s: Y) if under else (lambda P, s: -Y)
    stills = rearm_planted(base, lambda n, P0: bar_terms(fixedp(base_grip(P0)), 0.085, pd), ex)
    path = lambda P: [[bar_line(P)[0], PU]]
    checks = [chk("PD1", "top", "Hands start at chest height, elbows bent", lambda P: max(P.elbow("N"), P.elbow("F")), 65, 100),
              chk("PD2", "bottom", "Arms straight at the bottom", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("PD3", "all", "Elbows tucked at the sides, not drifting forward", lambda P: max(P["elbow" + s][0] - P["shoulder" + s][0] for s in "NF"), -0.05, 0.06, " H"),
              chk("PD4", "all", "Palms up / forward (underhand grip)" if under else "Palms down / back (overhand grip)",
                  lambda P: max(min(math.degrees(math.acos(max(-1, min(1, float(palm(P, s) @ v))))) for v in ((Y, X) if under else (-Y, -X))) for s in "NF"), 0, 50),
              wrist_chk(), shrug_chk(), cable_chk(path)]
    return make(slug, name, stills, checks, SIDE34, [("top", 650), ("bottom", 650)], ex,
                lambda P: short_bar(P) + cable_rods(path(P), P), lambda P: [pulley_disc(PU)], [tower(TX + 0.0, 0.0)])

# ---------------- rope overhead extension (low pulley behind) ----------------
def rope_overhead_ext():
    base = cached("batch6a", "band-overhead-extension")
    TX = -0.45; PU = np.array([TX + 0.05, 0.35, 0.0])
    ex = dict(grip=FIST)
    stills = [(n, rearm(P0, wrist_lock(), ex, w=20)) for n, P0 in base]
    knot = lambda P: (dumbbell(P, "N")[0] + dumbbell(P, "F")[0]) / 2 - 0.05 * P.up_t()
    def path(P):
        back = P.pelvis - 0.13 * P.ant_p() + 0.18 * P.up_l()
        return [[knot(P), back, PU]]
    ua = lambda P, s: math.degrees(math.acos(max(-1, min(1, float(unit(P["elbow" + s] - P["shoulder" + s]) @ Y)))))
    checks = [chk("RO1", "top", "Arms straight overhead", lambda P: min(P.elbow("N"), P.elbow("F")), 155, 180),
              chk("RO2", "bottom", "Hands lowered behind the head, elbows well bent", lambda P: max(P.elbow("N"), P.elbow("F")), 40, 100),
              chk("RO3", "all", "Elbows point up, close to the head", lambda P: max(ua(P, s) for s in "NF"), 0, 40),
              wrist_chk(), cable_chk(path)]
    return make("rope-overhead-extension", "Rope overhead extension", stills, checks, OBL,
                [(n, 600) for n, _ in base] + [(base[1][0], 350)], ex,
                lambda P: rope_from(P, knot(P)) + cable_rods(path(P), P), lambda P: [pulley_disc(PU)], [tower(TX, 0.0)])

# ---------------- face pull ----------------
def cable_face_pull():
    base = cached("batch6a", "band-face-pull")
    TX = 0.78; PU = np.array([TX - 0.05, 0.93, 0.0])
    ex = dict(grip=FIST)
    stills = rearm_planted(base, lambda n, P0: wrist_lock(), ex)
    knot = lambda P: (dumbbell(P, "N")[0] + dumbbell(P, "F")[0]) / 2 + 0.07 * unit(PU - (dumbbell(P, "N")[0] + dumbbell(P, "F")[0]) / 2)
    path = lambda P: [[knot(P), PU]]
    checks = [chk("FP1", "pull", "Elbows high, level with the shoulders", lambda P: max(abs(P["elbow" + s][1] - P["shoulder" + s][1]) for s in "NF"), 0, 0.05, " H"),
              chk("FP2", "pull", "Hands finish beside the ears", lambda P: min(P["wrist" + s][1] - P["shoulder" + s][1] for s in "NF"), 0.08, 0.25, " H"),
              chk("FP3", "arms straight", "Starts with straight arms toward the pulley", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              wrist_chk(), shrug_chk(), cable_chk(path)]
    return make("cable-face-pull", "Cable face pull", stills, checks, FRONT34, [("arms straight", 650), ("pull", 650)], ex,
                lambda P: rope_from(P, knot(P)) + cable_rods(path(P), P), lambda P: [pulley_disc(PU)], [tower(TX, 0.0)])

# ---------------- seated row (low pulley at the feet) ----------------
def seated_cable_row():
    base = cached("batch6a", "seated-band-row")
    ex = dict(grip=FIST)
    from rig import self_collision
    stills = [(n, rearm(P0, bar_terms(fixedp(base_grip(P0)), 0.08, lambda P, s: medial(P, s)) + [(2, lambda P: self_collision(P))], ex)) for n, P0 in base]
    toe_x = max(base[0][1]["toeN"][0], base[0][1]["toeF"][0])
    TX = toe_x + 0.16; PU = np.array([TX - 0.05, 0.10, 0.0])
    path = lambda P: [[bar_line(P)[0], PU]]
    checks = [chk("SR1", "all", "Sitting tall, not leaning back", lean_fwd, -4, 14),
              chk("SR2", "arms long", "Arms straight toward the pulley", lambda P: min(P.elbow("N"), P.elbow("F")), 155, 180),
              chk("SR3", "pull", "Handle pulled to the stomach, elbows back past the body", lambda P: max(P["elbow" + s][0] - P["shoulder" + s][0] for s in "NF"), -0.3, -0.06, " H"),
              chk("SR4", "pull", "Elbows close to the body", lambda P: max(abs(P["elbow" + s][2]) for s in "NF"), 0, 0.19, " H"),
              wrist_chk(), cable_chk(path)]
    return make("seated-cable-row", "Seated cable row", stills, checks, SIDE34, [("arms long", 650), ("pull", 650)], ex,
                lambda P: short_bar(P, 0.08) + cable_rods(path(P), P), lambda P: [pulley_disc(PU)], [tower(TX, 0.0)], pins=["heelN", "heelF"], turn_feet="")

# ---------------- curls ----------------
def cable_curl():
    base = cached("batch7a", "barbell-curl")
    ex = dict(grip=FIST)
    stills = [(n, rearm(P0, wrist_lock(), ex)) for n, P0 in base]
    toe_x = max(base[0][1]["toeN"][0], base[0][1]["toeF"][0])
    TX = toe_x + 0.18; PU = np.array([TX - 0.05, 0.07, 0.0])
    path = lambda P: [[bar_line(P)[0], PU]]
    ua = lambda P, s: math.degrees(math.acos(max(-1, min(1, float(unit(P["elbow" + s] - P["shoulder" + s]) @ -Y)))))
    checks = [chk("CC1", "bottom", "Arms long at the bottom", lambda P: min(P.elbow("N"), P.elbow("F")), 155, 180),
              chk("CC2", "top", "Elbows fully bent at the top", lambda P: max(P.elbow("N"), P.elbow("F")), 25, 65),
              chk("CC3", "all", "Elbows stay by the sides", lambda P: max(ua(P, s) for s in "NF"), 0, 25),
              chk("CC4", "all", "No body swing", lean_fwd, -3, 5), wrist_chk(), cable_chk(path)]
    return make("cable-curl", "Cable curl", stills, checks, SIDE34, [("bottom", 500), ("middle", 350), ("top", 600), ("middle", 350)], ex,
                lambda P: short_bar(P) + cable_rods(path(P), P), lambda P: [pulley_disc(PU)], [tower(TX, 0.0)])

def bayesian_curl():
    TX = -0.50; PU = np.array([TX + 0.05, 0.12, 0.0])
    st = stance(split=True, palms_in=False, x={"N": -0.08, "F": 0.12}, z={"N": 0.07, "F": -0.07}, knee={"N": 172, "F": 162}, lean=6)
    rest = [(2, lambda P: (P.elbow("F") - 160) / 5), (2, lambda P: (arm_fwd(P, "F") - 5) / 5)] + no_shrug()
    def pose(elbow):
        return with_extra(dict(st, arm={"N": -25}, elbow={"N": elbow}), rest + wrist_lock() + [(1, lambda P: aim(P, palm(P, "N"), P.ant_t()) / 10)])
    bottom, top = pose(168), pose(55)
    hpath = lambda P: [[dumbbell(P, "N")[0], PU]]
    sp = build("bayesian-cable-curl", "Bayesian cable curl", [("arm long", bottom), ("curl", top)], SIDE34, [("arm long", 650), ("curl", 650)],
               [chk("BY1", "all", "Upper arm stays angled back behind the body", lambda P: arm_fwd(P, "N"), -40, -12),
                chk("BY2", "curl", "Elbow fully bent at the top", lambda P: P.elbow("N"), 40, 75),
                chk("BY3", "arm long", "Arm long at the start (biceps stretched)", lambda P: P.elbow("N"), 155, 180),
                chk("BY4", "all", "Torso still, leaning only a little", lean_fwd, 0, 14), wrist_chk(), cable_chk(hpath)],
               grip=dict(N="fist", F="open"), one_side=True)
    sp["extras"].update(rods=lambda P: handle(P, "N") + cable_rods(hpath(P), P), ellipsoids=lambda P: [pulley_disc(PU)])
    sp["extras"]["boxes"] = [tower(TX, 0.0)]
    return sp

# ---------------- lateral raise (low pulley on the far side) ----------------
def cable_lateral_raise():
    TZ = -0.55; PU = np.array([0.14, 0.10, TZ + 0.05])
    st = stance(palms_in=True, z={"N": 0.08, "F": -0.08})
    hip = [(3, lambda P: list((P.p("palmF") - (P["hipF"] + 0.085 * np.array([0, 0, -1.0]) + 0.07 * P.up_l())) * 100))]
    def pose(side):
        return with_extra(dict(st, side={"N": side}, elbow={"N": 165}, frontal=True), hip + wrist_lock() + no_shrug() +
                          [(1, lambda P: aim(P, palm(P, "N"), -Y) / 10)])
    low_, high = pose(12), pose(85)
    hpath = lambda P: [[dumbbell(P, "N")[0], PU]]
    sp = build("cable-lateral-raise", "Cable lateral raise", [("arm down", low_), ("raised", high)], b2a.FRONT, [("arm down", 600), ("raised", 700)],
               [chk("LR1", "raised", "Arm raised out to the side to shoulder height", lambda P: arm_side(P, "N"), 75, 95),
                chk("LR2", "all", "Elbow soft, the same all the way", lambda P: P.elbow("N"), 150, 178),
                chk("LR3", "all", "Standing tall, not leaning away", lambda P: abs(math.degrees(math.asin(max(-1, min(1, float(P.up_t() @ Z)))))), 0, 8),
                wrist_chk(), shrug_chk(), cable_chk(hpath)], grip=dict(N="fist", F="open"), one_side=True)
    sp["extras"].update(rods=lambda P: handle(P, "N") + cable_rods(hpath(P), P), ellipsoids=lambda P: [pulley_disc(PU, True)])
    sp["extras"]["boxes"] = [tower(0.14, TZ)]
    return sp

# ---------------- flys (a tower each side) ----------------
SIDE_Z = 0.72

def fly_from(base_batch, base_slug, slug, name, py, px=-0.05, cam=FRONT34):
    base = cached(base_batch, base_slug)
    ex = dict(grip=FIST)
    stills = rearm_planted(base, lambda n, P0: wrist_lock(), ex)
    PUs = {"N": np.array([px, py, SIDE_Z - 0.05]), "F": np.array([px, py, -SIDE_Z + 0.05])}
    path = lambda P: [[dumbbell(P, s)[0], PUs[s]] for s in "NF"]
    names = [n for n, _ in base]
    checks = [chk("CF1", "all", "Same slight elbow bend the whole time", lambda P: max(abs(P.elbow(s) - 157) for s in "NF"), 0, 14),
              chk("CF2", names[-1], "Hands come together in front", lambda P: abs(P["wristN"][2] - P["wristF"][2]), 0.0, 0.2, " H"),
              wrist_chk(), shrug_chk(), cable_chk(path)]
    return make(slug, name, stills, checks, cam, [(n, 700) for n in names], ex,
                lambda P: sum((handle(P, s) for s in "NF"), []) + cable_rods(path(P), P),
                lambda P: [pulley_disc(PUs[s], True) for s in "NF"], [tower(px, SIDE_Z), tower(px, -SIDE_Z)])

def bow_dir(P, s, centre, up=0.35):
    """Which way the soft elbow should point in a fly: away from the 'barrel' being hugged (a point in front of the body),
    kept horizontal, plus a little up. This is the elbows-flared-out shape (never dropped or tucked in toward the body)."""
    S, W = P["shoulder" + s], P["wrist" + s]
    u = unit(W - S)
    if centre is None:      # arms sweeping down: elbows out to the sides and a little back
        t = (1 if s == "N" else -1) * Z - 0.5 * P.ant_t() + up * Y
        return unit(t - (t @ u) * u)
    d = (S + W) / 2 - centre(P)
    d = d - (d @ u) * u
    d[1] = 0.0
    if np.linalg.norm(d) < 1e-6:
        d = (1 if s == "N" else -1) * Z
    t = unit(d) + up * Y
    return unit(t - (t @ u) * u)

def bend_dir(P, s):
    """Direction the elbow sits off the shoulder-to-wrist line (the point of the elbow)."""
    S, E, W = P["shoulder" + s], P["elbow" + s], P["wrist" + s]
    u = unit(W - S)
    m = E - S - ((E - S) @ u) * u
    return unit(m)

def flare(centre, w=3, up=0.35):
    return [(w, lambda P, s=s: aim(P, bend_dir(P, s), bow_dir(P, s, centre, up)) / 10) for s in "NF"]

def flare_chk(centre, up=0.35, lim=35):
    return chk("FL1", "all", "Elbows flared out (pointing out and back, not dropped or tucked in)",
               lambda P: max(aim(P, bend_dir(P, s), bow_dir(P, s, centre, up)) for s in "NF"), 0, lim, "°")

def cable_fly(slug, name, kind):
    """Stand a step in front of the two pulleys, split stance, slight forward lean, soft elbows held the same all the way.
    mid: pulleys at shoulder height, hands from wide at shoulder height to meeting in front of the chest.
    high: pulleys high, hands from wide and a little above the shoulders down to meeting in front of the hips."""
    px = -0.24
    py = 0.84 if kind == "mid" else 1.15
    PUs = {"N": np.array([px, py, SIDE_Z - 0.05]), "F": np.array([px, py, -SIDE_Z + 0.05])}
    lean = 12 if kind == "mid" else 18
    st = stance(split=True, palms_in=False, lean=lean, x={"N": 0.12, "F": -0.12}, z={"N": 0.07, "F": -0.07}, knee={"N": 160, "F": 170})
    ELB = 158
    if kind == "mid":    # the barrel being hugged: in front of the chest / in front of the lower chest for the high-to-low
        centre = lambda P: (P["shoulderN"] + P["shoulderF"]) / 2 + 0.30 * P.ant_t() - 0.07 * Y
    else:
        centre = None
    def pose(w, pdir):
        return with_extra(st, w + [(3, lambda P, s=s: (P.elbow(s) - ELB) / 4) for s in "NF"] + wrist_lock() + no_shrug(3) + flare(centre) +
                          [(1, lambda P, s=s: aim(P, palm(P, s), pdir(P, s)) / 10) for s in "NF"])
    if kind == "mid":
        open_ = pose(both(wrist_at, -0.01, -0.03, 0.33), lambda P, s: P.ant_t())
        shut = pose(both(wrist_at, 0.31, -0.07, -0.075), lambda P, s: medial(P, s))
        names = ("open", "hands together")
    else:
        open_ = pose(both(wrist_at, -0.01, 0.07, 0.31), lambda P, s: P.ant_t())
        away = [(3, lambda P, s=s: max(0.0, 0.065 - min(float(np.linalg.norm(P["elbow" + s] - c)) - r for c, r in b6a.torso_spheres(P))) * 100) for s in "NF"]
        shut = pose(both(wrist_at, 0.24, -0.34, -0.095) + away, lambda P, s: medial(P, s))
        names = ("high and wide", "hands together low")
    path = lambda P: [[dumbbell(P, s)[0], PUs[s]] for s in "NF"]
    gap = lambda P: abs(P["wristN"][2] - P["wristF"][2])
    checks = [chk("CF1", "all", "Soft elbows, the same bend all the way (not locked, not pressing)", lambda P: max(abs(P.elbow(s) - ELB) for s in "NF"), 0, 10),
              chk("CF2", names[0], "Arms open wide, not pulled back behind the body", lambda P: min(P["wrist" + s][0] - P["shoulder" + s][0] for s in "NF"), -0.06, 0.08, " H"),
              chk("CF3", names[0], "Arms open wide to the sides", lambda P: min(abs(P["wrist" + s][2] - P["shoulder" + s][2]) for s in "NF"), 0.25, 0.4, " H"),
              chk("CF4", names[1], "Handles meet in front", gap, 0.04, 0.16, " H"),
              chk("CF5", "all", "Slight forward lean, stance staggered", lean_fwd, lean - 7, lean + 7)]
    if kind == "mid":
        checks += [chk("CF6", "hands together", "Hands meet in front of the chest, at chest height", lambda P: max(abs(P["wrist" + s][1] - P["shoulder" + s][1] + 0.07) for s in "NF"), 0, 0.05, " H"),
                   chk("CF7", "open", "Hands about shoulder height when open", lambda P: max(abs(P["wrist" + s][1] - P["shoulder" + s][1] + 0.03) for s in "NF"), 0, 0.06, " H")]
    else:
        checks += [chk("CF6", "hands together low", "Hands meet in front of the hips", lambda P: min(P["shoulder" + s][1] - P["wrist" + s][1] for s in "NF"), 0.25, 0.42, " H"),
                   chk("CF8", "hands together low", "Elbows held out away from the sides (arms make an arc, not pinned to the body)",
                       lambda P: min(min(float(np.linalg.norm(P["elbow" + s] - c)) - r for c, r in b6a.torso_spheres(P)) for s in "NF"), 0.05, 1, " H"),
                   chk("CF7", "high and wide", "Starts with the hands a little above the shoulders", lambda P: min(P["wrist" + s][1] - P["shoulder" + s][1] for s in "NF"), 0.03, 0.14, " H")]
    sp = build(slug, name, [(names[0], open_), (names[1], shut)], FRONT34, [(names[0], 700), (names[1], 650)],
               checks + [wrist_chk(), shrug_chk(), cable_chk(path), flare_chk(centre)], grip=FIST)
    sp["extras"].update(rods=lambda P: sum((handle(P, s) for s in "NF"), []) + cable_rods(path(P), P),
                        ellipsoids=lambda P: [pulley_disc(PUs[s], True) for s in "NF"])
    sp["extras"]["boxes"] = [tower(px, SIDE_Z), tower(px, -SIDE_Z)]
    return sp

# ---------------- pull-through (low pulley behind, rope between the legs) ----------------
def cable_pull_through():
    base = cached("batch6b", "band-pull-through")
    TX = -0.62; PU = np.array([TX + 0.05, 0.10, 0.0])
    ex = dict(grip=FIST)
    stills = [(n, rearm(P0, wrist_lock(), ex)) for n, P0 in base]
    knot = lambda P: (dumbbell(P, "N")[0] + dumbbell(P, "F")[0]) / 2 + 0.05 * unit(PU - (dumbbell(P, "N")[0] + dumbbell(P, "F")[0]) / 2)
    path = lambda P: [[knot(P), PU]]
    checks = [chk("PT1", "bottom", "Hips pushed back (not squatting down)", lambda P: P["heelN"][0] - P.pelvis[0], 0.0, 0.3, " H"),
              chk("PT2", "bottom", "Hands go back between the legs", lambda P: max(abs(P["wrist" + s][2]) for s in "NF"), 0, 0.05, " H"),
              chk("PT3", "all", "Arms stay straight; the hips do the work", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("PT4", "stand", "Stands tall, hips forward", lean_fwd, -3, 8), wrist_chk(), cable_chk(path)]
    return make("cable-pull-through", "Cable pull-through", stills, checks, b2a.TRUE_SIDE, [("stand", 600), ("bottom", 650)], ex,
                lambda P: rope_from(P, knot(P)) + cable_rods(path(P), P), lambda P: [pulley_disc(PU)], [tower(TX, 0.0)])

# ---------------- kickback (ankle strap, low pulley in front) ----------------
def cable_kickback():
    TX = 0.47; PU = np.array([TX - 0.05, 0.08, 0.06])
    hold = [(3, lambda P, s=s: list((P.p("palm" + s) - np.array([TX - 0.10, 0.64, 0.06 if s == "N" else -0.06])) * 100)) for s in "NF"] + \
           [(1, lambda P, s=s: aim(P, palm(P, s), X) / 10) for s in "NF"] + wrist_lock()
    base = dict(contact={"F": "flat"}, z={"N": 0.07, "F": -0.07}, x={"F": 0.02}, knee={"F": 168}, lean=18, extra=hold, palms_in=False)
    start = dict(base, contact={"N": "toes", "F": "flat"}, heel_up=0.06, x={"F": 0.02, "N": -0.07}, thigh={"N": -4, "F": 0}, knee={"N": 148, "F": 168}, q0=dict(s_flexN=50, s_flexF=50))
    kick = dict(base, thigh={"N": -32, "F": 0}, knee={"N": 168, "F": 168}, q0=dict(h_flexN=-25, s_flexN=50, s_flexF=50))
    strap = lambda P: P["ankleN"] + 0.03 * unit(P["toeN"] - P["heelN"])
    path = lambda P: [[strap(P), PU]]
    sp = build("cable-kickback", "Cable kickback", [("start", start), ("kick", kick)], SIDE34, [("start", 600), ("kick", 750)],
               [chk("KB1", "kick", "Leg pushes straight back from the hip", lambda P: P.knee("N"), 155, 180),
                chk("KB2", "kick", "Back stays flat, no arch to lift higher", lambda P: abs(deg_(P, "l_flex")), 0, 8),
                chk("KB3", "all", "Hips square (not twisting open)", lambda P: abs(P["hipN"][1] - P["hipF"][1]), 0, 0.02, " H"),
                chk("KB4", "all", "Hands hold the tower", lambda P: max(float(np.linalg.norm(P.p("palm" + s) - np.array([TX - 0.10, 0.64, 0.06 if s == "N" else -0.06]))) for s in "NF"), 0, 0.03, " H"),
                cable_chk(path)], grip=dict(N="open", F="open"), one_side=True)
    sp["extras"].update(rods=lambda P: [(strap(P) - 0.03 * Z, strap(P) + 0.03 * Z, 0.012, ATTACH)] + cable_rods(path(P), P),
                        ellipsoids=lambda P: [pulley_disc(PU)])
    sp["extras"]["boxes"] = [tower(TX, 0.06)]
    return sp

# ---------------- cable crunch (kneeling, rope beside the head) ----------------
def cable_crunch():
    TX = 0.66; PU = np.array([TX - 0.05, 1.15, 0.0])
    ex = dict(grip=FIST, boxes=[tower(TX, 0.0)])
    head_side = lambda P, s: P["headC"] + (0.098 if s == "N" else -0.098) * P.lat_s() - 0.01 * P.ant_t()
    hands = [(4, lambda P, s=s: list((P["wrist" + s] - head_side(P, s)) * 100)) for s in "NF"] + wrist_lock() + \
            [(1, lambda P, s=s: aim(P, palm(P, s), medial(P, s)) / 10) for s in "NF"]
    q0 = q_from(**dict(STAND_Q, py=0.30, kneeN=95, kneeF=95, dorsiN=0, dorsiF=0, s_flexN=150, s_flexF=150, elbowN=120, elbowF=120))
    tall = solve(q0, kneel_terms(lean=12) + hands, ex); tall = solve(tall.q, kneel_terms(lean=12) + hands, ex)
    pins = keep(tall, ["kneeN", "kneeF", "toeN", "toeF", "hipN", "hipF"], 15)
    crunch_t = pins + hands + neutral_neck(2) + [(5, lambda P: (deg_(P, "t_flex") - 34) / 3), (5, lambda P: (deg_(P, "l_flex") - 38) / 3)]
    q = tall.q.copy(); q[PI["t_flex"]] = math.radians(25); q[PI["l_flex"]] = math.radians(25)
    crunch = solve(q, crunch_t, ex)
    knot = lambda P: P["headC"] + 0.09 * unit(PU - P["headC"])
    path = lambda P: [[knot(P), PU]]
    rods = lambda P: rope_from(P, knot(P)) + cable_rods(path(P), P)
    checks = [chk("CR1", "crunch", "Spine curls down (ribs toward the hips)", lambda P: deg_(P, "t_flex") + deg_(P, "l_flex"), 45, 80),
              chk("CR2", "all", "Hips stay over the knees (no sitting back)", lambda P: abs(P.pelvis[0] - (P["kneeN"][0] + P["kneeF"][0]) / 2), 0, 0.04, " H"),
              chk("CR3", "all", "Hands stay beside the head", lambda P: max(float(np.linalg.norm(P["wrist" + s] - head_side(P, s))) for s in "NF"), 0, 0.03, " H"),
              chk("CR4", "all", "Knees on the floor", lambda P: max(abs(P["knee" + s][1] - 0.032) for s in "NF"), 0, 0.008, " H"),
              chk("CR5", "tall", "Starts kneeling tall", lambda P: deg_(P, "t_flex") + deg_(P, "l_flex"), -5, 10), wrist_chk(), cable_chk(path)]
    return dict(slug="cable-crunch", name="Cable crunch", camera=SIDE34, extras=dict(ex, rods=rods, ellipsoids=lambda P: [pulley_disc(PU)]),
                stills=[("tall", tall), ("crunch", crunch)], pins=["kneeN", "kneeF"], pin_from="tall", checks=checks, stand=False, turn_feet="",
                skip=["0.7"], loop=[("tall", 650), ("crunch", 700)])

# ---------------- woodchop (high pulley on the far side) ----------------
def woodchop():
    TZ = -0.70; PU = np.array([0.08, 1.12, TZ + 0.05])
    st = dict(contact={"N": "flat", "F": "flat"}, z={"N": 0.13, "F": -0.13}, knee={"N": 160, "F": 160}, lean=4, balance=True, square=False, palms_in=True)
    def hands_at(p):
        return [(4, lambda P, s=s: list((dumbbell(P, s)[0] - (p + np.array([0.0, 0.0, 0.022 if s == "N" else -0.022]))) * 100)) for s in "NF"] + \
               [(3, lambda P, s=s: (P.elbow(s) - 165) / 4) for s in "NF"] + wrist_lock()
    turn = lambda P: math.degrees(math.atan2(float(P.lat_s() @ X), float(P.lat_s() @ Z)))
    high = dict(with_extra(st, hands_at(np.array([0.17, 0.92, -0.26])) + [(5, lambda P: (turn(P) - 24) / 4)] + flat_spine(4)),
                q0=dict(t_twist=15, l_twist=10))
    lowp = dict(with_extra(st, hands_at(np.array([0.24, 0.46, 0.22])) + [(5, lambda P: (turn(P) + 24) / 4)] + flat_spine(4)),
                q0=dict(t_twist=-15, l_twist=-10))
    grip_c = lambda P: (dumbbell(P, "N")[0] + dumbbell(P, "F")[0]) / 2
    path = lambda P: [[grip_c(P), PU]]
    sp = build("cable-woodchop", "Cable woodchop", [("high", high), ("low", lowp)], b2a.FRONT, [("high", 650), ("low", 650)],
               [chk("WC1", "all", "Arms long, the chest turns and the arms follow", lambda P: min(P.elbow("N"), P.elbow("F")), 150, 180),
                chk("WC2", "high", "Starts high toward the pulley", lambda P: grip_c(P)[1] - P["shoulderN"][1], 0.0, 0.25, " H"),
                chk("WC3", "low", "Finishes low across the body by the other hip", lambda P: grip_c(P)[2], 0.15, 0.4, " H"),
                chk("WC4", "high", "Shoulders turn toward the pulley", turn, 12, 40),
                chk("WC5", "low", "Shoulders turn away from the pulley", turn, -40, -12),
                wrist_chk(), cable_chk(path)], grip=FIST, one_side=True)
    sp["extras"].update(rods=lambda P: [(dumbbell(P, "N")[0], dumbbell(P, "F")[0], 0.011, ATTACH)] + cable_rods(path(P), P),
                        ellipsoids=lambda P: [pulley_disc(PU, True)])
    sp["extras"]["boxes"] = [tower(0.08, TZ)]
    return sp

EX = {
    "cable-triceps-pushdown": lambda: pushdown("cable-triceps-pushdown", "Cable triceps pushdown"),
    "reverse-grip-cable-pushdown": lambda: pushdown("reverse-grip-cable-pushdown", "Reverse-grip cable pushdown", under=True),
    "rope-overhead-extension": rope_overhead_ext,
    "cable-face-pull": cable_face_pull,
    "seated-cable-row": seated_cable_row,
    "cable-curl": cable_curl,
    "bayesian-cable-curl": bayesian_curl,
    "cable-lateral-raise": cable_lateral_raise,
    "cable-fly": lambda: cable_fly("cable-fly", "Cable fly", "mid"),
    "low-to-high-cable-fly": lambda: fly_from("batch6a", "low-to-high-band-fly", "low-to-high-cable-fly", "Low-to-high cable fly", 0.12),
    "high-to-low-cable-fly": lambda: cable_fly("high-to-low-cable-fly", "High-to-low cable fly", "high"),
    "cable-pull-through": cable_pull_through,
    "cable-kickback": cable_kickback,
    "cable-crunch": cable_crunch,
    "cable-woodchop": woodchop,
}
ONE_SIDE = ["bayesian-cable-curl", "cable-lateral-raise", "cable-kickback", "cable-woodchop"]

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
