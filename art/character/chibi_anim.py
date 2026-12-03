# Imports the chibi parts: save lock-in-mode/character-chibi.py next to this file as chibi.py,
# character-chibi-views.py as chibi_views.py and character-chibi-poses.py as chibi_poses.py.
"""Animation states (§5 of the bible), built on the rig's named layers.

Each state is one self-contained animated SVG: the character's parts are grouped
(upper body, head, arms, headband tails, eyes, sparkle) and moved with CSS keyframes.
The same layer names and keyframe numbers are the spec for the app (react-native-svg +
Reanimated, or a Lottie export). Respects "reduce motion": a still pose is shown instead.

Keyframes live in Python tables (KEYS_*) and the CSS is generated from them, so the
preview SVG, the canvas spec table and the app all read one source of numbers.

who="her" (Ms. Locked-In, 2026-12-03): every state takes who=. Her extra layers reuse his
keyframes (for_who): "pony" (ponytail) plays "tails", "headB" (the head copy behind her
arms that carries the ponytail) plays "head".
"""
import math
import re
import chibi as C
from chibi import INK, COL, CX, TOP, H, W, SH, HEM, ANK, limb, rot

G = 372  # ground line in rig units


def for_who(keys, who):
    """Her layer aliases: the ponytail moves like his headband tails, headB like the head."""
    if who != "her":
        return keys
    k = dict(keys)
    for src, dst in (("tails", "pony"), ("head", "headB"), ("knHead", "knpony")):
        if src in k and dst not in k:
            k[dst] = k[src]
    return k


def layered(n, pose="ready", path="lean", expr=None, uid="i", arms=None, front=None, who="him"):
    a, b = C.Pnt(True, uid + "o", layers=True), C.Pnt(False, uid, layers=True)
    C.figure(a, n, pose, path, expr, arms, front, who=who)
    C.figure(b, n, pose, path, expr, arms, front, who=who)
    return (f'<g stroke="{INK}" stroke-width="6" stroke-linejoin="round">{"".join(a.out)}</g>'
            f'<g>{"".join(b.out)}</g>')


