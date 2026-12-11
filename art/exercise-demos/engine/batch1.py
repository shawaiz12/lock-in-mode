"""Batch 1: bodyweight home moves (side view). Each exercise = key-pose specs + form-card checks.

A spec solves its stills in order; contacts listed in `pins` are carried from the first still
that sets them, so hands and feet can't slide between stills.
"""
import math
import numpy as np
from model import norm180, solve, on_y, on_x, at, target, between, com_over, SIDES, Z_SHOULDER, ang3
from draw import chair, wall, block, Box, COL

def lerp_x(a, b, t=0.5):
    """Blend two poses' parameters; angles take the short way round."""
    from model import norm180, ANGLES
    return {k: (a[k] + norm180(b[k] - a[k]) * t) if k in ANGLES else (a[k] + (b[k] - a[k]) * t) for k in a}

H180 = lambda P: P.x["aH"] - P.x["aT"]                  # head vs torso (0 = neutral)

def head_neutral(w=1.0):
    return (w, lambda P: H180(P) / 4)

def feet_flat(s, y=0.0):
    return [(1, on_y("heel" + s, y)), (1, on_y("toe" + s, y))]

def keep(P, names, w=1):
    return [(w, at(n, P.p(n).copy())) for n in names]

def from_vert(P, key):
    return P.seg_from_vertical(key)

def foot_span(P, s):
    return P.p("heel" + s)[0], P.p("toe" + s)[0]

def com_mid(P, s, lo=1 / 3, hi=2 / 3):
    h, t = foot_span(P, s)
    return com_over(h + lo * (t - h), h + hi * (t - h))

def chk(cid, still, text, fn, lo, hi, unit="°"):
    if lo == 0 and unit == " H" and hi <= 0.01:      # contact checks: distance to the surface either way
        f0 = fn
        fn = lambda P, f0=f0: abs(f0(P))
    return dict(id=cid, still=still, text=text, fn=fn, lo=lo, hi=hi, unit=unit)

def rects(props):
    return [r for pr in props for r in pr.rects()]

STAND = dict(px=0, py=0.53, aL=90, aT=90, aH=90, thN=-90, shN=-90, foN=0, uaN=-90, faN=-88, haN=-88,
             thF=-90, shF=-90, foF=0, uaF=-90, faF=-88, haF=-88)
ARMS_FWD = dict(uaN=0, faN=0, haN=0, uaF=0, faF=0, haF=0)

def stand_terms():
    return feet_flat("N") + feet_flat("F") + [(1, target(lambda P: P.knee("N"), 178)), (1, target(lambda P: P.knee("F"), 178)),
                                              (1, target(lambda P: P.hip("N"), 178)), head_neutral()]

