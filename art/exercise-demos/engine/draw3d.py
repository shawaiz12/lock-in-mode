"""Draw a Pose3 from any camera: limbs as chains of spheres, torso as stacked elliptical slices,
head as an ellipsoid with hair/face/headband placed in 3D. Same look and checks as draw.py."""
import math
import numpy as np
from PIL import Image
from draw import COL, INK, MAGENTA, render_png, W, HH
from model import SIDES, torso_t, L
from model3d import unit, torso_w, surface_spheres, torso_low

S = 500
EASE = 0.008
LIMB = {"th": [(0, 0.047), (0.3, 0.047), (0.65, 0.041), (1, 0.032)], "sh": [(0, 0.032), (0.3, 0.040), (0.65, 0.028), (1, 0.020)],
        "ua": [(0, 0.040), (0.45, 0.033), (1, 0.027)], "fa": [(0, 0.027), (0.3, 0.029), (1, 0.018)]}

def radius(prof, f):
    return float(np.interp(f, [p[0] for p in prof], [p[1] for p in prof]))

def hull(pts):
    pts = sorted(set((round(x, 2), round(y, 2)) for x, y in pts))
    if len(pts) < 3:
        return pts
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]

class Camera:
    """Perspective camera looking along fwd at a target, from `dist` body heights away."""
    def __init__(self, fwd, dist=3.2, floor_line=False, up_hint=(0, 1.0, 0)):
        self.fwd = unit(np.asarray(fwd, float))
        self.right = unit(np.cross(self.fwd, np.asarray(up_hint, float)))
        self.up = np.cross(self.right, self.fwd)
        self.dist, self.floor_line = dist, floor_line
        self.target = np.zeros(3)

    def pos(self):
        return self.target - self.fwd * self.dist

    def depth(self, p):                 # bigger = nearer the camera (drawn later)
        return -float((p - self.pos()) @ self.fwd)

    def project(self, p):
        v = p - self.pos()
        z = float(v @ self.fwd)
        k = self.dist / z
        return float(v @ self.right) * k, float(v @ self.up) * k, k

def FRONT_CAM():                  # standing figure, camera in front at chest height
    return Camera([-1, -0.12, 0], floor_line=True)

def HIGH_FRONT():                 # prone figure seen from the head end, a little raised, close (perspective)
    return Camera([-1, -0.32, 0], dist=2.2)

def HIGH_34():                    # prone figure, low three-quarter view from the head end and near side
    return Camera([-0.8, -0.35, -1], dist=2.6)

def TOP():                        # straight down from above, head toward the right of the picture
    return Camera([0.0, -1, 0.0], dist=3.0, up_hint=(0, 0, -1.0))

FRONT = None
SIDE = Camera([0, 0, -1], floor_line=True)

def fit_frame(poses, cam, margin=60, max_scale=560):
    """Aim the camera at the poses and choose one framing (centre + scale) shared by all stills."""
    pts = [c for P in poses for c, _ in surface_spheres(P)]
    cam.target = np.mean([(P.pelvis + P["neck"]) / 2 for P in poses], axis=0)
    xy = [cam.project(p)[:2] for p in pts]
    xs, ys = [a for a, _ in xy], [b for _, b in xy]
    sc = min((W - 2 * margin) / max(max(xs) - min(xs), 1e-6), (HH - 2 * margin) / max(max(ys) - min(ys), 1e-6), max_scale)
    return ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, sc)

