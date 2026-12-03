# Imports the chibi parts: save lock-in-mode/character-chibi.py next to this file as chibi.py.
"""Chibi turnaround: 3/4, side and back views, reusing the parts in character_chibi.

Far-side limbs are drawn first in a darker shade. The back view is drawn in front-view
layout without face or logo, then mirrored, so the watch and headband knot land on the
correct side automatically.
who="her" draws Ms. Locked-In (2026-12-03): same bodies and kit, her ponytail, scrunchie,
curtain bangs, lash flicks, ear studs, hair tie and untied lace (Slim).
"""
import math
import chibi as C
from chibi import INK, COL, SHADE, CX, TOP, H, W, SH, HEM, ANK, G, limb, rot, tufts

FAR = dict(skin="#C9946C", tee="#BF3D04", jog="#2C2523", shoe="#E3D8C6", trim="#E9D6B4",
           gold="#E0A200", watch="#1E1814", sole="#CDBFA9", towel="#E9DCC5", tape="#B0A99B")


class VP(C.Pnt):
    far = False

    def part(self, key, svg, shade=True, dx=-6, dy=-5):
        if self.far and not self.outline:
            self.out.append(f'<g fill="{FAR.get(key, COL[key])}">{svg}</g>')
            return
        super().part(key, svg, shade, dx, dy)

    def line(self, d, w=2.2, color=INK, extra=""):
        if self.far and color != INK:
            color = FAR.get({v: k for k, v in COL.items()}.get(color, ""), color)
        super().line(d, w, color, extra)


def far(p, on):
    p.far = on


# ---------- shared body bits ----------

def torso(p, o, cx, kl=1.0, kr=1.0, logo=True, back=False):
    sw, ww = o["sw"], o["ww"]
    her = o.get("who") == "her"
    L = lambda v: cx - v * kl
    R = lambda v: cx + v * kr
    if her:
        path = (f'<path d="M{L(sw-8):.1f},{SH:.1f} L{R(sw-8):.1f},{SH:.1f} Q{R(sw+2):.1f},{SH+2:.1f} {R(sw):.1f},{SH+18:.1f} '
                f'Q{R(ww-2):.1f},{SH+44:.1f} {R(ww-1):.1f},{HEM-12:.1f} L{R(ww+6):.1f},{HEM:.1f} Q{cx:.1f},{HEM+6:.1f} {L(ww+6):.1f},{HEM:.1f} '
                f'L{L(ww-1):.1f},{HEM-12:.1f} Q{L(ww-2):.1f},{SH+44:.1f} {L(sw):.1f},{SH+18:.1f} Q{L(sw+2):.1f},{SH+2:.1f} {L(sw-8):.1f},{SH:.1f} Z"/>')
    else:
        path = (f'<path d="M{L(sw-8):.1f},{SH:.1f} L{R(sw-8):.1f},{SH:.1f} Q{R(sw+2):.1f},{SH+2:.1f} {R(sw):.1f},{SH+18:.1f} '
                f'Q{R(sw-2):.1f},{SH+48:.1f} {R(ww):.1f},{HEM-10:.1f} L{R(ww+5):.1f},{HEM:.1f} Q{cx:.1f},{HEM+6:.1f} {L(ww+5):.1f},{HEM:.1f} '
                f'L{L(ww):.1f},{HEM-10:.1f} Q{L(sw-2):.1f},{SH+48:.1f} {L(sw):.1f},{SH+18:.1f} Q{L(sw+2):.1f},{SH+2:.1f} {L(sw-8):.1f},{SH:.1f} Z"/>')
    p.part("tee", path, dx=-10, dy=-3)
    if back:
        p.part("trim", f'<path d="M{cx-16:.1f},{SH-4:.1f} Q{cx:.1f},{SH+8:.1f} {cx+16:.1f},{SH-4:.1f} L{cx+12:.1f},{SH-5:.1f} '
                       f'Q{cx:.1f},{SH+2:.1f} {cx-12:.1f},{SH-5:.1f} Z"/>', shade=False)
        if her:
            return
        p.line(f"M{cx-sw*0.45:.1f},{SH+30:.1f} q{sw*0.2:.1f},8 {sw*0.4:.1f},4 M{cx+sw*0.05:.1f},{SH+34:.1f} q{sw*0.2:.1f},4 {sw*0.4:.1f},-4", 1.7,
               extra='stroke-opacity="0.6"' if o["n"] >= 2 else 'stroke-opacity="0"')
        p.line(f"M{cx:.1f},{SH+20:.1f} l0,{40 if o['n']>=2 else 0}", 1.6, extra='stroke-opacity="0.5"')
        return
    tc = cx + (kr - kl) * 10
    p.part("trim", f'<path d="M{tc-16:.1f},{SH-2:.1f} Q{tc:.1f},{SH+22:.1f} {tc+16:.1f},{SH-2:.1f} L{tc+11:.1f},{SH-2:.1f} '
                   f'Q{tc:.1f},{SH+14:.1f} {tc-11:.1f},{SH-2:.1f} Z"/>', shade=False)
    if logo:
        lx, ly = cx + sw * 0.42 * kr, SH + 24
        sx = 0.75 if kr < 1 else 1
        p.ink(f'<g transform="translate({lx:.1f} {ly:.1f}) scale({sx} 1)"><rect x="-11" y="-6" width="22" height="12" rx="6" fill="{COL["trim"]}" stroke="{INK}" stroke-width="2"/>'
              f'<circle cx="5" cy="0" r="3.8" fill="{INK}"/></g>')
    if her:
        if o["n"] == 1:
            p.line(f"M{cx-12:.1f},{SH+30:.1f} q-4,22 -1,40", 1.8)
        else:
            p.line(f"M{cx-sw*0.55*kl:.1f},{SH+20:.1f} q4,10 2,22", 1.7, extra='stroke-opacity="0.7"')
        return
    if o["n"] >= 2:
        k = 1 if o["n"] == 3 else 0.6
        p.line(f"M{cx-sw*0.6*kl:.1f},{SH+30+8*k:.1f} Q{cx-sw*0.3*kl:.1f},{SH+38+10*k:.1f} {tc-4:.1f},{SH+32+8*k:.1f}", 1.9)
        p.line(f"M{tc+4:.1f},{SH+32+8*k:.1f} Q{cx+sw*0.3*kr:.1f},{SH+38+10*k:.1f} {cx+sw*0.6*kr:.1f},{SH+30+8*k:.1f}", 1.9)
    else:
        p.line(f"M{cx-14:.1f},{SH+26:.1f} q-4,24 -1,46", 1.8)