# ======================= horizontal push (head to the right) =======================
def push_family(slug, name, pivot="toes", hand_h=0.0, feet_h=0.0, grip="normal", wall_x=None):
    zW = {"N": 0.07 if grip == "close" else 0.15, "F": 0.07 if grip == "close" else 0.15}
    props = []
    if hand_h:
        props = block(0.58, 0.95, hand_h)
    if feet_h:
        props = block(-0.35, -0.02, feet_h)
    if wall_x is not None:
        props = wall(wall_x)
    R = rects(props)
    th0 = 17 if not (hand_h or feet_h or wall_x) else (32 if hand_h else (0 if feet_h else 68))
    if pivot == "knees":
        th0 = 26
    init = dict(px=0, py=0.3, aL=th0, aT=th0, aH=th0, thN=180 + th0, shN=180 + th0, foN=-90 + th0 - 0,
                thF=180 + th0, shF=180 + th0, foF=-90 + th0, uaN=-90, faN=-90, haN=0, uaF=-90, faF=-90, haF=0,
                zEN=0.13, zEF=0.13)
    if wall_x is not None:
        init.update(foN=0, foF=0, uaN=0, faN=0, haN=90, uaF=0, faF=0, haF=90, py=0.5)
    if pivot == "knees":
        init.update(shN=160, shF=160, foN=-110, foF=-110)
    line_end = "kneeN" if pivot == "knees" else "ankleN"
    body = [(2, target(lambda P: P.body_line(line_end, "pelvis", "shoulder"), 180)), head_neutral()]
    if pivot in ("toes", "feet"):
        body += [(1, target(lambda P: P.knee("N"), 180)), (1, target(lambda P: P.knee("F"), 180)),
                 (1, lambda P: (P.x["thF"] - P.x["thN"]) / 3)]                  # legs side by side
    if pivot == "toes" and wall_x is None:
        base = [(1, on_y("toetipN", feet_h)), (1, on_y("toetipF", feet_h))]
        if feet_h:
            base += [(1, on_x("toetipN", -0.07)), (1, on_x("toetipF", -0.07))]
        feet_pins = ["toetipN", "toetipF"]
    elif pivot == "knees":
        base = [(1, on_y("kneecapN", 0)), (1, on_y("kneecapF", 0)), (1, on_y("toetipN", 0)), (1, on_y("toetipF", 0))]
        feet_pins = ["kneecapN", "kneecapF", "toetipN", "toetipF"]
    else:
        base = feet_flat("N") + feet_flat("F")
        feet_pins = ["heelN", "toeN", "heelF", "toeF"]
    if wall_x is not None:
        hands = [(1, on_x("ankleN", wall_x - 0.434)), (2, lambda P: (P.J["ankleF"][0] - P.J["ankleN"][0]) * 100),   # feet side by side
                 (2, lambda P: (P.x["thF"] - P.x["thN"]) / 3), (2, lambda P: (P.x["shF"] - P.x["shN"]) / 3),
                 (1, on_x("wristN", wall_x - 0.016)), (1, on_x("wristF", wall_x - 0.016)),
                 (1, lambda P: (P.p("wristN")[1] - P.p("chest")[1]) * 100), (1, lambda P: (P.p("wristF")[1] - P.p("chest")[1]) * 100)]
    else:
        under = "chest" if grip == "close" else "shoulder"
        hands = [(1, on_y("wristN", hand_h + 0.017)), (1, on_y("wristF", hand_h + 0.017)),
                 (1, lambda P: (P.p("wristN")[0] - (P.p("chest") if under == "chest" else P.J["shoulder"])[0]) * 100),
                 (1, lambda P: (P.p("wristF")[0] - P.p("wristN")[0]) * 100)]
        if hand_h:
            hands += [(1, on_x("wristN", 0.64))]
    fixed = ("haN", "haF")
    ew = 3 if wall_x is not None else 1
    top = solve(init, base + hands + body + [(2, lambda P: P.x["sc"] * 100), (ew, target(lambda P: P.elbow("N"), 172)), (ew, target(lambda P: P.elbow("F"), 172))],
                fixed=fixed, zW=zW, rects=R)
    pins = keep(top, ["wristN", "wristF"] + feet_pins, w=3)
    ank = {s_: top.flex()["ankle" + s_] for s_ in SIDES}
    if wall_x is None:                      # on the toes or knees the foot stays rigid; flat feet (wall) must flex
        pins += [(2, between(lambda P, s_=s_: P.flex()["ankle" + s_] - ank[s_], -6, 6)) for s_ in SIDES]
    bot_init = dict(top.x)
    if wall_x is None:
        bot_init.update(uaN=180, faN=-60, uaF=180, faF=-60, zEN=0.2, zEF=0.2)
    else:
        bot_init.update(aL=62, aT=62, aH=62, thN=242, shN=242, thF=242, shF=242, uaN=-150, faN=-5, uaF=-150, faF=-5, zEN=0.22, zEF=0.22)
    tuck = 18 if grip == "close" else 45
    if wall_x is None:
        if hand_h:      # incline: chest comes to the edge of the support
            def depth_fn(P, x0=0.58, x1=0.95, h=hand_h):     # distance from the chest to the nearest point of the support
                c = P.p("chest")
                q = np.array([min(max(c[0], x0), x1), min(c[1], h)])
                return float(np.linalg.norm(c - q))
            dlo, dhi, dtext = 0.03, 0.07, "Chest a fist from the support"
        elif feet_h:    # decline: the face reaches the floor first
            depth_fn, dlo, dhi, dtext = (lambda P: P.p("nose")[1]), 0.02, 0.06, "Face just above the floor"
        else:
            depth_fn, dlo, dhi, dtext = (lambda P: P.p("chest")[1]), 0.03, 0.07, "Chest a fist from the floor"
        depth = (2, between(depth_fn, dlo + 0.01, dhi - 0.005))
        arm_bend = (0.3 if hand_h else 1, target(lambda P: P.elbow("N"), 58))
    else:
        depth = (2, between(lambda P: wall_x - P.p("nose")[0], 0.03, 0.05))
        arm_bend = (0, lambda P: 0.0)
    arm = [(1, target(lambda P: P.tuck("N"), tuck)), (1, target(lambda P: P.tuck("F"), tuck))]
    if wall_x is not None:                  # elbows up in the air, forearms level with the floor
        fore_level = lambda P, s_: math.degrees(math.atan2(abs(P.J["wrist" + s_][1] - P.J["elbow" + s_][1]), abs(P.J["wrist" + s_][0] - P.J["elbow" + s_][0]) + 1e-9))
        lift = lambda P, s_: math.degrees(math.atan2(abs(P.J["elbow" + s_][0] - P.J["shoulder"][0]), P.J["shoulder"][1] - P.J["elbow" + s_][1]))
        arm += [(2, between(lambda P: P.J["elbowN"][1] - P.p("chest")[1], -0.05, 0.2)), (2, between(lambda P: P.J["elbowF"][1] - P.p("chest")[1], -0.05, 0.2)),
]
    if wall_x is None:
        arm += [(0.5, lambda P: (P.J["elbowN"][1] - P.J["shoulder"][1]) * 30)]
    squeeze = [(2, lambda P: (P.x["sc"] - (0.02 if wall_x is None else 0.0)) * 100)]   # floor value calibrated from the push-up photo
    if wall_x is None and not hand_h:
        bottom = solve(bot_init, pins + body + arm + squeeze + [depth, arm_bend], fixed=fixed, zW=zW, rects=R)
    elif hand_h:                            # incline: lower toward the support's edge in steps
        cur = dict(top.x)
        d0 = depth_fn(top)
        for t in np.linspace(0.15, 1.0, 7):
            g = d0 + (0.05 - d0) * t
            cur = solve(cur, pins + body + arm + [(2, lambda P, g=g: (depth_fn(P) - g) * 100), (2, lambda P, t=t: (P.x["sc"] - 0.02 * t) * 100)], fixed=fixed, zW=zW, rects=R).x
        bottom = solve(cur, pins + body + arm + squeeze + [depth, arm_bend], fixed=fixed, zW=zW, rects=R)
    else:                                   # walk toward the wall in small steps so the solver can't jump to a folded arm
        g0 = wall_x - top.p("nose")[0]
        cur = dict(top.x)
        for t in np.linspace(0.15, 1.0, 7):
            g = g0 + (0.04 - g0) * t
            cur = solve(cur, pins + body + arm + squeeze + [(2, lambda P, g=g: (wall_x - P.p("nose")[0] - g) * 100)], fixed=fixed, zW=zW, rects=R).x
        bottom = solve(cur, pins + body + arm + squeeze + [depth], fixed=fixed, zW=zW, rects=R)
    chest_top = top.p("chest")[1] if wall_x is None else top.p("nose")[0]
    chest_bot = bottom.p("chest")[1] if wall_x is None else bottom.p("nose")[0]
    mid_init = lerp_x(top.x, bottom.x)
    mid_depth = (2, on_y("chest", (chest_top + chest_bot) / 2)) if wall_x is None else (2, on_x("nose", (chest_top + chest_bot) / 2))
    middle = solve(mid_init, pins + body + arm + [(2, lambda P: (P.x["sc"] - 0.01) * 100), mid_depth], fixed=fixed, zW=zW, rects=R)
    le = line_end
    checks = [
        chk("P1", "top", "Arms straight", lambda P: P.elbow("N"), 165, 180),
        chk("P3", "all", "Body straight line", lambda P: P.body_line(le, "pelvis", "shoulder"), 168, 180),
        chk("P4", "all", "Head neutral", lambda P: abs(H180(P)), 0, 15),
        chk("P12", "all", "Foot keeps its angle to the shin (vs top)", lambda P: max(abs(P.flex()["ankle" + s_] - ank[s_]) for s_ in SIDES), 0, 8 if wall_x is None else 60),
        chk("P7", "bottom", "Elbows well bent", lambda P: P.elbow("N"), 50, 80),
        chk("P8", "bottom", "Elbow tuck from body", lambda P: P.tuck("N"), 5 if grip == "close" else 30, 30 if grip == "close" else 50),
    ]
    if wall_x is None:
        checks += [chk("P6", "bottom", dtext, depth_fn, dlo, dhi, " H")]
        if grip == "close":
            checks += [chk("P2c", "top", "Hands under the chest (gap)", lambda P: abs(P.p("wristN")[0] - P.p("chest")[0]), 0, 0.03, " H")]
        else:
            checks += [chk("P2", "top", "Hands under shoulders (gap)", lambda P: abs(P.p("wristN")[0] - P.J["shoulder"][0]), 0, 0.02, " H")]
    else:
        checks += [chk("W1", "top", "Hands at chest height (gap)", lambda P: abs(P.p("wristN")[1] - P.p("chest")[1]), 0, 0.03, " H"),
                   chk("W5", "bottom", "Elbow no lower than the lower chest", lambda P: P.J["elbowN"][1] - P.p("chest")[1], -0.06, 0.3, " H"),
                   chk("W2", "bottom", "Face just short of the wall", lambda P: wall_x - P.p("nose")[0], 0.02, 0.06, " H"),
                   chk("W3", "all", "Heels down", lambda P: P.p("heelN")[1], 0, 0.006, " H")]
    def hand_gap(P):
        """Gap between the drawn hand and what it pushes on (floor, box top or wall)."""
        import draw
        pts = draw.Canvas(P, props).palm_pts("N")
        if wall_x is not None:
            return wall_x - max(p[0] for p in pts)
        return min(p[1] for p in pts) - hand_h
    checks += [chk("P12", "all", "Hands flat on the support (gap between hand and surface)", hand_gap, -0.004, 0.004, " H")]
    if pivot == "knees":
        checks += [chk("K1", "all", "Knees on the floor", lambda P: P.p("kneecapN")[1], 0, 0.006, " H")]
    return dict(slug=slug, name=name, stills=[("top", top), ("middle", middle), ("bottom", bottom)], props=props,
                pins=["wristN", "wristF"] + feet_pins, checks=checks,
                loop=[("top", 600), ("middle", 300), ("bottom", 600), ("middle", 300)])

