"""Lock In Mode characters, chibi version (about 2.5 heads tall).

One set of parts, build stages driven by numbers: Slim or Chubby (fat-loss goal) -> Athletic -> Buff,
an outline pass in soft brown ink, then flat colour with top-left light shading.
Two characters share the rig (pick your buddy, 2026-12-03): who="him" (Mr. Locked-In) and
who="her" (Ms. Locked-In). Same parts and stages; her own numbers, head, hair and small props.
"""
import math

INK = "#3A2A20"
COL = dict(skin="#E2AE85", tee="#E14705", trim="#FFF1D6", jog="#3B3230", hair="#3A2A20",
           hairhi="#6A5240", shoe="#F6EFE2", sole="#D9CDBA", gold="#FFB800", watch="#1E1814",
           screen="#8FB8A8", blush="#E8836A", towel="#FFF6E6", tape="#BDB6A8", eye="#24180F")
SHADE = dict(skin="#C48A62", tee="#B33A05", jog="#27211F", shoe="#DCCFBB", gold="#D49A00",
             towel="#E6D6BC", trim="#E9D3AE")
G = 372.0  # ground


def rot(v, a):
    r = math.radians(a)
    return (v[0] * math.cos(r) - v[1] * math.sin(r), v[0] * math.sin(r) + v[1] * math.cos(r))


def limb(p0, p1, w0, wm, w1, bias=0.5):
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1
    nx, ny = -dy / L, dx / L
    h0, hm, h1 = w0 / 2, wm / 2, w1 / 2
    mx, my = x0 + dx * bias, y0 + dy * bias
    k = 2 * hm - (h0 + h1) / 2
    return (f'<path d="M{x0+nx*h0:.1f},{y0+ny*h0:.1f} Q{mx+nx*k:.1f},{my+ny*k:.1f} {x1+nx*h1:.1f},{y1+ny*h1:.1f} '
            f'L{x1-nx*h1:.1f},{y1-ny*h1:.1f} Q{mx-nx*k:.1f},{my-ny*k:.1f} {x0-nx*h0:.1f},{y0-ny*h0:.1f} Z"/>'
            f'<circle cx="{x0:.1f}" cy="{y0:.1f}" r="{h0:.1f}"/><circle cx="{x1:.1f}" cy="{y1:.1f}" r="{h1:.1f}"/>')


class Pnt:
    def __init__(self, outline, uid, layers=False):
        self.outline, self.out, self.n, self.uid, self.layers = outline, [], 0, uid, layers

    def open(self, name, origin=None):
        """Start a named layer (animation group). origin = its pivot in user units."""
        if self.layers:
            st = f' style="transform-origin:{origin[0]:.1f}px {origin[1]:.1f}px"' if origin else ""
            self.out.append(f'<g class="{name}"{st}>')

    def close(self):
        if self.layers:
            self.out.append('</g>')

    def raw(self, s):
        self.out.append(s)

    def part(self, key, svg, shade=True, dx=-6, dy=-5):
        if self.outline:
            self.out.append(f'<g fill="{INK}">{svg}</g>')
            return
        self.out.append(f'<g fill="{COL[key]}">{svg}</g>')
        if shade and key in SHADE:
            self.n += 1
            mid = f"{self.uid}m{self.n}"
            self.out.append(
                f'<mask id="{mid}" maskUnits="userSpaceOnUse" x="-100" y="-150" width="500" height="700">'
                f'<g fill="#fff">{svg}</g><g fill="#000" transform="translate({dx},{dy})">{svg}</g></mask>'
                f'<g mask="url(#{mid})" fill="{SHADE[key]}">{svg}</g>')

    def cast(self, key, svg):
        if not self.outline:
            self.out.append(f'<g fill="{SHADE[key]}">{svg}</g>')

    def line(self, d, w=2.2, color=INK, extra=""):
        if not self.outline:
            self.out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{w}" '
                            f'stroke-linecap="round" stroke-linejoin="round" {extra}/>')

    def ink(self, svg):
        if not self.outline:
            self.out.append(svg)


SLIM = dict(sw=40, ww=37, delt=12, ua=(15, 15, 13), fa=(13, 13, 11), sleeve=27, loose=9, hand=11,
            hip=17, thigh=(30, 30, 27), shin=(27, 27, 25), arm_out=12)
BUFF = dict(sw=64, ww=44, delt=21, ua=(32, 38, 24), fa=(25, 29, 18), sleeve=22, loose=0, hand=13.5,
            hip=21, thigh=(42, 44, 34), shin=(34, 36, 29), arm_out=24)


# chubby path (fat-loss goal): Chubby -> Athletic -> Buff. Only the starting body differs;
# from stage 2 on both paths are the same character (Shawaiz, 2026-12-01).
CHUB = dict(sw=58, ww=62, delt=17, ua=(26, 27, 24), fa=(24, 24, 20), sleeve=22, loose=0, hand=13.5,
            hip=22, thigh=(50, 50, 46), shin=(46, 46, 40), arm_out=7, fore=2, arm_px=9, belly=72, cheek=15)

# Ms. Locked-In (2026-12-03): the same three stages and the same Slim/Chubby starts (Shawaiz's choice).
# Narrower shoulders than his; strength shows in round delts and arms, posture and gear, never a
# smaller waist: her waist and hips stay the same from Athletic to Buff.
HER_SLIM = dict(sw=37, ww=34, delt=11, ua=(14, 14, 12), fa=(12, 12, 10), sleeve=27, loose=9, hand=10.5,
                hip=17, thigh=(30, 30, 27), shin=(26, 26, 24), arm_out=12)
HER_BUFF = dict(sw=55, ww=40, delt=18, ua=(27, 31, 21), fa=(22, 25, 17), sleeve=22, loose=0, hand=12.5,
                hip=21, thigh=(42, 44, 34), shin=(33, 35, 28), arm_out=20)
HER_CHUB = dict(sw=52, ww=58, delt=16, ua=(24, 25, 22), fa=(22, 22, 19), sleeve=22, loose=0, hand=12.5,
                hip=22, thigh=(48, 48, 44), shin=(44, 44, 38), arm_out=7, fore=2, arm_px=9, belly=66, cheek=13)

BODIES = {"him": (SLIM, BUFF, CHUB), "her": (HER_SLIM, HER_BUFF, HER_CHUB)}


def stage(n, path="lean", who="him"):
    slim, buff, chub = BODIES[who]
    if path == "chubby" and n == 1:
        o = dict(chub)
    else:
        t = {1: 0.0, 2: 0.5, 3: 1.0}[n]
        o = {}
        for k, v in slim.items():
            w = buff[k]
            o[k] = tuple(a + (b - a) * t for a, b in zip(v, w)) if isinstance(v, tuple) else v + (w - v) * t
    o["n"], o["path"], o["who"] = n, path, who
    return o


# head geometry
CX, TOP, H, W = 150.0, 40.0, 132.0, 146.0
SH, HEM, ANK = 170.0, 252.0, 346.0