# Idle-ready: a slow breath (2.8 s), the head follows a beat later, arms swing a touch,
# the headband tails drift, a blink every 4.2 s, the sparkle twinkles.
IDLE_CSS = """
.upper{animation:breathe 2.8s ease-in-out infinite}
.head{animation:nod 2.8s ease-in-out .18s infinite}
.armL{animation:swingL 2.8s ease-in-out .1s infinite}
.armR{animation:swingR 2.8s ease-in-out .1s infinite}
.tails{animation:tails 2.8s ease-in-out .35s infinite}
.eye{animation:blink 4.2s linear infinite}
.spark{animation:spark 1.4s ease-in-out infinite}
.shadow{transform-origin:150px 372px;animation:shadow 2.8s ease-in-out infinite}
@keyframes breathe{0%,100%{transform:translateY(0) scale(1,1)}50%{transform:translateY(-3px) scale(1.012,0.995)}}
@keyframes nod{0%,100%{transform:translateY(0) rotate(0)}50%{transform:translateY(-2px) rotate(-1.6deg)}}
@keyframes swingL{0%,100%{transform:rotate(0)}50%{transform:rotate(2.5deg)}}
@keyframes swingR{0%,100%{transform:rotate(0)}50%{transform:rotate(-2.5deg)}}
@keyframes tails{0%,100%{transform:rotate(0)}50%{transform:rotate(9deg)}}
@keyframes blink{0%,90%,96%,100%{transform:scaleY(1)}93%{transform:scaleY(0.08)}}
@keyframes spark{0%,100%{transform:scale(1) rotate(0);opacity:1}50%{transform:scale(1.35) rotate(20deg);opacity:.75}}
@keyframes shadow{0%,100%{transform:scaleX(1)}50%{transform:scaleX(0.96)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


# The same idle numbers as a table, for pages that inline the loop (css_from with a prefix).
KEYS_IDLE = {
    "upper": (2.8, 0, [(0, {}), (50, dict(ty=-3, sx=1.012, sy=0.995)), (100, {})]),
    "head": (2.8, 0.18, [(0, {}), (50, dict(ty=-2, r=-1.6)), (100, {})]),
    "armL": (2.8, 0.1, [(0, {}), (50, dict(r=2.5)), (100, {})]),
    "armR": (2.8, 0.1, [(0, {}), (50, dict(r=-2.5)), (100, {})]),
    "tails": (2.8, 0.35, [(0, {}), (50, dict(r=9)), (100, {})]),
    "eye": (4.2, 0, [(0, {}), (90, {}), (93, dict(sy=0.08)), (96, {}), (100, {})]),
    "spark": (1.4, 0, [(0, {}), (50, dict(sx=1.35, sy=1.35, r=20, o=0.75)), (100, {})]),
    "shadow": (2.8, 0, [(0, {}), (50, dict(sx=0.96)), (100, {})]),
}


def idle(n=2, path="lean", uid="i", bg=None, shadow=True, who="him", t=None):
    body = layered(n, "ready", path, "ready", uid, who=who)
    sh = (f'<ellipse class="shadow" style="transform-origin:150px 372px" cx="{CX}" cy="{G}" rx="84" ry="10" '
          f'fill="{INK}" fill-opacity="0.13"/>') if shadow else ""
    rect = f'<rect x="10" y="-10" width="280" height="400" fill="{bg}"/>' if bg else ""
    keys = for_who(KEYS_IDLE, who)
    css = IDLE_CSS if who == "him" else css_from(keys, "id")
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 -10 280 400" width="280" height="400">'
         f'<style>{css}</style>{rect}{sh}{body}</svg>')
    return s if t is None else freeze(s, keys, t)


# ======================================================================
# Week kept: sips the mug, satisfied, steam rising (6 s loop)
# ======================================================================
# Story beat (bible §1, Act 2): the week is kept, so he has earned his morning mug.
# He stays standing, headband and sneakers on, free hand on his hip: proud and still
# ready for a 3rd workout, never lounging ("done for the week" would cut extra workouts).
# Face is "content" (savouring), never "relieved" (no sweat, no exhale puff: training is
# not an ordeal he escaped). The mug appears ONLY in this state (missed week = asleep).

LOOP = 6.0  # seconds; every layer's period divides it so the loop is seamless

# Arm angles (same convention as chibi.arm). Mug arm = screen left (his right hand, wristband
# from Athletic); free arm = screen right (watch), hand on the hip.
MUG_ARM = dict(lean=(16, -112), chubby=(14, -112))
HIP_ARM = dict(lean=(38, -62), chubby=(30, -40))

def _sip(**v):
    """Raise-sip-lower curve for one layer: v is the value at the top of the sip.
    Beats: hold 0-1.6 s, lift 1.6-2.4, sip 2.4-3.4, lower 3.4-4.2, "ahh" 4.2-5.0, settle 5.0-6.0."""
    hold = {k: (x * 1.08 if k == "r" else x) for k, x in v.items()}  # a touch more during the sip
    return [(0, {}), (27, {}), (40, v), (57, hold), (70, {}), (100, {})]


# layer -> (duration s, delay s, [(pct, dict(tx, ty, r, sx, sy, o))])
# tx/ty in rig px, r in degrees (positive = clockwise on screen), o = opacity.
KEYS_WEEK = {
    # whole upper body: two slow breaths per loop
    "upper": (3.0, 0, [(0, {}), (50, dict(ty=-3, sx=1.012, sy=0.995)), (100, {})]),
    # head: follows the breath, leans into the sip, settles with a happy little bob after
    "head": (LOOP, 0.18, [(0, {}), (14, dict(ty=-1.5, r=-1)), (27, {}), (40, dict(tx=-4, ty=-2, r=-6)),
                          (57, dict(tx=-4, ty=-2, r=-6.5)), (70, {}), (76, dict(ty=-3, r=2)), (83, {}),
                          (92, dict(ty=-1.5, r=-1)), (100, {})]),
    # mug arm: shoulder (two copies, behind and in front of the head, move together)
    "armL": (LOOP, 0, _sip(r=-24)),
    "armLf": (LOOP, 0, _sip(r=-24)),
    # mug arm: elbow lifts the mug to the mouth
    "fore": (LOOP, 0, _sip(r=-42)),
    # mug: counter-tilt so it only tips a little while he sips
    "mug": (LOOP, 0, _sip(r=28)),
    # free arm on the hip: tiny breathing sway
    "armR": (3.0, 0.1, [(0, {}), (50, dict(r=-1.5)), (100, {})]),
    "tails": (3.0, 0.35, [(0, {}), (50, dict(r=9)), (100, {})]),
    # eyes: open (one blink at 1 s) -> closed, savouring, from the sip to the "ahh" -> open
    "eyesOpen": (LOOP, 0, [(0, {}), (38, {}), (39, dict(o=0)), (84, dict(o=0)), (85, {}), (100, {})]),
    "eyesShut": (LOOP, 0, [(0, dict(o=0)), (38, dict(o=0)), (39, {}), (84, {}), (85, dict(o=0)), (100, dict(o=0))]),
    "eye": (LOOP, 0, [(0, {}), (15, {}), (16.5, dict(sy=0.08)), (18, {}), (100, {})]),
    # mouth: soft smile, a small open "ahh" after the sip
    "smile": (LOOP, 0, [(0, {}), (35, {}), (36, dict(o=0)), (84, dict(o=0)), (85, {}), (100, {})]),
    "ahh": (LOOP, 0, [(0, dict(o=0)), (66, dict(o=0)), (67, {}), (84, {}), (85, dict(o=0)), (100, dict(o=0))]),
    # steam: hidden while the mug is at his mouth, wisps rise and fade on a 2 s cycle
    "steam": (LOOP, 0, [(0, {}), (30, {}), (36, dict(o=0)), (66, dict(o=0)), (74, {}), (100, {})]),
    "wisp1": (2.0, 0, [(0, dict(ty=6, sx=0.8, o=0)), (25, dict(o=1)), (100, dict(ty=-16, sx=1.1, o=0))]),
    "wisp2": (2.0, 0.66, [(0, dict(ty=6, sx=0.8, o=0)), (25, dict(o=1)), (100, dict(ty=-16, sx=1.1, o=0))]),
    "wisp3": (2.0, 1.33, [(0, dict(ty=6, sx=0.8, o=0)), (25, dict(o=1)), (100, dict(ty=-16, sx=1.1, o=0))]),
    # the satisfied sparkle pops after the sip
    "spark": (LOOP, 0, [(0, dict(sx=0, sy=0, o=0)), (69, dict(sx=0, sy=0, o=0)), (74, dict(sx=1.25, sy=1.25, r=20)),
                        (80, dict(sx=1, sy=1, r=10)), (88, dict(sx=1, sy=1, r=0, o=0)), (100, dict(sx=0, sy=0, o=0))]),
    "shadow": (3.0, 0, [(0, {}), (50, dict(sx=0.96)), (100, {})]),
}

DEF = dict(tx=0, ty=0, r=0, sx=1, sy=1, o=1)


def _full(v):
    d = dict(DEF)
    d.update(v)
    return d


def _tf(v):
    return (f"translate({v['tx']:g}px,{v['ty']:g}px) rotate({v['r']:g}deg) scale({v['sx']:g},{v['sy']:g})")


def css_from(keys, name, prefix="", still_t=0.5):
    """CSS for one state. Every keyframe lists the same transform functions so they interpolate.
    prefix: put in front of every class (for pages that hold several states inline).
    still_t: the moment (s) shown with "reduce motion" on: a time for loops (a resting moment),
    or "end" for one-shots (each layer just before its own end: the held end pose)."""
    rules, kfs = [], []
    for layer, (dur, delay, frames) in keys.items():
        kname = f"{name}-{layer}"
        rules.append(f".{prefix}{layer}{{animation:{kname} {dur:g}s ease-in-out {delay:g}s infinite}}")
        steps = []
        for pct, v in frames:
            f = _full(v)
            steps.append(f"{pct:g}%{{transform:{_tf(f)};opacity:{f['o']:g}}}")
        kfs.append(f"@keyframes {kname}{{{''.join(steps)}}}")
    # still pose for "reduce motion"
    still = []
    for layer in keys:
        dur, delay, _ = keys[layer]
        f = sample(keys, layer, delay + dur - 0.001 if still_t == "end" else still_t)
        f = {k: round(v, 3) for k, v in f.items()}
        still.append(f".{prefix}{layer}{{transform:{_tf(f)};opacity:{f['o']:g}}}")
    return ("\n".join(rules) + "\n" + "\n".join(kfs) +
            "\n@media (prefers-reduced-motion:reduce){*{animation:none!important}" + "".join(still) + "}\n")


def sample(keys, layer, t):
    """Layer values at time t (s), linear between keyframes (for preview frames)."""
    dur, delay, frames = keys[layer]
    pct = (((t - delay) % dur) / dur) * 100
    for (p0, v0), (p1, v1) in zip(frames, frames[1:]):
        if p0 <= pct <= p1:
            a, b = _full(v0), _full(v1)
            k = 0 if p1 == p0 else (pct - p0) / (p1 - p0)
            k = 0.5 - 0.5 * math.cos(math.pi * k)  # ease-in-out
            return {key: a[key] + (b[key] - a[key]) * k for key in a}
    return _full(frames[-1][1])


def freeze(svg, keys, t):
    """Bake the pose at time t into transform attributes (static preview, no CSS animation)."""
    def sub(m):
        tag, cls, ox, oy = m.group(1), m.group(2), float(m.group(3)), float(m.group(4))
        if cls not in keys:
            return m.group(0)
        v = sample(keys, cls, t)
        tf = (f"translate({ox + v['tx']:.2f} {oy + v['ty']:.2f}) rotate({v['r']:.2f}) "
              f"scale({v['sx']:.3f} {v['sy']:.3f}) translate({-ox:.2f} {-oy:.2f})")
        op = f' opacity="{v["o"]:.3f}"' if tag == "g" else ""
        return f'<{tag} class="{cls}" transform="{tf}"{op}'
    svg = re.sub(r'<style>.*?</style>', '', svg, flags=re.S)
    svg = re.sub(r'<(g|ellipse) class="(\w+)" style="transform-origin:([-\d.]+)px ([-\d.]+)px"', sub, svg)
    return svg


# ---------- parts for this state ----------

def face_content(p, cx, top):
    """Content: soft open eyes and a smile; closed savouring eyes and a little "ahh" swap in."""
    ey = top + 0.68 * H
    p.ink('<g class="eyesOpen" style="transform-origin:150px 130px">')
    C._eyes(p, cx, ey)
    p.ink('</g><g class="eyesShut" style="transform-origin:150px 130px">')
    C._arcs(p, cx, ey + 1, up=True, w=3.8)
    p.ink('</g>')
    C._brows(p, cx, ey, 17, 15, 3.8)
    my = top + 0.83 * H
    p.ink('<g class="smile" style="transform-origin:150px 150px">')
    p.line(f"M{cx-9:.1f},{my:.1f} Q{cx:.1f},{my+7:.1f} {cx+9:.1f},{my:.1f}", 2.6)
    p.ink('</g><g class="ahh" style="transform-origin:150px 150px">')
    C._open_mouth(p, cx, my - 1, 8, 0.075, tongue=False)
    p.ink('</g>')


C.FACES["content"] = face_content


def _fk(o, S, a1, a2, s):
    d1 = rot((0, 1), -s * a1)
    d2 = rot((0, 1), -s * a2)
    E = (S[0] + d1[0] * 40, S[1] + d1[1] * 40)
    Wr = (E[0] + d2[0] * 37, E[1] + d2[1] * 37)
    hr = o["hand"]
    hc = (Wr[0] + d2[0] * hr * 0.75, Wr[1] + d2[1] * hr * 0.75)
    return d1, d2, E, Wr, hc


def upper_arm(p, o, S, a1, s):
    """The shoulder half of chibi.arm: upper arm, bicep line, sleeve with ringer trim."""
    px, py = S
    d1 = rot((0, 1), -s * a1)
    e = (px + d1[0] * 40, py + d1[1] * 40)
    ua = o["ua"]
    p.part("skin", limb((px, py), e, *ua, bias=0.45))
    nx, ny = -d1[1], d1[0]
    if o["n"] >= 2:
        m = (px + d1[0] * 40 * 0.62, py + d1[1] * 40 * 0.62)
        p.line(f"M{m[0]-s*nx*3:.1f},{m[1]-s*ny*3:.1f} q{d1[0]*6-s*nx*3:.1f},{d1[1]*6-s*ny*3:.1f} {d1[0]*12:.1f},{d1[1]*12:.1f}", 1.8)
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


def mug_parts(p, o, E, Wr, hc, d2):
    """Forearm, wristband, mug (handle in his hand) and steam. Drawn in front of the face."""
    fa = o["fa"]
    p.open("fore", E)
    p.part("skin", limb(E, Wr, *fa, bias=0.3))
    if o["n"] >= 2:
        f0 = (E[0] + d2[0] * 10, E[1] + d2[1] * 10)
        p.line(f"M{f0[0]:.1f},{f0[1]:.1f} l{d2[0]*12-2:.1f},{d2[1]*12:.1f}", 1.6)
        wc = (E[0] + d2[0] * 37 * 0.84, E[1] + d2[1] * 37 * 0.84)
        ang = math.degrees(math.atan2(d2[1], d2[0])) - 90
        p.part("gold", f'<rect x="{wc[0]-fa[2]*0.75:.1f}" y="{wc[1]-7:.1f}" width="{fa[2]*1.5:.1f}" height="14" rx="5" transform="rotate({ang:.1f} {wc[0]:.1f} {wc[1]:.1f})"/>')
    if o.get("who") == "her":
        # her spare hair tie, on the mug arm
        tc = (E[0] + d2[0] * 37 * 0.58, E[1] + d2[1] * 37 * 0.58)
        ang = math.degrees(math.atan2(d2[1], d2[0])) - 90
        p.part("tee", f'<rect x="{tc[0]-fa[1]*0.6:.1f}" y="{tc[1]-3:.1f}" width="{fa[1]*1.2:.1f}" height="6" rx="3" transform="rotate({ang:.1f} {tc[0]:.1f} {tc[1]:.1f})"/>', shade=False)
    hr = o["hand"]
    p.open("mug", hc)
    mx, my = hc[0] + hr * 0.55 + 19, hc[1] - 2      # mug centre: the handle sits in his hand
    w2, h2 = 18, 19
    # handle (left side), body, rim with the drink, brand stripe
    p.part("trim", f'<path d="M{mx-w2+2:.1f},{my-11:.1f} q-17,0 -17,11 q0,11 17,11 l0,-7 q-9,0 -9,-4 q0,-4 9,-4 Z"/>', shade=False)
    p.part("trim", f'<rect x="{mx-w2:.1f}" y="{my-h2:.1f}" width="{2*w2:.1f}" height="{2*h2:.1f}" rx="8"/>', dx=-4, dy=-4)
    p.line(f"M{mx-w2:.1f},{my-5:.1f} L{mx+w2:.1f},{my-5:.1f}", 4, COL["tee"])
    p.ink(f'<ellipse cx="{mx:.1f}" cy="{my-h2+1:.1f}" rx="{w2-3:.1f}" ry="3.6" fill="#7A4A2E" stroke="{INK}" stroke-width="2"/>')
    if not p.outline:
        # steam: ink-edged white wisps that read on cream and on dark scenes, curling away from his face
        sx0 = mx
        sy0 = my - h2 - 4
        p.ink(f'<g class="steam" style="transform-origin:{sx0:.1f}px {sy0:.1f}px">')
        for i, (dx, bend) in enumerate(((-8, 1), (1, 1.3), (10, 1))):
            x, y = sx0 + dx, sy0
            d = f"M{x:.1f},{y:.1f} q{-5*bend:.1f},-6 0,-11 q{5*bend:.1f},-5 {2:.1f},-11"
            p.ink(f'<g class="wisp{i+1}" style="transform-origin:{x:.1f}px {y:.1f}px">'
                  f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="5.2" stroke-linecap="round" stroke-opacity="0.55"/>'
                  f'<path d="{d}" fill="none" stroke="#FFFFFF" stroke-width="2.8" stroke-linecap="round"/></g>')
        p.ink('</g>')
    p.close()
    # his hand round the handle (over the mug), thumb on top
    p.part("skin", f'<ellipse cx="{hc[0]:.1f}" cy="{hc[1]:.1f}" rx="{hr*0.95:.1f}" ry="{hr*1.05:.1f}"/>')
    p.part("skin", f'<ellipse cx="{hc[0]+hr*0.35:.1f}" cy="{hc[1]-hr*0.8:.1f}" rx="{hr*0.5:.1f}" ry="{hr*0.38:.1f}"/>', shade=False)
    p.close()


def week_kept(n=2, path="lean", uid="w", bg=None, shadow=True, t=None, who="him"):
    """Week kept loop. t=None: animated SVG; t=seconds: a static preview frame."""
    kp = "chubby" if path == "chubby" and n == 1 else "lean"
    ma, ha = MUG_ARM[kp], HIP_ARM[kp]

    def arms(p, o, ax_):
        S = (CX - ax_, SH + 12)
        p.open("armL", S)
        upper_arm(p, o, S, ma[0], -1)
        p.close()
        p.open("armR", (CX + ax_, SH + 12))
        C.arm(p, o, CX + ax_, SH + 12, ha[0], ha[1], 1, watch=True)
        p.close()

    def front(p, o, ax_):
        # the forearm + mug sit in front of the face, so this layer carries its own outline
        if p.outline:
            return
        S = (CX - ax_, SH + 12)
        d1, d2, E, Wr, hc = _fk(o, S, ma[0], ma[1], -1)
        q_o, q_f = C.Pnt(True, p.uid + "fo", layers=True), C.Pnt(False, p.uid + "f", layers=True)
        mug_parts(q_o, o, E, Wr, hc, d2)
        mug_parts(q_f, o, E, Wr, hc, d2)
        p.open("armLf", S)
        p.raw(f'<g stroke="{INK}" stroke-width="6" stroke-linejoin="round">{"".join(q_o.out)}</g>{"".join(q_f.out)}')
        p.close()

    keys = for_who(KEYS_WEEK, who)
    body = layered(n, "ready", path, "content", uid, arms, front, who=who)
    sp = (52, 52) if who == "her" else (232, 52)   # her sparkle sits on the open side, away from the ponytail
    spark = (f'<g class="spark" style="transform-origin:{sp[0]}px {sp[1]}px"><g transform="translate({sp[0]-232} 0)">'
             f'<path d="M228,48 l4,-11 l4,11 l11,4 l-11,4 l-4,11 l-4,-11 l-11,-4 Z" '
             f'fill="{COL["gold"]}" stroke="{INK}" stroke-width="1.8" stroke-linejoin="round"/>'
             f'<path d="M252,74 l2,-5 l2,5 l5,2 l-5,2 l-2,5 l-2,-5 l-5,-2 Z" fill="{COL["gold"]}" stroke="{INK}" stroke-width="1.4" stroke-linejoin="round"/></g></g>')
    sh = (f'<ellipse class="shadow" style="transform-origin:150px 372px" cx="{CX}" cy="{G}" rx="84" ry="10" '
          f'fill="{INK}" fill-opacity="0.13"/>') if shadow else ""   # fill-opacity: the CSS animates opacity
    rect = f'<rect x="10" y="-10" width="280" height="400" fill="{bg}"/>' if bg else ""
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 -10 280 400" width="280" height="400">'
         f'<style>{css_from(keys, "wk")}</style>{rect}{sh}{body}{spark}</svg>')
    return s if t is None else freeze(s, keys, t)


def inline(svg, keys, prefix):
    """Animated SVG for pasting into a page: classes prefixed, no <style> (the page carries
    css_from(keys, name, prefix)), explicit closing tags, scales to its box."""
    svg = re.sub(r'<style>.*?</style>', '', svg, flags=re.S)
    svg = re.sub(r'class="(\w+)"', lambda m: f'class="{prefix}{m.group(1)}"' if m.group(1) in keys else m.group(0), svg)
    svg = re.sub(r'<(\w+)([^<>]*?)\s*/>', r'<\1\2></\1>', svg)
    # the root <svg> fills its box whatever its own size (full figure 280x400, bust crop 230x230)
    return re.sub(r'(<svg[^>]*?) width="\d+" height="\d+"', r'\1 width="100%" height="100%" aria-hidden="true"', svg, count=1)


# ======================================================================
# Asleep: missed week, dozing against a floor cushion (8 s loop)
# ======================================================================
# Shown from the end of a missed week until the next workout starts (that workout wakes him:
# the comeback one-shot). Cosy, not sad: leaning back, legs out, hands on his lap, a sleep
# bubble instead of "Zzz" (rule 7: no letters in the art). Headband and sneakers stay on
# (one step from waking); phone face-down beside him (resting, not scrolling). The same
# loop for any length of break: nothing decays, darkens or gathers dust.
# Replaces the Sheet 6 knees-hugging pose, which reads as sad/defeated.
import chibi_views as V
import chibi_poses as P

NAP_J = dict(A=(232, G - 16), K=(186, G - 30), Hp=(130, G - 24), S=(112, G - 104), E=(122, G - 66), W=(152, G - 52))
NAP_TILT, NAP_FOOT = 10, -78
CUSHION = dict(fill="#6E9C94", shade="#557F78")   # sage teal: the complement of his orange tee

KEYS_ASLEEP = {
    # slow sleep breath: leans back a touch on the in-breath (two copies: far arm + body)
    "upper": (4.0, 0, [(0, {}), (45, dict(ty=-1.6, r=-0.8)), (100, {})]),
    "upperB": (4.0, 0, [(0, {}), (45, dict(ty=-1.6, r=-0.8)), (100, {})]),
    # head rolls with the breath, then one small drowsy nod per loop
    "head": (8.0, 0.3, [(0, {}), (22, dict(r=-2)), (50, {}), (68, dict(r=-2)), (80, dict(r=4, ty=1.5)),
                        (88, dict(r=0.5)), (100, {})]),
    # the sleep bubble grows on the out-breath and shrinks on the in-breath
    "bubble": (4.0, 0, [(0, dict(sx=1.15, sy=1.15)), (45, dict(sx=0.55, sy=0.55)), (100, dict(sx=1.15, sy=1.15))]),
    "tails": (4.0, 0.4, [(0, {}), (50, dict(r=6)), (100, {})]),
    "shadow": (4.0, 0, [(0, {}), (45, dict(sx=0.98)), (100, {})]),
}


def _cushion(p):
    """Big floor cushion he leans on (behind him), with a seam and a button."""
    body = (f'<path d="M30,{G-2} C14,{G-40} 22,{G-118} 62,{G-136} C98,{G-150} 132,{G-128} 130,{G-92} '
            f'C128,{G-58} 140,{G-20} 128,{G-2} Z"/>')
    if p.outline:
        p.raw(f'<g fill="{INK}">{body}</g>')
        return
    p.raw(f'<g fill="{CUSHION["fill"]}">{body}</g>')
    p.raw(f'<g fill="{CUSHION["shade"]}"><path d="M30,{G-2} C18,{G-34} 22,{G-90} 44,{G-118} C34,{G-84} 40,{G-36} 58,{G-2} Z"/></g>')
    p.line(f"M64,{G-130} C56,{G-96} 58,{G-50} 70,{G-6}", 2, extra='stroke-dasharray="5 4"')
    p.ink(f'<circle cx="92" cy="{G-104}" r="4" fill="{CUSHION["shade"]}" stroke="{INK}" stroke-width="1.8"/>')


def _phone_down(p):
    """His phone lying face-down on the floor: we see its back and camera, no screen glow."""
    if p.outline:
        p.raw(f'<g fill="{INK}"><rect x="146" y="{G-8}" width="34" height="9" rx="3"/></g>')
        return
    p.raw(f'<g fill="{COL["watch"]}"><rect x="146" y="{G-8}" width="34" height="9" rx="3"/></g>')
    p.ink(f'<circle cx="152" cy="{G-4}" r="1.8" fill="#5B4A40"/><path d="M158,{G-6} l16,0" stroke="#3A3430" stroke-width="1.4"/>')


def nap_figure(p, o):
    J = dict(NAP_J)
    off = (-7, -5)
    f = lambda q: (q[0] + off[0], q[1] + off[1])
    p.open("upperB", f(J["Hp"]))
    P.arm_j(p, o, f(J["S"]), f(J["E"]), f(J["W"]), far=True)
    p.close()
    P.leg_j(p, o, f(J["Hp"]), f(J["K"]), f(J["A"]), NAP_FOOT, far=True)
    P.leg_j(p, o, J["Hp"], J["K"], J["A"], NAP_FOOT)
    p.open("upper", J["Hp"])
    P.torso_side(p, o, J["Hp"], J["S"])
    p.open("head", J["S"])
    P.head_at(p, o, J["S"], NAP_TILT, "sleepy")
    p.close()
    P.arm_j(p, o, J["S"], J["E"], J["W"], watch=True)
    p.close()


def asleep(n=2, path="lean", uid="s", bg=None, shadow=True, t=None, who="him"):
    """Missed-week loop. t=None: animated SVG; t=seconds: a static preview frame."""
    o = C.stage(n, path, who)
    keys = for_who(KEYS_ASLEEP, who)
    a, b = V.VP(True, uid + "o", layers=True), V.VP(False, uid, layers=True)
    for q in (a, b):
        _cushion(q)
        nap_figure(q, o)
        _phone_down(q)
    body = (f'<g stroke="{INK}" stroke-width="6" stroke-linejoin="round">{"".join(a.out)}</g>'
            f'<g>{"".join(b.out)}</g>')
    sh = (f'<ellipse class="shadow" style="transform-origin:150px 372px" cx="150" cy="{G+2}" rx="118" ry="9" '
          f'fill="{INK}" fill-opacity="0.12"/>') if shadow else ""
    rect = f'<rect x="10" y="-10" width="280" height="400" fill="{bg}"/>' if bg else ""
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 -10 280 400" width="280" height="400">'
         f'<style>{css_from(keys, "sl")}</style>{rect}{sh}{body}</svg>')
    return s if t is None else freeze(s, keys, t)


# ======================================================================
# Small nod: set ticked (one-shot, 0.7 s)
# ======================================================================
# Plays once on every set tick, alongside the tick pop; never blocks the next tap, the rest
# timer or its beep. Same nod for every set (no "meh" version for a short set: no judging).
# In the player he is a head-and-shoulders crop (BUST viewBox) ~56 px wide in the corner
# of the set row, never over the exercise demo. Reduce motion: no nod, only the tick pop.

NOD = 0.7  # seconds, the app plays it once
BUST = "35 0 230 230"  # head-and-shoulders crop of the 280 x 400 box (on dark: cream sticker border)
BUST_HER = "35 -12 250 250"   # her crop is a little wider and taller so the ponytail fits

KEYS_NOD = {
    # anticipation up, a quick nod down with closed happy eyes, a little overshoot, settle
    "head": (NOD, 0, [(0, {}), (15, dict(ty=-3, r=-1)), (42, dict(ty=9, sy=0.97, r=1.5)), (64, dict(ty=-3, r=-0.5)),
                      (82, dict(ty=1)), (100, {})]),
    "upper": (NOD, 0, [(0, {}), (15, dict(ty=-1.5)), (42, dict(ty=3, sx=1.01, sy=0.99)), (66, dict(ty=-1)), (100, {})]),
    "armL": (NOD, 0, [(0, {}), (42, dict(r=3)), (70, dict(r=-1)), (100, {})]),
    "armR": (NOD, 0, [(0, {}), (42, dict(r=-3)), (70, dict(r=1)), (100, {})]),
    # follow-through: the headband tails flick after the head
    "tails": (NOD, 0, [(0, {}), (30, dict(r=-6)), (58, dict(r=16)), (80, dict(r=-3)), (100, {})]),
    "eyesOpen": (NOD, 0, [(0, {}), (30, {}), (32, dict(o=0)), (70, dict(o=0)), (72, {}), (100, {})]),
    "eyesShut": (NOD, 0, [(0, dict(o=0)), (30, dict(o=0)), (32, {}), (70, {}), (72, dict(o=0)), (100, dict(o=0))]),
    "smile": (NOD, 0, [(0, {}), (30, {}), (32, dict(o=0)), (76, dict(o=0)), (78, {}), (100, {})]),
    "grin": (NOD, 0, [(0, dict(o=0)), (30, dict(o=0)), (32, {}), (76, {}), (78, dict(o=0)), (100, dict(o=0))]),
    # two short brand-orange beat marks by his head on the nod
    "ticks": (NOD, 0, [(0, dict(o=0, sx=0.6, sy=0.6)), (38, dict(o=0, sx=0.6, sy=0.6)), (48, dict(sx=1.1, sy=1.1)),
                       (80, dict(o=0)), (100, dict(o=0))]),
    "shadow": (NOD, 0, [(0, {}), (42, dict(sx=1.03)), (100, {})]),
}


def preview_keys(keys, total):
    """A one-shot as a preview loop: the same motion, then a hold until `total` seconds."""
    out = {}
    for layer, (dur, delay, frames) in keys.items():
        k = dur / total
        fr = [(round(p * k, 2), v) for p, v in frames]
        if fr[-1][0] < 100:
            fr.append((100, frames[-1][1]))
        out[layer] = (total, delay, fr)
    return out


def face_nod(p, cx, top):
    """Locked-in eyes and brows; closed happy eyes and an open grin swap in on the nod."""
    ey = top + 0.68 * H
    p.ink('<g class="eyesOpen" style="transform-origin:150px 130px">')
    C._eyes(p, cx, ey)
    p.ink('</g><g class="eyesShut" style="transform-origin:150px 130px">')
    C._arcs(p, cx, ey + 1, up=True, w=3.8)
    p.ink('</g>')
    C._brows(p, cx, ey, 14, 18)
    my = top + 0.83 * H
    p.ink('<g class="smile" style="transform-origin:150px 150px">')
    p.line(f"M{cx-7:.1f},{my:.1f} Q{cx-1:.1f},{my+4:.1f} {cx+8:.1f},{my-2:.1f}", 2.6)
    p.ink('</g><g class="grin" style="transform-origin:150px 150px">')
    C._open_mouth(p, cx, my - 2, 10, 0.09, tongue=True)
    p.ink('</g>')


C.FACES["nod"] = face_nod


def nod(n=2, path="lean", uid="n", bg=None, shadow=True, t=None, loop=2.0, bust=False, who="him"):
    """Set-ticked one-shot. loop: preview loop length (None = the bare 0.7 s one-shot spec).
    bust=True crops to head and shoulders (the player's corner avatar)."""
    keys = for_who(preview_keys(KEYS_NOD, loop) if loop else KEYS_NOD, who)
    body = layered(n, "ready", path, "nod", uid, who=who)
    tx = -190 if who == "her" else 0   # her beat marks sit on the open side, away from the ponytail
    ticks = (f'<g class="ticks" style="transform-origin:{236+tx}px 60px"><g transform="translate({tx} 0)">'
             f'<path d="M226,46 l10,-12 M240,64 l14,-6" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>'
             f'<path d="M226,46 l10,-12 M240,64 l14,-6" fill="none" stroke="{COL["tee"]}" stroke-width="3.6" stroke-linecap="round"/></g></g>')
    if who == "her":   # mirror the marks so they point outwards on her side
        ticks = (f'<g class="ticks" style="transform-origin:64px 60px"><g transform="translate(300 0) scale(-1 1)">'
                 f'<path d="M226,46 l10,-12 M240,64 l14,-6" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>'
                 f'<path d="M226,46 l10,-12 M240,64 l14,-6" fill="none" stroke="{COL["tee"]}" stroke-width="3.6" stroke-linecap="round"/></g></g>')
    sh = (f'<ellipse class="shadow" style="transform-origin:150px 372px" cx="{CX}" cy="{G}" rx="84" ry="10" '
          f'fill="{INK}" fill-opacity="0.13"/>') if shadow and not bust else ""
    vb = (BUST_HER if who == "her" else BUST) if bust else "10 -10 280 400"
    w, h = (230, 230) if bust else (280, 400)
    rect = f'<rect x="-50" y="-50" width="400" height="500" fill="{bg}"/>' if bg else ""
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" width="{w}" height="{h}">'
         f'<style>{css_from(keys, "nd", still_t="end")}</style>{rect}{sh}{body}{ticks}</svg>')
    return s if t is None else freeze(s, keys, t)