class Canvas3:
    def __init__(self, P, cam=None, props=(), frame=None):
        self.P, self.cam, self.props = P, cam or FRONT_CAM(), props
        if frame is None:
            frame = fit_frame([P], self.cam)
        self.cx, self.cy, self.scale = frame

    def px(self, p):
        x, y, k = self.cam.project(p)
        return (W / 2 + (x - self.cx) * self.scale, HH / 2 - (y - self.cy) * self.scale)

    # ---- primitives: (kind, data, fill, depth) ----
    def circ(self, c, r, fill):
        x, y = self.px(c)
        k = self.cam.project(c)[2]
        return ("c", (x, y, r * k * self.scale), fill, self.cam.depth(c))

    def poly(self, pts3, fill):
        dep = float(np.mean([self.cam.depth(p) for p in pts3]))
        return ("p", hull([self.px(p) for p in pts3]), fill, dep)

    def chain(self, a, b, prof, fill, f0=0.0, f1=1.0, ease=0.0, n=None):
        L_ = np.linalg.norm(b - a)
        n = n or max(6, int(L_ / 0.004))
        return [self.circ(a + f * (b - a), radius(prof, f) + ease, fill) for f in np.linspace(f0, f1, n)]

    # ---- body parts ----
    def leg(self, s, far, test):
        P = self.P
        sk = COL["skin_f"] if far else COL["skin"]
        h, k, a = P["hip" + s], P["knee" + s], P["ankle" + s]
        items = self.chain(k, a, LIMB["sh"], sk) + self.chain(h, k, LIMB["th"], sk)
        if test:
            items += self.chain(h, k, LIMB["th"], MAGENTA, 0, 0.5)
        items += self.chain(h, k, LIMB["th"], COL["shorts_f" if far else "shorts"], 0, 0.56, 0.005)
        n = P.foot_up(s)
        he, to = P["heel" + s], P["toe" + s]
        f_ = unit(to - he)
        sl = np.cross(n, f_)
        shoe, sole = [], []
        for f, h_, w_ in ((-0.04, 0.035, 0.030), (0.0, 0.050, 0.034), (0.3, 0.052, 0.040), (0.55, 0.040, 0.045), (0.8, 0.030, 0.043),
                          (1.0, 0.024, 0.036), (1.07, 0.012, 0.028)):
            base = he + f * (to - he)
            for sg in (1, -1):
                shoe += [base + sg * w_ * sl, base + sg * w_ * sl + h_ * n]
                sole += [base + sg * (w_ + 0.002) * sl - 0.002 * n, base + sg * (w_ + 0.002) * sl + 0.010 * n]
        items += [self.poly(sole, COL["sole"]), self.poly(shoe, COL["shoe_f" if far else "shoe"])]
        return items

    def arm(self, s, far):
        P = self.P
        sk = COL["skin_f"] if far else COL["skin"]
        sh, e, w, h = P["shoulder" + s], P["elbow" + s], P["wrist" + s], P["hand" + s]
        items = self.chain(w, h, [(0, 0.017), (0.6, 0.016), (1, 0.010)], sk)
        items += self.chain(e, w, LIMB["fa"], sk) + self.chain(sh, e, LIMB["ua"], sk)
        items.append(self.circ(sh, 0.036, COL["tee_f" if far else "tee"]))
        items += self.chain(sh, e, LIMB["ua"], COL["tee_f" if far else "tee"], 0, 0.40, 0.004)
        return items

    def torso(self):
        P = self.P
        nk, hc = P["neck"], P["headC"]
        items = self.chain(nk + 0.01 * unit(hc - nk), hc - 0.03 * unit(hc - nk), [(0, 0.032), (1, 0.029)], COL["skin"])   # neck under the tee
        for s, col, ease in [(s, COL["tee"], 0.0) for s in np.arange(0.05, 0.336, 0.006)] + \
                            [(s, COL["shorts"], 0.004) for s in np.arange(-0.068, 0.081, 0.006)]:     # shirt above the waistband, shorts below
            c, up, lat, an = P.spine(s)
            Wd = torso_w(s) + ease
            Dp = (torso_t(s, 1) + abs(torso_t(s, -1))) / 2 + ease
            off = (abs(torso_t(s, -1)) - torso_t(s, 1)) / 2
            cc = c + off * an
            pts = []
            for t in np.linspace(0, 2 * math.pi, 28, endpoint=False):
                q = cc + Wd * math.cos(t) * lat + Dp * math.sin(t) * an
                pts += [q - 0.006 * up, q + 0.006 * up]
            items.append(self.poly(pts, col))
        return items

    def head(self):
        P = self.P
        hc = P["headC"]
        up = unit(hc - P["neck"])
        fa = unit(P["headF"] - hc)
        fa = unit(fa - (fa @ up) * up)
        lat = np.cross(up, fa)
        tocam = -self.cam.fwd
        pts = {}
        for i in range(9):
            el = -math.pi / 2 + math.pi * i / 8
            for j in range(20):
                az = 2 * math.pi * j / 20
                dvec = math.cos(el) * (math.cos(az) * fa + math.sin(az) * lat) + math.sin(el) * up
                rad = np.array([0.064 if math.cos(az) > 0 else 0.060, 0.058, 0.072])
                q = hc + math.cos(el) * (math.cos(az) * fa * rad[0] + math.sin(az) * lat * rad[1]) + math.sin(el) * up * rad[2]
                pts[(i, j)] = (q, dvec)
        allp = [q for q, _ in pts.values()]
        items = [self.poly(allp, COL["skin"])]
        back = [q for q, dv in pts.values() if dv @ fa < -0.1 or dv @ up > 0.3]
        items.append(self.poly(back, COL["hair"]))
        face = [q for q, dv in pts.values() if dv @ fa > -0.05 and dv @ up < 0.32]
        items.append(self.poly(face, COL["skin"]))
        cap = [q for q, dv in pts.values() if dv @ up > 0.42]
        items.append(self.poly(cap + [hc + 0.075 * up + 0.03 * fa], COL["hair"]))
        return items, (hc, up, fa, lat, tocam)

    def head_details(self, hc, up, fa, lat, tocam):
        out = []
        # headband: ring around the forehead, front-facing arc only
        ring = []
        for j in range(40):
            az = math.pi + 2 * math.pi * j / 40
            dvec = math.cos(az) * fa + math.sin(az) * lat
            el = math.asin(0.034 / 0.072)
            q = hc + 0.034 * up + math.cos(el) * (0.066 if math.cos(az) > 0 else 0.062) * dvec
            ring.append((q, dvec @ tocam))
        segs = []
        cur = []
        for q, vis in ring + ring[:1]:
            if vis > -0.05:
                cur.append(self.px(q))
            elif cur:
                segs.append(cur); cur = []
        if cur:
            segs.append(cur)
        for sg in segs:
            if len(sg) > 1:
                d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in sg)
                out.append(f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="{0.024*self.scale:.1f}" stroke-linecap="round"/>')
                out.append(f'<path d="{d}" fill="none" stroke="{COL["band"]}" stroke-width="{0.014*self.scale:.1f}" stroke-linecap="round"/>')
        if fa @ tocam > 0.15:
            for sg in (1, -1):
                e = self.px(hc + 0.056 * fa + sg * 0.022 * lat + 0.008 * up)
                out.append(f'<circle cx="{e[0]:.1f}" cy="{e[1]:.1f}" r="{0.0055*self.scale:.1f}" fill="{INK}"/>')
            n = self.px(hc + 0.068 * fa - 0.008 * up)
            out.append(f'<circle cx="{n[0]:.1f}" cy="{n[1]:.1f}" r="{0.006*self.scale:.1f}" fill="{COL["skin_f"]}"/>')
        for sg in (1, -1):
            q = hc + sg * 0.058 * lat
            if (sg * lat) @ tocam > -0.3:
                e = self.px(q)
                out.append(f'<circle cx="{e[0]:.1f}" cy="{e[1]:.1f}" r="{0.011*self.scale:.1f}" fill="{COL["skin_f"]}" stroke="{INK}" stroke-width="{0.004*self.scale:.1f}"/>')
        return "".join(out)

    def layer(self, items, keep_order=False):
        ow = 0.0065 * self.scale
        if not keep_order:
            items = sorted(items, key=lambda it: it[3])      # far first, near last
        out = []
        for kind, d, fill, _ in items:
            if kind == "c":
                out.append(f'<circle cx="{d[0]:.1f}" cy="{d[1]:.1f}" r="{d[2]+ow:.1f}" fill="{INK}"/>')
            elif len(d) >= 3:
                out.append(f'<path d="M{" L".join(f"{x:.1f},{y:.1f}" for x, y in d)} Z" fill="{INK}" stroke="{INK}" stroke-width="{2*ow:.1f}" stroke-linejoin="round"/>')
        for kind, d, fill, _ in items:
            if kind == "c":
                out.append(f'<circle cx="{d[0]:.1f}" cy="{d[1]:.1f}" r="{d[2]:.1f}" fill="{fill}"/>')
            elif len(d) >= 3:
                out.append(f'<path d="M{" L".join(f"{x:.1f},{y:.1f}" for x, y in d)} Z" fill="{fill}"/>')
        return "".join(out)

    def svg(self, coverage=False):
        P, cam = self.P, self.cam
        groups = []
        for s in SIDES:
            far_l = cam.depth(P["knee" + s]) < cam.depth(P.pelvis)
            far_a = cam.depth(P["elbow" + s]) < cam.depth(P["neck"]) - 0.02
            mid = cam.depth((P.pelvis + P["neck"]) / 2)
            dl = cam.depth((P["hip" + s] + P["knee" + s] + P["ankle" + s]) / 3)
            da = cam.depth((P["shoulder" + s] + P["elbow" + s] + P["wrist" + s]) / 3)
            far_l = cam.depth(P["hip" + s]) < cam.depth(P["hip" + ("F" if s == "N" else "N")]) - 0.02
            far_a = cam.depth(P["shoulder" + s]) < cam.depth(P["shoulder" + ("F" if s == "N" else "N")]) - 0.02
            groups.append((dl - 0.01, "leg", self.leg(s, far_l, coverage)))
            groups.append((da + 0.005, "arm", self.arm(s, far_a)))
        t_items = self.torso()
        neck_items = [it for it in t_items if it[0] == "c"]
        tee = sorted([it for it in t_items if it[0] == "p" and it[2] == COL["tee"]], key=lambda it: it[3])
        sho = sorted([it for it in t_items if it[0] == "p" and it[2] == COL["shorts"]], key=lambda it: it[3])
        dt, ds = np.mean([it[3] for it in tee]), np.mean([it[3] for it in sho])
        ordered = sorted(neck_items, key=lambda it: it[3]) + ((sho + tee) if ds < dt - 0.01 else (tee + sho))
        groups.append((cam.depth((P.pelvis + P["neck"]) / 2), "torso", ordered))
        hitems, hframe = self.head()
        groups.append((max(cam.depth(P["headC"]), cam.depth((P.pelvis + P["neck"]) / 2)) + 0.01, "head", hitems))   # head always over its own neck
        groups.sort(key=lambda g: g[0])
        body = ""
        for _, kind, items in groups:
            body += self.layer(items, keep_order=(kind == "torso"))
            if kind == "head" and not coverage:
                body += self.head_details(*hframe)
        gc = np.array([P.pelvis[0], 0.0, P.pelvis[2]])
        ring = [self.px(gc + np.array([0.55 * math.cos(t), 0, 0.42 * math.sin(t)])) for t in np.linspace(0, 2 * math.pi, 48)]
        shadow = f'<path d="M{" L".join(f"{x:.1f},{y:.1f}" for x, y in ring)} Z" fill="{COL["floor"]}" stroke="{INK}" stroke-width="2" stroke-opacity="0.35"/>'
        floor = ""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{HH}" viewBox="0 0 {W} {HH}">'
                f'<rect width="100%" height="100%" fill="{COL["bg"]}"/>{shadow}{floor}{body}</svg>')

def coverage3(cv, path):
    render_png(cv.svg(coverage=True), path)
    im = np.asarray(Image.open(path).convert("RGB")).astype(int)
    return int((np.abs(im - np.array([255, 0, 255])).sum(axis=2) < 90).sum())

def penetration3(P):
    worst = max(0.0, -torso_low(P))
    for c, r in surface_spheres(P):
        worst = max(worst, r - c[1])
    return worst
