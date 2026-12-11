"""Draw any solved Pose: segment shapes from joint positions, clothes from the body outline,
props, plus the drawing checks (coverage, floor and prop penetration)."""
import math
import subprocess
import numpy as np
from PIL import Image, ImageDraw
from model import Pose, L, SIDES, rot_cw, rot_ccw, d, torso_t, TORSO

def unit(v):
    return v / (np.linalg.norm(v) + 1e-12)

INK = "#1A1410"
COL = dict(bg="#FFE9BD", skin="#C98B5E", skin_f="#A9714A", tee="#E14705", tee_f="#B23A04",
           shorts="#2B2B33", shorts_f="#1C1C22", shoe="#F6F2EA", shoe_f="#D9D2C4", sole="#2B2B33",
           hair="#2A1E18", band="#F2B233", floor="#E9CF9C", prop="#D9B88A", prop2="#B98E5E", wall="#F3DDAF")
MAGENTA = "#FF00FF"
EASE = 0.008
W, HH, S, FLOOR = 800, 620, 500, 585

# limb profiles: (fraction along segment, anterior half-width, posterior half-width)
THIGH = [(0, 0.050, 0.056), (0.25, 0.050, 0.052), (0.6, 0.044, 0.042), (1, 0.034, 0.030)]
SHANK = [(0, 0.032, 0.030), (0.3, 0.028, 0.043), (0.65, 0.022, 0.030), (1, 0.020, 0.020)]
UPPER = [(0, 0.040, 0.040), (0.45, 0.030, 0.035), (1, 0.026, 0.027)]
FORE = [(0, 0.026, 0.026), (0.3, 0.030, 0.028), (1, 0.018, 0.018)]
SHOE = [(-0.058, -0.030), (-0.055, -0.044), (0.115, -0.044), (0.13, -0.030), (0.122, -0.012), (0.09, -0.002),
        (0.05, 0.012), (0.028, 0.034), (-0.022, 0.040), (-0.058, 0.010)]
SOLE = [(-0.058, -0.030), (-0.055, -0.044), (0.115, -0.044), (0.13, -0.030), (0.126, -0.024), (0.11, -0.032),
        (-0.048, -0.032), (-0.058, -0.022)]
HEAD = [(0.068, 0.0), (0.06, 0.035), (0.035, 0.056), (0.0, 0.058), (-0.035, 0.045), (-0.055, 0.015),
        (-0.06, -0.01), (-0.05, -0.04), (-0.035, -0.055), (-0.02, -0.058), (-0.008, -0.06), (0.004, -0.071),
        (0.014, -0.06), (0.03, -0.056), (0.05, -0.04), (0.064, -0.02)]
HAIR = [(0.06, -0.042), (0.074, -0.01), (0.07, 0.03), (0.045, 0.062), (0.005, 0.066), (-0.028, 0.055),
        (0.0, 0.040), (0.03, 0.030), (0.045, 0.005), (0.05, -0.03)]
BAND = [(0.040, -0.056), (0.056, -0.047), (0.022, 0.063), (0.006, 0.062)]

def smoothstep(t):
    return t * t * (3 - 2 * t)

def interp(prof, f, i):
    for (f0, *a), (f1, *b) in zip(prof, prof[1:]):
        if f0 <= f <= f1:
            t = smoothstep((f - f0) / (f1 - f0))
            return a[i] + (b[i] - a[i]) * t
    return prof[-1][i + 1] if f > prof[-1][0] else prof[0][i + 1]

def limb(a, b, prof, ease=0.0, f0=0.0, f1=1.0, cap0=True, cap1=True, n=18):
    """World-space outline of a limb segment a->b (anterior = rot_ccw of the direction)."""
    v = b - a
    ln = np.linalg.norm(v)
    u = v / ln
    ant = rot_ccw(u)
    fs = np.linspace(f0, f1, n)
    A = [a + f * v + (interp(prof, f, 0) + ease) * ant for f in fs]
    Pp = [a + f * v - (interp(prof, f, 1) + ease) * ant for f in fs]
    pts = list(Pp)
    for end, f, sgn, cap in ((b, f1, 1, cap1), (a, f0, -1, cap0)):
        ta, tp = interp(prof, f, 0) + ease, interp(prof, f, 1) + ease
        c = a + f * v + (ta - tp) / 2 * ant
        r = (ta + tp) / 2
        if sgn > 0:
            if cap:
                for k in range(1, 12):
                    t = -math.pi / 2 + math.pi * k / 12
                    pts.append(c + r * (math.cos(t) * u + math.sin(t) * ant))
            pts += A[::-1]
        else:
            if cap:
                for k in range(1, 12):
                    t = math.pi / 2 + math.pi * k / 12
                    pts.append(c + r * (math.cos(t) * u + math.sin(t) * ant))
    return pts

