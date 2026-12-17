"""Batch 8a: upper-body machines (9 moves): chest press, shoulder press, pec deck, reverse pec deck, lateral raise,
row, lat pulldown, assisted pull-up, preacher curl.
Seated moves share one approved seated body (the seated dumbbell shoulder press) and re-solve only the arms; the
machine is drawn around it: seat, back or chest pad, a frame column and lever arms to the handles.
Wrists are locked straight (WR1); the handles stay level and in the fists."""
import os, sys, json, math, time, traceback
import numpy as np
from paths import OUT_ROOT
from rig import fk, q_from, PI, dumbbell, keep_hands, self_collision
from model3d import unit
from draw3d import Camera
import b2a, b3, b4b, b4c, b4d, b6a, b7a, b7b
from b2a import X, Y, Z, chk, deg_, palm, aim, keep, y_, solve, no_shrug, STAND_Q, medial
from b4b import side_spheres, low, SHOULDER_W
from b4c import neutral_neck, flat_spine
from b4d import lean_fwd
from b5a import arm_fwd, arm_side, SIDE34
from b6a import torso_spheres, FRONT34, shrug_chk, both
from b7a import cached, rearm, wrist_lock, wrist_chk, grips, bar_line, bar_terms, OBL, FIST
from b7b import handle, cable_rods, cable_chk, pulley_disc, flare, flare_chk

OUT = os.path.join(OUT_ROOT, "batch8a")
FRAME, PAD, LEVER, GRIPC = "#6B717B", "#3E4A5C", "#8A9099", "#2B2B2B"
SEAT = dict(c=np.array([-0.04, 0.12, 0.0]), ax=np.diag([0.17, 0.12, 0.17]), color="#8E8578")
SEAT_PAD = dict(c=np.array([-0.04, 0.24 - 0.012, 0.0]), ax=np.diag([0.17, 0.012, 0.16]), color=PAD)

def REAR34(): return Camera([0.70, -0.20, -0.68], dist=3.2)         # from behind on the near side: shows the rear delts and upper back working

def base_seated():
    return cached("batch2", "seated-dumbbell-shoulder-press")

def seat_props(P0, back=True, chest_pad=None):
    out = [SEAT, SEAT_PAD]
    bx = min(c[0] - r for c, r in torso_spheres(P0)) - 0.004
    if back:
        out.append(dict(c=np.array([bx - 0.018, 0.55, 0.0]), ax=np.diag([0.018, 0.30, 0.13]), color=PAD))
        out.append(dict(c=np.array([bx - 0.07, 0.44, 0.0]), ax=np.diag([0.03, 0.44, 0.05]), color=FRAME))
    if chest_pad is not None:
        out.append(chest_pad)
    return out

def chest_pad_for(P0, y=None):
    fx = max(c[0] + r for c, r in torso_spheres(P0) if abs(c[1] - P0["chest"][1]) < 0.06) + 0.004
    yy = P0["chest"][1] - 0.08 if y is None else y      # top of the pad at the chest line, under the arms
    return dict(c=np.array([fx + 0.02, yy, 0.0]), ax=np.diag([0.02, 0.09, 0.06]), color=PAD)

def grip_axis(axis):
    return [(3, lambda P, s=s: float(np.linalg.norm(np.cross(dumbbell(P, s)[1], axis))) * 10) for s in "NF"]

def grips_at(off_fn):
    """Each fist's grip centre at shoulder + off (dz measured outward)."""
    return [(4, lambda P, s=s: list((dumbbell(P, s)[0] - (P["shoulder" + s] + off_fn(s))) * 100)) for s in "NF"]

def lever_rods(pivots):
    def rods(P):
        out = []
        for s in "NF":
            c, ax = dumbbell(P, s)
            out += [(c - 0.05 * ax, c + 0.05 * ax, 0.012, GRIPC), (pivots[s] if not callable(pivots[s]) else pivots[s](P), c + 0.05 * ax, 0.011, LEVER)]
        return out
    return rods

def column(x, top, z=0.0):
    """Machine upright from the floor to `top`."""
    return dict(c=np.array([x, top / 2, z]), ax=np.diag([0.03, top / 2, 0.045]), color=FRAME)

def beams(anchor, pivots, P0):
    """Frame beams from the top of the upright to each lever pivot (pivots fixed in the room, taken from the base pose)."""
    pv = {s: (p(P0) if callable(p) else p) for s, p in pivots.items()}
    return [(np.asarray(anchor, float), pv[s], 0.016, FRAME) for s in "NF"] + [(pv["N"], pv["F"], 0.016, FRAME)], pv

