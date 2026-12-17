"""Depth-buffer renderer for the 3D figure.

Every body part is a set of ellipsoids that are ray-cast per pixel; each pixel keeps the nearest
surface, so occlusion is always physically right (no draw-order guessing). Outlines come from the
buffers: a thick line where one body part meets another or the background, a thin line where the
material changes inside a part (sleeve hem, shorts hem, hair line). Rendered at 2x and downsampled.
"""
import math
import numpy as np
import cv2
from PIL import Image
from draw import COL, W, HH
from model import torso_t, L
from model3d import unit, torso_w, surface_spheres

SS = 2
INK = np.array([26, 20, 16], float)
MAGENTA = (255, 0, 255)

BOTTLE = "#8CC3E3"

def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

LIMB = {"th": [(0, 0.047), (0.3, 0.047), (0.65, 0.041), (1, 0.032)], "sh": [(0, 0.032), (0.3, 0.040), (0.65, 0.028), (1, 0.020)],
        "ua": [(0, 0.040), (0.45, 0.033), (1, 0.027)], "fa": [(0, 0.027), (0.3, 0.029), (1, 0.018)]}

def rad(prof, f):
    return float(np.interp(f, [p[0] for p in prof], [p[1] for p in prof]))

PROP = "#8E8578"
BELL = "#3B3B44"