# ======================================================================
# Fist pump: new best (one-shot, 1.2 s, finish screen)
# ======================================================================
# Fires only on a real new best (stored numbers), once per finish screen however many bests
# (the UI shows the count). Middle tier: a few orange burst lines, no confetti (saved for
# level-up / new stage). Effort, not looks: no bicep flex. Same move on the Chubby path, no
# belly bounce. Never delays the finish screen's buttons. Reduce motion: holds the "yes" pose.

PUMP = 1.2
PUMP_ARM = (100, 185)   # pumping arm (screen right, the watch arm) in its END pose: elbow out, fist up
PUMP_END = 30           # degrees the shoulder ends rotated (elbow down, fist by his shoulder)


def _arm(*pairs):
    return [(p, dict(r=r)) for p, r in pairs]


KEYS_PUMP = {
    # shoulder: starts with the whole arm reaching up-right, yanks down, a second small pump, holds
    "armR": (PUMP, 0, _arm((0, -55), (18, -60), (40, PUMP_END + 4), (50, PUMP_END - 10), (60, PUMP_END + 4), (72, PUMP_END - 2), (100, PUMP_END))),
    "armRf": (PUMP, 0, _arm((0, -55), (18, -60), (40, PUMP_END + 4), (50, PUMP_END - 10), (60, PUMP_END + 4), (72, PUMP_END - 2), (100, PUMP_END))),
    # elbow: straight at the start (+85° lines the forearm up with the upper arm), bends hard on the yank
    "foreR": (PUMP, 0, _arm((0, 85), (18, 88), (40, -6), (50, 5), (60, -4), (72, 2), (100, 0))),
    "armL": (PUMP, 0, [(0, {}), (40, dict(r=6)), (60, dict(r=2)), (100, dict(r=3))]),
    # rises on the wind-up, drops into the pull, little bounce, settles proud
    "upper": (PUMP, 0, [(0, {}), (18, dict(ty=-6)), (40, dict(ty=5, sx=1.01, sy=0.98)), (55, dict(ty=-2)),
                        (70, dict(ty=1)), (100, {})]),
    "head": (PUMP, 0.04, [(0, {}), (18, dict(ty=-3, r=-2)), (40, dict(ty=6, r=3)), (55, dict(ty=-2, r=-1)),
                          (72, dict(r=1)), (100, {})]),
    "tails": (PUMP, 0.08, [(0, {}), (30, dict(r=-8)), (50, dict(r=20)), (75, dict(r=-4)), (100, dict(r=2))]),
    "eyesOpen": (PUMP, 0, [(0, {}), (36, {}), (38, dict(o=0)), (86, dict(o=0)), (88, {}), (100, {})]),
    "eyesShut": (PUMP, 0, [(0, dict(o=0)), (36, dict(o=0)), (38, {}), (86, {}), (88, dict(o=0)), (100, dict(o=0))]),
    "smile": (PUMP, 0, [(0, {}), (36, {}), (38, dict(o=0)), (100, dict(o=0))]),
    "grin": (PUMP, 0, [(0, dict(o=0)), (36, dict(o=0)), (38, {}), (100, {})]),
    "burst": (PUMP, 0, [(0, dict(o=0, sx=0.5, sy=0.5)), (38, dict(o=0, sx=0.5, sy=0.5)), (46, dict(sx=1.15, sy=1.15)),
                        (62, dict(sx=1, sy=1)), (84, dict(o=0, sx=1.1, sy=1.1)), (100, dict(o=0))]),
    "shadow": (PUMP, 0, [(0, {}), (18, dict(sx=0.95)), (40, dict(sx=1.04)), (100, {})]),
}