def with_frame(ex, anchor, pivots, P0, col_x, extra=()):
    """Adds the upright, the beams and the levers; returns ex and frame points that must stay in the picture."""
    bm, pv = beams(anchor, pivots, P0)
    lev = lever_rods(pv)
    ex = dict(ex, rods=lambda P: bm + list(extra) + lev(P))
    ex["boxes"] = ex.get("boxes", []) + [column(col_x, anchor[1])]
    return ex, [anchor] + [pv[s] for s in "NF"]

def off(dx, dy, dz):
    return lambda s: np.array([dx, dy, dz if s == "N" else -dz])

def spec(slug, name, stills, checks, cam, loop, ex, **kw):
    d = dict(slug=slug, name=name, camera=cam, extras=ex, stills=stills, checks=checks, loop=loop,
             pins=["heelN", "toeN", "heelF", "toeF"], pin_from=stills[0][0], stand=False)
    d.update(kw)
    return d

def seated_checks():
    return [chk("SE1", "all", "Sitting tall on the seat", lean_fwd, -8, 10), wrist_chk(), shrug_chk()]

def rearm_all_seated(base, terms_for, ex):
    from b7a import rearm_all
    return rearm_all(base, lambda n, P0: terms_for(n, P0) + [(2, lambda P: self_collision(P))], ex)