def tufts(cx, cy, rx, ry, a0, a1, count, out, lean, seed):
    """Jagged hair edge from angle a0 to a1 (degrees, maths convention, y up)."""
    lens = [1.0, 0.7, 1.15, 0.8, 1.0, 0.65, 1.1, 0.85, 0.95, 0.75, 1.05, 0.9]
    step = (a1 - a0) / count
    pts = []
    for i in range(count + 1):
        a = math.radians(a0 + i * step)
        pts.append((cx + rx * math.cos(a), cy - ry * math.sin(a)))
    d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f} "
    for i in range(count):
        am = math.radians(a0 + (i + 0.5 + lean) * step)
        L = out * lens[(i + seed) % len(lens)]
        tip = (cx + (rx + L) * math.cos(am), cy - (ry + L) * math.sin(am))
        c1 = ((pts[i][0] + tip[0]) / 2 + (tip[1] - pts[i][1]) * 0.12, (pts[i][1] + tip[1]) / 2 - (tip[0] - pts[i][0]) * 0.12)
        d += f"Q{c1[0]:.1f},{c1[1]:.1f} {tip[0]:.1f},{tip[1]:.1f} "
        d += f"Q{(tip[0]+pts[i+1][0])/2:.1f},{(tip[1]+pts[i+1][1])/2:.1f} {pts[i+1][0]:.1f},{pts[i+1][1]:.1f} "
    return d


def _face_shape(cx, top, ck):
    return (f'<path d="M{cx-W/2:.1f},{top+0.45*H:.1f} C{cx-W/2:.1f},{top+0.05*H:.1f} {cx+W/2:.1f},{top+0.05*H:.1f} {cx+W/2:.1f},{top+0.45*H:.1f} '
            f'C{cx+W/2+ck:.1f},{top+0.80*H:.1f} {cx+W*0.30+ck*1.6:.1f},{top+H+ck*0.3:.1f} {cx:.1f},{top+H+ck*0.3:.1f} '
            f'C{cx-W*0.30-ck*1.6:.1f},{top+H+ck*0.3:.1f} {cx-W/2-ck:.1f},{top+0.80*H:.1f} {cx-W/2:.1f},{top+0.45*H:.1f} Z"/>')


def head(p, o, expr):
    if o.get("who") == "her":
        return head_her(p, o, expr)
    cx, top = CX, TOP
    ck = o.get("cheek", 0)
    # headband tails behind the head (screen left), flicking out
    # back hair: messy mass with tufts all round the top
    back = tufts(cx, top + 0.50 * H, W / 2 + 5, 0.56 * H, 205, -25, 15, 10, 0.30, 0)
    back += f"L{cx+W*0.40:.1f},{top+0.80*H:.1f} L{cx-W*0.40:.1f},{top+0.80*H:.1f} Z"
    p.part("hair", f'<path d="{back}"/>', shade=False)
    tl = (cx - W / 2 + 2, top + 0.47 * H)
    p.open("tails", tl)
    p.part("gold", f'<path d="M{tl[0]:.1f},{tl[1]-4:.1f} C{tl[0]-14:.1f},{tl[1]:.1f} {tl[0]-18:.1f},{tl[1]+14:.1f} {tl[0]-30:.1f},{tl[1]+26:.1f} '
                   f'L{tl[0]-20:.1f},{tl[1]+30:.1f} C{tl[0]-10:.1f},{tl[1]+18:.1f} {tl[0]-6:.1f},{tl[1]+8:.1f} {tl[0]+2:.1f},{tl[1]+6:.1f} Z"/>'
                   f'<path d="M{tl[0]:.1f},{tl[1]:.1f} C{tl[0]-10:.1f},{tl[1]+8:.1f} {tl[0]-6:.1f},{tl[1]+22:.1f} {tl[0]-12:.1f},{tl[1]+38:.1f} '
                   f'L{tl[0]-2:.1f},{tl[1]+38:.1f} C{tl[0]+2:.1f},{tl[1]+22:.1f} {tl[0]:.1f},{tl[1]+10:.1f} {tl[0]+4:.1f},{tl[1]+6:.1f} Z"/>', shade=False)
    p.close()
    # ears
    for s in (-1, 1):
        p.part("skin", f'<ellipse cx="{cx+s*W/2:.1f}" cy="{top+0.66*H:.1f}" rx="11" ry="14"/>', shade=False)
        p.line(f"M{cx+s*(W/2+3):.1f},{top+0.61*H:.1f} q{s*4:.1f},6 0,12", 1.8)
    # face
    p.part("skin", _face_shape(cx, top, ck), dx=-8, dy=-3)
    # front hair: top mass + side locks, the fringe swept to screen right
    front = tufts(cx, top + 0.50 * H, W / 2 - 2, 0.50 * H, 178, 2, 11, 9, 0.40, 3)
    front += f"L{cx+W/2-2:.1f},{top+0.52*H:.1f} Q{cx:.1f},{top+0.20*H:.1f} {cx-W/2+2:.1f},{top+0.56*H:.1f} Z"
    p.part("hair", f'<path d="{front}"/>', shade=False)
    # shadow on the forehead under the band
    p.cast("skin", f'<path d="M{cx-W/2+4:.1f},{top+0.50*H:.1f} Q{cx:.1f},{top+0.30*H:.1f} {cx+W/2-4:.1f},{top+0.50*H:.1f} '
                   f'L{cx+W/2-4:.1f},{top+0.56*H:.1f} Q{cx:.1f},{top+0.38*H:.1f} {cx-W/2+4:.1f},{top+0.56*H:.1f} Z"/>')
    # headband across the forehead
    band = (f'<path d="M{cx-W/2-3:.1f},{top+0.40*H:.1f} Q{cx:.1f},{top+0.16*H:.1f} {cx+W/2+3:.1f},{top+0.40*H:.1f} '
            f'L{cx+W/2+3:.1f},{top+0.53*H:.1f} Q{cx:.1f},{top+0.30*H:.1f} {cx-W/2-3:.1f},{top+0.53*H:.1f} Z"/>')
    p.part("gold", band, dx=-3, dy=-5)
    # brand-orange stripe through the band: keeps it apart from the skin in greyscale
    p.line(f"M{cx-W/2-2:.1f},{top+0.465*H:.1f} Q{cx:.1f},{top+0.23*H:.1f} {cx+W/2+2:.1f},{top+0.465*H:.1f}", 4.5, COL["tee"])
    # strands falling over the band
    for x0, ln in ((-0.20, 1.0), (0.04, 0.8), (0.26, 0.9)):
        bx, by = cx + x0 * W, top + 0.27 * H + abs(x0) * 18
        p.part("hair", f'<path d="M{bx-7:.1f},{by:.1f} Q{bx+2:.1f},{by+16*ln:.1f} {bx+9:.1f},{by+28*ln:.1f} '
                       f'Q{bx+6:.1f},{by+12*ln:.1f} {bx+8:.1f},{by-2:.1f} Z"/>', shade=False)
    # hair shine
    p.line(f"M{cx-W*0.30:.1f},{top+0.06*H:.1f} Q{cx-W*0.10:.1f},{top-0.06*H:.1f} {cx+W*0.10:.1f},{top-0.04*H:.1f}", 3.5, COL["hairhi"])
    p.line(f"M{cx+W*0.18:.1f},{top+0.00*H:.1f} q{W*0.08:.1f},{0.0:.1f} {W*0.14:.1f},{0.06*H:.1f}", 3, COL["hairhi"])
    if p.outline:
        return
    FACES.get(expr, FACES["ready"])(p, cx, top)
    for s_ in (-1, 1):
        p.ink(f'<ellipse cx="{cx+s_*0.32*W:.1f}" cy="{top+0.80*H:.1f}" rx="10" ry="5.5" fill="{COL["blush"]}" fill-opacity="0.55"/>')