def face_yes(p, cx, top):
    """Locked in, then squeezed "yes!" eyes and a big open grin."""
    ey = top + 0.68 * H
    p.ink('<g class="eyesOpen" style="transform-origin:150px 130px">')
    C._eyes(p, cx, ey)
    p.ink('</g><g class="eyesShut" style="transform-origin:150px 130px">')
    for s_ in (-1, 1):
        ex = cx + s_ * 0.21 * W
        p.line(f"M{ex-s_*9:.1f},{ey-7:.1f} L{ex+s_*6:.1f},{ey:.1f} L{ex-s_*9:.1f},{ey+7:.1f}", 3.8, COL["eye"])
    p.ink('</g>')
    C._brows(p, cx, ey, 14, 19)
    my = top + 0.83 * H
    p.ink('<g class="smile" style="transform-origin:150px 150px">')
    p.line(f"M{cx-7:.1f},{my:.1f} Q{cx-1:.1f},{my+4:.1f} {cx+8:.1f},{my-2:.1f}", 2.6)
    p.ink('</g><g class="grin" style="transform-origin:150px 150px">')
    C._open_mouth(p, cx, my - 4, 15, 0.15)
    p.ink('</g>')


C.FACES["yes"] = face_yes


def fist_parts(p, o, E, Wr, d2):
    """Forearm with the watch and a clenched fist (layer foreR, elbow pivot), drawn in front of the head."""
    fa = o["fa"]
    p.open("foreR", E)
    p.part("skin", limb(E, Wr, *fa, bias=0.3))
    if o["n"] >= 2:
        f0 = (E[0] + d2[0] * 10, E[1] + d2[1] * 10)
        p.line(f"M{f0[0]:.1f},{f0[1]:.1f} l{d2[0]*12+2:.1f},{d2[1]*12:.1f}", 1.6)
    wc = (E[0] + d2[0] * 37 * 0.84, E[1] + d2[1] * 37 * 0.84)
    ang = math.degrees(math.atan2(d2[1], d2[0])) - 90
    p.part("watch", f'<rect x="{wc[0]-fa[2]*0.65:.1f}" y="{wc[1]-5:.1f}" width="{fa[2]*1.3:.1f}" height="10" rx="3.5" transform="rotate({ang:.1f} {wc[0]:.1f} {wc[1]:.1f})"/>', shade=False)
    p.ink(f'<rect x="{wc[0]-4:.1f}" y="{wc[1]-3:.1f}" width="8" height="6" rx="1.4" fill="{COL["screen"]}" transform="rotate({ang:.1f} {wc[0]:.1f} {wc[1]:.1f})"/>')
    hr = o["hand"] * 1.1
    hc = (Wr[0] + d2[0] * hr * 0.75, Wr[1] + d2[1] * hr * 0.75)
    p.part("skin", f'<circle cx="{hc[0]:.1f}" cy="{hc[1]:.1f}" r="{hr:.1f}"/>')
    # knuckle line and a thumb wrapped across the front
    p.line(f"M{hc[0]-hr*0.6:.1f},{hc[1]-hr*0.2:.1f} q{hr*0.6:.1f},{-hr*0.35:.1f} {hr*1.2:.1f},0", 1.8)
    p.part("skin", f'<ellipse cx="{hc[0]-hr*0.15:.1f}" cy="{hc[1]+hr*0.35:.1f}" rx="{hr*0.55:.1f}" ry="{hr*0.32:.1f}"/>', shade=False)
    p.close()
    return hc