# ======================= squat =======================
def squat_family(slug, name, kind="bodyweight"):
    props = []
    stand = solve(STAND, stand_terms())
    hx, tx = foot_span(stand, "N")
    if kind == "chair":
        props = chair(hx - 0.04, facing=1)
    R = rects(props)
    pins = keep(stand, ["heelN", "toeN", "heelF", "toeF"])
    b_init = dict(stand.x, py=0.30, aL=52, aT=52, aH=60, thN=-8, shN=-112, thF=-8, shF=-112, **ARMS_FWD)
    common = pins + [(1, com_mid(stand, "N")), (1, lambda P: (P.x["uaN"] - 0) / 10), (1, lambda P: (P.x["faN"] - P.x["uaN"]) / 10),
                     (1, lambda P: (P.x["uaF"] - P.x["uaN"]) / 10), (1, lambda P: (P.x["faF"] - P.x["faN"]) / 10),
                     (1, lambda P: (H180(P) - 8) / 4), (1, lambda P: (P.x["thF"] - P.x["thN"]) / 5), (1, lambda P: (P.x["shF"] - P.x["shN"]) / 5)]
    if kind == "chair":
        bottom = solve(b_init, common + [(2, on_y("glute" + "N", 0.262)), (1, target(lambda P: from_vert(P, "aT") - from_vert(P, "shN"), 8))], rects=R)
    else:
        bottom = solve(b_init, common + [(2, lambda P: (P.J["pelvis"][1] - P.J["kneeN"][1] + 0.01) * 100),
                                         (1, target(lambda P: from_vert(P, "aT") - from_vert(P, "shN"), 5))], rects=R)
    py_mid = (stand.J["pelvis"][1] + bottom.J["pelvis"][1]) / 2
    m_init = lerp_x(stand.x, bottom.x)
    middle = solve(m_init, common + [(2, lambda P: (P.J["pelvis"][1] - py_mid) * 100),
                                     (1, target(lambda P: from_vert(P, "aT") - from_vert(P, "shN"), 5))], rects=R)
    checks = [
        chk("S1", "stand", "Fully upright (knee)", lambda P: P.knee("N"), 172, 180),
        chk("S1", "stand", "Fully upright (hip)", lambda P: P.hip("N"), 172, 180),
        chk("S5", "bottom", "Torso lean matches shin lean", lambda P: from_vert(P, "aT") - from_vert(P, "shN"), -10, 15),
        chk("S7", "all", "Balanced over mid-foot (COM)", lambda P: (P.com()[0] - hx) / (tx - hx), 0.25, 0.75, " of foot"),
        chk("S8", "bottom", "Hips behind the ankles", lambda P: P.J["ankleN"][0] - P.J["pelvis"][0], 0.0, 0.5, " H"),
        chk("S8", "bottom", "Knees no more than 0.06 H past the toes", lambda P: P.J["kneeN"][0] - P.p("toeN")[0], -0.3, 0.06, " H"),
        chk("S9", "bottom", "Arms reach forward", lambda P: P.p("wristN")[0] - P.J["shoulder"][0], 0.05, 1, " H"),
    ]
    if kind == "chair":
        checks += [chk("C1", "bottom", "Sitting lightly on the seat (glute height)", lambda P: P.p("gluteN")[1] - 0.26, -0.006, 0.012, " H")]
    else:
        checks += [chk("S4", "bottom", "Depth: hip at or below the knee", lambda P: P.J["pelvis"][1] - P.J["kneeN"][1], -0.2, 0.02, " H")]
    loops = {"bodyweight": [("stand", 600), ("middle", 300), ("bottom", 600), ("middle", 300)],
             "chair": [("stand", 600), ("middle", 300), ("bottom", 700), ("middle", 300)],
             "tempo": [("stand", 600), ("middle", 1500), ("bottom", 1000), ("middle", 300)],
             "onehalf": [("stand", 600), ("middle", 300), ("bottom", 500), ("middle", 400), ("bottom", 500), ("middle", 300)]}
    return dict(slug=slug, name=name, stills=[("stand", stand), ("middle", middle), ("bottom", bottom)], props=props,
                pins=["heelN", "toeN", "heelF", "toeF"], checks=checks, loop=loops[kind])

