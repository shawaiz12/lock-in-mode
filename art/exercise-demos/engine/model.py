"""Body model, forward kinematics, landmarks, measurements and the pose solver.

Side-view (sagittal) model, units = body height H, y up, figure always solved facing right
(mirroring happens only when drawing). Arms carry a lateral offset (z) so tucked or flared
elbows foreshorten correctly in the side view and the tuck angle can be measured in 3D.
Angles are absolute, degrees CCW from +x, segment direction proximal -> distal.
"""
import math
import numpy as np
from scipy.optimize import least_squares

L = dict(thigh=0.245, shank=0.246, lumbar=0.130, thor=0.158, upper=0.186, fore=0.146)
Z_SHOULDER = 0.10
SIDES = ("N", "F")                     # near (camera side) and far
ANGLES = ["aL", "aT", "aH"] + [f"{p}{s}" for s in SIDES for p in ("th", "sh", "fo", "ua", "fa", "ha")]
EXTRA = [f"zE{s}" for s in SIDES]      # elbow lateral offset (free); wrist lateral offset is fixed per still
KEYS = ["px", "py", "sc"] + ANGLES + EXTRA   # sc = shoulder-blade squeeze (shoulder joint moves toward the back)

def d(a):
    r = math.radians(a)
    return np.array([math.cos(r), math.sin(r)])

def rot_cw(v):
    return np.array([v[1], -v[0]])

def rot_ccw(v):
    return np.array([-v[1], v[0]])

def norm180(a):
    return (a + 180) % 360 - 180

def ang3(a, b, c):
    v1, v2 = a - b, c - b
    cos = v1 @ v2 / (np.linalg.norm(v1) * np.linalg.norm(v2))
    return math.degrees(math.acos(max(-1, min(1, cos))))

# torso profile along the spine (s from the hip joint), back (+) and front (-) half-widths
TORSO = [(-0.06, 0.035, -0.035), (-0.04, 0.058, -0.052), (0.0, 0.075, -0.06), (0.03, 0.07, -0.068),
         (0.08, 0.055, -0.064), (0.13, 0.050, -0.062), (0.17, 0.054, -0.072), (0.22, 0.060, -0.085),
         (0.26, 0.062, -0.080), (0.288, 0.062, -0.065), (0.32, 0.045, -0.045), (0.335, 0.0, 0.0)]

def torso_t(s, side):
    xs = [p[0] for p in TORSO]
    ys = [p[1] if side > 0 else p[2] for p in TORSO]
    return float(np.interp(s, xs, ys))