# ---------------- chest press ----------------
def chest_press():
    base = base_seated()[:1] * 2
    P0 = base[0][1]
    ex = dict(grip=FIST)
    T = {0: off(0.12, -0.10, 0.10), 1: off(0.34, -0.07, 0.0)}
    stills = []
    for i, (n, P) in enumerate(base):
        t = grips_at(T[i]) + grip_axis(Y) + wrist_lock()
        if i == 1:
            t += [(3, lambda P, s=s: (P.elbow(s) - 172) / 4) for s in "NF"]
        else:
            t += [(2, lambda P, s=s: (P["elbow" + s][1] - P["wrist" + s][1] + 0.02) * 100) for s in "NF"]
        stills.append((("start", "press")[i], rearm(P, t + [(2, lambda P: self_collision(P))], ex)))
    piv = {s: np.array([-0.12, 0.60, 0.30 if s == "N" else -0.30]) for s in "NF"}     # side levers, pivots beside the back pad
    checks = [chk("CP1", "press", "Arms pushed straight out", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("CP2", "press", "Handles at chest height", lambda P: max(abs(dumbbell(P, s)[0][1] - P["shoulder" + s][1] + 0.07) for s in "NF"), 0, 0.04, " H"),
              chk("CP3", "start", "Handles start beside the chest, elbows bent", lambda P: max(P.elbow("N"), P.elbow("F")), 55, 105),
              chk("CP4", "start", "Elbows a little below the hands, not flared high", lambda P: max(P["elbow" + s][1] - P["wrist" + s][1] for s in "NF"), -0.15, 0.02, " H")] + seated_checks()
    ex, fp = with_frame(dict(ex, boxes=seat_props(P0)), (-0.165, 0.60, 0.0), piv, P0, -0.165)
    return spec("machine-chest-press", "Machine chest press", stills, checks, OBL, [("start", 650), ("press", 650)], ex, frame_pts=fp)

# ---------------- shoulder press ----------------
def shoulder_press():
    base = base_seated()
    P0 = base[0][1]
    ex = dict(grip=FIST)
    stills = [(n, rearm(P, wrist_lock() + grip_axis(Z) + [(2, lambda P: self_collision(P))], ex)) for n, P in base]
    piv = {s: np.array([-0.20, 0.82, 0.25 if s == "N" else -0.25]) for s in "NF"}     # levers hinge behind and above the head
    checks = [chk("SP1", "top", "Arms straight overhead", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("SP2", "start", "Handles start at about ear height", lambda P: max(abs(dumbbell(P, s)[0][1] - P["headC"][1] + 0.02) for s in "NF"), 0, 0.07, " H"),
              chk("SP3", "top", "Hands over the shoulders", lambda P: max(abs(dumbbell(P, s)[0][0] - P["shoulder" + s][0]) for s in "NF"), 0, 0.05, " H")] + seated_checks()
    ex, fp = with_frame(dict(ex, boxes=seat_props(P0)), (-0.165, 0.86, 0.0), piv, P0, -0.165)
    fp = fp + [dumbbell(base[-1][1], s)[0] + np.array([0, 0.06, 0]) for s in "NF"]
    return spec("machine-shoulder-press", "Machine shoulder press", stills, checks, OBL, [("start", 600), ("middle", 350), ("top", 600), ("middle", 350)], ex, frame_pts=fp)

# ---------------- pec deck and reverse pec deck ----------------
def pec_deck():
    P0 = base_seated()[0][1]
    ex = dict(grip=FIST)
    ELB = 158
    centre = lambda P: (P["shoulderN"] + P["shoulderF"]) / 2 + 0.30 * P.ant_t() - 0.06 * Y     # the barrel being hugged
    def pose(o, pdir):
        return rearm(P0, grips_at(o) + grip_axis(Y) + wrist_lock() + flare(centre) + [(12, lambda P, s=s: (P.elbow(s) - ELB) / 4) for s in "NF"] +
                     [(1, lambda P, s=s: aim(P, palm(P, s), pdir(P, s)) / 10) for s in "NF"] + [(2, lambda P: self_collision(P))], ex)
    open_ = pose(off(0.0, -0.03, 0.30), lambda P, s: P.ant_t())
    shut = pose(off(0.30, -0.06, -0.072), lambda P, s: medial(P, s))
    piv = {s: (lambda s: (lambda P: np.array([P["shoulder" + s][0] - 0.02, P["shoulder" + s][1] + 0.30, (0.13 if s == "N" else -0.13)])))(s) for s in "NF"}
    checks = [chk("PK1", "all", "Soft elbows, the same bend all the way", lambda P: max(abs(P.elbow(s) - ELB) for s in "NF"), 0, 10),
              chk("PK2", "open", "Arms open wide, not pulled back behind the body", lambda P: min(P["wrist" + s][0] - P["shoulder" + s][0] for s in "NF"), -0.06, 0.08, " H"),
              chk("PK3", "together", "Handles meet in front of the chest", lambda P: abs(P["wristN"][2] - P["wristF"][2]), 0.04, 0.16, " H"),
              flare_chk(centre),
              chk("PK4", "all", "Hands about chest height", lambda P: max(abs(P["wrist" + s][1] - P["shoulder" + s][1] + 0.05) for s in "NF"), 0, 0.06, " H")] + seated_checks()
    ex, fp = with_frame(dict(ex, boxes=seat_props(P0)), (-0.165, 0.90, 0.0), piv, P0, -0.165)
    return spec("pec-deck", "Pec deck", [("open", open_), ("together", shut)], checks, FRONT34, [("open", 700), ("together", 650)], ex, frame_pts=fp)

def reverse_pec_deck():
    P0 = base_seated()[0][1]
    ex = dict(grip=FIST)
    def pose(o):
        return rearm(P0, grips_at(o) + grip_axis(Y) + wrist_lock() + [(12, lambda P, s=s: (P.elbow(s) - 172) / 4) for s in "NF"] +
                     [(1, lambda P, s=s: aim(P, palm(P, s), medial(P, s)) / 10) for s in "NF"] + [(2, lambda P: self_collision(P))], ex)
    front = pose(off(0.33, -0.02, -0.06))
    wide = pose(off(0.02, -0.02, 0.32))
    piv = {s: (lambda s: (lambda P: np.array([P["shoulder" + s][0] + 0.12, P["shoulder" + s][1] + 0.30, (0.10 if s == "N" else -0.10)])))(s) for s in "NF"}
    checks = [chk("RP1", "all", "Arms straight", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("RP2", "all", "Arms at shoulder height", lambda P: max(abs(P["wrist" + s][1] - P["shoulder" + s][1]) for s in "NF"), 0, 0.06, " H"),
              chk("RP3", "arms open", "Arms open out to the sides, in line with the shoulders", lambda P: min(abs(P["wrist" + s][2] - P["shoulder" + s][2]) for s in "NF"), 0.26, 0.4, " H"),
              chk("RP4", "arms open", "Arms not swung behind the body", lambda P: min(P["wrist" + s][0] - P["shoulder" + s][0] for s in "NF"), -0.05, 0.1, " H")] + seated_checks()
    cp = chest_pad_for(P0)
    ex, fp = with_frame(dict(ex, boxes=seat_props(P0, back=False, chest_pad=cp)), (0.52, 0.92, 0.0), piv, P0, 0.52,
                        extra=[(cp["c"] + np.array([0.02, 0, 0]), np.array([0.52, cp["c"][1], 0.0]), 0.016, FRAME)])
    return spec("reverse-pec-deck", "Reverse pec deck", [("arms forward", front), ("arms open", wide)], checks, REAR34, [("arms forward", 650), ("arms open", 700)], ex, frame_pts=fp)

# ---------------- machine lateral raise (pads on the upper arms) ----------------
def machine_lateral_raise():
    P0 = base_seated()[0][1]
    ex = dict(grip=FIST)
    def pose(el):
        t = [(4, lambda P, s=s: list((P["elbow" + s] - (P["shoulder" + s] + el(s))) * 100)) for s in "NF"] + \
            [(3, lambda P, s=s: (P.elbow(s) - 95) / 4) for s in "NF"] + \
            [(3, lambda P, s=s: (P["wrist" + s][1] - P["elbow" + s][1]) * 100) for s in "NF"] + \
            [(2, lambda P, s=s: (P["wrist" + s][2] - P["elbow" + s][2]) * 100) for s in "NF"] + \
            [(4, lambda P, s=s: (P["wrist" + s][0] - P["elbow" + s][0] - 0.15) * 100) for s in "NF"] + \
            wrist_lock() + grip_axis(Z) + [(2, lambda P: self_collision(P))]
        return rearm(P0, t, ex)
    down = pose(off(0.0, -0.22, 0.05))
    up = pose(off(0.0, -0.015, 0.225))
    def pads(P):
        out = []
        for s in "NF":
            e = P["elbow" + s]; sh = P["shoulder" + s]; d = unit(e - sh); out_ = (1 if s == "N" else -1) * Z
            n = unit(out_ - (out_ @ d) * d)
            c = e - 0.05 * d + 0.055 * n
            out.append(dict(c=c, ax=np.column_stack([d * 0.06, n * 0.015, np.cross(d, n) * 0.04]), color=PAD))
        return out
    PV = {s: np.array([P0["shoulder" + s][0] - 0.05, P0["shoulder" + s][1] + 0.03, P0["shoulder" + s][2] + (0.10 if s == "N" else -0.10)]) for s in "NF"}
    BM = [(np.array([-0.165, 0.62, 0.0]), PV[s], 0.016, FRAME) for s in "NF"]
    def rods(P):
        out = list(BM)
        for s in "NF":
            sh = P["shoulder" + s]; e = P["elbow" + s]; d = unit(e - sh); out_ = (1 if s == "N" else -1) * Z
            n = unit(out_ - (out_ @ d) * d)
            out.append((PV[s], e - 0.05 * d + 0.07 * n, 0.011, LEVER))
            c, ax = dumbbell(P, s)
            out.append((c - 0.045 * ax, c + 0.045 * ax, 0.012, GRIPC))
        return out
    side = lambda P, s: math.degrees(math.acos(max(-1, min(1, float(unit(P["elbow" + s] - P["shoulder" + s]) @ -Y)))))
    checks = [chk("LR1", "raised", "Upper arms lifted out to about shoulder height", lambda P: min(side(P, s) for s in "NF"), 72, 95),
              chk("LR2", "arms down", "Starts with the upper arms by the sides", lambda P: max(side(P, s) for s in "NF"), 0, 25),
              chk("LR3", "all", "Elbows bent about 90°", lambda P: max(abs(P.elbow(s) - 95) for s in "NF"), 0, 15),
              chk("LR4", "all", "Forearms point straight forward, hands in front of the body (never back behind it)",
                  lambda P: min(P["wrist" + s][0] - P["elbow" + s][0] for s in "NF"), 0.12, 0.2, " H"),
              chk("LR5", "all", "Forearms level, hands not dropping below or rising above the elbows", lambda P: max(abs(P["wrist" + s][1] - P["elbow" + s][1]) for s in "NF"), 0, 0.04, " H")] + seated_checks()
    ex = dict(ex, boxes=seat_props(P0), draw_boxes=pads, rods=rods)
    return spec("machine-lateral-raise", "Machine lateral raise", [("arms down", down), ("raised", up)], checks, FRONT34, [("arms down", 600), ("raised", 700)], ex)

# ---------------- machine row (chest supported) ----------------
def machine_row():
    P0 = base_seated()[0][1]
    ex = dict(grip=FIST)
    reach = rearm(P0, grips_at(off(0.36, -0.10, -0.01)) + grip_axis(Y) + wrist_lock() + [(3, lambda P, s=s: (P.elbow(s) - 172) / 4) for s in "NF"] +
                  [(2, lambda P: self_collision(P))], ex)
    pull = rearm(P0, grips_at(off(0.09, -0.15, 0.04)) + grip_axis(Y) + wrist_lock() +
                 [(2, lambda P, s=s: max(0.0, abs(float((P["elbow" + s] - P["shoulder" + s]) @ Z)) - 0.10) * 100) for s in "NF"] + [(2, lambda P: self_collision(P))], ex)
    piv = {s: (lambda s: (lambda P: np.array([P["shoulder" + s][0] + 0.45, P["shoulder" + s][1] + 0.25, (0.14 if s == "N" else -0.14)])))(s) for s in "NF"}
    checks = [chk("MR1", "reach", "Arms long toward the handles", lambda P: min(P.elbow("N"), P.elbow("F")), 160, 180),
              chk("MR2", "pull", "Elbows pulled back past the body", lambda P: max(P["elbow" + s][0] - P["shoulder" + s][0] for s in "NF"), -0.3, -0.05, " H"),
              chk("MR3", "pull", "Elbows close to the body", lambda P: max(abs(P["elbow" + s][2]) for s in "NF"), 0, 0.2, " H")] + seated_checks()
    cp = chest_pad_for(P0)
    ex, fp = with_frame(dict(ex, boxes=seat_props(P0, back=False, chest_pad=cp)), (0.52, 0.92, 0.0), piv, P0, 0.52,
                        extra=[(cp["c"] + np.array([0.02, 0, 0]), np.array([0.52, cp["c"][1], 0.0]), 0.016, FRAME)])
    return spec("machine-row", "Machine row", [("reach", reach), ("pull", pull)], checks, OBL, [("reach", 650), ("pull", 650)], ex, frame_pts=fp)

# ---------------- lat pulldown ----------------
def lat_pulldown():
    P0 = base_seated()[0][1]
    ex = dict(grip=FIST)
    sh = lambda P: (P["shoulderN"] + P["shoulderF"]) / 2
    up_T = lambda P: np.array([sh(P)[0] + 0.05, sh(P)[1] + 0.37, 0.0])
    chest_T = lambda P: np.array([P["chest"][0] + 0.045, sh(P)[1] - 0.035, 0.0])
    up = rearm(P0, bar_terms(up_T, 0.27, lambda P, s: P.ant_t()) + [(2, lambda P: self_collision(P))], ex)
    down = rearm(P0, bar_terms(chest_T, 0.27, lambda P, s: P.ant_t()) + [(2, lambda P: self_collision(P))] +
                 [(3, lambda P, s=s: (P["elbow" + s][1] - P["wrist" + s][1] + 0.15) * 100) for s in "NF"] +
                 [(1, lambda P, s=s: (P["elbow" + s][2] - P["wrist" + s][2]) * 50) for s in "NF"] +
                 [(2, lambda P, s=s: (P["elbow" + s][0] - P["wrist" + s][0] + 0.04) * 100) for s in "NF"], ex)
    PU = np.array([0.16, 1.28, 0.0])
    COLX = max(P0["toeN"][0], P0["toeF"][0]) + 0.20
    path = lambda P: [[bar_line(P)[0], PU]]
    thigh_pads = [dict(c=np.array([P0["kneeN"][0] - 0.06, P0["kneeN"][1] + 0.075, g * 0.10]), ax=np.diag([0.04, 0.035, 0.09]), color=PAD) for g in (1, -1)]
    head_gap = lambda P: min(float(np.linalg.norm(bar_line(P)[0] + t * Z - P["headC"])) - 0.064 for t in np.linspace(-0.1, 0.1, 9))
    def rods(P):
        c, ax = bar_line(P)
        # facing the machine: the weight-stack upright is in front, its top beam reaches back over the head to the pulley
        return [(c - 0.40 * ax, c + 0.40 * ax, 0.009, GRIPC)] + cable_rods(path(P), P) + \
               [(PU + np.array([-0.03, 0.035, 0]), np.array([COLX, 1.315, 0.0]), 0.02, FRAME),
                (PU + np.array([0, 0.012, 0]), np.array([COLX, 1.29, 0.0]), 0.004, "#1E1E1E"),
                (np.array([P0["kneeN"][0] - 0.06, P0["kneeN"][1] + 0.075, 0.0]), np.array([COLX, P0["kneeN"][1] + 0.075, 0.0]), 0.016, FRAME),
                (np.array([P0["kneeN"][0] - 0.06, P0["kneeN"][1] + 0.075, 0.19]), np.array([P0["kneeN"][0] - 0.06, P0["kneeN"][1] + 0.075, -0.19]), 0.012, FRAME)]
    checks = [chk("LP1", "arms up", "Starts with straight arms reaching up", lambda P: min(P.elbow("N"), P.elbow("F")), 155, 180),
              chk("LP2", "pulled down", "Bar pulled to the top of the chest", lambda P: float(np.linalg.norm(bar_line(P)[0] - chest_T(P))), 0, 0.03, " H"),
              chk("LP3", "pulled down", "Elbows down by the sides", lambda P: max(P["elbow" + s][1] - P["shoulder" + s][1] for s in "NF"), -0.3, -0.08, " H"),
              chk("LP4", "all", "Bar passes in front of the face, not into it", head_gap, 0.005, 1, " H"),
              chk("LP5", "all", "Wide grip", lambda P: float(np.linalg.norm(grips(P)[0] - grips(P)[1])) / SHOULDER_W, 1.7, 2.4, "x")] + seated_checks() + [cable_chk(path)]
    stack = dict(c=np.array([COLX + 0.02, 0.66, 0.0]), ax=np.diag([0.05, 0.66, 0.10]), color=FRAME)
    ex = dict(ex, boxes=seat_props(P0, back=False) + thigh_pads + [stack], rods=rods, ellipsoids=lambda P: [pulley_disc(PU)])
    return spec("lat-pulldown", "Lat pulldown", [("arms up", up), ("pulled down", down)], checks, OBL, [("arms up", 650), ("pulled down", 650)], ex, frame_pts=[PU + np.array([0, 0.05, 0]), np.array([COLX, 1.33, 0.0])])

# ---------------- assisted pull-up (kneeling on the assist pad) ----------------
def assisted_pull_up():
    base = cached("batch3", "pull-up")
    ex = dict(grip=FIST)
    UPPER = ["headC", "neck", "chest", "waist", "shoulderN", "shoulderF", "hipN", "hipF"]
    stills = []
    for n, P0 in base:
        t = keep(P0, UPPER, 20) + [(20, lambda P, s=s, g=dumbbell(P0, s)[0]: list((dumbbell(P, s)[0] - g) * 100)) for s in "NF"] + \
            [(4, lambda P, s=s, e=P0["elbow" + s]: list((P["elbow" + s] - e) * 100)) for s in "NF"] + \
            [(3, lambda P, s=s: (P.knee(s) - 90) / 4) for s in "NF"] + \
            [(3, lambda P, s=s: (P["knee" + s][0] - P["hip" + s][0]) * 100) for s in "NF"] + \
            [(2, lambda P, s=s: (P["ankle" + s][1] - P["knee" + s][1]) * 100) for s in "NF"] + \
            [(2, lambda P, s=s: (P["knee" + s][2] - (0.07 if s == "N" else -0.07)) * 100) for s in "NF"] + \
            [(1, lambda P, s=s: (deg_(P, "dorsi" + s) + 20) / 6) for s in "NF"] + wrist_lock()
        q = P0.q.copy()
        for s in "NF":
            q[PI["knee" + s]] = math.radians(90); q[PI["h_flex" + s]] = 0.0
        stills.append((n, solve(q, t, ex)))
    def pad(P):
        k = (P["kneeN"] + P["kneeF"]) / 2; a = (P["ankleN"] + P["ankleF"]) / 2
        c = (k + a) / 2 - np.array([0, 0.045, 0])
        return [dict(c=c, ax=np.diag([abs(k[0] - a[0]) / 2 + 0.05, 0.012, 0.13]), color=PAD),
                dict(c=np.array([c[0], (c[1] - 0.012) / 2, 0.0]), ax=np.diag([0.025, (c[1] - 0.012) / 2, 0.025]), color=FRAME)]
    wall, draw, bar = b3.bar_props()
    src = b3.EX["pull-up"]()
    checks = [c for c in src["checks"] if c["id"] != "H2" and "leg" not in c["text"].lower() and "feet" not in c["text"].lower() and "knee" not in c["text"].lower()] + [
        chk("AP3", "all", "Body hangs nearly straight under the bar (the pad takes the knees, so a little lean is fine)", lambda P: abs(P.com()[0] - b3.BX), 0, 0.06, " H"),
        chk("AP1", "all", "Knees on the assist pad, bent about 90°", lambda P: max(abs(P.knee(s) - 90) for s in "NF"), 0, 12),
        chk("AP2", "all", "Knees under the hips (body hangs straight)", lambda P: max(abs(P["knee" + s][0] - P["hip" + s][0]) for s in "NF"), 0, 0.04, " H"), wrist_chk(14)]
    posts = [dict(c=np.array([b3.BX, (b3.BY + 0.06) / 2, g * 0.44]), ax=np.diag([0.02, (b3.BY + 0.06) / 2, 0.02]), color=FRAME) for g in (1, -1)]
    feet = [dict(c=np.array([b3.BX, 0.01, g * 0.44]), ax=np.diag([0.30, 0.01, 0.03]), color=FRAME) for g in (1, -1)]
    # a free-standing assisted machine (uprights at the bar ends), no wall behind: the bent shins point back freely
    ex = dict(src["extras"], boxes=[], draw_boxes=lambda P: posts + feet + pad(P))
    return dict(src, slug="assisted-pull-up-machine", name="Assisted pull-up machine", stills=stills, checks=checks, extras=ex)

# ---------------- preacher curl ----------------
LOWER = ["hipN", "hipF", "kneeN", "kneeF", "ankleN", "ankleF", "heelN", "toeN", "heelF", "toeF"]

def non_arm_spheres(P):
    """Everything the preacher pad must not touch: torso, head, legs, feet (the upper arms rest on it, so they are left out)."""
    from model3d import LIMB_R, torso_points
    out = list(torso_spheres(P)) + [(c, 0.0) for c in torso_points(P, 10)] + [(P["headC"], 0.064)]
    for s in "NF":
        for key, a, b in (("th", "hip" + s, "knee" + s), ("sh", "knee" + s, "ankle" + s)):
            r0, r1 = LIMB_R[key]
            out += [(P[a] + f * (P[b] - P[a]), r0 + (r1 - r0) * f) for f in np.linspace(0, 1, 7)]
    return out

def preacher_curl():
    """Sitting at the preacher bench leaning a little forward, armpits at the top edge of the pad, the backs of the upper
    arms lying on the sloped pad. The pad sits in front of the chest (never inside it); only the forearms move."""
    from rig import box_pen
    from model3d import LIMB_R
    P0 = base_seated()[0][1]
    ex = dict(grip=FIST)
    LEAN = 24
    from model3d import torso_points
    seat_ok = [(4, lambda P: max(0.0, 0.243 - min(float(c[1]) for c in torso_points(P, 10))) * 100)]     # buttocks stay on top of the seat
    PL = rearm(P0, [(4, lambda P: (lean_fwd(P) - LEAN) / 2)] + flat_spine(3) + neutral_neck(3) + seat_ok + [(2, lambda P: self_collision(P))], ex,
               body=[k for k in LOWER if not k.startswith("hip")])
    a = math.radians(35)                                   # upper arms 35° below horizontal, reaching forward
    dirv = np.array([math.cos(a), -math.sin(a), 0.0])
    L = float(np.linalg.norm(P0["elbowN"] - P0["shoulderN"]))
    E_T = lambda P, s: P["shoulder" + s] + L * dirv + np.array([0, 0, -0.025 if s == "N" else 0.025])
    def pose(el):
        t = [(4, lambda P, s=s: list((P["elbow" + s] - E_T(P, s)) * 100)) for s in "NF"] + \
            [(3, lambda P, s=s: (P.elbow(s) - el) / 4) for s in "NF"] + \
            [(2, lambda P, s=s: (P["wrist" + s][2] - P["elbow" + s][2]) * 100) for s in "NF"] + \
            [(2, lambda P: (dumbbell(P, "N")[0][1] - dumbbell(P, "F")[0][1]) * 100), (2, lambda P: (dumbbell(P, "N")[0][0] - dumbbell(P, "F")[0][0]) * 100)] + \
            grip_axis(Z) + wrist_lock() + [(1, lambda P, s=s: aim(P, palm(P, s), unit(P["shoulder" + s] - P["wrist" + s])) / 10) for s in "NF"] + [(2, lambda P: self_collision(P))]
        return rearm(PL, t, ex)
    bottom, mid, top = pose(160), pose(105), pose(62)
    stills = [("bottom", bottom), ("middle", mid), ("top", top)]
    # the pad: its top face lies along the underside of the upper arms; it starts where it clears the chest
    S = (bottom["shoulderN"] + bottom["shoulderF"]) / 2
    E = (bottom["elbowN"] + bottom["elbowF"]) / 2
    d = unit(E - S); n = unit(Y - (Y @ d) * d)             # n: up off the pad face
    LA = float(np.linalg.norm(E - S))
    H = 0.024                                              # half thickness (about 8 cm of padding)
    def pad_at(t0):
        t1 = LA + 0.03
        r = (LIMB_R["ua"][0] + LIMB_R["ua"][1]) / 2
        c = S + (t0 + t1) / 2 * d - (r + H) * n
        return dict(c=c, ax=np.column_stack([d * (t1 - t0) / 2, n * H, Z * 0.15]), color=PAD)
    def pen(box):
        return max(box_pen(c, r, box) for _, P in stills for c, r in non_arm_spheres(P))
    t0 = next(t for t in np.linspace(0.0, LA - 0.03, 60) if pen(pad_at(t)) <= 0.0)
    PADB = pad_at(t0)
    low_end = PADB["c"] + d * ((LA + 0.03 - t0) / 2) - n * H
    COLX = max(max(P["kneeN"][0], P["toeN"][0], P["toeF"][0]) for _, P in stills) + 0.11
    post = dict(c=np.array([COLX, (low_end[1] - 0.04) / 2, 0.0]), ax=np.diag([0.028, (low_end[1] - 0.04) / 2, 0.045]), color=FRAME)
    base_plate = dict(c=np.array([COLX - 0.10, 0.012, 0.0]), ax=np.diag([0.16, 0.012, 0.16]), color=FRAME)
    strut = [(PADB["c"] - n * H, np.array([COLX, low_end[1] - 0.04, 0.0]), 0.016, FRAME)]
    def rods(P):
        c, ax = bar_line(P)
        return strut + [(c - 0.17 * ax, c + 0.17 * ax, 0.0085, GRIPC)]
    ua_pen = lambda P: max(box_pen(P["shoulder" + s] + f * (P["elbow" + s] - P["shoulder" + s]), LIMB_R["ua"][0] + (LIMB_R["ua"][1] - LIMB_R["ua"][0]) * f, PADB)
                           for s in "NF" for f in np.linspace(0.3, 1, 6))
    def ua_gap(P):     # how far the back of the upper arm sits off the pad face near the elbow
        out = 0.0
        for s in "NF":
            e = P["shoulder" + s] + 0.85 * (P["elbow" + s] - P["shoulder" + s])
            r = LIMB_R["ua"][0] + (LIMB_R["ua"][1] - LIMB_R["ua"][0]) * 0.85
            face = PADB["c"] + n * H
            out = max(out, float((e - face) @ n) - r)
        return out
    checks = [chk("PC1", "bottom", "Arms long at the bottom (not locked)", lambda P: min(P.elbow("N"), P.elbow("F")), 150, 172),
              chk("PC2", "top", "Elbows fully bent at the top (forearms about upright, not past it)", lambda P: max(P.elbow("N"), P.elbow("F")), 52, 72),
              chk("PC9", "all", "Bar stays clear of the face", lambda P: float(np.linalg.norm(bar_line(P)[0] - P["headC"])) - 0.064, 0.05, 1, " H"),
              chk("PC3", "all", "Upper arms stay still (elbows don't move)", lambda P: max(float(np.linalg.norm(P["elbow" + s] - E_T(P, s))) for s in "NF"), 0, 0.02, " H"),
              chk("PC4", "all", "Bar level in both hands", lambda P: abs(dumbbell(P, "N")[0][1] - dumbbell(P, "F")[0][1]), 0, 0.01, " H"),
              chk("PC5", "all", "Pad is in front of the body: chest, belly, legs and head all clear of it",
                  lambda P: max(box_pen(c, r, PADB) for c, r in non_arm_spheres(P)), 0, 0.004, " H"),
              chk("PC6", "all", "Upper arms lie on the pad, not sunk into it", ua_pen, 0, 0.008, " H"),
              chk("PC7", "all", "Upper arms rest on the pad, not floating above it", ua_gap, -0.01, 0.012, " H"),
              chk("PC8", "all", "Leaning a little forward onto the pad", lean_fwd, LEAN - 8, LEAN + 8),
              wrist_chk(), shrug_chk()]
    ex = dict(ex, boxes=seat_props(P0, back=False) + [post], draw_boxes=lambda P: [PADB], rods=rods)
    return spec("preacher-curl", "Preacher curl", stills, checks, SIDE34,
                [("bottom", 550), ("middle", 350), ("top", 600), ("middle", 350)], ex, frame_pts=[list(PADB["c"])])

EX = {
    "machine-chest-press": chest_press, "machine-shoulder-press": shoulder_press, "pec-deck": pec_deck,
    "reverse-pec-deck": reverse_pec_deck, "machine-lateral-raise": machine_lateral_raise, "machine-row": machine_row,
    "lat-pulldown": lat_pulldown, "assisted-pull-up-machine": assisted_pull_up, "preacher-curl": preacher_curl,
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
        print(f"{slug:26} {len(rows)-len(bad):3}/{len(rows)}  {time.time()-t:6.1f}s  " + "; ".join(f'{b["id"]}@{b["still"]} {b["text"][:30]}={b["value"]:.3g}' for b in bad), flush=True)
        json.dump(dict(slug=slug, name=sp["name"], rows=rows, files=files), open(os.path.join(OUT, slug, "result.json"), "w"), default=float)
