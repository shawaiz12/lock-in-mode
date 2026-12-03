"""Pose sheet: push-up, plank, squat, asleep (side view, jointed limbs) and mug, celebration (front).

Same parts and colours as the chibi rig; limbs are placed by joint points instead of angles.
who="her" (2026-12-03): pass C.stage(n, path, "her") as o; head_side, shoes and torso depth follow o["who"].
"""
import math
import chibi as C
import chibi_views as V
from chibi import INK, COL, CX, TOP, H, W, SH, HEM, ANK, G, limb, rot

NECK = (CX, TOP + H)          # where head_side's neck sits
ANK0 = (CX, ANK - 4)          # where shoe_side's ankle sits


def unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1
    return dx / L, dy / L


def ang(a, b):
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def arm_j(p, o, S, E, Wr, far=False, watch=False, fist=False):
    V.far(p, far)
    ua, fa = o["ua"], o["fa"]
    p.part("skin", limb(S, E, *ua, bias=0.45))
    p.part("skin", limb(E, Wr, *fa, bias=0.3))
    d1, d2 = unit(S, E), unit(E, Wr)
    if watch and not far:
        wc = (E[0] + (Wr[0] - E[0]) * 0.84, E[1] + (Wr[1] - E[1]) * 0.84)
        a = ang(E, Wr) - 90
        p.part("watch", f'<rect x="{wc[0]-fa[2]*0.65:.1f}" y="{wc[1]-5:.1f}" width="{fa[2]*1.3:.1f}" height="10" rx="3.5" transform="rotate({a:.1f} {wc[0]:.1f} {wc[1]:.1f})"/>', shade=False)
        p.ink(f'<rect x="{wc[0]-4:.1f}" y="{wc[1]-3:.1f}" width="8" height="6" rx="1.4" fill="{COL["screen"]}" transform="rotate({a:.1f} {wc[0]:.1f} {wc[1]:.1f})"/>')
    top_ = (S[0] - d1[0] * 6, S[1] - d1[1] * 6)
    end = (S[0] + d1[0] * o["sleeve"], S[1] + d1[1] * o["sleeve"])
    we = ua[1] + 6 + o["loose"]
    p.part("tee", f'<circle cx="{S[0]:.1f}" cy="{S[1]:.1f}" r="{o["delt"]:.1f}"/>', shade=False)
    p.part("tee", limb(top_, end, 2 * o["delt"] + 4, 2 * o["delt"] + 2, we, bias=0.5))
    if not far:
        nx, ny = -d1[1], d1[0]
        t0 = (top_[0] + (end[0] - top_[0]) * 0.86, top_[1] + (end[1] - top_[1]) * 0.86)
        h = we / 2 - 2
        p.line(f"M{t0[0]-nx*h:.1f},{t0[1]-ny*h:.1f} L{t0[0]+nx*h:.1f},{t0[1]+ny*h:.1f}", 5, COL["trim"])
    hr = o["hand"]
    hc = (Wr[0] + d2[0] * hr * 0.7, Wr[1] + d2[1] * hr * 0.7)
    p.part("skin", f'<circle cx="{hc[0]:.1f}" cy="{hc[1]:.1f}" r="{hr:.1f}"/>')
    if fist and not far:
        p.line(f"M{hc[0]-hr*0.5:.1f},{hc[1]-hr*0.1:.1f} q{hr*0.5:.1f},{-hr*0.3:.1f} {hr:.1f},0", 1.6)
    V.far(p, False)


def leg_j(p, o, Hp, K, A, foot_rot=0, far=False):
    V.far(p, far)
    th, sn = o["thigh"], o["shin"]
    p.part("jog", limb(Hp, K, *th, bias=0.4))
    p.part("jog", limb(K, A, *sn, bias=0.3))
    a = ang(K, A) - 90
    p.part("jog", f'<rect x="{A[0]-sn[2]/2-5:.1f}" y="{A[1]-8:.1f}" width="{sn[2]+10:.1f}" height="14" rx="7" transform="rotate({a:.1f} {A[0]:.1f} {A[1]:.1f})"/>')
    if not far:
        d = unit(Hp, K)
        nx, ny = -d[1], d[0]
        p.line(f"M{Hp[0]-nx*4:.1f},{Hp[1]-ny*4:.1f} L{K[0]-nx*4:.1f},{K[1]-ny*4:.1f} L{A[0]-nx*3:.1f},{A[1]-ny*3:.1f}", 2.6, COL["trim"])
    p.raw(f'<g transform="translate({A[0]-ANK0[0]:.1f} {A[1]-ANK0[1]:.1f}) rotate({foot_rot} {ANK0[0]} {ANK0[1]})">')
    V.shoe_side(p, o, ANK0[0], far)
    p.raw('</g>')
    V.far(p, False)