def fist_pump(n=2, path="lean", uid="f", bg=None, shadow=True, t=None, loop=2.4, who="him"):
    """New-best one-shot. loop: preview loop length (None = the bare 1.2 s one-shot spec)."""
    keys = for_who(preview_keys(KEYS_PUMP, loop) if loop else KEYS_PUMP, who)
    end = {}

    def arms(p, o, ax_):
        S = (CX + ax_, SH + 12)
        p.open("armR", S)
        upper_arm(p, o, S, PUMP_ARM[0], 1)
        p.close()
        p.open("armL", (CX - ax_, SH + 12))
        C.arm(p, o, CX - ax_, SH + 12, o["arm_out"], -25, -1, hand="fist", band=(o["n"] >= 2))
        p.close()

    def front(p, o, ax_):
        if p.outline:
            return
        S = (CX + ax_, SH + 12)
        d1, d2, E, Wr, hc = _fk(o, S, PUMP_ARM[0], PUMP_ARM[1], 1)
        q_o, q_f = C.Pnt(True, p.uid + "fo", layers=True), C.Pnt(False, p.uid + "f", layers=True)
        fist_parts(q_o, o, E, Wr, d2)
        hc = fist_parts(q_f, o, E, Wr, d2)
        # where the fist lands at the end of the pump (for the burst lines)
        v = rot((hc[0] - S[0], hc[1] - S[1]), PUMP_END)
        end["fist"] = (S[0] + v[0], S[1] + v[1])
        p.open("armRf", S)
        p.raw(f'<g stroke="{INK}" stroke-width="6" stroke-linejoin="round">{"".join(q_o.out)}</g>{"".join(q_f.out)}')
        p.close()

    body = layered(n, "ready", path, "yes", uid, arms, front, who=who)
    fx, fy = end["fist"]
    lines = ""
    for a in (-60, -20, 20):
        dx, dy = rot((0, -1), a)
        x0, y0 = fx + dx * 24, fy + dy * 24
        seg = f"M{x0:.1f},{y0:.1f} l{dx*14:.1f},{dy*14:.1f}"
        lines += (f'<path d="{seg}" fill="none" stroke="{INK}" stroke-width="7.5" stroke-linecap="round"/>'
                  f'<path d="{seg}" fill="none" stroke="{COL["tee"]}" stroke-width="4" stroke-linecap="round"/>')
    burst = f'<g class="burst" style="transform-origin:{fx:.1f}px {fy:.1f}px">{lines}</g>'
    sh = (f'<ellipse class="shadow" style="transform-origin:150px 372px" cx="{CX}" cy="{G}" rx="84" ry="10" '
          f'fill="{INK}" fill-opacity="0.13"/>') if shadow else ""
    rect = f'<rect x="10" y="-10" width="280" height="400" fill="{bg}"/>' if bg else ""
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 -10 280 400" width="280" height="400">'
         f'<style>{css_from(keys, "fp", still_t="end")}</style>{rect}{sh}{body}{burst}</svg>')
    return s if t is None else freeze(s, keys, t)