class ZCanvas:
    def __init__(self, P, cam, frame, extras=None):
        self.P, self.cam = P, cam
        self.ex = extras or {}
        self.cx, self.cy, self.scale = frame
        self.w, self.h = W * SS, HH * SS
        self.depth = np.full((self.h, self.w), np.inf)
        self.col = np.zeros((self.h, self.w, 3), np.uint8)
        self.gid = np.zeros((self.h, self.w), np.int32)        # body part (thick outline between parts)
        self.mat = np.zeros((self.h, self.w), np.int32)        # material (thin outline inside a part)
        bg = rgb(COL["bg"])
        self.col[:] = bg
        self._mats = {}
        # pixel rays: point = C + t * (fwd*dist + right*u + up*v)
        xs = (np.arange(self.w) + 0.5) / SS
        ys = (np.arange(self.h) + 0.5) / SS
        self.U = (xs - W / 2) / self.scale + self.cx
        self.V = -(ys - HH / 2) / self.scale + self.cy
        self.C = cam.pos()

    def mat_id(self, color):
        return self._mats.setdefault(color, len(self._mats) + 1)

    def project(self, p):
        x, y, k = self.cam.project(p)
        return (W / 2 + (x - self.cx) * self.scale) * SS, (HH / 2 - (y - self.cy) * self.scale) * SS, k

    def ellipsoid(self, c, axes, color, gid, shade=None):
        """axes: 3x3, columns = semi-axis vectors. shade(local_q) -> color overrides per pixel."""
        c = np.asarray(c, float)
        R = max(np.linalg.norm(axes[:, i]) for i in range(3))
        px, py, k = self.project(c)
        rp = R * k * self.scale * SS + 3
        x0, x1 = max(0, int(px - rp)), min(self.w, int(px + rp) + 1)
        y0, y1 = max(0, int(py - rp)), min(self.h, int(py + rp) + 1)
        if x0 >= x1 or y0 >= y1:
            return
        cam = self.cam
        U, V = np.meshgrid(self.U[x0:x1], self.V[y0:y1])
        D = cam.fwd[None, None, :] * cam.dist + cam.right[None, None, :] * U[..., None] + cam.up[None, None, :] * V[..., None]
        Minv = np.linalg.inv(axes)
        o = Minv @ (self.C - c)
        d = D @ Minv.T
        a = (d * d).sum(-1)
        b = 2 * (d @ o)
        cc = o @ o - 1
        disc = b * b - 4 * a * cc
        hit = disc > 0
        if not hit.any():
            return
        t = np.where(hit, (-b - np.sqrt(np.maximum(disc, 0))) / (2 * a), np.inf)
        zb = self.depth[y0:y1, x0:x1]
        win = hit & (t < zb)
        if not win.any():
            return
        zb[win] = t[win]
        if shade is None:
            colr = rgb(color) if isinstance(color, str) else color
            self.col[y0:y1, x0:x1][win] = colr
            self.mat[y0:y1, x0:x1][win] = self.mat_id(colr)
        else:
            q = o[None, None, :] + t[..., None] * d          # local unit-sphere coordinates of the hit
            cols = shade(q[win])
            self.col[y0:y1, x0:x1][win] = cols
            self.mat[y0:y1, x0:x1][win] = np.array([self.mat_id(tuple(int(v) for v in cc_)) for cc_ in cols])
        self.gid[y0:y1, x0:x1][win] = gid

    def box(self, c, axes, color, gid):
        """Oriented box: axes columns = half-extent vectors."""
        c = np.asarray(c, float)
        R = float(np.linalg.norm(axes.sum(axis=1))) + 0.01
        R = max(R, float(np.sqrt((np.linalg.norm(axes, axis=0) ** 2).sum())))
        px, py, k = self.project(c)
        rp = R * k * self.scale * SS + 3
        x0, x1 = max(0, int(px - rp)), min(self.w, int(px + rp) + 1)
        y0, y1 = max(0, int(py - rp)), min(self.h, int(py + rp) + 1)
        if x0 >= x1 or y0 >= y1:
            return
        cam = self.cam
        U, V = np.meshgrid(self.U[x0:x1], self.V[y0:y1])
        D = cam.fwd[None, None, :] * cam.dist + cam.right[None, None, :] * U[..., None] + cam.up[None, None, :] * V[..., None]
        Minv = np.linalg.inv(axes)
        o = Minv @ (self.C - c)
        d = D @ Minv.T
        with np.errstate(divide="ignore", invalid="ignore"):
            t1 = (-1 - o[None, None, :]) / d
            t2 = (1 - o[None, None, :]) / d
        tn = np.nanmax(np.minimum(t1, t2), axis=-1)
        tf = np.nanmin(np.maximum(t1, t2), axis=-1)
        hit = (tn <= tf) & (tf > 0)
        t = np.where(hit, tn, np.inf)
        zb = self.depth[y0:y1, x0:x1]
        win = hit & (t < zb)
        if not win.any():
            return
        zb[win] = t[win]
        # shade faces a little so the box reads as solid
        q = o[None, None, :] + t[..., None] * d
        face = np.argmax(np.abs(q), axis=-1)
        base = np.array(rgb(color), float)
        shade = np.where(face == 1, 1.0, np.where(face == 0, 0.88, 0.8))[..., None] * base[None, None, :]
        self.col[y0:y1, x0:x1][win] = shade[win].astype(np.uint8)
        self.mat[y0:y1, x0:x1][win] = 900 + face[win]
        self.gid[y0:y1, x0:x1][win] = gid

    def t_of(self, p):
        return float((p - self.C) @ self.cam.fwd) / self.cam.dist

    def surface_line(self, pts, width=3, gid=None):
        """Draw a 3D polyline that lies on a surface, only where that surface is the visible one."""
        vis = []
        for p in pts:
            x, y, _ = self.project(p)
            xi, yi = int(x), int(y)
            ok = 0 <= xi < self.w and 0 <= yi < self.h and self.depth[yi, xi] >= self.t_of(p) - 0.012 and (gid is None or self.gid[yi, xi] == gid)
            vis.append(((xi, yi), ok))
        for (a, oa), (b, ob) in zip(vis, vis[1:]):
            if oa and ob:
                cv2.line(self.col, a, b, tuple(int(v) for v in INK), width, cv2.LINE_AA)

    # open hand like the reference: palm + four separate fingers (index..little) + thumb
    FING = [(0.0165, 0.041, 0.0064), (0.0055, 0.046, 0.0066), (-0.0055, 0.043, 0.0064), (-0.0160, 0.035, 0.0058)]

    def hand(self, s, g, sk):
        """Fist (gripping) or open hand with separate fingers; finger lines drawn on the side facing the camera."""
        P = self.P
        R = P.frames["hand" + s]
        w = P["wrist" + s]
        dirv, across, palm = R @ np.array([0, -1.0, 0]), R @ np.array([0, 0, 1.0]), R @ np.array([1.0, 0, 0])
        fist = self.ex.get("grip", {}).get(s, "open") == "fist"
        if fist:
            self.ellipsoid(w + 0.042 * dirv + 0.006 * palm, np.column_stack([dirv * 0.040, across * 0.024, palm * 0.024]), sk, g)
            self._fingers.append(("fist", w, dirv, across, palm, g))
            return
        tsg = 1.0 if s == "N" else -1.0           # thumb on the outside when the palm faces forward
        self.ellipsoid(w + 0.031 * dirv, np.column_stack([dirv * 0.036, across * 0.023, palm * 0.0105]), sk, g)
        tips = []
        for a, ln, r in self.FING:
            a = tsg * a
            d = unit(dirv + 0.10 * (a / 0.016) * across)
            base = w + 0.054 * dirv + a * across
            self.chain(base, base + ln * d, [(0, r), (0.8, r * 0.95), (1, r * 0.85)], sk, g, step=0.0015)
            tips.append((base, d, ln, r))
        # thumb: a touch darker so a thin line separates it from the palm, as in the reference
        thumb_col = tuple(max(0, v - 10) for v in rgb(sk))
        tb = w + 0.016 * dirv + tsg * 0.019 * across + 0.004 * palm
        td = unit(0.85 * dirv + tsg * 0.40 * across + 0.20 * palm)
        self.chain(tb, tb + 0.046 * td, [(0, 0.0090), (0.6, 0.0075), (1, 0.0064)], thumb_col, g, step=0.0015)
        self._fingers.append(("open", w, dirv, across, palm, g, tips))

    def fingers(self):
        tocam = -self.cam.fwd
        wd = max(2, int(0.0030 * self.scale * SS))
        for item in self._fingers:
            kind, w, dirv, across, palm, g = item[:6]
            face = palm if palm @ tocam > 0 else -palm
            if kind == "fist":       # knuckle lines across the closed fingers
                for k in (-0.0075, 0.0, 0.0075):
                    pts = [w + f * dirv + k * across + 0.026 * face for f in np.linspace(0.050, 0.074, 8)]
                    self.surface_line(pts, width=wd, gid=g)
                continue
            tips = item[6]
            for (b1, d1, l1, r1), (b2, d2, l2, r2) in zip(tips, tips[1:]):   # line in each gap, knuckles to the shorter tip
                L = min(l1, l2) - 0.004
                pts = [((b1 + f * d1) + (b2 + f * d2)) / 2 + 0.0045 * face for f in np.linspace(0.004, L, 10)]
                self.surface_line(pts, width=wd, gid=g)

    def dumbbells(self, g):
        if self.ex.get("bell_style") == "bottle":         # a full water bottle held round its middle, cap end forward/up
            for c, ax in self.ex.get("bells", lambda P: [])(self.P):
                self.chain(c - 0.090 * ax, c + 0.060 * ax, [(0, 0.025), (0.8, 0.025), (1, 0.017)], BOTTLE, g, step=0.003)
                self.chain(c + 0.066 * ax, c + 0.082 * ax, [(0, 0.012), (1, 0.012)], "#2E6FA8", g, step=0.003)
            return
        for c, ax in self.ex.get("bells", lambda P: [])(self.P):
            u = unit(np.cross(ax, np.array([0.3, 1.0, 0.2])))
            v = np.cross(ax, u)
            for sg in (1, -1):
                hc = c + sg * 0.062 * ax
                self.ellipsoid(hc, np.column_stack([ax * 0.022, u * 0.040, v * 0.040]), BELL, g)
                self.ellipsoid(hc + sg * 0.018 * ax, np.column_stack([ax * 0.008, u * 0.030, v * 0.030]), "#55555F", g)
            self.chain(c - 0.045 * ax, c + 0.045 * ax, [(0, 0.0085), (1, 0.0085)], "#9A9AA4", g)

    def sphere(self, c, r, color, gid):
        self.ellipsoid(c, np.eye(3) * r, color, gid)

    def chain(self, a, b, prof, color, gid, f0=0.0, f1=1.0, ease=0.0, step=0.012):
        L_ = float(np.linalg.norm(b - a))
        n = max(4, int(L_ * (f1 - f0) / step) + 2)
        for f in np.linspace(f0, f1, n):
            self.sphere(a + f * (b - a), rad(prof, f) + ease, color, gid)

    # ---- figure ----
    def draw(self, coverage=False):
        P = self.P
        self._fingers = []
        sides = (("N", 1), ("F", -1))
        far = {s: self.cam.depth(P["hip" + s]) < self.cam.depth(P["hip" + o]) - 0.02 for s, o in (("N", "F"), ("F", "N"))}
        fara = {s: self.cam.depth(P["shoulder" + s]) < self.cam.depth(P["shoulder" + o]) - 0.02 for s, o in (("N", "F"), ("F", "N"))}
        gid = {"legN": 1, "legF": 2, "armN": 3, "armF": 4, "torso": 5, "head": 6, "shorts": 7}   # shorts = one garment, one outline
        # legs: skin, test colour under the shorts, shorts with a straight hem
        for s, _ in sides:
            g = gid["leg" + s]
            sk = COL["skin_f"] if far[s] else COL["skin"]
            h, k, a = P["hip" + s], P["knee" + s], P["ankle" + s]
            self.chain(k, a, LIMB["sh"], sk, g)
            self.chain(h, k, LIMB["th"], sk, g, 0.45, 1.0)
            self.chain(h, k, LIMB["th"], MAGENTA if coverage else sk, g, 0.0, 0.5)
            self.chain(h, k, LIMB["th"], COL["shorts_f" if far[s] else "shorts"], gid["shorts"], 0.0, 0.56, ease=0.006)
            self.shoe(s, g, far[s])
        # torso: shirt above the waistband, shorts below (shorts a touch wider so the waistband sits on top)
        for s_ in np.arange(-0.068, 0.336, 0.006):
            c, up, lat, an = P.spine(s_)
            for col, lo, hi, ease in ((COL["tee"], 0.05, 0.34, 0.0), (COL["shorts"], -0.07, 0.081, 0.006)):
                if lo <= s_ <= hi:
                    Wd = torso_w(s_) + ease
                    Dp = (torso_t(s_, 1) + abs(torso_t(s_, -1))) / 2 + ease
                    off = (abs(torso_t(s_, -1)) - torso_t(s_, 1)) / 2
                    self.ellipsoid(c + off * an, np.column_stack([lat * Wd, an * Dp, up * 0.010]), col, gid["shorts"] if col == COL["shorts"] else gid["torso"])
        nk, hc = P["neck"], P["headC"]
        self.chain(nk - 0.01 * unit(hc - nk), hc - 0.02 * unit(hc - nk), [(0, 0.033), (1, 0.030)], COL["skin"], gid["torso"])
        # arms
        for s, sg in sides:
            g = gid["arm" + s]
            sk = COL["skin_f"] if fara[s] else COL["skin"]
            tee = COL["tee_f"] if fara[s] else COL["tee"]
            sh, e, w, hd = P["shoulder" + s], P["elbow" + s], P["wrist" + s], P["hand" + s]
            self.chain(e, w, LIMB["fa"], sk, g)
            self.chain(sh, e, LIMB["ua"], sk, g, 0.35, 1.0)
            self.chain(sh, e, LIMB["ua"], tee, g, 0.0, 0.42, ease=0.005)
            self.sphere(sh, 0.037, tee, g)
            self.hand(s, g, sk)
        self.head(gid["head"])
        self.dumbbells(9)
        db = self.ex.get("draw_boxes", [])
        db = db(P) if callable(db) else db                # props that move with the body (a backpack held in the hands)
        for i, bx in enumerate(self.ex.get("boxes", []) + list(db)):
            self.box(bx["c"], bx["ax"], bx.get("color", PROP), 20 + i)
        rods = self.ex.get("rods")                       # bars, bands, towels: round rods (p0, p1, radius, colour)
        for i, (a, b, r, col) in enumerate(rods(P) if callable(rods) else (rods or [])):
            self.chain(np.asarray(a, float), np.asarray(b, float), [(0, r), (1, r)], col, 40 + i, step=max(0.002, r * 0.5))
        ells = self.ex.get("ellipsoids")                 # barbell plates and other flat discs: (centre, 3x3 axis columns, colour)
        for i, (c, M, col) in enumerate(ells(P) if callable(ells) else (ells or [])):
            self.ellipsoid(np.asarray(c, float), np.asarray(M, float), col, 80 + i)

    def shoe(self, s, g, far):
        P = self.P
        he, to = P["heel" + s], P["toe" + s]
        f = unit(to - he)
        n = P.foot_up(s)
        lat = unit(np.cross(n, f))
        shoe = COL["shoe_f" if far else "shoe"]
        # one smooth body + a heel, sole tucked underneath (never poking out of the outline)
        self.ellipsoid(he + 0.085 * f + 0.027 * n, np.column_stack([f * 0.098, lat * 0.040, n * 0.029]), shoe, g)
        self.ellipsoid(he + 0.030 * f + 0.033 * n, np.column_stack([f * 0.040, lat * 0.036, n * 0.034]), shoe, g)
        self.ellipsoid(he + 0.085 * f + 0.007 * n, np.column_stack([f * 0.094, lat * 0.038, n * 0.008]), COL["sole"], g)

    def head(self, g):
        P = self.P
        hc = P["headC"]
        up = unit(hc - P["neck"])
        fa = unit(P["headF"] - hc)
        fa = unit(fa - (fa @ up) * up)
        lat = np.cross(up, fa)
        skin, hair, band = np.array(rgb(COL["skin"])), np.array(rgb(COL["hair"])), np.array(rgb(COL["band"]))

        def shade(q):
            qn = q / np.linalg.norm(q, axis=1, keepdims=True)       # q in (face, lat, up) unit-sphere coords
            out = np.tile(skin, (len(q), 1))
            is_hair = (qn[:, 2] > 0.42) | ((qn[:, 0] < -0.15) & (qn[:, 2] > -0.35))
            out[is_hair] = hair
            out[(qn[:, 2] > 0.30) & (qn[:, 2] < 0.52)] = band
            return out.astype(np.uint8)

        self.ellipsoid(hc + 0.004 * fa, np.column_stack([fa * 0.066, lat * 0.059, up * 0.074]), None, g, shade=shade)
        for sg in (1, -1):
            self.ellipsoid(hc + sg * 0.057 * lat - 0.005 * fa, np.column_stack([fa * 0.012, lat * 0.008, up * 0.017]), COL["skin_f"], g)
            self.sphere(hc + 0.060 * fa + sg * 0.022 * lat + 0.006 * up, 0.0065, "#1A1410", g)
        self.sphere(hc + 0.069 * fa - 0.010 * up, 0.008, COL["skin_f"], g)

    def floor(self):
        P = self.P
        gc = np.array([P.pelvis[0], 0.0, P.pelvis[2]])
        ring = np.array([self.project(gc + np.array([0.55 * math.cos(t), 0, 0.42 * math.sin(t)]))[:2] for t in np.linspace(0, 2 * math.pi, 64)], np.int32)
        img = np.zeros((self.h, self.w), np.uint8)
        cv2.fillPoly(img, [ring], 255)
        bgmask = np.isinf(self.depth) & (img > 0)
        self.col[bgmask] = rgb(COL["floor"])
        edge = cv2.morphologyEx(img, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
        self.col[edge & np.isinf(self.depth)] = (200, 172, 128)

    def outlines(self):
        g = self.gid
        thick = max(3, int(round(0.0065 * self.scale * SS)))
        e = np.zeros_like(g, bool)
        e[:, 1:] |= g[:, 1:] != g[:, :-1]; e[:, :-1] |= g[:, 1:] != g[:, :-1]
        e[1:, :] |= g[1:, :] != g[:-1, :]; e[:-1, :] |= g[1:, :] != g[:-1, :]
        # same part folding over itself (e.g. a forearm in front of its own upper arm): a big depth jump
        dz = self.depth.copy(); dz[np.isinf(dz)] = 1e3
        jump = np.zeros_like(e)
        jump[:, 1:] |= np.abs(dz[:, 1:] - dz[:, :-1]) > 0.06; jump[1:, :] |= np.abs(dz[1:, :] - dz[:-1, :]) > 0.06
        e |= jump & (g > 0)
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (thick, thick))
        thick_mask = cv2.dilate(e.astype(np.uint8), k) > 0
        m = self.mat
        t = np.zeros_like(e)
        t[:, 1:] |= (m[:, 1:] != m[:, :-1]) & (g[:, 1:] == g[:, :-1]) & (g[:, 1:] > 0)
        t[1:, :] |= (m[1:, :] != m[:-1, :]) & (g[1:, :] == g[:-1, :]) & (g[1:, :] > 0)
        thin_mask = cv2.dilate(t.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))) > 0
        self.col[thick_mask | thin_mask] = INK.astype(np.uint8)

    def render(self, path, coverage=False):
        self.draw(coverage)
        self.floor()
        self.outlines()
        if not coverage:
            self.fingers()
        Image.fromarray(self.col).resize((W, HH), Image.LANCZOS).save(path)
        return path

def render_z(P, cam, frame, path, coverage=False, extras=None):
    return ZCanvas(P, cam, frame, extras).render(path, coverage)

def coverage_z(P, cam, frame, path, extras=None):
    ZCanvas(P, cam, frame, extras).render(path, coverage=True)
    im = np.asarray(Image.open(path).convert("RGB")).astype(int)
    return int((np.abs(im - np.array(MAGENTA)).sum(axis=2) < 90).sum())