def pistol_family(slug, name, to_chair=False):
    st_init = dict(STAND, thF=-60, shF=-60, foF=30, **ARMS_FWD)
    free = [(1, target(lambda P: P.knee("F"), 176))]
    stand = solve(st_init, feet_flat("N") + free + [(1, target(lambda P: P.knee("N"), 178)), (1, target(lambda P: P.hip("N"), 178)),
                                                    head_neutral(), (1, com_mid(None, "N") if False else (lambda P: 0)),
                                                    (1, target(lambda P: P.hip("F"), 145)), (1, lambda P: (P.x["uaN"]) / 10),
                                                    (1, lambda P: (P.x["faN"] - P.x["uaN"]) / 10)])
    hx, tx = foot_span(stand, "N")
    stand = solve(stand.x, feet_flat("N") + free + [(1, target(lambda P: P.knee("N"), 178)), (1, target(lambda P: P.hip("N"), 178)),
                                                    head_neutral(), (2, com_over(hx + 0.3 * (tx - hx), hx + 0.7 * (tx - hx))),
                                                    (1, target(lambda P: P.hip("F"), 145)), (1, lambda P: (P.x["uaN"]) / 10),
                                                    (1, lambda P: (P.x["faN"] - P.x["uaN"]) / 10)])
    props = chair(hx - 0.04, facing=1) if to_chair else []
    R = rects(props)
    pins = keep(stand, ["heelN", "toeN"])
    b_init = dict(stand.x, py=0.25, aL=45, aT=45, aH=55, thN=-5, shN=-122, thF=10, shF=10, foF=100)
    common = pins + free + [(2, com_over(hx + 0.25 * (tx - hx), hx + 0.75 * (tx - hx))), (1, lambda P: (P.x["uaN"]) / 10),
                            (1, lambda P: (P.x["faN"] - P.x["uaN"]) / 10), (1, lambda P: (P.x["uaF"] - P.x["uaN"]) / 10),
                            (1, lambda P: (P.x["faF"] - P.x["faN"]) / 10), (1, lambda P: (H180(P) - 8) / 4),
                            (2, between(lambda P: P.p("heelF")[1], 0.025, 0.08))]
    if to_chair:
        bottom = solve(b_init, common + [(2, on_y("gluteN", 0.262))], rects=R)
    else:
        bottom = solve(b_init, common + [(2, lambda P: (P.J["pelvis"][1] - P.J["kneeN"][1] + 0.02) * 100)], rects=R)
    py_mid = (stand.J["pelvis"][1] + bottom.J["pelvis"][1]) / 2
    m_init = lerp_x(stand.x, bottom.x)
    middle = solve(m_init, common[:-1] + [(2, lambda P: (P.J["pelvis"][1] - py_mid) * 100),
                                          (2, between(lambda P: P.p("heelF")[1], 0.04, 0.3))], rects=R)
    checks = [
        chk("Q1", "all", "Free leg straight", lambda P: P.knee("F"), 165, 180),
        chk("Q2", "middle", "Free foot off the floor", lambda P: P.p("heelF")[1], 0.02, 1, " H"),
        chk("Q2", "bottom", "Free foot off the floor", lambda P: P.p("heelF")[1], 0.02, 1, " H"),
        chk("Q3", "all", "Balanced over the standing foot (COM)", lambda P: (P.com()[0] - hx) / (tx - hx), 0.2, 0.8, " of foot"),
        chk("Q4", "stand", "Standing leg straight", lambda P: P.knee("N"), 170, 180),
        chk("S9", "bottom", "Arms reach forward", lambda P: P.p("wristN")[0] - P.J["shoulder"][0], 0.05, 1, " H"),
    ]
    if to_chair:
        checks += [chk("C1", "bottom", "Sitting lightly on the seat (glute height)", lambda P: P.p("gluteN")[1] - 0.26, -0.006, 0.012, " H")]
    else:
        checks += [chk("Q5", "bottom", "Depth: hip at or below the knee", lambda P: P.J["pelvis"][1] - P.J["kneeN"][1], -0.3, 0.0, " H")]
    return dict(slug=slug, name=name, stills=[("stand", stand), ("middle", middle), ("bottom", bottom)], props=props,
                pins=["heelN", "toeN"], checks=checks, loop=[("stand", 600), ("middle", 400), ("bottom", 600), ("middle", 400)])

# ======================= single leg (near = front leg) =======================
SPLIT_TOP = dict(STAND, thN=-78, shN=-96, thF=-104, shF=-108, foF=-42)

def split_family(slug, name, kind="split"):
    props, R = [], []
    torso_up = [(1, lambda P: from_vert(P, "aT") / 8), head_neutral(), (1, lambda P: (P.x["uaN"] + 90) / 10), (1, lambda P: (P.x["faN"] + 88) / 10),
                (1, lambda P: (P.x["uaF"] + 90) / 10), (1, lambda P: (P.x["faF"] + 88) / 10)]
    if kind == "supported":
        torso_up = torso_up[:4]
    stride_terms = [(1, lambda P: (P.J["ankleN"][0] - P.J["ankleF"][0] - 0.40) * 100)]
    bot_terms = lambda hx, tx: [(2, on_y("kneecapF", 0.045)), (1, target(lambda P: P.knee("N"), 92)),
                                (1, com_over(hx - 0.25, tx))]
    if kind in ("split", "supported", "walking"):
        top = solve(SPLIT_TOP, feet_flat("N") + [(1, on_y("footlowF", 0)), (2, between(lambda P: P.p("heelF")[1], 0.04, 0.1)),
                                                 (1, target(lambda P: P.knee("N"), 170)), (1, target(lambda P: P.knee("F"), 165))] + stride_terms + torso_up)
        hx, tx = foot_span(top, "N")
        if kind == "supported":
            props = chair(top.J["pelvis"][0] - 0.12, facing=-1)
            props = [Box(b.x0, b.x1, b.y0, b.y1, fill=b.fill, behind=True, legs=b.legs, solid=False) for b in props]
            R = []                       # the chair stands beside him (behind, in depth): no collisions
            hold = [(2, at("wristF", (props[1].x0 + 0.015, props[1].y1 + 0.03)))]
            top = solve(top.x, feet_flat("N") + [(1, on_y("footlowF", 0)), (2, between(lambda P: P.p("heelF")[1], 0.04, 0.1)),
                                                 (1, target(lambda P: P.knee("N"), 170)), (1, target(lambda P: P.knee("F"), 165))] + stride_terms + torso_up + hold)
        pins = keep(top, ["heelN", "toeN", "footlowF"]) + ([(2, at("wristF", top.p("wristF").copy()))] if kind == "supported" else [])
        b_init = dict(top.x, py=0.31, thN=-8, shN=-98, thF=-98, shF=165, foF=-55)
        bottom = solve(b_init, pins + bot_terms(hx, tx) + torso_up)
        m_init = lerp_x(top.x, bottom.x)
        pm = (top.J["pelvis"][1] + bottom.J["pelvis"][1]) / 2
        middle = solve(m_init, pins + [(2, lambda P: (P.J["pelvis"][1] - pm) * 100), (1, com_over(hx - 0.25, tx))] + torso_up)
        stills = [("top", top), ("middle", middle), ("bottom", bottom)]
        pinlist = ["heelN", "toeN", "footlowF"]
        loop = [("top", 600), ("middle", 300), ("bottom", 600), ("middle", 300)]
        if kind == "walking":
            stand = solve(dict(STAND), feet_flat("F") + [(1, target(lambda P: P.knee("N"), 178)), (1, target(lambda P: P.knee("F"), 178)), head_neutral(),
                                                         (1, at("footlowF", top.p("footlowF") + np.array([0.155, 0]))), (1, on_y("heelN", 0)), (1, on_y("toeN", 0))])
            stills = [("stand", stand), ("step", middle), ("bottom", bottom)]
            pinlist = []
            loop = [("stand", 600), ("step", 350), ("bottom", 600), ("step", 350)]
    elif kind == "reverse":
        stand = solve(STAND, stand_terms())
        hx, tx = foot_span(stand, "N")
        pins = keep(stand, ["heelN", "toeN"])
        b_init = dict(stand.x, py=0.31, thN=-8, shN=-98, thF=-98, shF=165, foF=-55)
        bottom = solve(b_init, pins + bot_terms(hx, tx) + [(1, on_y("footlowF", 0)), (1, between(lambda P: P.p("heelF")[1], 0.03, 0.12))] + torso_up)
        backpin = keep(bottom, ["footlowF"])
        m_init = lerp_x(stand.x, bottom.x)
        pm = (stand.J["pelvis"][1] + bottom.J["pelvis"][1]) * 0.5
        middle = solve(m_init, pins + backpin + [(2, lambda P: (P.J["pelvis"][1] - (stand.J["pelvis"][1] * 0.7 + bottom.J["pelvis"][1] * 0.3)) * 100),
                                                 (1, com_over(hx - 0.2, tx))] + torso_up)
        stills = [("stand", stand), ("step back", middle), ("bottom", bottom)]
        pinlist = ["heelN", "toeN"]
        loop = [("stand", 600), ("step back", 350), ("bottom", 600), ("step back", 350)]
    elif kind == "bulgarian":
        top0 = solve(dict(SPLIT_TOP, thF=-110, shF=170, foF=175), feet_flat("N") + [(1, target(lambda P: P.knee("N"), 168)),
                                                                                  (1, lambda P: (P.J["ankleN"][0] - P.p("instepF")[0] - 0.62) * 100),
                                                                                  (1, on_y("instepF", 0.268))] + torso_up)
        cx = top0.p("instepF")[0]
        props = chair(cx + 0.06, facing=1)
        R = rects(props)
        top = solve(top0.x, feet_flat("N") + [(1, target(lambda P: P.knee("N"), 168)), (1, at("instepF", (cx, 0.268)))] + torso_up, rects=R)
        hx, tx = foot_span(top, "N")
        pins = keep(top, ["heelN", "toeN", "instepF"])
        lean = [(1, lambda P: (from_vert(P, "aT") - 12) / 8), head_neutral()] + torso_up[2:]
        b_init = dict(top.x, py=0.33, thN=-8, shN=-98, thF=-100, shF=150)
        bottom = solve(b_init, pins + [(1, target(lambda P: P.knee("N"), 92)), (1, com_over(hx - 0.05, tx + 0.02)),
                                       (1, between(lambda P: P.p("kneecapF")[1], 0.06, 0.2))] + lean, rects=R)
        m_init = lerp_x(top.x, bottom.x)
        pm = (top.J["pelvis"][1] + bottom.J["pelvis"][1]) / 2
        middle = solve(m_init, pins + [(2, lambda P: (P.J["pelvis"][1] - pm) * 100), (1, com_over(hx - 0.05, tx + 0.02))] + lean, rects=R)
        stills = [("top", top), ("middle", middle), ("bottom", bottom)]
        pinlist = ["heelN", "toeN", "instepF"]
        loop = [("top", 600), ("middle", 300), ("bottom", 600), ("middle", 300)]
    first = stills[0][0]
    checks = [
        chk("L0", first, "Starts tall (front knee nearly straight)", lambda P: P.knee("N"), 155, 180),
        chk("L1", "bottom", "Front knee about 90°", lambda P: P.knee("N"), 80, 105),
        chk("L3", "all", "Front heel down", lambda P: P.p("heelN")[1], 0, 0.006, " H"),
        chk("L5", "bottom", "Front knee not far past the toes", lambda P: P.J["kneeN"][0] - P.p("toeN")[0], -0.3, 0.05, " H"),
    ]
    if kind == "bulgarian":
        checks += [chk("L2b", "bottom", "Back knee clear of the floor", lambda P: P.p("kneecapF")[1], 0.04, 0.25, " H"),
                   chk("L4b", "all", "Torso lean (from vertical)", lambda P: from_vert(P, "aT"), 0, 30)]
    else:
        checks += [chk("L2", "bottom", "Back knee just above the floor", lambda P: P.p("kneecapF")[1], 0.02, 0.08, " H"),
                   chk("L4", "all", "Torso upright (from vertical)", lambda P: from_vert(P, "aT"), 0, 15)]
    return dict(slug=slug, name=name, stills=stills, props=props, pins=pinlist, checks=checks, loop=loop)