# ======================================================================
# Level-up and new stage: the big celebration (one-shots, full width)
# ======================================================================
# Level-up: crouch, jump with both arms up, confetti, land, cheer (2.4 s).
# New stage: a bright flash hides the body change (old and new are never seen side by side
# or mid-morph: never a before/after weight-loss picture), then the same jump (3.0 s).
# Copy celebrates kept weeks, not bodies. Only the biggest moment plays (new stage > level-up
# > fist pump); tap anywhere skips to the end pose. Stage win-back after a break uses the same
# reveal; a stage drop never animates. Confetti lives here and in the comeback only.
# Reduce motion: the end pose, still, no confetti.

LEVEL = 2.4
STAGE = 3.0
CONF_COLS = ("tee", "gold", "trim", "tee", "gold", "trim")
CONF_TEAL = "#6E9C94"


def kf(dur, pts):
    """Keyframes from (seconds, values) pairs."""
    return [(round(100 * t / dur, 2), v) for t, v in pts]


def _celebrate_keys(dur, t0):
    """The jump-and-cheer, starting at t0 seconds inside a one-shot of `dur` seconds."""
    j = lambda t: t0 + t
    hold = lambda v: [(0, v)] + ([(t0, v)] if t0 else [])
    keys = {
        # whole figure: crouch, stretch up, peak, land squash, settle
        "jump": (dur, 0, kf(dur, hold({}) + [(j(0.22), dict(sx=1.05, sy=0.93)), (j(0.5), dict(ty=-30, sx=0.97, sy=1.05)),
                                           (j(0.72), dict(ty=-36)), (j(0.98), dict(sx=1.07, sy=0.92)), (j(1.15), dict(ty=-8, sy=1.02)),
                                           (j(1.32), {}), (dur, {})])),
        "shadow": (dur, 0, kf(dur, hold({}) + [(j(0.22), dict(sx=1.06)), (j(0.72), dict(sx=0.6, o=0.5)), (j(0.98), dict(sx=1.1)),
                                             (j(1.32), {}), (dur, {})])),
        # arms swing from down at his sides to straight up as he jumps, then a little wave
        "armL": (dur, 0, kf(dur, hold(dict(r=-100)) + [(j(0.22), dict(r=-108)), (j(0.5), dict(r=4)), (j(0.75), {}),
                                                     (j(1.3), dict(r=6)), (j(1.6), {}), (dur, {})])),
        "armR": (dur, 0, kf(dur, hold(dict(r=100)) + [(j(0.22), dict(r=108)), (j(0.5), dict(r=-4)), (j(0.75), {}),
                                                    (j(1.3), dict(r=-6)), (j(1.6), {}), (dur, {})])),
        "head": (dur, 0.04, kf(dur, hold({}) + [(j(0.22), dict(ty=4)), (j(0.5), dict(ty=-4, r=-2)), (j(0.98), dict(ty=5, r=2)),
                                              (j(1.32), {}), (dur, {})])),
        "tails": (dur, 0.08, kf(dur, hold({}) + [(j(0.5), dict(r=-14)), (j(0.98), dict(r=22)), (j(1.4), dict(r=-5)), (dur, dict(r=2))])),
        "eyesOpen": (dur, 0, kf(dur, hold({}) + [(j(0.42), {}), (j(0.46), dict(o=0)), (j(1.7), dict(o=0)), (j(1.75), {}), (dur, {})])),
        "eyesShut": (dur, 0, kf(dur, hold(dict(o=0)) + [(j(0.42), dict(o=0)), (j(0.46), {}), (j(1.7), {}), (j(1.75), dict(o=0)), (dur, dict(o=0))])),
        "smile": (dur, 0, kf(dur, hold({}) + [(j(0.42), {}), (j(0.46), dict(o=0)), (dur, dict(o=0))])),
        "grin": (dur, 0, kf(dur, hold(dict(o=0)) + [(j(0.42), dict(o=0)), (j(0.46), {}), (dur, {})])),
        # gold rays behind him open up on the jump and turn slowly
        "rays": (dur, 0, kf(dur, hold(dict(sx=0, sy=0, o=0)) + [(j(0.4), dict(sx=0, sy=0, o=0)), (j(0.8), dict(sx=1.1, sy=1.1, r=10)),
                                                             (j(1.2), dict(sx=1, sy=1, r=18)), (dur, dict(sx=1, sy=1, r=40, o=0.85))])),
    }
    # confetti: pieces burst from behind him, drift down turning, and are gone by the end
    import random
    rnd = random.Random(7)
    for i in range(16):
        a = math.radians(-160 + i * (140 / 15) + rnd.uniform(-5, 5))
        dist = rnd.uniform(110, 150)
        dx, dy = math.cos(a) * dist, math.sin(a) * dist * 0.85
        spin = rnd.choice((-1, 1)) * rnd.uniform(200, 420)
        keys[f"cf{i}"] = (dur, 0, kf(dur, hold(dict(sx=0, sy=0, o=0)) + [
            (j(0.55), dict(sx=0, sy=0, o=0)), (j(0.62), dict(sx=1, sy=1, tx=dx * 0.15, ty=dy * 0.15)),
            (j(1.0), dict(tx=dx, ty=dy, r=spin * 0.4)),
            (j(1.65), dict(tx=dx * 1.08, ty=dy + 70, r=spin * 0.8, o=0.9)),
            (min(j(2.0), dur), dict(tx=dx * 1.1, ty=dy + 110, r=spin, o=0)), (dur, dict(o=0, sx=0, sy=0))]))
    return keys