class Pose:
    """Joint positions (2D) for one still, plus the 3D arm points used for measuring."""
    def __init__(self, x, zW):
        self.x = dict(x)
        self.zW = dict(zW)
        P = np.array([x["px"], x["py"]])
        J = {"pelvis": P}
        J["waist"] = P + L["lumbar"] * d(x["aL"])
        J["shoulder"] = J["waist"] + L["thor"] * d(x["aT"]) + x.get("sc", 0.0) * rot_ccw(d(x["aT"]))
        for s in SIDES:
            k = P + L["thigh"] * d(x["th" + s])
            J["knee" + s] = k
            J["ankle" + s] = k + L["shank"] * d(x["sh" + s])
            zs = Z_SHOULDER
            ze = x["zE" + s]
            pu = math.sqrt(max(L["upper"] ** 2 - (ze - zs) ** 2, 1e-6))
            pf = math.sqrt(max(L["fore"] ** 2 - (self.zW[s] - ze) ** 2, 1e-6))
            J["elbow" + s] = J["shoulder"] + pu * d(x["ua" + s])
            J["wrist" + s] = J["elbow" + s] + pf * d(x["fa" + s])
        self.J = J
        self.dirs = {k: d(x[k]) for k in ANGLES}

    # ---------- landmarks ----------
    def p(self, name):
        J, D = self.J, self.dirs
        side = name[-1] if name[-1] in SIDES else None
        base = name[:-1] if side else name
        if base in J or name in J:
            return J[name]
        if base in ("heel", "toe", "toetip", "ball"):
            a, f = J["ankle" + side], D["fo" + side]
            w = rot_ccw(f)
            off = {"heel": (-0.050, -0.044), "toe": (0.115, -0.044), "toetip": (0.130, -0.022), "ball": (0.080, -0.044)}[base]   # on the sole's bottom
            return a + off[0] * f + off[1] * w
        if base == "footlow":      # lowest point of the shoe (the real contact when up on the toes)
            a, f = J["ankle" + side], D["fo" + side]
            w = rot_ccw(f)
            return min((a + u_ * f + v_ * w for u_, v_ in ((0.04, -0.044), (0.08, -0.044), (0.115, -0.044), (0.13, -0.030), (0.122, -0.012))), key=lambda q: q[1])
        if base == "kneecap":      # front of the knee/shin, for kneeling
            return J["knee" + side] + 0.036 * rot_ccw(D["sh" + side])
        if base == "shin":
            return J["ankle" + side] + 0.12 * D["sh" + side] * -1 + 0.026 * rot_ccw(D["sh" + side])
        if base == "glute":         # underside of the thigh near the hip, for sitting
            return J["pelvis"] + 0.06 * D["th" + side] + 0.052 * rot_cw(D["th" + side])
        if base == "hand":         # fingertips
            return J["wrist" + side] + 0.10 * D["ha" + side]
        if base == "palm":
            return J["wrist" + side] + 0.045 * D["ha" + side]
        if base == "elbowpad":     # underside of the forearm at the elbow (forearm planks)
            return J["elbow" + side] + 0.028 * rot_cw(D["fa" + side])
        if base == "wristpad":
            return J["wrist" + side] + 0.02 * rot_cw(D["fa" + side])
        if base == "instep":       # top of the foot (back foot on a chair)
            f = D["fo" + side]
            return J["ankle" + side] + 0.065 * f + 0.020 * rot_ccw(f)
        if name in ("nose", "crown", "chin"):
            u = D["aH"]; n = rot_ccw(u)
            hc = self.p("ear") + 0.012 * u - 0.010 * n
            off = {"nose": (0.004, -0.071), "crown": (0.070, 0.0), "chin": (-0.05, -0.045)}[name]
            return hc + off[0] * u + off[1] * n
        if name == "ear":
            return J["shoulder"] + 0.03 * D["aT"] + 0.10 * D["aH"]
        if name == "headback":
            return self.p("ear") + 0.012 * D["aH"] + 0.050 * rot_ccw(D["aH"])
        if name == "chest":         # lowest front point of the chest
            return self.torso_pt(0.22, -1)
        if name == "upperback":
            return self.torso_pt(0.24, 1)
        if name == "backlow":       # lowest point of the upper back / shoulders (the real floor contact when the torso tilts)
            return min((self.torso_pt(s_, 1) for s_ in np.linspace(0.18, 0.33, 16)), key=lambda q: q[1])
        if name == "sacrum":
            return self.torso_pt(0.0, 1)
        raise KeyError(name)

    def torso_pt(self, s, side):
        """Point on the torso surface at spine position s (front side=-1, back side=+1)."""
        J, D = self.J, self.dirs
        if s <= L["lumbar"]:
            base, t = J["pelvis"] + s * D["aL"], D["aL"]
        else:
            base, t = J["waist"] + (s - L["lumbar"]) * D["aT"], D["aT"]
        nrm = rot_ccw(t) if side > 0 else rot_cw(t)
        return base + abs(torso_t(s, side)) * nrm

    def arm3(self, s):
        J = self.J
        sh = np.array([*J["shoulder"], Z_SHOULDER])
        el = np.array([*J["elbow" + s], self.x["zE" + s]])
        wr = np.array([*J["wrist" + s], self.zW[s]])
        return sh, el, wr

    # ---------- measurements ----------
    def knee(self, s):
        return ang3(self.J["pelvis"], self.J["knee" + s], self.J["ankle" + s])

    def hip(self, s):
        return ang3(self.J["waist"], self.J["pelvis"], self.J["knee" + s])

    def elbow(self, s):
        return ang3(*self.arm3(s))

    def body_line(self, a, b, c):
        return ang3(self.p(a), self.p(b), self.p(c))

    def seg_from_vertical(self, key):
        v = self.dirs[key]
        return math.degrees(math.atan2(abs(v[0]), abs(v[1])))

    def tuck(self, s):
        """Upper arm vs the body's long axis seen from above the back (0 = along the body)."""
        sh, el, _ = self.arm3(s)
        v = el - sh
        axis = np.array([*(-self.dirs["aT"]), 0.0])
        along = v @ axis
        return math.degrees(math.atan2(abs(v[2] - 0), along)) if abs(along) > 1e-9 else 90.0

    def com(self):
        J, D = self.J, self.dirs
        parts = [(0.25, J["pelvis"] + 0.5 * L["lumbar"] * D["aL"]), (0.247, J["waist"] + 0.5 * L["thor"] * D["aT"]),
                 (0.081, self.p("ear"))]
        for s in SIDES:
            parts += [(0.100, J["pelvis"] + 0.433 * L["thigh"] * D["th" + s]),
                      (0.0465, J["knee" + s] + 0.433 * L["shank"] * D["sh" + s]),
                      (0.0145, J["ankle" + s] + 0.04 * D["fo" + s]),
                      (0.028, (J["shoulder"] + J["elbow" + s]) / 2), (0.016, (J["elbow" + s] + J["wrist" + s]) / 2),
                      (0.006, self.p("palm" + s))]
        m = sum(w for w, _ in parts)
        return sum(w * p for w, p in parts) / m

    def flex(self):
        """Signed joint flexions (degrees) used for joint limits."""
        x = self.x
        out = {"spine": norm180(x["aL"] - x["aT"]), "neck": norm180(x["aT"] - x["aH"])}
        for s in SIDES:
            out["knee" + s] = norm180(x["th" + s] - x["sh" + s])
            out["hip" + s] = norm180(x["th" + s] - (x["aL"] + 180))
            out["ankle" + s] = norm180(x["fo" + s] - (x["sh" + s] + 90))   # + = toes toward the shin
            out["elbow" + s] = norm180(x["fa" + s] - x["ua" + s])
            out["shoulder" + s] = norm180(x["ua" + s] - (x["aT"] + 180))
            out["wrist" + s] = norm180(x["ha" + s] - x["fa" + s])
        return out