# ---------- Ms. Locked-In's head ----------
PONY = (CX + W * 0.26, TOP + 0.06 * H)   # scrunchie on the crown, back and to screen right: the ponytail pivot
OPEN_EYES = ("ready", "locked", "neutral", "surprised", "content", "nod", "yes")   # proud/focused draw their own lids


def _scrunchie(p, x, y, r=15, tilt=-32):
    """Puffy gold scrunchie wrapped round the ponytail base, tilted along the tail, with a straight
    brand-orange stripe (keeps it apart from skin in greyscale, like his band) and gathered ruffles."""
    bumps = "".join(f'<circle cx="{x + r*0.78*math.cos(math.radians(a)):.1f}" cy="{y + r*0.30*math.sin(math.radians(a)):.1f}" r="{r*0.42:.1f}"/>'
                    for a in range(0, 360, 40))
    tf = f'transform="rotate({tilt} {x:.1f} {y:.1f})"'
    p.part("gold", f'<g {tf}>{bumps}</g>', dx=-2, dy=-3)
    p.line(f"M{x-r*1.05:.1f},{y:.1f} L{x+r*1.05:.1f},{y:.1f}", 3.4, COL["tee"], extra=tf)
    ticks = "".join(f"M{x+dx:.1f},{y+s*r*0.36:.1f} l{dx*0.15:.1f},{s*4:.1f} " for dx in (-r*0.7, -r*0.25, r*0.2, r*0.65) for s in (-1, 1))
    p.line(ticks, 1.4, extra=f'stroke-opacity="0.6" {tf}')


def pony(p, o):
    """High ponytail behind the head and arms: rises from the crown, arcs out to screen right, falls
    to a soft tip. Layer "pony" (pivot = the scrunchie) plays the follow-through his headband tails play;
    it sits in "headB" (same keyframes as "head") so it follows the head but stays behind raised arms."""
    sx, sy = PONY
    p.open("pony", PONY)
    shape = (f'<path d="M{sx-16:.1f},{sy+4:.1f} C{sx-6:.1f},{sy-34:.1f} {sx+50:.1f},{sy-38:.1f} {sx+68:.1f},{sy+6:.1f} '
             f'C{sx+82:.1f},{sy+40:.1f} {sx+70:.1f},{sy+74:.1f} {sx+78:.1f},{sy+104:.1f} '
             f'C{sx+62:.1f},{sy+94:.1f} {sx+54:.1f},{sy+80:.1f} {sx+52:.1f},{sy+60:.1f} '
             f'C{sx+48:.1f},{sy+80:.1f} {sx+40:.1f},{sy+88:.1f} {sx+30:.1f},{sy+96:.1f} '
             f'C{sx+42:.1f},{sy+64:.1f} {sx+44:.1f},{sy+30:.1f} {sx+24:.1f},{sy+12:.1f} '
             f'C{sx+12:.1f},{sy+4:.1f} {sx:.1f},{sy+10:.1f} {sx-16:.1f},{sy+4:.1f} Z"/>')
    p.part("hair", shape, shade=False)
    p.line(f"M{sx+18:.1f},{sy-14:.1f} C{sx+48:.1f},{sy-18:.1f} {sx+62:.1f},{sy+14:.1f} {sx+60:.1f},{sy+46:.1f}", 3, COL["hairhi"])
    p.line(f"M{sx+30:.1f},{sy+20:.1f} C{sx+40:.1f},{sy+38:.1f} {sx+40:.1f},{sy+56:.1f} {sx+36:.1f},{sy+74:.1f}", 1.8,
           extra='stroke-opacity="0.7"')
    p.close()


def head_her(p, o, expr):
    cx, top = CX, TOP
    ck = o.get("cheek", 0)
    sx, sy = PONY
    # (the ponytail itself is drawn by figure(), behind the arms: see pony())
    # back hair: smoother than his (fewer, softer tufts), down to the jaw at the sides
    back = tufts(cx, top + 0.50 * H, W / 2 + 4, 0.56 * H, 210, -30, 9, 5, 0.35, 2)
    back += f"L{cx+W*0.44:.1f},{top+0.86*H:.1f} L{cx-W*0.44:.1f},{top+0.86*H:.1f} Z"
    p.part("hair", f'<path d="{back}"/>', shade=False)
    # ears with a small gold stud
    for s in (-1, 1):
        p.part("skin", f'<ellipse cx="{cx+s*W/2:.1f}" cy="{top+0.66*H:.1f}" rx="11" ry="14"/>', shade=False)
        p.line(f"M{cx+s*(W/2+3):.1f},{top+0.61*H:.1f} q{s*4:.1f},6 0,12", 1.8)
        p.ink(f'<circle cx="{cx+s*(W/2+1):.1f}" cy="{top+0.76*H:.1f}" r="3.2" fill="{COL["gold"]}" stroke="{INK}" stroke-width="1.5"/>')
    p.part("skin", _face_shape(cx, top, ck), dx=-8, dy=-3)
    # shadow under the bangs
    p.cast("skin", f'<path d="M{cx-W/2+4:.1f},{top+0.56*H:.1f} Q{cx-W*0.22:.1f},{top+0.36*H:.1f} {cx+8:.1f},{top+0.34*H:.1f} '
                   f'Q{cx+W*0.24:.1f},{top+0.36*H:.1f} {cx+W/2-4:.1f},{top+0.54*H:.1f} L{cx+W/2-4:.1f},{top+0.60*H:.1f} '
                   f'Q{cx+W*0.24:.1f},{top+0.42*H:.1f} {cx+8:.1f},{top+0.40*H:.1f} Q{cx-W*0.22:.1f},{top+0.42*H:.1f} {cx-W/2+4:.1f},{top+0.62*H:.1f} Z"/>')
    # front hair: smooth top, curtain bangs parted just off centre (screen right of the middle)
    front = tufts(cx, top + 0.50 * H, W / 2 - 2, 0.50 * H, 178, 2, 7, 4, 0.40, 5)
    front += (f"L{cx+W/2-2:.1f},{top+0.58*H:.1f} Q{cx+W*0.22:.1f},{top+0.30*H:.1f} {cx+8:.1f},{top+0.27*H:.1f} "
              f"Q{cx-W*0.24:.1f},{top+0.30*H:.1f} {cx-W/2+2:.1f},{top+0.60*H:.1f} Z")
    p.part("hair", f'<path d="{front}"/>', shade=False)
    # side locks framing the face, in front of the ears
    for s in (-1, 1):
        x = cx + s * (W / 2 - 3)
        p.part("hair", f'<path d="M{x-s*10:.1f},{top+0.42*H:.1f} Q{x+s*6:.1f},{top+0.62*H:.1f} {x+s*2:.1f},{top+0.90*H:.1f} '
                       f'Q{x-s*6:.1f},{top+0.74*H:.1f} {x-s*14:.1f},{top+0.58*H:.1f} Z"/>', shade=False)
    # the part line and hair shine
    p.line(f"M{cx+8:.1f},{top+0.28*H:.1f} Q{cx+6:.1f},{top+0.12*H:.1f} {cx+14:.1f},{top+0.02*H:.1f}", 1.8, COL["hairhi"])
    p.line(f"M{cx-W*0.34:.1f},{top+0.12*H:.1f} Q{cx-W*0.18:.1f},{top-0.02*H:.1f} {cx-W*0.02:.1f},{top-0.03*H:.1f}", 3.5, COL["hairhi"])
    # the scrunchie sits on the crown, over the hair
    _scrunchie(p, sx, sy)
    if p.outline:
        return
    FACES.get(expr, FACES["ready"])(p, cx, top)
    if expr in OPEN_EYES or expr is None:
        # one lash flick at the outer top corner of each eye
        ey = top + 0.68 * H
        for s_ in (-1, 1):
            ex = cx + s_ * 0.21 * W
            x0, y0 = ex + s_ * 0.062 * W * 0.75, ey - 0.090 * H * 0.62
            p.line(f"M{x0:.1f},{y0:.1f} q{s_*3:.1f},-1 {s_*6:.1f},-4 M{x0-s_*3:.1f},{y0-2:.1f} l{s_*1.5:.1f},-4", 2.4, COL["eye"])
    for s_ in (-1, 1):
        p.ink(f'<ellipse cx="{cx+s_*0.32*W:.1f}" cy="{top+0.80*H:.1f}" rx="10" ry="5.5" fill="{COL["blush"]}" fill-opacity="0.55"/>')