def step_up():
    STEP_H = 0.10
    props = block(0.02, 0.36, STEP_H)
    R = rects(props)
    up = [(1, lambda P: from_vert(P, "aT") / 6 if from_vert(P, "aT") > 20 else 0), head_neutral(),
          (1, lambda P: (P.x["uaN"] + 90) / 10), (1, lambda P: (P.x["faN"] + 85) / 10), (1, lambda P: (P.x["uaF"] + 90) / 10), (1, lambda P: (P.x["faF"] + 85) / 10)]
    s_init = dict(STAND, px=-0.08, py=0.5, thN=-60, shN=-110, aL=80, aT=80, aH=85)
    start = solve(dict(s_init, thF=-100, shF=-100), feet_flat("N", STEP_H) + feet_flat("F") + [(1, on_x("heelN", 0.08)), (3, between(lambda P: P.p("toeF")[0], -0.6, -0.02)), (1, target(lambda P: P.knee("F"), 172)),
                                                                     (1, lambda P: (P.com()[0] - (P.p("toeF")[0] + P.p("heelN")[0]) / 2) * 50)] + up, rects=R)
    pins = keep(start, ["heelN", "toeN"])
    hx, tx = foot_span(start, "N")
    top = solve(dict(STAND, px=hx + 0.03, py=0.63), pins + feet_flat("F", STEP_H) + [(1, target(lambda P: P.knee("N"), 178)), (1, target(lambda P: P.knee("F"), 178)),
                                                                                       (1, target(lambda P: P.hip("N"), 178)), (1, com_over(hx + 0.04, tx - 0.04))] + up, rects=R)
    m_init = lerp_x(start.x, top.x)
    middle = solve(m_init, pins + [(1, target(lambda P: P.knee("N"), 145)), (2, on_y("toeF", 0.03)), (2, com_over(hx + 0.25 * (tx - hx), tx - 0.02))] + up, rects=R)
    checks = [chk("U1", "start", "Whole front foot on the step", lambda P: max(abs(P.p("heelN")[1] - STEP_H), abs(P.p("toeN")[1] - STEP_H)), 0, 0.006, " H"),
              chk("U2", "top", "Standing tall on the step (knee)", lambda P: P.knee("N"), 170, 180),
              chk("U3", "all", "Torso upright (from vertical)", lambda P: from_vert(P, "aT"), 0, 20),
              chk("U4", "middle", "Balanced over the step foot (COM)", lambda P: (P.com()[0] - hx) / (tx - hx), 0.1, 1.0, " of foot")]
    return dict(slug="step-up", name="Step-up", stills=[("start", start), ("middle", middle), ("top", top)], props=props,
                pins=["heelN", "toeN"], checks=checks, loop=[("start", 600), ("middle", 350), ("top", 600), ("middle", 350)])

# ======================= lying on the back (head to the left) =======================
LIE = dict(px=0.0, py=0.075, aL=180, aT=180, aH=180, thN=45, shN=-50, foN=0, thF=45, shF=-50, foF=0,
           uaN=0, faN=0, haN=0, uaF=0, faF=0, haF=0)

def back_flat():
    return [(2, on_y("sacrum", 0)), (2, on_y("backlow", 0)), (1, on_y("headback", 0)), head_neutral()]

def arms_floor():
    return [(1, lambda P: P.p("wristpadN")[1] * 100), (1, lambda P: P.p("elbowpadN")[1] * 100),
            (1, lambda P: P.p("wristpadF")[1] * 100), (1, lambda P: P.p("elbowpadF")[1] * 100),
            (1, lambda P: (P.x["uaN"] - P.x["uaF"]) / 5)]