# joint ranges (signed flexion, degrees): what a healthy adult can do
LIMITS = {"spine": (-20, 65), "neck": (-45, 60), "knee": (-2, 158), "hip": (-25, 140), "ankle": (-60, 42),
          "elbow": (-2, 152), "shoulder": (-65, 185), "wrist": (-95, 95)}

def limit_of(k):
    return LIMITS[k[:-1]] if k[-1] in SIDES and k[:-1] in LIMITS else LIMITS[k]

# ---------- solver ----------
# widest half-width along each drawn limb (matches draw.py profiles)
WIDTH = {"th": [(0, 0.056), (0.25, 0.052), (0.6, 0.044), (1, 0.034)], "sh": [(0, 0.032), (0.3, 0.043), (0.65, 0.030), (1, 0.020)],
         "ua": [(0, 0.040), (0.45, 0.035), (1, 0.027)], "fa": [(0, 0.026), (0.3, 0.030), (1, 0.018)]}

def surface_points(P):
    """Points on the outer surface of the body (limb outlines with end caps, torso, hands)."""
    pts = []
    for s in SIDES:
        for key, a, b in (("th", "pelvis", "knee" + s), ("sh", "knee" + s, "ankle" + s), ("ua", "shoulder", "elbow" + s), ("fa", "elbow" + s, "wrist" + s)):
            A, B = P.J[a], P.J[b]
            u = (B - A) / max(np.linalg.norm(B - A), 1e-9)
            n = rot_ccw(u)
            prof = WIDTH[key]
            for f in (0.0, 0.15, 0.3, 0.45, 0.6, 0.75, 0.9, 1.0):
                w = float(np.interp(f, [p[0] for p in prof], [p[1] for p in prof]))
                c = A + f * (B - A)
                pts += [c + w * n, c - w * n]
            for c, w, sgn in ((A, prof[0][1], -1), (B, prof[-1][1], 1)):      # round end caps
                for ang in (0.5, 1.0, 1.5):
                    pts.append(c + w * (math.sin(ang) * sgn * u + math.cos(ang) * n))
                    pts.append(c + w * (math.sin(ang) * sgn * u - math.cos(ang) * n))
        w, h = P.J["wrist" + s], P.dirs["ha" + s]
        for f in (0.3, 0.6, 1.0):
            c = w + 0.095 * f * h
            pts += [c + 0.016 * rot_ccw(h), c - 0.016 * rot_ccw(h)]
        a, f = P.J["ankle" + s], P.dirs["fo" + s]                      # the shoe's drawn outline
        for u_, v_ in ((-0.058, -0.030), (-0.055, -0.044), (0.04, -0.044), (0.115, -0.044), (0.13, -0.030), (0.122, -0.012), (-0.058, 0.010)):
            pts.append(a + u_ * f + v_ * rot_ccw(f))
    for sp in (-0.06, -0.04, 0.0, 0.03, 0.08, 0.13, 0.18, 0.22, 0.26, 0.29, 0.32):
        pts += [P.torso_pt(sp, 1), P.torso_pt(sp, -1)]
    return pts