def arm(p, o, px, py, a1, a2, s, hand="mitt", watch=False, band=False):
    d1 = rot((0, 1), -s * a1)
    d2 = rot((0, 1), -s * a2)
    L1, L2 = 40.0, 37.0
    e = (px + d1[0] * L1, py + d1[1] * L1)
    w = (e[0] + d2[0] * L2, e[1] + d2[1] * L2)
    ua, fa = o["ua"], o["fa"]
    p.part("skin", limb((px, py), e, *ua, bias=0.45))
    p.part("skin", limb(e, w, *fa, bias=0.3))
    nx, ny = -d1[1], d1[0]
    if o["n"] >= 2:
        m = (px + d1[0] * L1 * 0.62, py + d1[1] * L1 * 0.62)
        p.line(f"M{m[0]-s*nx*3:.1f},{m[1]-s*ny*3:.1f} q{d1[0]*6-s*nx*3:.1f},{d1[1]*6-s*ny*3:.1f} {d1[0]*12:.1f},{d1[1]*12:.1f}", 1.8)
        f0 = (e[0] + d2[0] * 10, e[1] + d2[1] * 10)
        p.line(f"M{f0[0]:.1f},{f0[1]:.1f} l{d2[0]*12+s*2:.1f},{d2[1]*12:.1f}", 1.6)
    wc = (e[0] + d2[0] * L2 * 0.84, e[1] + d2[1] * L2 * 0.84)
    ang = math.degrees(math.atan2(d2[1], d2[0])) - 90
    if watch:
        p.part("watch", f'<rect x="{wc[0]-fa[2]*0.65:.1f}" y="{wc[1]-5:.1f}" width="{fa[2]*1.3:.1f}" height="10" rx="3.5" transform="rotate({ang:.1f} {wc[0]:.1f} {wc[1]:.1f})"/>', shade=False)
        p.ink(f'<rect x="{wc[0]-4:.1f}" y="{wc[1]-3:.1f}" width="8" height="6" rx="1.4" fill="{COL["screen"]}" transform="rotate({ang:.1f} {wc[0]:.1f} {wc[1]:.1f})"/>')
    if band:
        p.part("gold", f'<rect x="{wc[0]-fa[2]*0.75:.1f}" y="{wc[1]-7:.1f}" width="{fa[2]*1.5:.1f}" height="14" rx="5" transform="rotate({ang:.1f} {wc[0]:.1f} {wc[1]:.1f})"/>')
    if o.get("who") == "her" and not watch:
        # her habit: a spare hair tie on the wrist (above the gold wristband from Athletic)
        tc = (e[0] + d2[0] * L2 * 0.58, e[1] + d2[1] * L2 * 0.58)
        p.part("tee", f'<rect x="{tc[0]-fa[1]*0.6:.1f}" y="{tc[1]-3:.1f}" width="{fa[1]*1.2:.1f}" height="6" rx="3" transform="rotate({ang:.1f} {tc[0]:.1f} {tc[1]:.1f})"/>', shade=False)
    # cast shadow below the sleeve, then the sleeve with a ringer trim
    sl, lo = o["sleeve"], o["loose"]
    p_top = (px - d1[0] * 6, py - d1[1] * 6)
    p_end = (px + d1[0] * sl, py + d1[1] * sl)
    p.cast("skin", f'<circle cx="{p_end[0]+d1[0]*4:.1f}" cy="{p_end[1]+d1[1]*4:.1f}" r="{ua[1]/2:.1f}"/>')
    p.part("tee", f'<circle cx="{px:.1f}" cy="{py-2:.1f}" r="{o["delt"]:.1f}"/>', shade=False)
    we = ua[1] + 6 + lo
    p.part("tee", limb(p_top, p_end, 2 * o["delt"] + 4 + lo * 0.2, 2 * o["delt"] + 2 + lo * 0.6, we, bias=0.5))
    t0 = (p_top[0] + (p_end[0] - p_top[0]) * 0.86, p_top[1] + (p_end[1] - p_top[1]) * 0.86)
    hw_ = we / 2 - 1.5
    ea, eb = (t0[0] - nx * hw_, t0[1] - ny * hw_), (t0[0] + nx * hw_, t0[1] + ny * hw_)
    outer, inner = (ea, eb) if abs(ea[0] - CX) > abs(eb[0] - CX) else (eb, ea)
    inner = (t0[0] + (inner[0] - t0[0]) * 0.25, t0[1] + (inner[1] - t0[1]) * 0.25)
    p.line(f"M{outer[0]:.1f},{outer[1]:.1f} L{inner[0]:.1f},{inner[1]:.1f}", 5.5, COL["trim"])
    # mitten hand with a thumb
    hr = o["hand"]
    hc = (w[0] + d2[0] * hr * 0.75, w[1] + d2[1] * hr * 0.75)
    if hand == "fist":
        p.part("skin", f'<circle cx="{hc[0]:.1f}" cy="{hc[1]:.1f}" r="{hr:.1f}"/>')
        p.line(f"M{hc[0]-hr*0.5:.1f},{hc[1]-hr*0.1:.1f} q{hr*0.5:.1f},{-hr*0.3:.1f} {hr:.1f},0", 1.6)
    else:
        p.part("skin", f'<ellipse cx="{hc[0]:.1f}" cy="{hc[1]:.1f}" rx="{hr*0.95:.1f}" ry="{hr*1.05:.1f}"/>'
                       f'<ellipse cx="{hc[0]-s*hr*0.8:.1f}" cy="{hc[1]-d2[1]*hr*0.25:.1f}" rx="{hr*0.38:.1f}" ry="{hr*0.5:.1f}"/>')