def towel_front(p, cx, kl=1.0, kr=1.0, tx=22):
    for s, k in ((-1, kl), (1, kr)):
        x = cx + s * tx * k
        p.part("towel", f'<path d="M{x-s*4-8:.1f},{SH-14:.1f} L{x-s*4+8:.1f},{SH-14:.1f} L{x+s*6+9:.1f},{SH+40:.1f} L{x+s*6-9:.1f},{SH+42:.1f} Z"/>')
        p.line(f"M{x+s*3-8:.1f},{SH+26:.1f} L{x+s*5+8:.1f},{SH+25:.1f}", 2.6, COL["tee"])
        p.line(f"M{x+s*4-8:.1f},{SH+32:.1f} L{x+s*6+8:.1f},{SH+31:.1f}", 2.6, COL["tee"])
    p.part("towel", f'<path d="M{cx-(tx+8)*kl:.1f},{SH-12:.1f} Q{cx:.1f},{SH+4:.1f} {cx+(tx+8)*kr:.1f},{SH-12:.1f} L{cx+(tx+4)*kr:.1f},{SH-20:.1f} '
                    f'Q{cx:.1f},{SH-6:.1f} {cx-(tx+4)*kl:.1f},{SH-20:.1f} Z"/>')


def tails(p, x, y, flip=1):
    """Headband tails from a knot at (x, y); flip=-1 sends them to screen right."""
    f = flip
    p.part("gold", f'<path d="M{x:.1f},{y-4:.1f} C{x-f*14:.1f},{y:.1f} {x-f*18:.1f},{y+14:.1f} {x-f*30:.1f},{y+26:.1f} '
                   f'L{x-f*20:.1f},{y+30:.1f} C{x-f*10:.1f},{y+18:.1f} {x-f*6:.1f},{y+8:.1f} {x+f*2:.1f},{y+6:.1f} Z"/>'
                   f'<path d="M{x:.1f},{y:.1f} C{x-f*10:.1f},{y+8:.1f} {x-f*6:.1f},{y+22:.1f} {x-f*12:.1f},{y+38:.1f} '
                   f'L{x-f*2:.1f},{y+38:.1f} C{x+f*2:.1f},{y+22:.1f} {x:.1f},{y+10:.1f} {x+f*4:.1f},{y+6:.1f} Z"/>', shade=False)
    p.part("gold", f'<circle cx="{x:.1f}" cy="{y+2:.1f}" r="6"/>', shade=False)


def eyes_ready(p, ex_list, ey, squash=None, lashes=False):
    squash = squash or [1.0] * len(ex_list)
    for (ex, s), k in zip(ex_list, squash):
        p.ink(f'<ellipse cx="{ex:.1f}" cy="{ey:.1f}" rx="{0.062*W*k:.1f}" ry="{0.090*H:.1f}" fill="{COL["eye"]}"/>'
              f'<circle cx="{ex+3*k:.1f}" cy="{ey-5:.1f}" r="3.2" fill="#fff"/><circle cx="{ex-3*k:.1f}" cy="{ey+5:.1f}" r="1.5" fill="#fff"/>')
        p.line(f"M{ex-s*9*k:.1f},{ey-14:.1f} L{ex+s*8*k:.1f},{ey-18:.1f}", 4.2)
        if lashes:
            x0, y0 = ex + s * 0.062 * W * k * 0.75, ey - 0.090 * H * 0.62
            p.line(f"M{x0:.1f},{y0:.1f} q{s*4*k:.1f},-2 {s*7*k:.1f},-6", 2.4, COL["eye"])


# ---------- her hair pieces (shared by the views) ----------

def pony_shape(p, sx, sy, flip=1, hang=1.0):
    """Ponytail from a scrunchie at (sx, sy), arcing out to the flip side (1 = screen right) and down."""
    f = flip
    X = lambda dx: sx + f * dx
    Y = lambda dy: sy + dy * (hang if dy > 20 else 1)
    shape = (f'<path d="M{X(-16):.1f},{Y(4):.1f} C{X(-6):.1f},{Y(-34):.1f} {X(50):.1f},{Y(-38):.1f} {X(68):.1f},{Y(6):.1f} '
             f'C{X(82):.1f},{Y(40):.1f} {X(70):.1f},{Y(74):.1f} {X(78):.1f},{Y(104):.1f} '
             f'C{X(62):.1f},{Y(94):.1f} {X(54):.1f},{Y(80):.1f} {X(52):.1f},{Y(60):.1f} '
             f'C{X(48):.1f},{Y(80):.1f} {X(40):.1f},{Y(88):.1f} {X(30):.1f},{Y(96):.1f} '
             f'C{X(42):.1f},{Y(64):.1f} {X(44):.1f},{Y(30):.1f} {X(24):.1f},{Y(12):.1f} '
             f'C{X(12):.1f},{Y(4):.1f} {X(0):.1f},{Y(10):.1f} {X(-16):.1f},{Y(4):.1f} Z"/>')
    p.part("hair", shape, shade=False)
    p.line(f"M{X(18):.1f},{Y(-14):.1f} C{X(48):.1f},{Y(-18):.1f} {X(62):.1f},{Y(14):.1f} {X(60):.1f},{Y(46):.1f}", 3, COL["hairhi"])
    p.line(f"M{X(30):.1f},{Y(20):.1f} C{X(40):.1f},{Y(38):.1f} {X(40):.1f},{Y(56):.1f} {X(36):.1f},{Y(74):.1f}", 1.8,
           extra='stroke-opacity="0.7"')