KEYS_LEVEL = _celebrate_keys(LEVEL, 0)
KEYS_STAGE = _celebrate_keys(STAGE, 0.6)
KEYS_STAGE.update({
    # the flash hides the change: it peaks at 0.5 s, exactly when the bodies swap
    "flash": (STAGE, 0, kf(STAGE, [(0, dict(sx=0.2, sy=0.2, o=0)), (0.15, dict(sx=0.3, sy=0.3, o=0)), (0.42, dict(sx=1.15, sy=1.15)),
                                   (0.62, dict(sx=1.25, sy=1.25)), (0.9, dict(sx=1.4, sy=1.4, o=0)), (STAGE, dict(o=0))])),
    "oldBody": (STAGE, 0, kf(STAGE, [(0, {}), (0.49, {}), (0.5, dict(o=0)), (STAGE, dict(o=0))])),
    "newBody": (STAGE, 0, kf(STAGE, [(0, dict(o=0)), (0.49, dict(o=0)), (0.5, {}), (STAGE, {})])),
})


def _rays():
    out = ""
    for i in range(12):
        a = i * 30
        w = 9 if i % 2 else 14
        out += (f'<path d="M150,170 L{150 + 210*math.cos(math.radians(a - w/2)):.1f},{170 + 210*math.sin(math.radians(a - w/2)):.1f} '
                f'L{150 + 210*math.cos(math.radians(a + w/2)):.1f},{170 + 210*math.sin(math.radians(a + w/2)):.1f} Z" '
                f'fill="{COL["gold"] if i % 2 == 0 else "#FFD866"}" fill-opacity="0.55"/>')
    return f'<g class="rays" style="transform-origin:150px 170px">{out}</g>'


def _confetti(keys):
    out = ""
    import random
    rnd = random.Random(3)
    for i in range(16):
        if f"cf{i}" not in keys:
            continue
        col = CONF_TEAL if i % 7 == 3 else COL[CONF_COLS[i % len(CONF_COLS)]]
        w, h = (12, 7) if i % 3 else (9, 9)
        shape = (f'<rect x="{150-w/2}" y="{160-h/2}" width="{w}" height="{h}" rx="2" fill="{col}" stroke="{INK}" stroke-width="1.6"/>'
                 if i % 4 else f'<circle cx="150" cy="160" r="5" fill="{col}" stroke="{INK}" stroke-width="1.6"/>')
        out += f'<g class="cf{i}" style="transform-origin:150px 160px">{shape}</g>'
    return out


def _flash():
    return (f'<g class="flash" style="transform-origin:150px 220px">'
            f'<circle cx="150" cy="220" r="150" fill="#FFF8E6"/><circle cx="150" cy="220" r="110" fill="#FFFFFF"/>'
            f'<circle cx="150" cy="220" r="150" fill="none" stroke="{COL["gold"]}" stroke-width="10"/></g>')


def _no_cheer_lines(svg):
    """The cheer pose's static orange strokes: the rays and confetti do that job here."""
    return re.sub(r'<path d="[^"]*" fill="none" stroke="#E14705" stroke-width="3.2"[^>]*/>', '', svg)


def _wrap(keys, name, inner, bg, shadow, t, extra_front="", extra_back=""):
    sh = (f'<ellipse class="shadow" style="transform-origin:150px 372px" cx="{CX}" cy="{G}" rx="84" ry="10" '
          f'fill="{INK}" fill-opacity="0.13"/>') if shadow else ""
    rect = f'<rect x="10" y="-10" width="280" height="400" fill="{bg}"/>' if bg else ""
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 -10 280 400" width="280" height="400">'
         f'<style>{css_from(keys, name, still_t="end")}</style>{rect}{extra_back}{sh}'
         f'<g class="jump" style="transform-origin:150px 372px">{inner}</g>{extra_front}</svg>')
    return s if t is None else freeze(s, keys, t)


def level_up(n=2, path="lean", uid="l", bg=None, shadow=True, t=None, loop=3.6, who="him"):
    """Level-up one-shot (2.4 s). loop: preview loop length (None = the bare one-shot)."""
    keys = for_who(preview_keys(KEYS_LEVEL, loop) if loop else KEYS_LEVEL, who)
    body = _no_cheer_lines(layered(n, "cheer", path, "yes", uid, who=who))
    return _wrap(keys, "lv", body, bg, shadow, t, extra_back=_rays() + _confetti(keys))


def stage_up(n_from=1, path="lean", uid="g", bg=None, shadow=True, t=None, loop=4.2, who="him"):
    """New-stage one-shot (3.0 s): flash, the body changes behind it, then the celebration."""
    keys = for_who(preview_keys(KEYS_STAGE, loop) if loop else KEYS_STAGE, who)
    # the old body stands still until the flash hides it: its layers get their own names
    old = re.sub(r'class="(\w+)"', r'class="old\1"', layered(n_from, "ready", path, "ready", uid + "a", who=who))
    new = _no_cheer_lines(layered(n_from + 1, "cheer", "lean", "yes", uid + "b", who=who))
    inner = (f'<g class="oldBody" style="transform-origin:150px 372px">{old}</g>'
             f'<g class="newBody" style="transform-origin:150px 372px">{new}</g>')
    return _wrap(keys, "sg", inner, bg, shadow, t, extra_front=_flash(), extra_back=_rays() + _confetti(keys))


# ======================================================================
# Comeback: wakes, laces his shoes, welcome back (one-shot, 3.8 s, top of the ladder)
# ======================================================================
# Plays on the finish screen of the FIRST workout after a real break (the comeback system's
# 2+ week bands), once per break; never between tapping Start and the workout. Copy welcomes
# the return and never names the gap. No body change here (a stage drop stays silent; the
# stage won back after 3 comeback workouts uses the new-stage reveal). Three beats, each cut
# hidden by a cartoon dust poof: the sleep bubble pops and he jolts awake; he kneels and ties
# his shoe until a bow appears; he jumps up and cheers with rays and confetti.
# Tap anywhere skips to the end pose; reduce motion = the end pose, still.
# Her version: the lace she ties is the untied lace from her Slim/Chubby look.

BACK = 3.8
KNEEL_J = dict(Hp=(128, G - 64), S=(182, G - 110), E=(214, G - 88), W=(200, G - 50),
               nK=(178, G - 84), nA=(186, ANK - 4), fK=(132, G - 10), fA=(100, G - 16))


def kneel_figure(p, o):
    """Kneeling on his far knee, tying the near shoe (side view, facing right)."""
    J = KNEEL_J
    off = (-7, -5)
    f = lambda q: (q[0] + off[0], q[1] + off[1])
    p.open("knArmF", f(J["S"]))
    P.arm_j(p, o, f(J["S"]), f(J["E"]), f(J["W"]), far=True)
    p.close()
    P.leg_j(p, o, f(J["Hp"]), J["fK"], J["fA"], 70, far=True)
    P.leg_j(p, o, J["Hp"], J["nK"], J["nA"], 0)
    p.open("knUpper", J["Hp"])
    P.torso_side(p, o, J["Hp"], J["S"])
    p.open("knHead", J["S"])
    P.head_at(p, o, J["S"], 48, "ready")
    p.close()
    p.open("knArmN", J["S"])
    P.arm_j(p, o, J["S"], J["E"], J["W"], watch=True)
    p.close()
    p.close()


def _bow():
    """The shoelace bow that appears when he's done (on the near shoe)."""
    x, y = 198, ANK - 30
    d = (f"M{x},{y} c-10,-12 -20,-4 -14,4 c4,5 10,2 14,-4 Z M{x},{y} c10,-12 20,-4 14,4 c-4,5 -10,2 -14,-4 Z")
    return (f'<g class="bow" style="transform-origin:{x}px {y}px">'
            f'<path d="{d}" fill="#FFFFFF" stroke="{INK}" stroke-width="2.2" stroke-linejoin="round"/>'
            f'<path d="M{x},{y} l-6,12 M{x},{y} l7,11" fill="none" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>'
            f'<path d="M{x},{y} l-6,12 M{x},{y} l7,11" fill="none" stroke="#FFFFFF" stroke-width="2.4" stroke-linecap="round"/>'
            f'<circle cx="{x}" cy="{y}" r="3" fill="#FFFFFF" stroke="{INK}" stroke-width="1.8"/></g>')


def _poof(cls):
    """A cartoon dust cloud that hides a cut between poses."""
    puffs = ((92, 300, 58), (150, 268, 74), (212, 300, 58), (118, 342, 50), (186, 344, 50), (150, 214, 50), (60, 344, 34), (244, 344, 34))
    ink = "".join(f'<circle cx="{x}" cy="{y}" r="{r+3}" fill="{INK}"/>' for x, y, r in puffs)
    fill = "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#FFF6E6"/>' for x, y, r in puffs)
    hi = "".join(f'<circle cx="{x-r*0.25:.0f}" cy="{y-r*0.3:.0f}" r="{r*0.45:.0f}" fill="#FFFFFF"/>' for x, y, r in puffs[:3])
    return f'<g class="{cls}" style="transform-origin:150px 300px">{ink}{fill}{hi}</g>'