def shoe(p, o, ac, s):
    n = o["n"]
    x0 = ac - 21 + s * 5
    body = (f'<path d="M{x0:.1f},{G-4:.1f} Q{x0-2:.1f},{G-26:.1f} {x0+18:.1f},{G-28:.1f} L{x0+30:.1f},{G-28:.1f} '
            f'Q{x0+48:.1f},{G-26:.1f} {x0+46:.1f},{G-4:.1f} Z"/>')
    p.part("shoe", body, dx=-5, dy=-4)
    p.part("sole", f'<rect x="{x0-3:.1f}" y="{G-10:.1f}" width="52" height="11" rx="5.5"/>', shade=False)
    for i in range(3):
        p.line(f"M{x0+15:.1f},{G-24+i*4.5:.1f} l16,0", 1.6)
    p.line(f"M{x0+4:.1f},{G-11:.1f} Q{x0+6:.1f},{G-18:.1f} {x0+12:.1f},{G-12:.1f}", 1.5)
    p.line(f"M{x0+42:.1f},{G-11:.1f} Q{x0+40:.1f},{G-18:.1f} {x0+34:.1f},{G-12:.1f}", 1.5)
    if n >= 2:
        p.part("gold", f'<path d="M{x0+s*0+ (6 if s>0 else 30):.1f},{G-12:.1f} l10,-9 l4,3 l-8,6 Z"/>', shade=False)
    if n == 1 and s > 0:
        if o.get("who") == "her":
            # her Act 1 flaw: an untied lace trailing on the ground (she ties it in the comeback)
            for d in (f"M{x0+24:.1f},{G-20:.1f} C{x0+40:.1f},{G-22:.1f} {x0+44:.1f},{G-4:.1f} {x0+58:.1f},{G-1:.1f}",
                      f"M{x0+24:.1f},{G-20:.1f} C{x0+28:.1f},{G-8:.1f} {x0+36:.1f},{G+2:.1f} {x0+48:.1f},{G+3:.1f}"):
                p.line(d, 4.8, INK)
                p.line(d, 2.2, COL["trim"])
        else:
            p.part("tape", f'<rect x="{x0+26:.1f}" y="{G-14:.1f}" width="16" height="11" rx="2" transform="rotate(-8 {x0+34:.1f} {G-8:.1f})"/>', shade=False)
            p.line(f"M{x0+28:.1f},{G-12:.1f} l11,7 M{x0+39:.1f},{G-13:.1f} l-11,7", 1.3)


def leg(p, o, s, pose):
    hipx = CX + s * o["hip"]
    spread = 6 if pose == "ready" else 12
    kx, ax = hipx + s * spread * 0.5, hipx + s * spread
    th, sn = o["thigh"], o["shin"]
    knee = (kx, (HEM + ANK) / 2)
    p.part("jog", limb((hipx, HEM - 6), knee, *th, bias=0.4))
    p.part("jog", limb(knee, (ax, ANK - 4), *sn, bias=0.3))
    p.part("jog", f'<rect x="{ax-sn[2]/2-5:.1f}" y="{ANK-12:.1f}" width="{sn[2]+10:.1f}" height="14" rx="7"/>')
    # track-pant stripes on the outer side
    ox0, ox1 = hipx + s * (th[0] / 2 - 6), ax + s * (sn[2] / 2 - 5)
    p.line(f"M{ox0:.1f},{HEM:.1f} L{ox1:.1f},{ANK-12:.1f}", 2.6, COL["trim"])
    p.line(f"M{ox0-s*5:.1f},{HEM+2:.1f} L{ox1-s*5:.1f},{ANK-12:.1f}", 2.2, COL["trim"])
    p.line(f"M{knee[0]-s*4:.1f},{knee[1]-3:.1f} q{s*4:.1f},3 {s*8:.1f},0", 1.6)
    shoe(p, o, ax, s)