def torso_side(p, o, Hp, S):
    if o.get("belly"):
        dc, dw = (66, 58) if o.get("who") == "her" else (70, 62)
    elif o.get("who") == "her":
        dc, dw = {1: (44, 38), 2: (57, 42), 3: (70, 46)}[o["n"]]
    else:
        dc, dw = {1: (48, 40), 2: (66, 47), 3: (84, 54)}[o["n"]]
    p.part("tee", limb(Hp, S, dw + 6, dc, dc * 0.86, bias=0.55), dx=-8, dy=-4)
    d = unit(Hp, S)
    nx, ny = -d[1], d[0]
    if o.get("belly"):
        # round tummy hanging towards the ground side
        if ny < 0:
            nx, ny = -nx, -ny
        m = ((Hp[0] + S[0]) / 2 - d[0] * 6 + nx * 22, (Hp[1] + S[1]) / 2 - d[1] * 6 + ny * 22)
        a = math.degrees(math.atan2(d[1], d[0]))
        p.part("tee", f'<ellipse cx="{m[0]:.1f}" cy="{m[1]:.1f}" rx="38" ry="26" transform="rotate({a:.1f} {m[0]:.1f} {m[1]:.1f})"/>', dx=-6, dy=-6)
        nx, ny = -d[1], d[0]
    h0 = (Hp[0] + d[0] * 6, Hp[1] + d[1] * 6)
    p.line(f"M{h0[0]-nx*(dw/2+2):.1f},{h0[1]-ny*(dw/2+2):.1f} L{h0[0]+nx*(dw/2+2):.1f},{h0[1]+ny*(dw/2+2):.1f}", 1.8, extra='stroke-opacity="0.5"')


def head_at(p, o, S, tilt, expr="ready"):
    d = (math.sin(math.radians(tilt)), -math.cos(math.radians(tilt)))
    nk = (S[0] + d[0] * 2, S[1] + d[1] * 2)
    p.raw(f'<g transform="translate({nk[0]-NECK[0]:.1f} {nk[1]-NECK[1]:.1f}) rotate({tilt} {NECK[0]} {NECK[1]})">')
    p.part("skin", f'<rect x="{CX-10:.1f}" y="{NECK[1]-22:.1f}" width="22" height="30"/>', shade=False)
    if o.get("who") == "her":
        o = dict(o, pony_tilt=-tilt * 0.85)   # her ponytail keeps hanging down when the head tips forward
    V.head_side(p, o, expr)
    p.raw('</g>')


def side_pose(p, o, J, tilt, expr, foot_rot=0):
    """J: dict of joints. Far limbs first (darker), then torso, near leg, head, near arm."""
    off = (-7, -5)
    f = lambda q: (q[0] + off[0], q[1] + off[1])
    arm_j(p, o, f(J["S"]), f(J["E"]), f(J["W"]), far=True)
    leg_j(p, o, f(J["Hp"]), f(J["K"]), f(J["A"]), foot_rot, far=True)
    leg_j(p, o, J["Hp"], J["K"], J["A"], foot_rot)
    torso_side(p, o, J["Hp"], J["S"])
    head_at(p, o, J["S"], tilt, expr)
    arm_j(p, o, J["S"], J["E"], J["W"], watch=True, fist=J.get("fist", False))


def shadow(p, x, w):
    p.ink(f'<ellipse cx="{x}" cy="{G+2}" rx="{w}" ry="7" fill="#3A2A20" fill-opacity="0.12"/>')


POSES = {}


def pushup(p, o):
    shadow(p, 120, 115)
    J = dict(A=(22, G - 26), K=(64, G - 38), Hp=(106, G - 50), S=(176, G - 76), E=(180, G - 44), W=(182, G - 14))
    side_pose(p, o, J, 34, "struggling", foot_rot=70)


def plank(p, o):
    shadow(p, 120, 115)
    J = dict(A=(20, G - 24), K=(62, G - 34), Hp=(104, G - 44), S=(174, G - 62), E=(174, G - 18), W=(210, G - 14))
    side_pose(p, o, J, 40, "struggling", foot_rot=70)