def bridge_family(slug, name, single=False, thrust=False):
    props, R = [], []
    bench_x = None
    free = []
    if single and not thrust:
        free = [(1, target(lambda P: P.knee("F"), 176)), (1, target(lambda P: P.hip("F"), 95))]
    elif single:
        free = [(2, target(lambda P: P.knee("F"), 90)), (2, target(lambda P: P.hip("F"), 90))]
    if thrust:
        bench_x = -0.12
        props = block(bench_x - 0.40, bench_x, 0.24, fill=COL["prop2"])
        R = rects(props)
    feet = feet_flat("N") + ([] if single else feet_flat("F"))
    line = (2, target(lambda P: P.body_line("shoulder", "pelvis", "kneeN"), 178))
    if thrust:
        rest = np.array([bench_x - 0.02, 0.24])
        edge_touch = lambda P: float(np.linalg.norm(P.p("upperback") - rest))
        from model import rot_cw
        on_hips = lambda P, s_: list((P.p("wrist" + s_) - (P.J["pelvis"] + 0.07 * rot_cw(P.dirs["aL"]) + 0.03 * P.dirs["aL"])) * 100)
        hip_top = lambda P: P.J["pelvis"] + 0.075 * rot_cw(P.dirs["aL"]) + 0.02 * P.dirs["aL"]     # front of the hip bone
        on_hips = lambda P, s_: list((P.p("palm" + s_) - hip_top(P)) * 100)
        from model import norm180
        along_thigh = lambda P, s_: norm180(P.x["ha" + s_] - P.x["thN"]) / 6        # fingers point down the thigh
        support = [(3, lambda P: edge_touch(P) * 100), (1, lambda P: on_hips(P, "N")), (1, lambda P: on_hips(P, "F")),
                   (1, lambda P: along_thigh(P, "N")), (1, lambda P: along_thigh(P, "F"))]
        t_init = dict(LIE, px=0.15, py=0.30, aL=182, aT=182, aH=200, thN=5, shN=-88, thF=5 if not single else 95, shF=-88 if not single else 5,
                      uaN=-35, faN=40, uaF=-35, faF=40, zEN=0.2, zEF=0.2)
        top = solve(t_init, [(3, f) for _, f in feet] + support + free + [line, (2, target(lambda P: from_vert(P, "shN"), 0)), (1, lambda P: (H180(P) + 25) / 4)], rects=R)
    else:
        support = back_flat()[1:3] + arms_floor()      # head stays on the floor; the neck may bend as the hips lift
        t_init = dict(LIE, py=0.28, aL=200, aT=200, aH=200, thN=20, shN=-80, thF=20 if not single else 110, shF=-80 if not single else 110)
        top = solve(t_init, feet + support + free + [line, (2, target(lambda P: from_vert(P, "shN"), 5))], rects=R)
    pins = keep(top, ["heelN", "toeN"] + ([] if single else ["heelF", "toeF"]), w=3)
    if thrust:                              # lower the hips from the top in small steps
        cur = dict(top.x)
        h0 = top.p("sacrum")[1]
        for t in np.linspace(0.25, 1.0, 4):
            h = h0 + (0.09 - h0) * t
            cur = solve(cur, pins + support + free + [(2, lambda P, h=h: (P.p("sacrum")[1] - h) * 100), (1, lambda P, t=t: (H180(P) + 25 * (1 - t)) / 4)], rects=R).x
        start = solve(cur, pins + support + free + [(2, between(lambda P: P.p("sacrum")[1], 0.07, 0.11)), (1, lambda P: H180(P) / 4)], rects=R)
    else:
        start = solve(dict(top.x, py=0.075, aL=180, aT=180, aH=180), pins + [(2, on_y("sacrum", 0))] + support + free, rects=R)
    m_init = lerp_x(start.x, top.x)
    pm = (start.J["pelvis"][1] + top.J["pelvis"][1]) / 2
    middle = solve(m_init, pins + support + free + [(2, lambda P: (P.J["pelvis"][1] - pm) * 100)] +
                   ([(1, lambda P: (H180(P) + 12) / 4)] if thrust else []), rects=R)
    checks = [chk("B1", "top", "Shoulder-hip-knee straight line", lambda P: P.body_line("shoulder", "pelvis", "kneeN"), 168, 180),
              chk("B2", "all", "Feet flat", lambda P: max(abs(P.p("heelN")[1]), abs(P.p("toeN")[1])), 0, 0.006, " H"),
              chk("B3", "top", "Shins near vertical", lambda P: from_vert(P, "shN"), 0, 20)]
    if thrust:
        checks += [chk("T1", "all", "Upper back resting on the bench edge", edge_touch, 0, 0.01, " H"),
                   chk("T0", "start", "Hips lowered near the floor", lambda P: P.p("sacrum")[1], 0.05, 0.13, " H"),
                   chk("T2", "top", "Chin tucked (head forward of torso line)", lambda P: -H180(P), 10, 45)]
    else:
        checks += [chk("B0", "start", "Hips resting on the floor", lambda P: P.p("sacrum")[1], 0, 0.01, " H"),
                   chk("B4", "all", "Upper back and head on the floor", lambda P: max(abs(P.p("backlow")[1]), abs(P.p("headback")[1])), 0, 0.008, " H")]
    if single and not thrust:
        checks += [chk("B5", "all", "Free leg straight", lambda P: P.knee("F"), 165, 180)]
    elif single:
        checks += [chk("B5", "all", "Free foot lifted clear of the floor", lambda P: P.p("heelF")[1], 0.08, 1, " H"),
                   chk("B6", "all", "Free knee bent about 90°", lambda P: P.knee("F"), 75, 105)]
    if thrust:
        checks += [chk("T3", "all", "Palm resting on the hip", lambda P: float(np.linalg.norm(P.p("palmN") - hip_top(P))), 0, 0.03, " H"),
                   chk("T4", "all", "Fingers point down the thigh (vs thigh line)", lambda P: abs(norm180(P.x["haN"] - P.x["thN"])), 0, 30)]
    return dict(slug=slug, name=name, stills=[("start", start), ("middle", middle), ("top", top)], props=props,
                pins=["heelN", "toeN"] + ([] if single else ["heelF", "toeF"]), checks=checks,
                loop=[("start", 600), ("middle", 300), ("top", 700), ("middle", 300)])