def figure(p, n, pose="ready", path="lean", expr=None, arms=None, front=None, who="him"):
    """arms(p, o, ax_): optional hook that draws both arms (e.g. holding a prop).
    front(p, o, ax_): optional hook drawn after the head, inside the upper layer (props in front of the face).
    who: "him" (Mr. Locked-In) or "her" (Ms. Locked-In)."""
    o = stage(n, path, who)
    her = who == "her"
    cx = CX
    sw, ww = o["sw"], o["ww"]
    leg(p, o, -1, pose)
    leg(p, o, 1, pose)
    p.cast("jog", f'<rect x="{cx-ww-6:.1f}" y="{HEM-6:.1f}" width="{2*ww+12:.1f}" height="14" rx="6"/>')
    p.open("upper", (cx, HEM))
    # neck
    nw = 22 if her else 26
    p.part("skin", f'<rect x="{cx-nw/2:.1f}" y="{SH-20:.1f}" width="{nw}" height="28"/>', shade=False)
    if o.get("belly"):
        bl = o["belly"]
        torso = (f'<path d="M{cx-sw+12:.1f},{SH-2:.1f} L{cx+sw-12:.1f},{SH-2:.1f} Q{cx+sw+4:.1f},{SH:.1f} {cx+sw+2:.1f},{SH+22:.1f} '
                 f'C{cx+bl:.1f},{SH+48:.1f} {cx+bl:.1f},{HEM-24:.1f} {cx+ww:.1f},{HEM-2:.1f} '
                 f'Q{cx:.1f},{HEM+10:.1f} {cx-ww:.1f},{HEM-2:.1f} '
                 f'C{cx-bl:.1f},{HEM-24:.1f} {cx-bl:.1f},{SH+48:.1f} {cx-sw-2:.1f},{SH+22:.1f} Q{cx-sw-4:.1f},{SH:.1f} {cx-sw+12:.1f},{SH-2:.1f} Z"/>')
    elif her:
        # a relaxed ringer tee, gently shaped (not fitted): same waist at every stage
        torso = (f'<path d="M{cx-sw+8:.1f},{SH:.1f} L{cx+sw-8:.1f},{SH:.1f} Q{cx+sw+2:.1f},{SH+2:.1f} {cx+sw:.1f},{SH+18:.1f} '
                 f'Q{cx+ww-2:.1f},{SH+44:.1f} {cx+ww-1:.1f},{HEM-12:.1f} L{cx+ww+6:.1f},{HEM:.1f} Q{cx:.1f},{HEM+6:.1f} {cx-ww-6:.1f},{HEM:.1f} '
                 f'L{cx-ww+1:.1f},{HEM-12:.1f} Q{cx-ww+2:.1f},{SH+44:.1f} {cx-sw:.1f},{SH+18:.1f} Q{cx-sw-2:.1f},{SH+2:.1f} {cx-sw+8:.1f},{SH:.1f} Z"/>')
    else:
        torso = (f'<path d="M{cx-sw+8:.1f},{SH:.1f} L{cx+sw-8:.1f},{SH:.1f} Q{cx+sw+2:.1f},{SH+2:.1f} {cx+sw:.1f},{SH+18:.1f} '
                 f'Q{cx+sw-2:.1f},{SH+48:.1f} {cx+ww:.1f},{HEM-10:.1f} L{cx+ww+5:.1f},{HEM:.1f} Q{cx:.1f},{HEM+6:.1f} {cx-ww-5:.1f},{HEM:.1f} '
                 f'L{cx-ww:.1f},{HEM-10:.1f} Q{cx-sw+2:.1f},{SH+48:.1f} {cx-sw:.1f},{SH+18:.1f} Q{cx-sw-2:.1f},{SH+2:.1f} {cx-sw+8:.1f},{SH:.1f} Z"/>')
    p.part("tee", torso, dx=-10, dy=-3)
    # collar trim, logo, folds / chest lines
    p.part("trim", f'<path d="M{cx-17:.1f},{SH-2:.1f} Q{cx:.1f},{SH+22:.1f} {cx+17:.1f},{SH-2:.1f} L{cx+12:.1f},{SH-2:.1f} '
                   f'Q{cx:.1f},{SH+14:.1f} {cx-12:.1f},{SH-2:.1f} Z"/>', shade=False)
    lx, ly = cx + sw * 0.42, SH + 24
    p.ink(f'<rect x="{lx-11:.1f}" y="{ly-6:.1f}" width="22" height="12" rx="6" fill="{COL["trim"]}" stroke="{INK}" stroke-width="2"/>'
          f'<circle cx="{lx+5:.1f}" cy="{ly:.1f}" r="3.8" fill="{INK}"/>')
    if o.get("belly"):
        # tee stretched over a round belly; chest lines appear as he gets stronger
        bl = o["belly"]
        p.line(f"M{cx-ww+4:.1f},{HEM-8:.1f} Q{cx:.1f},{HEM+3:.1f} {cx+ww-4:.1f},{HEM-8:.1f}", 4.5, COL["trim"])
        if n == 1:
            p.line(f"M{cx-bl*0.45:.1f},{HEM-30:.1f} Q{cx:.1f},{HEM-14:.1f} {cx+bl*0.45:.1f},{HEM-30:.1f}", 1.8, extra='stroke-opacity="0.5"')
        if n >= 2 and not her:
            k = 1 if n == 3 else 0.6
            p.line(f"M{cx-sw*0.6:.1f},{SH+28+8*k:.1f} Q{cx-sw*0.3:.1f},{SH+36+10*k:.1f} {cx-4:.1f},{SH+30+8*k:.1f}", 1.9)
            p.line(f"M{cx+4:.1f},{SH+30+8*k:.1f} Q{cx+sw*0.3:.1f},{SH+36+10*k:.1f} {cx+sw*0.6:.1f},{SH+28+8*k:.1f}", 1.9)
    elif her:
        if n == 1:   # loose tee: soft hanging folds
            p.line(f"M{cx-12:.1f},{SH+30:.1f} q-4,22 -1,40 M{cx+10:.1f},{SH+42:.1f} q3,16 0,30", 1.8)
        else:        # fitted at the shoulders: one fold at the side, the strength is in her arms
            p.line(f"M{cx-sw*0.55:.1f},{SH+20:.1f} q4,10 2,22", 1.7, extra='stroke-opacity="0.7"')
    elif n >= 2:
        k = 1 if n == 3 else 0.6
        p.line(f"M{cx-sw*0.6:.1f},{SH+30+8*k:.1f} Q{cx-sw*0.3:.1f},{SH+38+10*k:.1f} {cx-4:.1f},{SH+32+8*k:.1f}", 1.9)
        p.line(f"M{cx+4:.1f},{SH+32+8*k:.1f} Q{cx+sw*0.3:.1f},{SH+38+10*k:.1f} {cx+sw*0.6:.1f},{SH+30+8*k:.1f}", 1.9)
        if n == 3:
            p.line(f"M{cx:.1f},{SH+50:.1f} l0,18 M{cx-12:.1f},{SH+58:.1f} q6,2 10,0 M{cx+2:.1f},{SH+58:.1f} q6,2 10,0", 1.5,
                   extra='stroke-opacity="0.55"')
    else:
        p.line(f"M{cx-14:.1f},{SH+26:.1f} q-4,24 -1,46 M{cx+12:.1f},{SH+40:.1f} q3,18 0,34", 1.8)
    p.line(f"M{cx-ww+4:.1f},{HEM-20:.1f} q6,3 11,1", 1.8)
    # towel round the neck (Buff stage gear)
    if n == 3:
        tx = 18 if her else 22
        for s in (-1, 1):
            x = cx + s * tx
            p.part("towel", f'<path d="M{x-s*4-8:.1f},{SH-14:.1f} L{x-s*4+8:.1f},{SH-14:.1f} L{x+s*6+9:.1f},{SH+40:.1f} L{x+s*6-9:.1f},{SH+42:.1f} Z"/>')
            p.line(f"M{x+s*3-8:.1f},{SH+26:.1f} L{x+s*5+8:.1f},{SH+25:.1f}", 2.6, COL["tee"])
            p.line(f"M{x+s*4-8:.1f},{SH+32:.1f} L{x+s*6+8:.1f},{SH+31:.1f}", 2.6, COL["tee"])
            p.line(f"M{x+s*6-8:.1f},{SH+42:.1f} l0,4 M{x+s*6-3:.1f},{SH+42:.1f} l0,4 M{x+s*6+2:.1f},{SH+41:.1f} l0,4 M{x+s*6+7:.1f},{SH+41:.1f} l0,4", 1.4)
        p.part("towel", f'<path d="M{cx-tx-8:.1f},{SH-12:.1f} Q{cx:.1f},{SH+4:.1f} {cx+tx+8:.1f},{SH-12:.1f} L{cx+tx+4:.1f},{SH-20:.1f} Q{cx:.1f},{SH-6:.1f} {cx-tx-4:.1f},{SH-20:.1f} Z"/>')
    # her ponytail: behind the arms, in a copy of the head layer so it moves with the head
    if her:
        p.open("headB", (cx, TOP + H))
        pony(p, o)
        p.close()
    # arms
    ax_ = sw - 8 + o.get("arm_px", 0)
    if arms:
        arms(p, o, ax_)
    elif pose == "cheer":
        p.open("armL", (cx - ax_, SH + 12))
        arm(p, o, cx - ax_, SH + 12, 118, 142, -1, band=(n >= 2))
        p.close()
        p.open("armR", (cx + ax_, SH + 12))
        arm(p, o, cx + ax_, SH + 12, 118, 142, 1, watch=True)
        p.close()
    else:
        p.open("armL", (cx - ax_, SH + 12))
        arm(p, o, cx - ax_, SH + 12, o["arm_out"], o.get("fore", 6), -1, band=(n >= 2))
        p.close()
        p.open("armR", (cx + ax_, SH + 12))
        arm(p, o, cx + ax_, SH + 12, o["arm_out"], o.get("fore", 6), 1, watch=True)
        p.close()
    p.open("head", (cx, TOP + H))
    head(p, o, expr or ("happy" if pose == "cheer" else "ready"))
    p.close()
    if front:
        front(p, o, ax_)
    p.close()
    if pose == "cheer":
        for (x, y, a) in ((40, 70, -30), (52, 46, -60), (258, 70, 30), (246, 46, 60)):
            if her and x > 150:
                x, y = x + 12, y - 30   # keep her burst lines clear of the ponytail
            dx, dy = rot((0, -14), a)
            p.line(f"M{x:.1f},{y:.1f} l{dx:.1f},{dy:.1f}", 3.2, COL["tee"])
    elif (expr or "ready") in ("ready", "locked"):
        sp = (66, 40) if her else (247, 59)   # her sparkle sits on the open side, away from the ponytail
        star = (f'<path d="M244,56 l3,-8 l3,8 l8,3 l-8,3 l-3,8 l-3,-8 l-8,-3 Z" fill="{COL["gold"]}" stroke="{INK}" '
                f'stroke-width="1.6" stroke-linejoin="round"/>')
        if her:
            star = f'<g transform="translate({sp[0] - 247} {sp[1] - 59})">{star}</g>'
        p.ink(f'<g class="spark" style="transform-origin:{sp[0]}px {sp[1]}px">{star}</g>')



