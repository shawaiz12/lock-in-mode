"""3D figure: joint positions solved directly (bone lengths and rigid frames as constraints).

World: x = forward (the way a standing figure faces), y = up, z = the figure's left... more
precisely the 'N' (near) side of the 2D model is +z. Units = body height H. Poses are usually
seeded from a solved 2D side-view pose (lift()) and then moved in 3D.
"""
import math
import numpy as np
from scipy.optimize import least_squares
from model import L, Z_SHOULDER, SIDES, rot_ccw

JOINTS = ["hipN", "hipF", "kneeN", "kneeF", "ankleN", "ankleF", "heelN", "heelF", "toeN", "toeF", "waist", "neck",
          "shoulderN", "shoulderF", "elbowN", "elbowF", "wristN", "wristF", "handN", "handF", "headC", "headF"]
IDX = {k: i for i, k in enumerate(JOINTS)}
HIP_W = 0.10
SH_W = 2 * Z_SHOULDER
FOOT = dict(ah=math.hypot(0.050, 0.044), at=math.hypot(0.115, 0.044), ht=0.165)
HAND = 0.095
NECK_HEAD = 0.135
FACE = 0.065

def unit(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v * 0

def ang(a, b, c):
    v1, v2 = unit(a - b), unit(c - b)
    return math.degrees(math.acos(max(-1.0, min(1.0, float(v1 @ v2)))))

class Pose3:
    def __init__(self, X):
        self.X = np.asarray(X, float).reshape(-1, 3)
        self.debug = []

    def __getitem__(self, k):
        if k in IDX:
            return self.X[IDX[k]]
        return self.p(k)

    # frames
    @property
    def pelvis(self):
        return (self["hipN"] + self["hipF"]) / 2

    def lat_p(self):
        return unit(self["hipN"] - self["hipF"])

    def lat_s(self):
        return unit(self["shoulderN"] - self["shoulderF"])

    def up_l(self):
        return unit(self["waist"] - self.pelvis)

    def up_t(self):
        return unit(self["neck"] - self["waist"])

    def ant_p(self):
        return unit(np.cross(self.up_l(), self.lat_p()))       # +x when standing with N at +z

    def ant_t(self):
        return unit(np.cross(self.up_t(), self.lat_s()))

    def spine(self, s):
        """(centre, up, lateral, anterior) of the torso at spine position s (from the hip joints)."""
        if s <= L["lumbar"]:
            c, up, lat, an = self.pelvis + s * self.up_l(), self.up_l(), self.lat_p(), self.ant_p()
        else:
            c, up, lat, an = self["waist"] + (s - L["lumbar"]) * self.up_t(), self.up_t(), self.lat_s(), self.ant_t()
        return c, up, lat, an

    def p(self, name):
        side = name[-1] if name[-1] in SIDES else None
        base = name[:-1] if side else name
        if name == "pelvis":
            return self.pelvis
        if name == "chest":          # lowest front point of the chest
            from model import torso_t
            c, up, lat, an = self.spine(0.22)
            return c + abs(torso_t(0.22, -1)) * an
        if name == "sacrum":
            from model import torso_t
            c, up, lat, an = self.spine(0.0)
            return c - torso_t(0.0, 1) * an
        if name == "backlow":
            from model import torso_t
            return min((self.spine(s)[0] - torso_t(s, 1) * self.spine(s)[3] for s in np.linspace(0.18, 0.33, 16)), key=lambda q: q[1])
        if base == "palm":
            return self["wrist" + side] + 0.45 * (self["hand" + side] - self["wrist" + side])
        if name == "nose":
            return self["headC"] + 0.071 * unit(self["headF"] - self["headC"])
        if name == "crown":
            return self["headC"] + 0.07 * unit(self["headC"] - self["neck"])
        raise KeyError(name)

    # measurements
    def knee(self, s):
        return ang(self["hip" + s], self["knee" + s], self["ankle" + s])

    def elbow(self, s):
        return ang(self["shoulder" + s], self["elbow" + s], self["wrist" + s])

    def hip(self, s):
        return ang(self["waist"], self["hip" + s], self["knee" + s])

    def spine_bend(self):
        return math.degrees(math.acos(max(-1, min(1, float(self.up_l() @ self.up_t())))))

    def twist(self):
        a, b = self.lat_p(), self.lat_s()
        return math.degrees(math.acos(max(-1, min(1, float(a @ b)))))

    def com(self):
        P = self.pelvis
        parts = [(0.497, (P + self["neck"]) / 2), (0.081, self["headC"])]
        for s in SIDES:
            parts += [(0.100, (self["hip" + s] + self["knee" + s]) / 2), (0.0465, (self["knee" + s] + self["ankle" + s]) / 2),
                      (0.0145, (self["heel" + s] + self["toe" + s]) / 2), (0.028, (self["shoulder" + s] + self["elbow" + s]) / 2),
                      (0.016, (self["elbow" + s] + self["wrist" + s]) / 2), (0.006, self.p("palm" + s))]
        m = sum(w for w, _ in parts)
        return sum(w * p for w, p in parts) / m

    def foot_up(self, s):
        h, t, a = self["heel" + s], self["toe" + s], self["ankle" + s]
        f = unit(t - h)
        v = a - h
        return unit(v - (v @ f) * f)

    def mirrored(self):
        """Same pose on the other side: N<->F and z -> -z."""
        X = self.X.copy()
        out = X.copy()
        for k, i in IDX.items():
            j = IDX[k[:-1] + ("F" if k[-1] == "N" else "N")] if (k[-1] in SIDES and not k.startswith("head")) else i
            out[i] = X[j] * np.array([1, 1, -1])
        return Pose3(out)

def lift(P2, zW=None):
    """Seed a 3D pose from a solved 2D side-view pose (model.Pose)."""
    J, D = P2.J, P2.dirs
    X = np.zeros((len(JOINTS), 3))
    put = lambda k, xy, z: X.__setitem__(IDX[k], [xy[0], xy[1], z])
    for s, sg in (("N", 1), ("F", -1)):
        put("hip" + s, J["pelvis"], sg * HIP_W / 2)
        put("knee" + s, J["knee" + s], sg * HIP_W / 2)
        put("ankle" + s, J["ankle" + s], sg * HIP_W / 2)
        a, f = J["ankle" + s], D["fo" + s]
        w = rot_ccw(f)
        put("heel" + s, a - 0.050 * f - 0.044 * w, sg * HIP_W / 2)
        put("toe" + s, a + 0.115 * f - 0.044 * w, sg * HIP_W / 2)
        put("shoulder" + s, J["shoulder"], sg * Z_SHOULDER)
        put("elbow" + s, J["elbow" + s], sg * P2.x["zE" + s])
        zw = P2.zW[s]
        put("wrist" + s, J["wrist" + s], sg * zw)
        put("hand" + s, J["wrist" + s] + HAND * D["ha" + s], sg * zw)
    put("waist", J["waist"], 0)
    put("neck", J["shoulder"], 0)
    u = D["aH"]
    ear = P2.p("ear")
    hc = ear + 0.012 * u - 0.010 * rot_ccw(u)
    hc = J["shoulder"] + NECK_HEAD * unit(hc - J["shoulder"])
    put("headC", hc, 0)
    put("headF", hc + FACE * (-rot_ccw(u)), 0)
    return Pose3(X)

# ---------- solver ----------
def structure(P, spine_free=False):
    """Bone lengths, rigid frames and joint limits (all poses)."""
    r = []
    d = lambda a, b, l: (np.linalg.norm(P[a] - P[b]) - l) * 300
    r += [d("hipN", "hipF", HIP_W), (np.linalg.norm(P["waist"] - P.pelvis) - L["lumbar"]) * 300, d("waist", "neck", L["thor"]),
          d("shoulderN", "shoulderF", SH_W), d("neck", "headC", NECK_HEAD), d("headC", "headF", FACE)]
    r += list(((P["shoulderN"] + P["shoulderF"]) / 2 - P["neck"]) * 300)
    r += [float(P.lat_p() @ P.up_l()) * 200, float(P.lat_s() @ P.up_t()) * 200]
    r += [float(unit(P["headF"] - P["headC"]) @ unit(P["headC"] - P["neck"])) * 100]     # face square to the neck
    for s in SIDES:
        r += [d("hip" + s, "knee" + s, L["thigh"]), d("knee" + s, "ankle" + s, L["shank"]), d("shoulder" + s, "elbow" + s, L["upper"]),
              d("elbow" + s, "wrist" + s, L["fore"]), d("wrist" + s, "hand" + s, HAND),
              d("ankle" + s, "heel" + s, FOOT["ah"]), d("ankle" + s, "toe" + s, FOOT["at"]), d("heel" + s, "toe" + s, FOOT["ht"])]
        # the ankle sits on the inside... no: above the sole, in line with the leg (no rolled foot)
        f = unit(P["toe" + s] - P["heel" + s])
        lat_foot = unit(np.cross(P.foot_up(s), f))
        r.append(float(lat_foot @ unit(P["knee" + s] - P["ankle" + s])) * 30)
        # joint limits (soft hinges)
        k = P.knee(s)
        r.append(3 * max(0, 22 - k) / 10)
        mid = (P["hip" + s] + P["ankle" + s]) / 2
        r.append(30 * max(0, -float((P["knee" + s] - mid) @ P.ant_p()) - 0.004) * (1 if k < 172 else 0))   # knees bend forward
        r.append(3 * max(0, 28 - P.elbow(s)) / 10)
        r.append(3 * max(0, 40 - P.hip(s)) / 10)
        ak = ang(P["knee" + s], P["ankle" + s], P["toe" + s] + 0 * P["heel" + s])
        r.append(3 * (max(0, 45 - ak) + max(0, ak - 160)) / 10)
    if not spine_free:
        r.append(2.0 * P.spine_bend() / 3)
        r.append(1.0 * P.twist() / 5)
    # head neutral on the thorax: head axis follows the upper back, face looks where the chest faces (no turn)
    r += list((unit(P["headC"] - P["neck"]) - P.up_t()) * 15)
    r.append(float(unit(P["headF"] - P["headC"]) @ P.lat_s()) * 40)
    return r

LIMB_R = {"th": (0.047, 0.032), "sh": (0.037, 0.020), "ua": (0.040, 0.027), "fa": (0.028, 0.018)}

def surface_spheres(P):
    """(centre, radius) spheres covering the drawn body, for floor/prop guarding."""
    out = []
    for s in SIDES:
        for key, a, b in (("th", "hip" + s, "knee" + s), ("sh", "knee" + s, "ankle" + s), ("ua", "shoulder" + s, "elbow" + s), ("fa", "elbow" + s, "wrist" + s)):
            r0, r1 = LIMB_R[key]
            for f in np.linspace(0, 1, 5):
                out.append((P[a] + f * (P[b] - P[a]), r0 + (r1 - r0) * f))
        for f in (0.3, 1.0):
            out.append((P["wrist" + s] + f * (P["hand" + s] - P["wrist" + s]), 0.014))
        n = P.foot_up(s)
        for f, rr in ((0.0, 0.026), (0.5, 0.028), (1.0, 0.020)):
            out.append((P["heel" + s] + f * (P["toe" + s] - P["heel" + s]) + rr * n, rr))
    out.append((P["headC"], 0.064))
    return out

_SL = np.linspace(-0.05, 0.32, 14)
_SLICE = None

def _slices():
    global _SLICE
    if _SLICE is None:
        from model import torso_t
        _SLICE = [(s, torso_w(s), (torso_t(s, 1) + abs(torso_t(s, -1))) / 2, (abs(torso_t(s, -1)) - torso_t(s, 1)) / 2) for s in _SL]
    return _SLICE

def torso_low(P):
    """Lowest y of the torso surface (ellipse slices)."""
    pel, ul, latp, antp = P.pelvis, P.up_l(), P.lat_p(), P.ant_p()
    wst, ut, lats, antt = P["waist"], P.up_t(), P.lat_s(), P.ant_t()
    lo = 9.0
    for s, Wd, Dp, off in _slices():
        if s <= L["lumbar"]:
            cy, laty, any_ = pel[1] + s * ul[1], latp[1], antp[1]
        else:
            cy, laty, any_ = wst[1] + (s - L["lumbar"]) * ut[1], lats[1], antt[1]
        lo = min(lo, cy + off * any_ - math.hypot(Wd * laty, Dp * any_))
    return lo

TORSO_W = [(-0.065, 0.080), (-0.03, 0.095), (0.03, 0.092), (0.10, 0.076), (0.17, 0.085), (0.24, 0.094), (0.29, 0.098), (0.32, 0.07), (0.335, 0.04)]

def torso_w(s):
    return float(np.interp(s, [p[0] for p in TORSO_W], [p[1] for p in TORSO_W]))

REPLAY, RECORD = [], []

def solve3(init, terms, pins=(), spine_free=False, steps=1):
    """Least squares over all joint positions. terms: (weight, fn(P) -> float|list).
    With REPLAY filled (cached results, in call order) it returns those instead of solving."""
    if REPLAY:
        P = Pose3(REPLAY.pop(0))
        RECORD.append(P.X.copy())
        return P
    P = _solve3(init, terms, spine_free)
    RECORD.append(P.X.copy())
    return P

def _solve3(init, terms, spine_free=False):
    x0 = init.X.ravel().copy()
    labels = []
    gw = [30.0]

    def res(v, record=False):
        P = Pose3(v)
        out = []
        for i, (w, fn) in enumerate(terms):
            r = fn(P)
            r = list(r) if isinstance(r, (list, tuple, np.ndarray)) else [r]
            out += [w * float(q) for q in r]
            if record:
                labels.extend([f"term{i}"] * len(r))
        st = structure(P, spine_free)
        out += st
        if record:
            labels.extend(["structure"] * len(st))
        for c, rr in surface_spheres(P):
            out.append(gw[0] * max(0, rr - c[1] - 0.002))
        out.append(gw[0] * max(0, -torso_low(P) - 0.002))
        out += list(0.002 * (v - x0))
        return out

    r = least_squares(res, x0, method="trf", max_nfev=250, xtol=1e-9, ftol=1e-9)
    gw[0] = 300.0
    r = least_squares(res, r.x, method="trf", max_nfev=120, xtol=1e-9, ftol=1e-9)
    P = Pose3(r.x)
    labels.clear()
    final = res(r.x, record=True)
    lab = labels + ["guard/prior"] * (len(final) - len(labels))
    P.debug = sorted(((abs(q), l) for q, l in zip(final, lab) if abs(q) > 0.05), reverse=True)[:8]
    return P

# helpers
def at3(name, xyz):
    xyz = np.asarray(xyz, float)
    return lambda P: list((P[name] - xyz) * 100)

def y3(name, y):
    return lambda P: (P[name][1] - y) * 100

def keep3(P, names, w=3):
    return [(w, at3(n, P[n].copy())) for n in names]


def torso_points(P, n_around=10):
    """Points on the torso surface (ellipse slices), for keeping the torso out of solid props."""
    pel, ul, latp, antp = P.pelvis, P.up_l(), P.lat_p(), P.ant_p()
    wst, ut, lats, antt = P["waist"], P.up_t(), P.lat_s(), P.ant_t()
    pts = []
    for s, Wd, Dp, off in _slices():
        if s <= L["lumbar"]:
            c, lat, an = pel + s * ul, latp, antp
        else:
            c, lat, an = wst + (s - L["lumbar"]) * ut, lats, antt
        c = c + off * an
        for k in range(n_around):
            t = 2 * math.pi * k / n_around
            pts.append(c + Wd * math.cos(t) * lat + Dp * math.sin(t) * an)
    return pts