def stud(p, x, y):
    p.ink(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="{COL["gold"]}" stroke="{INK}" stroke-width="1.5"/>')


# ---------- 3/4 view ----------

def head_q(p, o):
    cx, top = CX + 4, TOP
    w = W * 0.96
    fx = cx + 0.15 * w  # the face centre turns towards screen right
    back = tufts(cx, top + 0.50 * H, w / 2 + 5, 0.56 * H, 205, -25, 15, 10, 0.30, 0)
    back += f"L{cx+w*0.40:.1f},{top+0.80*H:.1f} L{cx-w*0.40:.1f},{top+0.80*H:.1f} Z"
    p.part("hair", f'<path d="{back}"/>', shade=False)
    tails(p, cx - w / 2 + 4, top + 0.47 * H)
    p.part("skin", f'<ellipse cx="{cx-w/2+10:.1f}" cy="{top+0.66*H:.1f}" rx="11" ry="14"/>', shade=False)
    p.line(f"M{cx-w/2+7:.1f},{top+0.61*H:.1f} q-4,6 0,12", 1.8)
    face = (f'<path d="M{cx-w/2+4:.1f},{top+0.45*H:.1f} C{cx-w/2+4:.1f},{top+0.05*H:.1f} {cx+w/2:.1f},{top+0.05*H:.1f} {cx+w/2:.1f},{top+0.45*H:.1f} '
            f'C{cx+w/2+2:.1f},{top+0.78*H:.1f} {fx+w*0.22:.1f},{top+H:.1f} {fx:.1f},{top+H:.1f} '
            f'C{fx-w*0.34:.1f},{top+H:.1f} {cx-w/2+4:.1f},{top+0.82*H:.1f} {cx-w/2+4:.1f},{top+0.45*H:.1f} Z"/>')
    p.part("skin", face, dx=-8, dy=-3)
    front = tufts(cx + 4, top + 0.50 * H, w / 2 - 4, 0.50 * H, 176, 2, 11, 9, 0.45, 3)
    front += f"L{cx+w/2-2:.1f},{top+0.52*H:.1f} Q{cx+6:.1f},{top+0.20*H:.1f} {cx-w/2+6:.1f},{top+0.56*H:.1f} Z"
    p.part("hair", f'<path d="{front}"/>', shade=False)
    band = (f'<path d="M{cx-w/2+2:.1f},{top+0.42*H:.1f} Q{cx+10:.1f},{top+0.16*H:.1f} {cx+w/2+3:.1f},{top+0.38*H:.1f} '
            f'L{cx+w/2+3:.1f},{top+0.51*H:.1f} Q{cx+10:.1f},{top+0.30*H:.1f} {cx-w/2+2:.1f},{top+0.55*H:.1f} Z"/>')
    p.part("gold", band, dx=-3, dy=-5)
    p.line(f"M{cx-w/2+3:.1f},{top+0.485*H:.1f} Q{cx+10:.1f},{top+0.23*H:.1f} {cx+w/2+2:.1f},{top+0.445*H:.1f}", 4.5, COL["tee"])
    for x0, ln in ((-0.10, 1.0), (0.14, 0.8), (0.34, 0.9)):
        bx, by = cx + x0 * w, top + 0.27 * H + abs(x0) * 14
        p.part("hair", f'<path d="M{bx-7:.1f},{by:.1f} Q{bx+2:.1f},{by+16*ln:.1f} {bx+9:.1f},{by+28*ln:.1f} '
                       f'Q{bx+6:.1f},{by+12*ln:.1f} {bx+8:.1f},{by-2:.1f} Z"/>', shade=False)
    p.line(f"M{cx-w*0.28:.1f},{top+0.06*H:.1f} Q{cx-w*0.08:.1f},{top-0.06*H:.1f} {cx+w*0.12:.1f},{top-0.04*H:.1f}", 3.5, COL["hairhi"])
    if p.outline:
        return
    ey = top + 0.68 * H
    eyes_ready(p, [(fx - 0.20 * w, -1), (fx + 0.15 * w, 1)], ey, [1.0, 0.78])
    p.line(f"M{fx-6:.1f},{top+0.83*H:.1f} Q{fx:.1f},{top+0.87*H:.1f} {fx+8:.1f},{top+0.81*H:.1f}", 2.6)
    p.ink(f'<ellipse cx="{fx-0.34*w:.1f}" cy="{top+0.80*H:.1f}" rx="10" ry="5.5" fill="{COL["blush"]}" fill-opacity="0.55"/>'
          f'<ellipse cx="{fx+0.27*w:.1f}" cy="{top+0.80*H:.1f}" rx="7" ry="5" fill="{COL["blush"]}" fill-opacity="0.55"/>')


def head_q_her(p, o):
    """Her 3/4 head (turned to screen right): ponytail arcs back to screen left, bangs part over her right eye."""
    cx, top = CX + 4, TOP
    w = W * 0.96
    fx = cx + 0.15 * w
    sx, sy = cx - w * 0.22, top + 0.05 * H
    pony_shape(p, sx, sy, flip=-1)
    back = tufts(cx, top + 0.50 * H, w / 2 + 4, 0.56 * H, 210, -30, 9, 5, 0.35, 2)
    back += f"L{cx+w*0.42:.1f},{top+0.86*H:.1f} L{cx-w*0.44:.1f},{top+0.86*H:.1f} Z"
    p.part("hair", f'<path d="{back}"/>', shade=False)
    p.part("skin", f'<ellipse cx="{cx-w/2+10:.1f}" cy="{top+0.66*H:.1f}" rx="11" ry="14"/>', shade=False)
    p.line(f"M{cx-w/2+7:.1f},{top+0.61*H:.1f} q-4,6 0,12", 1.8)
    stud(p, cx - w / 2 + 9, top + 0.76 * H)
    face = (f'<path d="M{cx-w/2+4:.1f},{top+0.45*H:.1f} C{cx-w/2+4:.1f},{top+0.05*H:.1f} {cx+w/2:.1f},{top+0.05*H:.1f} {cx+w/2:.1f},{top+0.45*H:.1f} '
            f'C{cx+w/2+2:.1f},{top+0.78*H:.1f} {fx+w*0.22:.1f},{top+H:.1f} {fx:.1f},{top+H:.1f} '
            f'C{fx-w*0.34:.1f},{top+H:.1f} {cx-w/2+4:.1f},{top+0.82*H:.1f} {cx-w/2+4:.1f},{top+0.45*H:.1f} Z"/>')
    p.part("skin", face, dx=-8, dy=-3)
    pt = fx + 6   # the part turns with the face
    p.cast("skin", f'<path d="M{cx-w/2+8:.1f},{top+0.58*H:.1f} Q{pt-w*0.26:.1f},{top+0.38*H:.1f} {pt:.1f},{top+0.34*H:.1f} '
                   f'Q{pt+w*0.20:.1f},{top+0.36*H:.1f} {cx+w/2-4:.1f},{top+0.52*H:.1f} L{cx+w/2-4:.1f},{top+0.58*H:.1f} '
                   f'Q{pt+w*0.20:.1f},{top+0.42*H:.1f} {pt:.1f},{top+0.40*H:.1f} Q{pt-w*0.26:.1f},{top+0.44*H:.1f} {cx-w/2+8:.1f},{top+0.64*H:.1f} Z"/>')
    front = tufts(cx + 4, top + 0.50 * H, w / 2 - 4, 0.50 * H, 176, 2, 7, 4, 0.40, 5)
    front += (f"L{cx+w/2-2:.1f},{top+0.56*H:.1f} Q{pt+w*0.18:.1f},{top+0.30*H:.1f} {pt:.1f},{top+0.27*H:.1f} "
              f"Q{pt-w*0.28:.1f},{top+0.30*H:.1f} {cx-w/2+6:.1f},{top+0.62*H:.1f} Z")
    p.part("hair", f'<path d="{front}"/>', shade=False)
    x = cx - w / 2 + 6   # near side lock (the far one hides behind the cheek)
    p.part("hair", f'<path d="M{x+10:.1f},{top+0.42*H:.1f} Q{x-6:.1f},{top+0.62*H:.1f} {x-2:.1f},{top+0.90*H:.1f} '
                   f'Q{x+6:.1f},{top+0.74*H:.1f} {x+14:.1f},{top+0.58*H:.1f} Z"/>', shade=False)
    p.line(f"M{pt:.1f},{top+0.28*H:.1f} Q{pt-2:.1f},{top+0.12*H:.1f} {pt+6:.1f},{top+0.02*H:.1f}", 1.8, COL["hairhi"])
    p.line(f"M{cx-w*0.30:.1f},{top+0.12*H:.1f} Q{cx-w*0.14:.1f},{top-0.02*H:.1f} {cx+w*0.02:.1f},{top-0.03*H:.1f}", 3.5, COL["hairhi"])
    C._scrunchie(p, sx, sy, tilt=32)
    if p.outline:
        return
    ey = top + 0.68 * H
    eyes_ready(p, [(fx - 0.20 * w, -1), (fx + 0.15 * w, 1)], ey, [1.0, 0.78], lashes=True)
    p.line(f"M{fx-6:.1f},{top+0.83*H:.1f} Q{fx:.1f},{top+0.87*H:.1f} {fx+8:.1f},{top+0.81*H:.1f}", 2.6)
    p.ink(f'<ellipse cx="{fx-0.34*w:.1f}" cy="{top+0.80*H:.1f}" rx="10" ry="5.5" fill="{COL["blush"]}" fill-opacity="0.55"/>'
          f'<ellipse cx="{fx+0.27*w:.1f}" cy="{top+0.80*H:.1f}" rx="7" ry="5" fill="{COL["blush"]}" fill-opacity="0.55"/>')


def threeq(p, n, path="lean", who="him"):
    o = C.stage(n, path, who)
    her = who == "her"
    cx = CX
    kl, kr = 0.96, 0.74
    # far side first (screen right), darker
    far(p, True)
    C.arm(p, o, cx + (o["sw"] - 12) * kr, SH + 12, o["arm_out"] * 0.5, 4, 1, watch=True)
    C.leg(p, o, 1, "ready")
    far(p, False)
    C.leg(p, o, -1, "ready")
    p.cast("jog", f'<rect x="{cx-o["ww"]*kl-6:.1f}" y="{HEM-6:.1f}" width="{o["ww"]*(kl+kr)+12:.1f}" height="14" rx="6"/>')
    p.part("skin", f'<rect x="{cx-10:.1f}" y="{SH-20:.1f}" width="{22 if her else 26}" height="28"/>', shade=False)
    torso(p, o, cx, kl, kr)
    if n == 3:
        towel_front(p, cx + 4, kl, kr, 18 if her else 22)
    C.arm(p, o, cx - (o["sw"] - 8) * kl, SH + 12, o["arm_out"], 6, -1, band=(n >= 2))
    (head_q_her if her else head_q)(p, o)


# ---------- side view (facing screen right: we see his left side) ----------

def shoe_side(p, o, ac, far_=False):
    n = o["n"]
    heel, toe = ac - 18, ac + 30
    p.part("shoe", f'<path d="M{heel:.1f},{G-4:.1f} Q{heel-2:.1f},{G-30:.1f} {ac+2:.1f},{G-30:.1f} '
                   f'Q{ac+14:.1f},{G-26:.1f} {toe-6:.1f},{G-18:.1f} Q{toe+4:.1f},{G-14:.1f} {toe:.1f},{G-4:.1f} Z"/>', dx=-4, dy=-4)
    p.part("sole", f'<rect x="{heel-4:.1f}" y="{G-10:.1f}" width="{toe-heel+8:.1f}" height="11" rx="5.5"/>', shade=False)
    if not far_:
        for i in range(3):
            p.line(f"M{ac+2+i*6:.1f},{G-28+i*3:.1f} l5,4", 1.6)
        p.line(f"M{toe-14:.1f},{G-11:.1f} Q{toe-10:.1f},{G-20:.1f} {toe-2:.1f},{G-13:.1f}", 1.5)
        if n >= 2:
            p.part("gold", f'<path d="M{ac-10:.1f},{G-12:.1f} l12,-12 l5,3 l-10,9 Z"/>', shade=False)
        if n == 1 and o.get("who") == "her":
            for d in (f"M{ac+8:.1f},{G-24:.1f} C{ac+24:.1f},{G-24:.1f} {ac+30:.1f},{G-6:.1f} {ac+44:.1f},{G-1:.1f}",
                      f"M{ac+8:.1f},{G-24:.1f} C{ac+12:.1f},{G-10:.1f} {ac+20:.1f},{G+2:.1f} {ac+32:.1f},{G+3:.1f}"):
                p.line(d, 4.8, INK)
                p.line(d, 2.2, COL["trim"])
        elif n == 1:
            p.part("tape", f'<rect x="{toe-20:.1f}" y="{G-14:.1f}" width="16" height="11" rx="2" transform="rotate(-8 {toe-12:.1f} {G-8:.1f})"/>', shade=False)
            p.line(f"M{toe-18:.1f},{G-12:.1f} l11,7 M{toe-7:.1f},{G-13:.1f} l-11,7", 1.3)


def leg_side(p, o, x, dx_knee, dx_ank, far_=False):
    th, sn = o["thigh"], o["shin"]
    knee = (x + dx_knee, (HEM + ANK) / 2)
    ank = (x + dx_ank, ANK - 4)
    p.part("jog", limb((x, HEM - 6), knee, *th, bias=0.4))
    p.part("jog", limb(knee, ank, *sn, bias=0.3))
    p.part("jog", f'<rect x="{ank[0]-sn[2]/2-5:.1f}" y="{ANK-12:.1f}" width="{sn[2]+10:.1f}" height="14" rx="7"/>')
    if not far_:
        p.line(f"M{x-2:.1f},{HEM:.1f} L{ank[0]-2:.1f},{ANK-12:.1f}", 2.6, COL["trim"])
        p.line(f"M{x+3:.1f},{HEM+2:.1f} L{ank[0]+3:.1f},{ANK-12:.1f}", 2.2, COL["trim"])
    shoe_side(p, o, ank[0], far_)


def _side_face(p, cx, top, w, expr, lashes=False):
    ex, ey = cx + w * 0.32, top + 0.68 * H
    blush = f'<ellipse cx="{cx+w*0.24:.1f}" cy="{top+0.81*H:.1f}" rx="9" ry="5" fill="{COL["blush"]}" fill-opacity="0.55"/>'
    if expr == "sleepy":
        p.line(f"M{ex-8:.1f},{ey-1:.1f} Q{ex:.1f},{ey+6:.1f} {ex+8:.1f},{ey-1:.1f}", 3.2, COL["eye"])
        p.line(f"M{ex-8:.1f},{ey-13:.1f} L{ex+7:.1f},{ey-15:.1f}", 3.4)
        # sleep bubble from the nose (layer "bubble": grows and shrinks with the breath)
        bx, by = cx + w * 0.56, top + 0.76 * H
        p.ink(blush + f'<g class="bubble" style="transform-origin:{bx-8:.1f}px {by+4:.1f}px">'
              f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="10" fill="#DFF1FA" fill-opacity="0.85" stroke="{INK}" stroke-width="1.8"/>'
              f'<circle cx="{bx+3:.1f}" cy="{by-4:.1f}" r="2.6" fill="#fff"/></g>')
        p.line(f"M{cx+w*0.37:.1f},{top+0.86*H:.1f} q4,2 6,0", 2.4)
        return
    if expr == "struggling":
        p.line(f"M{ex-7:.1f},{ey-6:.1f} L{ex+6:.1f},{ey:.1f} L{ex-7:.1f},{ey+6:.1f}", 3.6, COL["eye"])
        p.line(f"M{ex-8:.1f},{ey-14:.1f} L{ex+8:.1f},{ey-18:.1f}", 4.2)
        y0 = top + 0.82 * H
        p.ink(f'<rect x="{cx+w*0.33:.1f}" y="{y0:.1f}" width="14" height="10" rx="3" fill="#fff" stroke="{INK}" stroke-width="2"/>'
              f'<path d="M{cx+w*0.33:.1f},{y0+5:.1f} l14,0 M{cx+w*0.33+7:.1f},{y0:.1f} l0,10" stroke="{INK}" stroke-width="1.4"/>' + blush)
        p.ink(f'<path d="M{cx-w*0.05:.1f},{top+0.18*H:.1f} q7,10 0,14 q-7,-4 0,-14 Z" fill="#BFE3F2" stroke="{INK}" stroke-width="1.8"/>')
        return
    p.ink(f'<ellipse cx="{ex:.1f}" cy="{ey:.1f}" rx="{0.045*W:.1f}" ry="{0.088*H:.1f}" fill="{COL["eye"]}"/>'
          f'<circle cx="{ex+2:.1f}" cy="{ey-5:.1f}" r="2.8" fill="#fff"/>')
    p.line(f"M{ex-8:.1f},{ey-16:.1f} L{ex+7:.1f},{ey-14:.1f}", 4.2)
    if lashes:   # in profile the flick sits at the back corner of the eye
        p.line(f"M{ex-5:.1f},{ey-8:.1f} q-4,-1 -8,-5", 2.4, COL["eye"])
    p.line(f"M{cx+w*0.36:.1f},{top+0.85*H:.1f} q5,1 9,-3", 2.6)
    p.ink(blush)


def _side_face_shape(cx, top, w):
    return (f'<path d="M{cx-w*0.30:.1f},{top+0.30*H:.1f} C{cx-w*0.10:.1f},{top+0.04*H:.1f} {cx+w*0.46:.1f},{top+0.06*H:.1f} {cx+w*0.48:.1f},{top+0.46*H:.1f} '
            f'C{cx+w*0.52:.1f},{top+0.66*H:.1f} {cx+w*0.50:.1f},{top+0.86*H:.1f} {cx+w*0.30:.1f},{top+0.97*H:.1f} '
            f'C{cx+w*0.10:.1f},{top+1.03*H:.1f} {cx-w*0.24:.1f},{top+0.96*H:.1f} {cx-w*0.34:.1f},{top+0.72*H:.1f} Z"/>')


def head_side(p, o, expr="ready"):
    if o.get("who") == "her":
        return head_side_her(p, o, expr)
    cx, top = CX + 2, TOP
    w = W * 0.92
    back = tufts(cx - 6, top + 0.48 * H, w / 2 + 6, 0.52 * H, 235, 40, 12, 10, -0.25, 1)
    back += f"L{cx+w*0.30:.1f},{top+0.30*H:.1f} L{cx-w*0.10:.1f},{top+0.70*H:.1f} Z"
    p.part("hair", f'<path d="{back}"/>', shade=False)
    p.open("tails", (cx - w * 0.42, top + 0.48 * H))
    tails(p, cx - w * 0.42, top + 0.48 * H)
    p.close()
    p.part("skin", _side_face_shape(cx, top, w), dx=-7, dy=-3)
    # tiny nose bump
    p.part("skin", f'<path d="M{cx+w*0.47:.1f},{top+0.66*H:.1f} q6,3 0,7 Z"/>', shade=False)
    p.part("skin", f'<ellipse cx="{cx-w*0.10:.1f}" cy="{top+0.66*H:.1f}" rx="11" ry="14"/>', shade=False)
    p.line(f"M{cx-w*0.10-3:.1f},{top+0.61*H:.1f} q-4,6 0,12", 1.8)
    # fringe hanging over the forehead at the front
    front = tufts(cx + 4, top + 0.48 * H, w / 2 - 2, 0.48 * H, 130, 15, 6, 10, 0.45, 2)
    front += f"L{cx+w*0.42:.1f},{top+0.48*H:.1f} L{cx-w*0.05:.1f},{top+0.40*H:.1f} Z"
    p.part("hair", f'<path d="{front}"/>', shade=False)
    band = (f'<path d="M{cx-w*0.40:.1f},{top+0.40*H:.1f} L{cx+w*0.50:.1f},{top+0.34*H:.1f} L{cx+w*0.51:.1f},{top+0.47*H:.1f} '
            f'L{cx-w*0.38:.1f},{top+0.53*H:.1f} Z"/>')
    p.part("gold", band, dx=-3, dy=-5)
    p.line(f"M{cx-w*0.39:.1f},{top+0.465*H:.1f} L{cx+w*0.505:.1f},{top+0.405*H:.1f}", 4.5, COL["tee"])
    for bx in (cx + w * 0.18, cx + w * 0.38):
        by = top + 0.30 * H
        p.part("hair", f'<path d="M{bx-6:.1f},{by:.1f} Q{bx+4:.1f},{by+14:.1f} {bx+12:.1f},{by+24:.1f} Q{bx+6:.1f},{by+10:.1f} {bx+6:.1f},{by-2:.1f} Z"/>', shade=False)
    p.line(f"M{cx-w*0.30:.1f},{top+0.08*H:.1f} Q{cx-w*0.05:.1f},{top-0.05*H:.1f} {cx+w*0.20:.1f},{top+0.00*H:.1f}", 3.5, COL["hairhi"])
    if p.outline:
        return
    _side_face(p, cx, top, w, expr)


def head_side_her(p, o, expr="ready"):
    """Her profile (facing screen right): ponytail from the crown sweeping back to screen left, bangs at the front."""
    cx, top = CX + 2, TOP
    w = W * 0.92
    sx, sy = cx - w * 0.22, top + 0.02 * H
    # gravity: when the head tilts (poses.head_at sets pony_tilt), the tail is turned back so it still hangs down
    gt = o.get("pony_tilt", 0)
    p.raw(f'<g transform="rotate({gt:.1f} {sx:.1f} {sy:.1f})">')
    p.open("pony", (sx, sy))
    pony_shape(p, sx, sy, flip=-1)
    p.close()
    p.raw('</g>')
    back = tufts(cx - 6, top + 0.48 * H, w / 2 + 5, 0.52 * H, 235, 40, 8, 5, -0.25, 1)
    back += f"L{cx+w*0.30:.1f},{top+0.30*H:.1f} L{cx-w*0.10:.1f},{top+0.80*H:.1f} Z"
    p.part("hair", f'<path d="{back}"/>', shade=False)
    p.part("skin", _side_face_shape(cx, top, w), dx=-7, dy=-3)
    p.part("skin", f'<path d="M{cx+w*0.47:.1f},{top+0.66*H:.1f} q6,3 0,7 Z"/>', shade=False)
    p.part("skin", f'<ellipse cx="{cx-w*0.10:.1f}" cy="{top+0.66*H:.1f}" rx="11" ry="14"/>', shade=False)
    p.line(f"M{cx-w*0.10-3:.1f},{top+0.61*H:.1f} q-4,6 0,12", 1.8)
    stud(p, cx - w * 0.10, top + 0.77 * H)
    # hair over the whole crown (from the nape round to the forehead), the bangs falling over the forehead,
    # and the hairline running down behind the ear, so no skin shows on the back of the head
    front = tufts(cx - 2, top + 0.48 * H, w / 2 + 3, 0.51 * H, 215, 12, 7, 4, 0.40, 2)
    front += (f"L{cx+w*0.47:.1f},{top+0.50*H:.1f} Q{cx+w*0.36:.1f},{top+0.36*H:.1f} {cx+w*0.20:.1f},{top+0.30*H:.1f} "
              f"Q{cx+w*0.04:.1f},{top+0.34*H:.1f} {cx-w*0.04:.1f},{top+0.42*H:.1f} "
              f"Q{cx-w*0.12:.1f},{top+0.48*H:.1f} {cx-w*0.17:.1f},{top+0.54*H:.1f} "
              f"Q{cx-w*0.24:.1f},{top+0.66*H:.1f} {cx-w*0.21:.1f},{top+0.86*H:.1f} "
              f"L{cx-w*0.42:.1f},{top+0.82*H:.1f} Z")
    p.part("hair", f'<path d="{front}"/>', shade=False)
    # strands sweeping from the forehead back to the scrunchie
    for k in (0.10, 0.28):
        p.line(f"M{cx+w*(0.20-k):.1f},{top+(0.30+k*0.3)*H:.1f} Q{cx-w*0.08:.1f},{top+(0.14+k*0.2)*H:.1f} {sx+6:.1f},{sy+8:.1f}", 2,
               COL["hairhi"], extra='stroke-opacity="0.8"')
    # (no side lock in profile: in front of the ear it reads as a stripe across the cheek)
    p.line(f"M{cx-w*0.30:.1f},{top+0.10*H:.1f} Q{cx-w*0.05:.1f},{top-0.04*H:.1f} {cx+w*0.22:.1f},{top+0.02*H:.1f}", 3.5, COL["hairhi"])
    C._scrunchie(p, sx, sy, tilt=40)
    if p.outline:
        return
    _side_face(p, cx, top, w, expr, lashes=True)


def side(p, n, path="lean", who="him"):
    o = C.stage(n, path, who)
    her = who == "her"
    cx = CX
    chub = bool(o.get("belly"))
    t = {1: 0, 2: 0.5, 3: 1}[n]
    dc = (42 + (70 - 42) * t) if her else (46 + (86 - 46) * t)   # chest depth
    dw = (38 + (48 - 38) * t) if her else (40 + (54 - 40) * t)
    far(p, True)
    C.arm(p, o, cx - 4, SH + 12, 10, 2, -1)
    leg_side(p, o, cx - 6, -4, -10, far_=True)
    far(p, False)
    leg_side(p, o, cx + 2, 4, 2)
    p.cast("jog", f'<rect x="{cx-dw*0.55:.1f}" y="{HEM-6:.1f}" width="{dw*1.1:.1f}" height="14" rx="6"/>')
    p.part("skin", f'<rect x="{cx-8:.1f}" y="{SH-20:.1f}" width="{20 if her else 24}" height="28"/>', shade=False)
    if chub:
        # round tummy pushing the tee forward, flat back
        p.part("tee", f'<path d="M{cx-28:.1f},{SH:.1f} Q{cx:.1f},{SH-6:.1f} {cx+18:.1f},{SH-1:.1f} Q{cx+34:.1f},{SH+12:.1f} {cx+36:.1f},{SH+28:.1f} '
                      f'C{cx+62:.1f},{SH+46:.1f} {cx+62:.1f},{HEM-10:.1f} {cx+30:.1f},{HEM+4:.1f} Q{cx:.1f},{HEM+10:.1f} {cx-28:.1f},{HEM+1:.1f} '
                      f'Q{cx-36:.1f},{HEM-30:.1f} {cx-34:.1f},{SH+40:.1f} Q{cx-36:.1f},{SH+10:.1f} {cx-28:.1f},{SH:.1f} Z"/>', dx=-10, dy=-3)
        p.line(f"M{cx-26:.1f},{HEM-6:.1f} Q{cx+4:.1f},{HEM+4:.1f} {cx+30:.1f},{HEM-4:.1f}", 4.5, COL["trim"])
    else:
        p.part("tee", f'<path d="M{cx-dc*0.42:.1f},{SH:.1f} Q{cx:.1f},{SH-6:.1f} {cx+dc*0.34:.1f},{SH-1:.1f} '
                      f'Q{cx+dc*0.62:.1f},{SH+22:.1f} {cx+dc*0.50:.1f},{SH+46:.1f} Q{cx+dw*0.48:.1f},{HEM-20:.1f} {cx+dw*0.52+3:.1f},{HEM:.1f} '
                      f'Q{cx:.1f},{HEM+6:.1f} {cx-dw*0.52-3:.1f},{HEM:.1f} Q{cx-dw*0.52:.1f},{HEM-24:.1f} {cx-dc*0.48:.1f},{SH+40:.1f} '
                      f'Q{cx-dc*0.56:.1f},{SH+12:.1f} {cx-dc*0.42:.1f},{SH:.1f} Z"/>', dx=-10, dy=-3)
    p.part("trim", f'<path d="M{cx-6:.1f},{SH-4:.1f} Q{cx+8:.1f},{SH+4:.1f} {cx+dc*0.30:.1f},{SH-2:.1f} L{cx+dc*0.28:.1f},{SH-7:.1f} '
                   f'Q{cx+8:.1f},{SH-2:.1f} {cx-6:.1f},{SH-9:.1f} Z"/>', shade=False)
    if n == 3:
        p.part("towel", f'<path d="M{cx-14:.1f},{SH-16:.1f} Q{cx+4:.1f},{SH-6:.1f} {cx+16:.1f},{SH-12:.1f} L{cx+24:.1f},{SH+38:.1f} '
                        f'L{cx+8:.1f},{SH+40:.1f} L{cx+4:.1f},{SH-2:.1f} Q{cx-6:.1f},{SH-2:.1f} {cx-18:.1f},{SH-8:.1f} Z"/>')
        p.line(f"M{cx+9:.1f},{SH+24:.1f} l14,-1 M{cx+10:.1f},{SH+30:.1f} l14,-1", 2.6, COL["tee"])
    # near arm (his left) with the watch, hanging slightly forward
    C.arm(p, o, cx + 2, SH + 12, 8, 16, 1, watch=True)
    head_side(p, o)


# ---------- back view ----------

def head_back(p, o):
    cx, top = CX, TOP
    tails(p, cx - W / 2 + 2, top + 0.47 * H)
    back = tufts(cx, top + 0.50 * H, W / 2 + 5, 0.56 * H, 205, -25, 15, 10, 0.30, 0)
    back += f"L{cx+W*0.40:.1f},{top+0.74*H:.1f} Q{cx:.1f},{top+0.86*H:.1f} {cx-W*0.40:.1f},{top+0.74*H:.1f} Z"
    p.part("hair", f'<path d="{back}"/>', shade=False)
    for s in (-1, 1):
        p.part("skin", f'<ellipse cx="{cx+s*(W/2+2):.1f}" cy="{top+0.66*H:.1f}" rx="10" ry="13"/>', shade=False)
    # nape tufts
    nape = tufts(cx, top + 0.64 * H, W * 0.36, 0.16 * H, 200, 340, 6, 6, 0.5, 2)
    p.part("hair", f'<path d="{nape} Z"/>', shade=False)
    band = (f'<path d="M{cx-W/2-3:.1f},{top+0.40*H:.1f} Q{cx:.1f},{top+0.26*H:.1f} {cx+W/2+3:.1f},{top+0.40*H:.1f} '
            f'L{cx+W/2+3:.1f},{top+0.53*H:.1f} Q{cx:.1f},{top+0.40*H:.1f} {cx-W/2-3:.1f},{top+0.53*H:.1f} Z"/>')
    p.part("gold", band, dx=-3, dy=-5)
    p.line(f"M{cx-W/2-2:.1f},{top+0.465*H:.1f} Q{cx:.1f},{top+0.33*H:.1f} {cx+W/2+2:.1f},{top+0.465*H:.1f}", 4.5, COL["tee"])
    p.part("gold", f'<circle cx="{cx-W/2+2:.1f}" cy="{top+0.47*H:.1f}" r="7"/>', shade=False)
    p.line(f"M{cx-W*0.25:.1f},{top+0.10*H:.1f} Q{cx:.1f},{top-0.02*H:.1f} {cx+W*0.20:.1f},{top+0.06*H:.1f}", 3.5, COL["hairhi"])
    p.line(f"M{cx-W*0.30:.1f},{top+0.66*H:.1f} q{W*0.10:.1f},-6 {W*0.18:.1f},0 M{cx+W*0.06:.1f},{top+0.66*H:.1f} q{W*0.10:.1f},-6 {W*0.20:.1f},2",
           2.6, COL["hairhi"])


def head_back_her(p, o):
    """Drawn in front layout, then mirrored by back(): smooth back of the head, the ponytail falling
    over it from the scrunchie (same spot as the front view, so it lands on the right side)."""
    cx, top = CX, TOP
    sx, sy = C.PONY
    back = tufts(cx, top + 0.50 * H, W / 2 + 4, 0.56 * H, 210, -30, 9, 5, 0.35, 2)
    back += f"L{cx+W*0.42:.1f},{top+0.80*H:.1f} Q{cx:.1f},{top+0.90*H:.1f} {cx-W*0.42:.1f},{top+0.80*H:.1f} Z"
    p.part("hair", f'<path d="{back}"/>', shade=False)
    for s in (-1, 1):
        p.part("skin", f'<ellipse cx="{cx+s*(W/2+2):.1f}" cy="{top+0.66*H:.1f}" rx="10" ry="13"/>', shade=False)
        stud(p, cx + s * (W / 2 + 2), top + 0.76 * H)
    # hair gathered up towards the scrunchie
    for dx in (-0.30, -0.12, 0.08):
        p.line(f"M{cx+W*dx:.1f},{top+0.78*H:.1f} Q{cx+W*(dx+0.10):.1f},{top+0.40*H:.1f} {sx-6:.1f},{sy+10:.1f}", 2.2, COL["hairhi"],
               extra='stroke-opacity="0.8"')
    p.line(f"M{cx-W*0.25:.1f},{top+0.12*H:.1f} Q{cx-W*0.05:.1f},{top+0.00*H:.1f} {cx+W*0.10:.1f},{top+0.02*H:.1f}", 3.5, COL["hairhi"])
    # the ponytail falls down her back, over the back hair
    p.part("hair", f'<path d="M{sx-14:.1f},{sy+4:.1f} C{sx-6:.1f},{sy-22:.1f} {sx+30:.1f},{sy-20:.1f} {sx+34:.1f},{sy+16:.1f} '
                   f'C{sx+40:.1f},{sy+60:.1f} {sx+24:.1f},{sy+100:.1f} {sx+34:.1f},{sy+132:.1f} '
                   f'C{sx+12:.1f},{sy+118:.1f} {sx+2:.1f},{sy+96:.1f} {sx+4:.1f},{sy+70:.1f} '
                   f'C{sx+4:.1f},{sy+40:.1f} {sx-10:.1f},{sy+24:.1f} {sx-14:.1f},{sy+4:.1f} Z"/>', shade=False)
    p.line(f"M{sx+16:.1f},{sy:.1f} C{sx+26:.1f},{sy+30:.1f} {sx+18:.1f},{sy+70:.1f} {sx+22:.1f},{sy+104:.1f}", 2.2, COL["hairhi"])
    C._scrunchie(p, sx, sy, tilt=-10)


def back(p, n, path="lean", who="him"):
    o = C.stage(n, path, who)
    her = who == "her"
    cx = CX
    p.raw(f'<g transform="translate({2*cx} 0) scale(-1 1)">')
    C.leg(p, o, -1, "ready")
    C.leg(p, o, 1, "ready")
    p.cast("jog", f'<rect x="{cx-o["ww"]-6:.1f}" y="{HEM-6:.1f}" width="{2*o["ww"]+12:.1f}" height="14" rx="6"/>')
    nw = 22 if her else 26
    p.part("skin", f'<rect x="{cx-nw/2:.1f}" y="{SH-20:.1f}" width="{nw}" height="28"/>', shade=False)
    torso(p, o, cx, back=True)
    if n == 3:
        tw = 30 if her else 34
        p.part("towel", f'<path d="M{cx-tw:.1f},{SH-6:.1f} Q{cx:.1f},{SH+12:.1f} {cx+tw:.1f},{SH-6:.1f} L{cx+tw-4:.1f},{SH-18:.1f} '
                        f'Q{cx:.1f},{SH-2:.1f} {cx-tw+4:.1f},{SH-18:.1f} Z"/>')
        p.line(f"M{cx-tw+8:.1f},{SH-6:.1f} Q{cx:.1f},{SH+8:.1f} {cx+tw-8:.1f},{SH-6:.1f}", 2.4, COL["tee"])
    C.arm(p, o, cx - (o["sw"] - 8), SH + 12, o["arm_out"], 6, -1, band=(n >= 2))
    C.arm(p, o, cx + (o["sw"] - 8), SH + 12, o["arm_out"], 6, 1, watch=True)
    (head_back_her if her else head_back)(p, o)
    p.raw('</g>')


VIEWS = {"front": lambda p, n, who="him": C.figure(p, n, "ready", who=who),
         "threeq": lambda p, n, who="him": threeq(p, n, who=who),
         "side": lambda p, n, who="him": side(p, n, who=who),
         "back": lambda p, n, who="him": back(p, n, who=who),
         "chubby_front": lambda p, n, who="him": C.figure(p, 1, "ready", "chubby", who=who),
         "chubby_side": lambda p, n, who="him": side(p, 1, "chubby", who=who)}


def render(view, n, uid, who="him"):
    a, b = VP(True, uid + "o"), VP(False, uid)
    VIEWS[view](a, n, who)
    VIEWS[view](b, n, who)
    return (f'<g stroke="{INK}" stroke-width="6" stroke-linejoin="round">{"".join(a.out)}</g><g>{"".join(b.out)}</g>')


def svg(view, n, who="him"):
    uid = f"{view[0]}{n}" if who == "him" else f"h{view[0]}{n}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 -10 280 400" width="280" height="400">'
            f'{render(view, n, uid, who)}</svg>')