# ---------- faces (expression sheet) ----------
def _eyes(p, cx, ey, rx=None, ry=None, shine=True, dx=0):
    rx = rx or 0.062 * W
    ry = ry or 0.090 * H
    for s in (-1, 1):
        ex = cx + s * 0.21 * W + dx
        sh = (f'<circle cx="{ex+3:.1f}" cy="{ey-5:.1f}" r="3.4" fill="#fff"/><circle cx="{ex-3:.1f}" cy="{ey+5:.1f}" r="1.6" fill="#fff"/>'
              if shine else "")
        p.ink(f'<g class="eye" style="transform-origin:{ex:.1f}px {ey:.1f}px">'
              f'<ellipse cx="{ex:.1f}" cy="{ey:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{COL["eye"]}"/>{sh}</g>')


def _brows(p, cx, ey, inner, outer, w=4.2):
    """inner/outer: y offsets above the eye for the inner and outer brow ends."""
    for s in (-1, 1):
        ex = cx + s * 0.21 * W
        p.line(f"M{ex-s*9:.1f},{ey-inner:.1f} L{ex+s*8:.1f},{ey-outer:.1f}", w)


def _arcs(p, cx, ey, up=True, w=3.6):
    for s in (-1, 1):
        ex = cx + s * 0.21 * W
        d = -9 if up else 7
        p.line(f"M{ex-10:.1f},{ey+(3 if up else -2):.1f} Q{ex:.1f},{ey+d:.1f} {ex+10:.1f},{ey+(3 if up else -2):.1f}", w, COL["eye"])


def _open_mouth(p, cx, y0, w=13, h=0.13, tongue=True):
    p.ink(f'<path d="M{cx-w:.1f},{y0:.1f} Q{cx:.1f},{y0-2:.1f} {cx+w:.1f},{y0:.1f} Q{cx+w-2:.1f},{y0+h*H:.1f} {cx:.1f},{y0+h*H:.1f} '
          f'Q{cx-w+2:.1f},{y0+h*H:.1f} {cx-w:.1f},{y0:.1f} Z" fill="#7A2E1E" stroke="{INK}" stroke-width="2.2" stroke-linejoin="round"/>')
    if tongue:
        yt = y0 + h * H - 4
        p.ink(f'<path d="M{cx-w*0.45:.1f},{yt:.1f} Q{cx:.1f},{yt-6:.1f} {cx+w*0.45:.1f},{yt:.1f} Q{cx:.1f},{yt+3:.1f} {cx-w*0.45:.1f},{yt:.1f} Z" fill="#E8836A"/>')


def _sweat(p, x, y, r=7):
    p.ink(f'<path d="M{x:.1f},{y-r*1.8:.1f} Q{x+r:.1f},{y-r*0.2:.1f} {x:.1f},{y+r*0.6:.1f} Q{x-r:.1f},{y-r*0.2:.1f} {x:.1f},{y-r*1.8:.1f} Z" '
          f'fill="#BFE3F2" stroke="{INK}" stroke-width="2" stroke-linejoin="round"/>')


def _sparkle(p, x, y, r=8):
    p.ink(f'<path d="M{x},{y-r} l{r*0.3},{r*0.7} l{r*0.7},{r*0.3} l{-r*0.7},{r*0.3} l{-r*0.3},{r*0.7} l{-r*0.3},{-r*0.7} '
          f'l{-r*0.7},{-r*0.3} l{r*0.7},{-r*0.3} Z" fill="{COL["gold"]}" stroke="{INK}" stroke-width="1.6" stroke-linejoin="round"/>')


def face_ready(p, cx, top):  # locked in: determined
    ey = top + 0.68 * H
    _eyes(p, cx, ey)
    _brows(p, cx, ey, 14, 18)
    p.line(f"M{cx-7:.1f},{top+0.83*H:.1f} Q{cx-1:.1f},{top+0.87*H:.1f} {cx+8:.1f},{top+0.81*H:.1f}", 2.6)


def face_neutral(p, cx, top):
    ey = top + 0.68 * H
    _eyes(p, cx, ey)
    _brows(p, cx, ey, 18, 18, 3.6)
    p.line(f"M{cx-6:.1f},{top+0.84*H:.1f} L{cx+6:.1f},{top+0.84*H:.1f}", 2.6)


def face_happy(p, cx, top):
    ey = top + 0.68 * H
    _arcs(p, cx, ey)
    _open_mouth(p, cx, top + 0.80 * H)


def face_laughing(p, cx, top):
    ey = top + 0.66 * H
    for s in (-1, 1):   # squeezed > < eyes
        ex = cx + s * 0.21 * W
        p.line(f"M{ex-s*9:.1f},{ey-7:.1f} L{ex+s*6:.1f},{ey:.1f} L{ex-s*9:.1f},{ey+7:.1f}", 3.8, COL["eye"])
    _open_mouth(p, cx, top + 0.79 * H, 16, 0.16)
    p.ink(f'<path d="M{cx-0.36*W:.1f},{ey+6:.1f} q-4,8 0,12 q4,-4 0,-12 Z" fill="#BFE3F2" stroke="{INK}" stroke-width="1.6"/>')


def face_struggling(p, cx, top):
    ey = top + 0.68 * H
    ex = cx - 0.21 * W   # one eye open, one squeezed shut
    p.ink(f'<ellipse cx="{ex:.1f}" cy="{ey:.1f}" rx="{0.055*W:.1f}" ry="{0.075*H:.1f}" fill="{COL["eye"]}"/>'
          f'<circle cx="{ex+3:.1f}" cy="{ey-4:.1f}" r="3" fill="#fff"/>')
    ex2 = cx + 0.21 * W
    p.line(f"M{ex2-9:.1f},{ey-6:.1f} L{ex2+6:.1f},{ey:.1f} L{ex2-9:.1f},{ey+6:.1f}", 3.8, COL["eye"])
    p.line(f"M{ex-8:.1f},{ey-12:.1f} L{ex+9:.1f},{ey-16:.1f} M{ex2-9:.1f},{ey-16:.1f} L{ex2+9:.1f},{ey-10:.1f}", 4.2)
    y0 = top + 0.80 * H   # gritted teeth
    p.ink(f'<rect x="{cx-14:.1f}" y="{y0:.1f}" width="28" height="12" rx="4" fill="#fff" stroke="{INK}" stroke-width="2.2"/>'
          f'<path d="M{cx-14:.1f},{y0+6:.1f} L{cx+14:.1f},{y0+6:.1f} M{cx-5:.1f},{y0:.1f} L{cx-5:.1f},{y0+12:.1f} M{cx+5:.1f},{y0:.1f} L{cx+5:.1f},{y0+12:.1f}" stroke="{INK}" stroke-width="1.5"/>')
    _sweat(p, cx + 0.44 * W, top + 0.50 * H)
    _sweat(p, cx - 0.46 * W, top + 0.62 * H, 5)