def spine_frame(P, s):
    J, D = P.J, P.dirs
    blend = smoothstep(min(max((s - (L["lumbar"] - 0.03)) / 0.06, 0), 1))
    t = (1 - blend) * D["aL"] + blend * D["aT"]
    t = t / np.linalg.norm(t)
    base = J["pelvis"] + s * D["aL"] if s <= L["lumbar"] else J["waist"] + (s - L["lumbar"]) * D["aT"]
    return base, t

def torso_poly(P, s0=-0.06, s1=0.335, ease=0.0, n=40):
    ss = np.linspace(s0, s1, n)
    back, front = [], []
    for s in ss:
        base, t = spine_frame(P, s)
        back.append(base + (torso_t(s, 1) + ease) * rot_ccw(t))
        front.append(base + (abs(torso_t(s, -1)) + ease) * rot_cw(t))
    return back + front[::-1]

def local(origin, u, n, pts):
    return [origin + a * u + b * n for a, b in pts]

class Canvas:
    def __init__(self, P, props=(), mirror=False):
        self.P, self.props, self.mirror = P, props, mirror
        pts = self.body_points()
        for pr in props:
            pts += [np.array(c) for c in pr.corners()]
        xs = [q[0] for q in pts]
        self.cx = (min(xs) + max(xs)) / 2

    def body_points(self):
        P = self.P
        pts = torso_poly(P)
        for s in SIDES:
            pts += limb(P.J["pelvis"], P.J["knee" + s], THIGH) + limb(P.J["knee" + s], P.J["ankle" + s], SHANK)
            pts += limb(P.J["shoulder"], P.J["elbow" + s], UPPER) + limb(P.J["elbow" + s], P.J["wrist" + s], FORE)
            pts += self.shoe_pts(s) + self.hand_pts(s)
        pts += self.head_pts()
        return pts

    def px(self, v):
        x = (v[0] - self.cx) * S
        return (W / 2 + (-x if self.mirror else x), FLOOR - v[1] * S)

    def path(self, pts):
        return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in (self.px(p) for p in pts)) + " Z"

    def shoe_pts(self, s):
        a, f = self.P.J["ankle" + s], self.P.dirs["fo" + s]
        return local(a, f, rot_ccw(f), SHOE)

    def hand_pts(self, s):
        """Outer envelope of the whole hand (used for framing and floor checks)."""
        P = self.P
        w, h = P.J["wrist" + s], P.dirs["ha" + s]
        return limb(w, w + 0.095 * h, [(0, 0.017, 0.015), (0.5, 0.016, 0.015), (1, 0.010, 0.009)])

    def palm_pts(self, s):
        P = self.P
        w, h = P.J["wrist" + s], P.dirs["ha" + s]
        return limb(w, w + 0.060 * h, [(0, 0.017, 0.015), (0.8, 0.016, 0.015), (1, 0.014, 0.013)])

    # Cartoon hand like the reference: one bold outer outline around palm + fingers, thin lines between the
    # fingers. (start along hand, length, offset across, radius); longest first so every tip shows; thumb last.
    FINGERS = [(0.050, 0.046, 0.0028, 0.0068),    # middle
               (0.050, 0.043, -0.0006, 0.0066),   # ring
               (0.049, 0.041, 0.0052, 0.0066),    # index
               (0.048, 0.034, -0.0040, 0.0060)]   # little finger
    THUMB = (0.020, 0.040, 0.0040, 0.0064)

    def finger_paths(self, s):
        P = self.P
        w, h = P.J["wrist" + s], P.dirs["ha" + s]
        n = rot_ccw(h)
        out = []
        for i, (f0, ln, k, r) in enumerate(self.FINGERS + [self.THUMB]):
            a = w + f0 * h + k * n
            if i == len(self.FINGERS):
                b, prof = a + ln * unit(h + 0.10 * n), [(0, r * 1.2, r * 1.2), (1, r, r)]
            else:
                b, prof = a + ln * h, [(0, r, r), (1, r * 0.92, r * 0.92)]
            out.append(self.path(limb(a, b, prof)))
        return out

    def hand_svg(self, s, far):
        """Thin lines between the fingers (the bold silhouette comes from the arm layer)."""
        sk = COL["skin_f"] if far else COL["skin"]
        P = self.P
        w, h = P.J["wrist" + s], P.dirs["ha" + s]
        thin = f'stroke="{INK}" stroke-width="{0.0032*S:.1f}" stroke-linejoin="round"'
        fp = self.finger_paths(s)
        out = "".join(f'<path d="{d}" fill="{sk}" {thin}/>' for d in fp[:-1])
        # palm on top hides the finger bases, so the lines only run between the fingers past the knuckles
        out += f'<path d="{self.path(limb(w - 0.01 * h, w + 0.056 * h, [(0, 0.0135, 0.0115), (1, 0.0125, 0.0105)]))}" fill="{sk}"/>'
        out += f'<path d="{fp[-1]}" fill="{sk}" {thin}/>'
        out += f'<path d="{self.path(limb(w - 0.01 * h, w + 0.028 * h, [(0, 0.0135, 0.0115), (1, 0.0125, 0.0105)]))}" fill="{sk}"/>'
        return out

    def head_frame(self):
        P = self.P
        u = P.dirs["aH"]
        n = rot_ccw(u)
        ear = P.p("ear")
        return ear + 0.012 * u - 0.010 * n, u, n, ear

    def head_pts(self):
        hc, u, n, _ = self.head_frame()
        return local(hc, u, n, HEAD)

    # ---- layers ----
    def layer(self, parts):
        out = [f'<path d="{d_}" fill="{INK}" stroke="{INK}" stroke-width="{0.013*S:.1f}" stroke-linejoin="round"/>' for d_, _ in parts]
        out += [f'<path d="{d_}" fill="{c}"/>' for d_, c in parts]
        return "".join(out)

    def leg_parts(self, s, far, test=False):
        P = self.P
        sk = COL["skin_f"] if far else COL["skin"]
        hp, k, a = P.J["pelvis"], P.J["knee" + s], P.J["ankle" + s]
        thigh = [(self.path(limb(hp, k, THIGH)), sk)]
        if test:     # coverage test: the upper half of the thigh is the skin that must always be covered
            thigh.append((self.path(limb(hp, k, THIGH, f1=0.5, cap1=False)), MAGENTA))
        return [(self.path(limb(k, a, SHANK)), sk)] + thigh + [
                (self.path(limb(hp, k, THIGH, ease=EASE, f1=0.55, cap1=False)), COL["shorts_f" if far else "shorts"]),
                (self.path(self.shoe_pts(s)), COL["shoe_f" if far else "shoe"]),
                (self.path(local(a, P.dirs["fo" + s], rot_ccw(P.dirs["fo" + s]), SOLE)), COL["sole"])]

    def arm_parts(self, s, far, skin=None):
        P = self.P
        sk = skin or (COL["skin_f"] if far else COL["skin"])
        sh, e, w = P.J["shoulder"], P.J["elbow" + s], P.J["wrist" + s]
        return [(self.path(self.palm_pts(s)), sk)] + [(d_, sk) for d_ in self.finger_paths(s)] + [
                (self.path(limb(e, w, FORE)), sk),
                (self.path(limb(sh, e, UPPER)), sk),
                (self.path(limb(sh, e, UPPER, ease=EASE, f1=0.42, cap1=False)), COL["tee_f" if far else "tee"])]

    def body_parts(self, skin=None):
        P = self.P
        sk = skin or COL["skin"]
        hc, u, n, ear = self.head_frame()
        neck0 = P.J["shoulder"] + 0.02 * P.dirs["aT"] - 0.008 * rot_ccw(P.dirs["aT"])
        neck = limb(neck0, hc - 0.025 * u, [(0, 0.032, 0.032), (1, 0.028, 0.028)])
        return [(self.path(neck), sk),
                (self.path(torso_poly(P)), COL["tee"]),
                (self.path(torso_poly(P, -0.065, 0.08, ease=EASE)), COL["shorts"]),
                (self.path(self.head_pts()), sk)]

    def finger_lines(self, s):
        """Black lines along the end of the hand to suggest fingers."""
        P = self.P
        w, h = P.J["wrist" + s], P.dirs["ha" + s]
        n = rot_ccw(h)
        out = ""
        for k in (-0.0058, 0.0058):
            a, b = self.px(w + 0.052 * h + k * n), self.px(w + 0.091 * h + k * 0.8 * n)
            out += (f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="{INK}" '
                    f'stroke-width="{0.0036*S:.1f}" stroke-linecap="round"/>')
        return out

    def head_details(self):
        hc, u, n, ear = self.head_frame()
        e = self.px(hc - 0.012 * u + 0.012 * n)
        eye = self.px(hc + 0.014 * u - 0.044 * n)
        out = self.layer([(self.path(local(hc, u, n, HAIR)), COL["hair"]),
                          (self.path(local(hc, u, n, BAND)), COL["band"])])
        out += (f'<ellipse cx="{e[0]:.1f}" cy="{e[1]:.1f}" rx="{0.010*S:.1f}" ry="{0.014*S:.1f}" '
                f'fill="{COL["skin_f"]}" stroke="{INK}" stroke-width="{0.004*S:.1f}"/>')
        out += f'<circle cx="{eye[0]:.1f}" cy="{eye[1]:.1f}" r="{0.005*S:.1f}" fill="{INK}"/>'
        return out

    def svg(self, extra="", label=None, coverage=False, order=None):
        far_first = order or ["armF", "legF", "body", "legN", "armN"]
        parts = {"armF": self.arm_parts("F", True), "legF": self.leg_parts("F", True, coverage),
                 "body": self.body_parts(), "legN": self.leg_parts("N", False, coverage), "armN": self.arm_parts("N", False)}
        g = ""
        for k in far_first:
            g += self.layer(parts[k])
            if k.startswith("arm") and not coverage:
                g += self.hand_svg(k[-1], k[-1] == "F")
            if k == "body" and not coverage:
                g += self.head_details()
        props = "".join(pr.svg(self) for pr in self.props if pr.behind) + "".join("" for _ in [])
        front_props = "".join(pr.svg(self) for pr in self.props if not pr.behind)
        xs = [self.px(q)[0] for q in self.body_points()]
        shadow = f'<ellipse cx="{(min(xs)+max(xs))/2:.1f}" cy="{FLOOR+4}" rx="{(max(xs)-min(xs))/2+20:.1f}" ry="7" fill="{COL["floor"]}"/>'
        floor = f'<line x1="16" y1="{FLOOR}" x2="{W-16}" y2="{FLOOR}" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>'
        lab = (f'<text x="22" y="38" font-family="DejaVu Sans, sans-serif" font-weight="bold" font-size="22" fill="{INK}">{label}</text>') if label else ""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{HH}" viewBox="0 0 {W} {HH}">'
                f'<rect width="100%" height="100%" fill="{COL["bg"]}"/>{shadow}{floor}{props}{g}{front_props}{extra}{lab}</svg>')