# ======================= planks (head to the right) =======================
def plank_family(slug, name, knees=False, long_lever=False):
    th0 = 12 if not knees else 20
    init = dict(px=0, py=0.2, aL=th0, aT=th0, aH=th0, thN=180 + th0, shN=180 + th0, foN=-80, thF=180 + th0, shF=180 + th0, foF=-80,
                uaN=-90, faN=0, haN=0, uaF=-90, faF=0, haF=0)
    if knees:
        init.update(shN=160, shF=160, foN=-110, foF=-110)
    end = "kneeN" if knees else "ankleN"
    base = ([(1, on_y("kneecapN", 0)), (1, on_y("kneecapF", 0))] if knees else [(1, target(lambda P: P.knee("N"), 180)), (1, target(lambda P: P.knee("F"), 180))])
    base += [(1, on_y("toetipN", 0)), (1, on_y("toetipF", 0)), (2, target(lambda P: P.body_line(end, "pelvis", "shoulder"), 180)), head_neutral(),
             (1, on_y("elbowpadN", 0)), (1, on_y("wristpadN", 0)), (1, on_y("elbowpadF", 0)), (1, on_y("wristpadF", 0)),
             (1, lambda P: (P.x["uaF"] - P.x["uaN"]) / 5)]
    off = 0.05 if long_lever else 0.0
    base += [(2, lambda P: (P.J["elbowN"][0] - P.J["shoulder"][0] - off) * 100)]
    hold = solve(init, base, fixed=("haN", "haF"))
    checks = [chk("K1" if knees else "PL1", "hold", "Body straight line", lambda P: P.body_line(end, "pelvis", "shoulder"), 168, 180),
              chk("PL2", "hold", "Head neutral", lambda P: abs(H180(P)), 0, 15),
              chk("PL4", "hold", "Forearms flat on the floor", lambda P: max(P.p("elbowpadN")[1], P.p("wristpadN")[1]), 0, 0.006, " H")]
    if long_lever:
        checks += [chk("LL1", "hold", "Elbows ahead of the shoulders", lambda P: P.J["elbowN"][0] - P.J["shoulder"][0], 0.03, 0.08, " H")]
    else:
        checks += [chk("PL3", "hold", "Elbows under the shoulders (gap)", lambda P: abs(P.J["elbowN"][0] - P.J["shoulder"][0]), 0, 0.02, " H")]
    return dict(slug=slug, name=name, stills=[("hold", hold)], props=[], pins=[], checks=checks, loop=[("hold", 1000)])

def dead_bug():
    tab = dict(LIE, thN=90, shN=0, foN=90, thF=90, shF=0, foF=90, uaN=90, faN=90, haN=90, uaF=90, faF=90, haF=90)
    hold_back = back_flat()
    start = solve(tab, hold_back + [(1, target(lambda P: P.hip("N"), 90)), (1, target(lambda P: P.knee("N"), 90)), (1, target(lambda P: P.hip("F"), 90)),
                                    (1, target(lambda P: P.knee("F"), 90)), (1, lambda P: (P.x["uaN"] - 90) / 5), (1, lambda P: (P.x["faN"] - 90) / 5),
                                    (1, lambda P: (P.x["uaF"] - 90) / 5), (1, lambda P: (P.x["faF"] - 90) / 5)])
    ext_init = dict(start.x, uaN=172, faN=172, haN=172, thF=8, shF=8, foF=98)
    keep_n = [(1, target(lambda P: P.hip("N"), 90)), (1, target(lambda P: P.knee("N"), 90)), (1, lambda P: (P.x["uaF"] - 90) / 5), (1, lambda P: (P.x["faF"] - 90) / 5)]
    ext = solve(ext_init, hold_back + keep_n + [(1, target(lambda P: P.knee("F"), 176)), (2, between(lambda P: P.p("heelF")[1], 0.03, 0.06)),
                                                (1, target(lambda P: P.elbow("N"), 176)), (2, between(lambda P: P.p("handN")[1], 0.03, 0.06))])
    m_init = lerp_x(start.x, ext.x)
    middle = solve(m_init, hold_back + keep_n + [(1, target(lambda P: P.knee("F"), 150)), (1, target(lambda P: P.hip("F"), 135)),
                                                 (1, lambda P: (P.x["uaN"] - (start.x["uaN"] + ext.x["uaN"]) / 2) / 5)])
    checks = [chk("D1", "all", "Lower back stays down", lambda P: P.p("sacrum")[1], 0, 0.008, " H"),
              chk("D2", "start", "Hips and knees at 90°", lambda P: max(abs(P.hip("N") - 90), abs(P.knee("N") - 90)), 0, 10),
              chk("D3", "reach", "Reaching leg straight, just off the floor", lambda P: P.p("heelF")[1], 0.02, 0.08, " H"),
              chk("D4", "reach", "Reaching arm just off the floor", lambda P: P.p("handN")[1], 0.02, 0.08, " H"),
              chk("D5", "reach", "Reaching leg straight", lambda P: P.knee("F"), 165, 180)]
    return dict(slug="dead-bug", name="Dead bug", stills=[("start", start), ("middle", middle), ("reach", ext)], props=[], pins=[],
                checks=checks, loop=[("start", 600), ("middle", 400), ("reach", 700), ("middle", 400)])

def crunch():
    hands = [(2, lambda P: list((P.p("wristN") - P.p("ear") - 0.03 * P.dirs["aH"]) * 100)), (2, lambda P: list((P.p("wristF") - P.p("wristN")) * 100))]
    init = dict(LIE, uaN=120, faN=200, haN=180, uaF=120, faF=200, haF=180, zEN=0.26, zEF=0.26)
    zW = {"N": 0.10, "F": 0.10}
    start = solve(init, feet_flat("N") + feet_flat("F") + back_flat() + hands + [(1, target(lambda P: P.knee("N"), 80)), (1, lambda P: (P.x["zEN"] - 0.27) * 20),
                                                                                 (1, lambda P: (P.x["zEF"] - 0.27) * 20)], zW=zW, spine_free=True)
    pins = keep(start, ["heelN", "toeN", "heelF", "toeF", "sacrum"])
    t_init = dict(start.x, aT=150, aH=142, uaN=110, uaF=110)
    low = [(2, lambda P: P.torso_pt(0.12, 1)[1] * 100)]
    top = solve(t_init, pins + low + hands + [(2, on_y("upperback", 0.08)), (1, lambda P: (H180(P) + 12) / 4), (1, lambda P: (P.x["zEN"] - 0.27) * 20)], zW=zW, spine_free=True)
    m_init = lerp_x(start.x, top.x)
    middle = solve(m_init, pins + low + hands + [(2, on_y("upperback", 0.04)), (1, lambda P: (H180(P) + 6) / 4)], zW=zW, spine_free=True)
    checks = [chk("C0", "start", "Shoulders resting on the floor", lambda P: P.p("upperback")[1], 0, 0.008, " H"),
              chk("C1", "top", "Shoulder blades off the floor", lambda P: P.p("upperback")[1], 0.05, 0.12, " H"),
              chk("C2", "all", "Lower back stays down", lambda P: max(abs(P.p("sacrum")[1]), abs(P.torso_pt(0.12, 1)[1])), 0, 0.01, " H"),
              chk("C3", "top", "Chin off the chest (neck bend)", lambda P: -H180(P), 0, 30),
              chk("C4", "all", "Hands beside the head", lambda P: np.linalg.norm(P.p("wristN") - P.p("ear")), 0, 0.07, " H")]
    return dict(curls=True, slug="crunch", name="Crunch", stills=[("start", start), ("middle", middle), ("top", top)], props=[], pins=["heelN", "toeN", "heelF", "toeF"],
                checks=checks, loop=[("start", 600), ("middle", 300), ("top", 600), ("middle", 300)])