def squat(p, o):
    shadow(p, 150, 70)
    J = dict(A=(152, ANK - 4), K=(186, ANK - 40), Hp=(140, ANK - 52), S=(178, ANK - 126), E=(214, ANK - 104), W=(250, ANK - 96))
    side_pose(p, o, J, 22, "ready")


ASLEEP_J = dict(A=(200, G - 14), K=(186, G - 66), Hp=(128, G - 26), S=(150, G - 104), E=(176, G - 84), W=(196, G - 66))


def asleep(p, o):
    shadow(p, 150, 90)
    side_pose(p, o, dict(ASLEEP_J), 52, "sleepy")


def mug(p, o):
    shadow(p, 150, 60)
    p.raw('<g>')
    sw = o["sw"]
    C.leg(p, o, -1, "ready")
    C.leg(p, o, 1, "ready")
    p.part("skin", f'<rect x="{CX-13:.1f}" y="{SH-20:.1f}" width="26" height="28"/>', shade=False)
    V.torso(p, o, CX)
    if o.get("who") == "her":
        C.pony(p, o)
    C.arm(p, o, CX - (sw - 8), SH + 12, 6, -95, -1)
    C.arm(p, o, CX + (sw - 8), SH + 12, 6, -95, 1, watch=True)
    C.head(p, o, "relieved")
    mx, my = CX, SH + 40
    p.part("trim", f'<rect x="{mx-21:.1f}" y="{my-22:.1f}" width="42" height="44" rx="9"/>'
                   f'<path d="M{mx+20:.1f},{my-12:.1f} q17,0 17,12 q0,12 -17,12 l0,-7 q10,0 10,-5 q0,-5 -10,-5 Z"/>')
    p.line(f"M{mx-21:.1f},{my-8:.1f} L{mx+21:.1f},{my-8:.1f}", 4, COL["tee"])
    p.part("skin", f'<circle cx="{mx-23:.1f}" cy="{my+8:.1f}" r="{o["hand"]:.1f}"/><circle cx="{mx+23:.1f}" cy="{my+10:.1f}" r="{o["hand"]:.1f}"/>')
    for x in (mx - 9, mx + 1, mx + 11):
        p.line(f"M{x:.1f},{my-28:.1f} q-5,-6 0,-12 q5,-6 0,-12", 2.6, "#FFF8EC")
    p.raw('</g>')


def celebrate(p, o):
    shadow(p, 150, 50)
    for x, y, c, a in ((40, 60, "tee", 20), (70, 20, "gold", -30), (236, 30, "gold", 40), (262, 90, "tee", -15), (30, 140, "gold", 60), (270, 160, "trim", 10)):
        p.ink(f'<rect x="{x}" y="{y}" width="12" height="7" rx="2" fill="{COL[c]}" stroke="{INK}" stroke-width="1.6" transform="rotate({a} {x} {y})"/>')
    p.raw('<g transform="translate(0 -26)">')
    C.figure(p, o["n"], "cheer", o.get("path", "lean"), "laughing", who=o.get("who", "him"))
    p.raw('</g>')
    for x in (118, 150, 182):
        p.line(f"M{x},{G-10} l0,12", 3, COL["tee"])


POSES = dict(pushup=pushup, plank=plank, squat=squat, asleep=asleep, mug=mug, celebrate=celebrate)


FIT = dict(pushup=(0.84, 18), plank=(0.84, 18))   # wide poses: scale about the ground centre, nudge right


def render(name, n=2, uid="p", path="lean", who="him"):
    o = C.stage(n, path, who)
    a, b = V.VP(True, uid + "o"), V.VP(False, uid)
    POSES[name](a, o)
    POSES[name](b, o)
    body = f'<g stroke="{INK}" stroke-width="6" stroke-linejoin="round">{"".join(a.out)}</g><g>{"".join(b.out)}</g>'
    if name in FIT:
        k, dx = FIT[name]
        body = f'<g transform="translate({150 + dx} {G}) scale({k}) translate(-150 {-G})">{body}</g>'
    return body


def svg(name, n=2, path="lean", who="him"):
    uid = name[:3] if who == "him" else "h" + name[:3]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -20 300 410" width="300" height="410">'
            f'{render(name, n, uid, path, who)}</svg>')