# ---------- props (world units; x of the near edge, facing handled by mirror) ----------
class Box:
    def __init__(self, x0, x1, y0, y1, fill=None, behind=True, legs=False, solid=True):
        self.x0, self.x1, self.y0, self.y1, self.solid = x0, x1, y0, y1, solid
        self.fill, self.behind, self.legs = fill or COL["prop"], behind, legs

    def corners(self):
        return [(self.x0, self.y0), (self.x1, self.y1)]

    def rects(self):
        if not self.legs:
            return [(self.x0, self.x1, self.y0, self.y1)]
        t = 0.03
        return [(self.x0, self.x1, self.y1 - t, self.y1), (self.x0 + 0.01, self.x0 + 0.035, 0, self.y1 - t),
                (self.x1 - 0.035, self.x1 - 0.01, 0, self.y1 - t)]

    def svg(self, cv):
        out = ""
        for x0, x1, y0, y1 in self.rects():
            (a, b), (c, e) = cv.px((x0, y1)), cv.px((x1, y0))
            out += (f'<rect x="{min(a,c):.1f}" y="{b:.1f}" width="{abs(c-a):.1f}" height="{e-b:.1f}" rx="4" '
                    f'fill="{self.fill}" stroke="{INK}" stroke-width="3"/>')
        return out