def _pop():
    """Little burst where the sleep bubble pops."""
    x, y = 218, 262
    lines = "".join(f'<path d="M{x + 12*math.cos(math.radians(a)):.1f},{y + 12*math.sin(math.radians(a)):.1f} l{8*math.cos(math.radians(a)):.1f},{8*math.sin(math.radians(a)):.1f}" '
                    f'fill="none" stroke="{INK}" stroke-width="2.6" stroke-linecap="round"/>' for a in range(0, 360, 60))
    return f'<g class="pop" style="transform-origin:{x}px {y}px">{lines}</g>'


def _vis(on, off, dur=BACK):
    """Opacity track: visible from `on` to `off` seconds."""
    pts = [(0, dict(o=0 if on > 0 else 1))]
    if on > 0:
        pts += [(on - 0.01, dict(o=0)), (on, {})]
    pts += [(off - 0.01, {}), (off, dict(o=0)), (dur, dict(o=0))] if off < dur else [(dur, {})]
    return (dur, 0, kf(dur, pts))


KEYS_BACK = _celebrate_keys(BACK, 1.7)
KEYS_BACK.update({
    "napBody": _vis(0, 0.6), "kneelBody": _vis(0.6, 1.65), "standBody": _vis(1.65, BACK),
    # beat 1: the bubble swells and pops, he jolts awake
    "nabubble": (BACK, 0, kf(BACK, [(0, dict(sx=1.0, sy=1.0)), (0.22, dict(sx=1.45, sy=1.45)), (0.27, dict(sx=1.6, sy=1.6, o=0)), (BACK, dict(o=0))])),
    "pop": (BACK, 0, kf(BACK, [(0, dict(o=0, sx=0.6, sy=0.6)), (0.26, dict(o=0, sx=0.6, sy=0.6)), (0.3, dict(sx=1.1, sy=1.1)), (0.5, dict(o=0, sx=1.3, sy=1.3)), (BACK, dict(o=0))])),
    "nahead": (BACK, 0, kf(BACK, [(0, {}), (0.27, {}), (0.36, dict(r=-12, ty=-4)), (0.5, dict(r=-8, ty=-2)), (BACK, dict(r=-8, ty=-2))])),
    "naupper": (BACK, 0, kf(BACK, [(0, {}), (0.27, {}), (0.36, dict(r=-3, ty=-3)), (BACK, dict(r=-3, ty=-3))])),
    "naupperB": (BACK, 0, kf(BACK, [(0, {}), (0.27, {}), (0.36, dict(r=-3, ty=-3)), (BACK, dict(r=-3, ty=-3))])),
    "poof1": (BACK, 0, kf(BACK, [(0, dict(sx=0.3, sy=0.3, o=0)), (0.42, dict(sx=0.3, sy=0.3, o=0)), (0.58, dict(sx=1.05, sy=1.05)),
                                 (0.68, dict(sx=1.1, sy=1.1)), (0.9, dict(sx=1.25, sy=1.25, o=0)), (BACK, dict(o=0))])),
    # beat 2: he tugs the laces twice, the bow appears, a small "done" nod
    "knArmN": (BACK, 0, kf(BACK, [(0, {}), (0.8, {}), (0.92, dict(r=-7)), (1.04, dict(r=4)), (1.16, dict(r=-7)), (1.28, dict(r=4)), (1.4, {}), (BACK, {})])),
    "knArmF": (BACK, 0, kf(BACK, [(0, {}), (0.8, {}), (0.92, dict(r=-6)), (1.04, dict(r=4)), (1.16, dict(r=-6)), (1.28, dict(r=4)), (1.4, {}), (BACK, {})])),
    "knUpper": (BACK, 0, kf(BACK, [(0, {}), (0.8, {}), (0.92, dict(ty=-2)), (1.04, {}), (1.16, dict(ty=-2)), (1.28, {}), (1.45, dict(ty=-4, r=-3)), (1.6, {}), (BACK, {})])),
    "knHead": (BACK, 0, kf(BACK, [(0, {}), (1.4, {}), (1.48, dict(r=-10)), (1.6, dict(r=-6)), (BACK, dict(r=-6))])),
    "bow": (BACK, 0, kf(BACK, [(0, dict(sx=0, sy=0, o=0)), (1.28, dict(sx=0, sy=0, o=0)), (1.38, dict(sx=1.3, sy=1.3)), (1.46, dict(sx=1, sy=1)), (BACK, {})])),
    "poof2": (BACK, 0, kf(BACK, [(0, dict(sx=0.3, sy=0.3, o=0)), (1.48, dict(sx=0.3, sy=0.3, o=0)), (1.62, dict(sx=1.05, sy=1.05)),
                                 (1.72, dict(sx=1.1, sy=1.1)), (1.95, dict(sx=1.25, sy=1.25, o=0)), (BACK, dict(o=0))])),
})


def comeback(n=2, path="lean", uid="c", bg=None, shadow=True, t=None, loop=5.0, who="him"):
    """Comeback one-shot (3.8 s): wake, lace up, welcome back. loop: preview loop length."""
    keys = for_who(preview_keys(KEYS_BACK, loop) if loop else KEYS_BACK, who)
    o = C.stage(n, path, who)
    # beat 1: the nap pose from the asleep loop (its layers renamed na*)
    a, b = V.VP(True, uid + "no", layers=True), V.VP(False, uid + "n", layers=True)
    for q in (a, b):
        _cushion(q)
        nap_figure(q, o)
        _phone_down(q)
    nap = (f'<g stroke="{INK}" stroke-width="6" stroke-linejoin="round">{"".join(a.out)}</g><g>{"".join(b.out)}</g>')
    nap = re.sub(r'class="(\w+)"', r'class="na\1"', nap)
    # beat 2: kneeling, tying the shoe
    a, b = V.VP(True, uid + "ko", layers=True), V.VP(False, uid + "k", layers=True)
    for q in (a, b):
        kneel_figure(q, o)
    kneel = (f'<g stroke="{INK}" stroke-width="6" stroke-linejoin="round">{"".join(a.out)}</g><g>{"".join(b.out)}</g>') + _bow()
    # beat 3: standing, the celebration
    stand = _no_cheer_lines(layered(n, "cheer", path, "yes", uid + "s", who=who))
    inner = (f'<g class="napBody" style="transform-origin:150px 372px">{nap}{_pop()}</g>'
             f'<g class="kneelBody" style="transform-origin:150px 372px"><g transform="translate(-34 0)">{kneel}</g></g>'
             f'<g class="standBody" style="transform-origin:150px 372px">{stand}</g>')
    return _wrap(keys, "cb", inner, bg, shadow, t, extra_front=_poof("poof1") + _poof("poof2"), extra_back=_rays() + _confetti(keys))


STATES = {"idle": idle, "week_kept": week_kept, "asleep": asleep, "nod": nod, "fist_pump": fist_pump,
          "level_up": level_up, "stage_up": stage_up, "comeback": comeback}

BODIES = (("slim", 1, "lean"), ("chubby", 1, "chubby"), ("athletic", 2, "lean"), ("buff", 3, "lean"))

if __name__ == "__main__":
    import os
    import sys
    who = sys.argv[1] if len(sys.argv) > 1 else "him"
    from pathlib import Path
    out = sys.argv[2] if len(sys.argv) > 2 else str(Path(__file__).parent / "out" / f"anim-{who}")
    os.makedirs(out, exist_ok=True)
    for name, n, path in BODIES:
        u = name[:2] + ("h" if who == "her" else "")
        open(f"{out}/idle-{name}.svg", "w").write(idle(n, path, uid="i" + u, who=who))
        open(f"{out}/week-kept-{name}.svg", "w").write(week_kept(n, path, uid="w" + u, who=who))
        open(f"{out}/asleep-{name}.svg", "w").write(asleep(n, path, uid="s" + u, who=who))
        open(f"{out}/nod-{name}.svg", "w").write(nod(n, path, uid="n" + u, loop=None, who=who))
        open(f"{out}/fist-pump-{name}.svg", "w").write(fist_pump(n, path, uid="f" + u, loop=None, who=who))
        open(f"{out}/level-up-{name}.svg", "w").write(level_up(n, path, uid="l" + u, loop=None, who=who))
        if n < 3:
            open(f"{out}/stage-up-{name}.svg", "w").write(stage_up(n, path, uid="g" + u, loop=None, who=who))
        s = comeback(n, path, uid="c" + u, loop=None, who=who)
        open(f"{out}/comeback-{name}.svg", "w").write(s)
        print(name, len(s))