def face_proud(p, cx, top):
    ey = top + 0.68 * H
    for s in (-1, 1):   # smug half-closed eyes
        ex = cx + s * 0.21 * W
        p.ink(f'<path d="M{ex-9:.1f},{ey-2:.1f} Q{ex:.1f},{ey-6:.1f} {ex+9:.1f},{ey-2:.1f} Q{ex+8:.1f},{ey+11:.1f} {ex:.1f},{ey+11:.1f} '
              f'Q{ex-8:.1f},{ey+11:.1f} {ex-9:.1f},{ey-2:.1f} Z" fill="{COL["eye"]}"/><circle cx="{ex+3:.1f}" cy="{ey+3:.1f}" r="2.4" fill="#fff"/>')
        p.line(f"M{ex-11:.1f},{ey-3:.1f} Q{ex:.1f},{ey-8:.1f} {ex+11:.1f},{ey-3:.1f}", 3.2)
    _brows(p, cx, ey, 20, 17, 4)
    p.ink(f'<path d="M{cx-14:.1f},{top+0.80*H:.1f} Q{cx:.1f},{top+0.90*H:.1f} {cx+14:.1f},{top+0.80*H:.1f} Z" fill="#fff" stroke="{INK}" stroke-width="2.2" stroke-linejoin="round"/>')
    _sparkle(p, cx + 0.56 * W, top + 0.30 * H, 10)
    _sparkle(p, cx - 0.58 * W, top + 0.78 * H, 7)


def face_sleepy(p, cx, top):
    ey = top + 0.70 * H
    _arcs(p, cx, ey, up=False, w=3.4)
    _brows(p, cx, ey, 16, 12, 3.4)
    p.ink(f'<ellipse cx="{cx:.1f}" cy="{top+0.86*H:.1f}" rx="5" ry="4" fill="#7A2E1E" stroke="{INK}" stroke-width="2"/>')
    # sleep bubble from the nose
    p.ink(f'<circle cx="{cx+0.18*W:.1f}" cy="{top+0.80*H:.1f}" r="11" fill="#DFF1FA" fill-opacity="0.85" stroke="{INK}" stroke-width="1.8"/>'
          f'<circle cx="{cx+0.18*W+4:.1f}" cy="{top+0.80*H-4:.1f}" r="3" fill="#fff"/>')


def face_surprised(p, cx, top):
    ey = top + 0.68 * H
    for s in (-1, 1):   # big white eyes with small pupils
        ex = cx + s * 0.21 * W
        p.ink(f'<ellipse cx="{ex:.1f}" cy="{ey:.1f}" rx="{0.07*W:.1f}" ry="{0.10*H:.1f}" fill="#fff" stroke="{INK}" stroke-width="2.6"/>'
              f'<circle cx="{ex:.1f}" cy="{ey+1:.1f}" r="4.5" fill="{COL["eye"]}"/>')
    _brows(p, cx, ey, 24, 22, 4)
    p.ink(f'<ellipse cx="{cx:.1f}" cy="{top+0.86*H:.1f}" rx="7" ry="8" fill="#7A2E1E" stroke="{INK}" stroke-width="2.2"/>')
    for (x, y, a) in ((cx + 0.50 * W, top + 0.10 * H, 20), (cx + 0.58 * W, top + 0.26 * H, 55), (cx - 0.52 * W, top + 0.12 * H, -25)):
        dx, dy = rot((0, -14), a)
        p.line(f"M{x:.1f},{y:.1f} l{dx:.1f},{dy:.1f}", 3.2, COL["tee"])


def face_relieved(p, cx, top):
    ey = top + 0.70 * H
    _arcs(p, cx, ey, up=False, w=3.4)
    _brows(p, cx, ey, 14, 19, 3.6)
    p.line(f"M{cx-9:.1f},{top+0.83*H:.1f} Q{cx:.1f},{top+0.89*H:.1f} {cx+9:.1f},{top+0.83*H:.1f}", 2.6)
    # exhale puff
    px, py = cx - 0.40 * W, top + 0.92 * H
    p.ink(f'<path d="M{px:.1f},{py:.1f} a7,7 0 1,1 -4,-12 a8,8 0 0,1 14,-4 a7,7 0 0,1 4,14 Z" fill="#FFF8EC" stroke="{INK}" stroke-width="1.8" stroke-linejoin="round"/>')
    _sweat(p, cx + 0.42 * W, top + 0.52 * H, 5)


def face_focused(p, cx, top):
    ey = top + 0.69 * H
    for s in (-1, 1):   # narrowed eyes: flat top lid
        ex = cx + s * 0.21 * W
        p.ink(f'<path d="M{ex-9:.1f},{ey-5:.1f} L{ex+9:.1f},{ey-5:.1f} Q{ex+9:.1f},{ey+10:.1f} {ex:.1f},{ey+10:.1f} Q{ex-9:.1f},{ey+10:.1f} {ex-9:.1f},{ey-5:.1f} Z" fill="{COL["eye"]}"/>'
              f'<circle cx="{ex+3:.1f}" cy="{ey:.1f}" r="2.4" fill="#fff"/>')
        p.line(f"M{ex-10:.1f},{ey-6:.1f} L{ex+10:.1f},{ey-6:.1f}", 3)
    _brows(p, cx, ey, 12, 14, 4.6)
    p.line(f"M{cx-5:.1f},{top+0.85*H:.1f} L{cx+5:.1f},{top+0.85*H:.1f}", 2.6)


FACES = dict(ready=face_ready, locked=face_ready, neutral=face_neutral, happy=face_happy, laughing=face_laughing,
             struggling=face_struggling, proud=face_proud, sleepy=face_sleepy, surprised=face_surprised,
             relieved=face_relieved, focused=face_focused)


def render(n, pose="ready", uid="a", path="lean", expr=None, who="him"):
    a, b = Pnt(True, uid + "o"), Pnt(False, uid)
    figure(a, n, pose, path, expr, who=who)
    figure(b, n, pose, path, expr, who=who)
    return (f'<g stroke="{INK}" stroke-width="6" stroke-linejoin="round">{"".join(a.out)}</g>'
            f'<g>{"".join(b.out)}</g>')


def svg(n, pose="ready", path="lean", who="him"):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 -10 280 400" width="280" height="400">'
            f'{render(n, pose, f"{who[0]}{path[0]}{n}{pose[0]}", path, who=who)}</svg>')