def chair(x_front, facing=1, seat=0.26, depth=0.24, back=True):
    """Chair with its front edge at x_front; facing=+1 means a person sitting faces +x."""
    x0, x1 = (x_front - depth, x_front) if facing > 0 else (x_front, x_front + depth)
    parts = [Box(x0, x1, 0, seat, legs=True)]
    if back:
        bx = x0 if facing > 0 else x1 - 0.03
        parts.append(Box(bx, bx + 0.03, seat, seat + 0.27, fill=COL["prop2"]))
    return parts

def wall(x):
    return [Box(x, x + 0.08, 0, 1.15, fill=COL["wall"])]

def block(x0, x1, h, fill=None):
    return [Box(x0, x1, 0, h, fill=fill)]

# ---------- drawing checks ----------
def render_png(svg_text, path):
    with open(path[:-4] + ".svg", "w") as f:
        f.write(svg_text)
    subprocess.run(["rsvg-convert", path[:-4] + ".svg", "-o", path], check=True)

def coverage_px(cv, path):
    """Shared rule 0.5: skin (drawn magenta here) must not show where shorts/tee should cover."""
    render_png(cv.svg(coverage=True), path)
    im = np.asarray(Image.open(path).convert("RGB")).astype(int)
    hit = np.abs(im - np.array([255, 0, 255])).sum(axis=2) < 90      # any must-be-covered skin showing anywhere
    return int(hit.sum())

def penetration(cv, tol=0.008):
    """Deepest point of the body below the floor or inside a prop (world units)."""
    worst = 0.0
    rects = [r for pr in cv.props if pr.solid for r in pr.rects()]   # a chair beside him (in depth) isn't solid
    for q in cv.body_points():
        worst = max(worst, -q[1])
        for x0, x1, y0, y1 in rects:
            if x0 < q[0] < x1 and y0 < q[1] < y1:
                worst = max(worst, min(q[0] - x0, x1 - q[0], q[1] - y0, y1 - q[1]))
    return worst