GUARD = ["nose", "crown", "chin", "headback", "chest", "upperback", "sacrum"] + [
    f"{b}{s}" for s in SIDES for b in ("kneecap", "heel", "toe", "toetip", "hand", "elbowpad", "glute", "elbow", "wrist")]

def solve(init, terms, fixed=(), zW=None, rects=(), spine_free=False):
    """least squares over the free keys. terms: list of (weight, fn(Pose) -> float or list)."""
    zW = zW or {"N": Z_SHOULDER, "F": Z_SHOULDER}
    x0 = {k: 0.0 for k in KEYS}
    x0.update({"zEN": Z_SHOULDER, "zEF": Z_SHOULDER})
    x0.update(init)
    free = [k for k in KEYS if k not in fixed]

    def build(v):
        x = dict(x0)
        x.update(zip(free, v))
        return Pose(x, zW)

    labels = []
    gw = [30.0]                             # guard weight: soft first pass, strong second pass

    def res(v, record=False):
        P = build(v)
        out = []
        for i, (w, fn) in enumerate(terms):
            r = fn(P)
            r = r if isinstance(r, (list, tuple)) else [r]
            out += [w * q for q in r]
            if record:
                labels.extend([f"term{i}"] * len(r))
        if not spine_free:                      # neutral spine by default: lower and upper back in line
            out.append(2.0 * P.flex()["spine"] / 3)
            if record:
                labels.append("flat-back")
        for k, val in P.flex().items():        # joint limits as hinge penalties
            lo, hi = limit_of(k)
            out.append(3.0 * (max(0, lo - val) + max(0, val - hi)))
            if record:
                labels.append("limit:" + k)
        for q in [P.p(name) for name in GUARD] + surface_points(P):   # nothing through the floor or into a prop
            out.append(gw[0] * max(0, -q[1] - 0.002))      # touching (<=2 mm) is fine
            for rx0, rx1, ry0, ry1 in rects:
                if rx0 < q[0] < rx1 and ry0 < q[1] < ry1:
                    out.append(gw[0] * max(0, min(q[0] - rx0, rx1 - q[0], q[1] - ry0, ry1 - q[1]) - 0.002))
                else:
                    out.append(0.0)
        out.append(100 * (max(0, -0.01 - P.x["sc"]) + max(0, P.x["sc"] - 0.03)))   # shoulder blades: small range
        for s in SIDES:                         # elbow lateral offset stays plausible
            z = P.x["zE" + s]
            out.append(50 * (max(0, Z_SHOULDER - 0.03 - z) + max(0, z - (Z_SHOULDER + 0.17))))
        for s_ in SIDES:                        # wrists rest straight unless the hand is planted (ha fixed)
            out.append(0.0 if "ha" + s_ in fixed else 0.08 * norm180(P.x["ha" + s_] - P.x["fa" + s_]) / 10)
        # small pull toward the initial guess keeps the solution stable and natural
        out += [0.002 * (a - x0[k]) for k, a in zip(free, v)]
        return out

    v0 = [x0[k] for k in free]
    r = least_squares(res, v0, method="trf", max_nfev=4000, xtol=1e-10, ftol=1e-10)     # pass 1: find the shape
    gw[0] = 300.0
    r = least_squares(res, r.x, method="trf", max_nfev=800, xtol=1e-9, ftol=1e-9)      # pass 2: nothing may clip
    P = build(r.x)
    labels.clear()
    final = res(r.x, record=True)
    lab = labels + ["other"] * (len(final) - len(labels))
    P.debug = sorted(((abs(q), l) for q, l in zip(final, lab) if abs(q) > 0.05), reverse=True)[:8]
    return P

# ---------- term helpers ----------
def on_y(name, y):
    return lambda P: (P.p(name)[1] - y) * 100

def at(name, xy):
    return lambda P: list((P.p(name) - np.asarray(xy)) * 100)

def on_x(name, xv):
    return lambda P: (P.p(name)[0] - xv) * 100

def target(fn, val):
    return lambda P: (fn(P) - val) / 10.0

def between(fn, lo, hi):
    """Hinge penalty outside [lo, hi]. Distances (body-height units) are scaled like on_y/at (x100);
    angles (degrees) like target (/2)."""
    k = 100.0 if (abs(lo) <= 1.5 and abs(hi) <= 1.5) else 0.5
    return lambda P: (max(0, lo - fn(P)) + max(0, fn(P) - hi)) * k

def com_over(x0, x1):
    return lambda P: max(0, x0 - P.com()[0]) * 100 + max(0, P.com()[0] - x1) * 100