def reverse_crunch():
    tab = dict(LIE, thN=90, shN=0, foN=90, thF=90, shF=0, foF=90)
    start = solve(tab, back_flat() + arms_floor() + [(1, target(lambda P: P.hip("N"), 90)), (1, target(lambda P: P.knee("N"), 90)),
                                                     (1, lambda P: (P.x["thF"] - P.x["thN"]) / 3), (1, lambda P: (P.x["shF"] - P.x["shN"]) / 3)], spine_free=True)
    legs = [(1, target(lambda P: P.knee("N"), 90)), (1, lambda P: (P.x["thF"] - P.x["thN"]) / 3), (1, lambda P: (P.x["shF"] - P.x["shN"]) / 3)]
    upper = [(2, on_y("upperback", 0)), (1, on_y("headback", 0)), head_neutral()] + arms_floor()
    top = solve(dict(start.x, aL=160, thN=125, shN=35, thF=125, shF=35), upper + legs + [(2, on_y("sacrum", 0.07))], spine_free=True)
    m_init = lerp_x(start.x, top.x)
    middle = solve(m_init, upper + legs + [(2, on_y("sacrum", 0.03))], spine_free=True)
    checks = [chk("R0", "start", "Hips resting on the floor", lambda P: P.p("sacrum")[1], 0, 0.01, " H"),
              chk("R1", "top", "Hips curl off the floor", lambda P: P.p("sacrum")[1], 0.04, 0.12, " H"),
              chk("R2", "all", "Upper back stays down", lambda P: P.p("upperback")[1], 0, 0.008, " H"),
              chk("R3", "all", "Knees stay bent about 90°", lambda P: P.knee("N"), 75, 105),
              chk("R4", "start", "Hips at 90°", lambda P: P.hip("N"), 80, 100)]
    return dict(curls=True, slug="reverse-crunch", name="Reverse crunch", stills=[("start", start), ("middle", middle), ("top", top)], props=[], pins=[],
                checks=checks, loop=[("start", 600), ("middle", 300), ("top", 600), ("middle", 300)])

def leg_raise():
    init = dict(LIE, thN=8, shN=8, foN=98, thF=8, shF=8, foF=98)
    under = [(1, lambda P: (P.p("wristN")[0] - P.J["pelvis"][0]) * 100), (1, on_y("wristpadN", 0)), (1, on_y("elbowpadN", 0)),
             (1, lambda P: (P.x["uaF"] - P.x["uaN"]) / 5), (1, lambda P: (P.x["faF"] - P.x["faN"]) / 5)]
    legs = [(1, target(lambda P: P.knee("N"), 178)), (1, lambda P: (P.x["thF"] - P.x["thN"]) / 3), (1, lambda P: (P.x["shF"] - P.x["shN"]) / 3),
            (1, lambda P: (P.x["foN"] - P.x["shN"] - 90) / 5), (1, lambda P: (P.x["foF"] - P.x["foN"]) / 3)]
    start = solve(init, back_flat() + under + legs + [(2, between(lambda P: P.p("heelN")[1], 0.03, 0.06))])
    top = solve(dict(start.x, thN=88, shN=88, foN=178, thF=88, shF=88, foF=178), back_flat() + under + legs + [(1, target(lambda P: from_vert(P, "thN"), 3))])
    m_init = lerp_x(start.x, top.x)
    middle = solve(m_init, back_flat() + under + legs + [(1, target(lambda P: P.hip("N"), 135))])
    checks = [chk("LR1", "all", "Legs straight", lambda P: P.knee("N"), 165, 180),
              chk("LR2", "top", "Legs point at the ceiling (from vertical)", lambda P: from_vert(P, "thN"), 0, 12),
              chk("LR3", "start", "Heels just above the floor", lambda P: P.p("heelN")[1], 0.02, 0.07, " H"),
              chk("LR4", "all", "Lower back stays down", lambda P: P.p("sacrum")[1], 0, 0.008, " H")]
    return dict(slug="lying-leg-raise", name="Lying leg raise", stills=[("start", start), ("middle", middle), ("top", top)], props=[], pins=[],
                checks=checks, loop=[("start", 600), ("middle", 400), ("top", 600), ("middle", 400)])

EXERCISES = {
    "push-up": lambda: push_family("push-up", "Push-up"),
    "knee-push-up": lambda: push_family("knee-push-up", "Knee push-up", pivot="knees"),
    "incline-push-up": lambda: push_family("incline-push-up", "Incline push-up", hand_h=0.26),
    "decline-push-up": lambda: push_family("decline-push-up", "Decline push-up", feet_h=0.26),
    "close-grip-push-up": lambda: push_family("close-grip-push-up", "Close-grip push-up", grip="close"),
    "wall-push-up": lambda: push_family("wall-push-up", "Wall push-up", pivot="feet", wall_x=0.62),
    "bodyweight-squat": lambda: squat_family("bodyweight-squat", "Bodyweight squat"),
    "chair-squat": lambda: squat_family("chair-squat", "Chair squat", "chair"),
    "tempo-squat": lambda: squat_family("tempo-squat", "Tempo squat", "tempo"),
    "one-and-a-half-squat": lambda: squat_family("one-and-a-half-squat", "One-and-a-half squat", "onehalf"),
    "pistol-squat-to-chair": lambda: pistol_family("pistol-squat-to-chair", "Pistol squat to chair", True),
    "pistol-squat": lambda: pistol_family("pistol-squat", "Pistol squat"),
    "split-squat": lambda: split_family("split-squat", "Split squat"),
    "supported-split-squat": lambda: split_family("supported-split-squat", "Supported split squat", "supported"),
    "reverse-lunge": lambda: split_family("reverse-lunge", "Reverse lunge", "reverse"),
    "walking-lunge": lambda: split_family("walking-lunge", "Walking lunge", "walking"),
    "bulgarian-split-squat": lambda: split_family("bulgarian-split-squat", "Bulgarian split squat", "bulgarian"),
    "step-up": step_up,
    "glute-bridge": lambda: bridge_family("glute-bridge", "Glute bridge"),
    "single-leg-glute-bridge": lambda: bridge_family("single-leg-glute-bridge", "Single-leg glute bridge", single=True),
    "hip-thrust": lambda: bridge_family("hip-thrust", "Hip thrust", thrust=True),
    "single-leg-hip-thrust": lambda: bridge_family("single-leg-hip-thrust", "Single-leg hip thrust", single=True, thrust=True),
    "plank": lambda: plank_family("plank", "Plank"),
    "knee-plank": lambda: plank_family("knee-plank", "Knee plank", knees=True),
    "long-lever-plank": lambda: plank_family("long-lever-plank", "Long-lever plank", long_lever=True),
    "dead-bug": dead_bug,
    "crunch": crunch,
    "reverse-crunch": reverse_crunch,
    "lying-leg-raise": leg_raise,
}
