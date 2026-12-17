"""Batch 8b: lower-body machines (11 moves): leg press, single-leg leg press, hack squat, Smith machine split squat,
lying leg curl machine, leg extension machine, standing calf raise machine, leg press calf raise, seated calf raise
machine, hip abduction machine, hip adduction machine.
Every machine is drawn around the body: pads are placed against the body surface (never inside it), moving parts
(sled, footplate, rollers, shoulder pads, knee pads) are placed from each still, and the moving part must travel on
its rail. Wrists are locked straight (WR1) wherever the hands hold handles."""
import os, sys, json, math, time, traceback
import numpy as np
from paths import OUT_ROOT
from rig import fk, q_from, PI, dumbbell, self_collision, box_pen, rotvec
from model3d import unit, surface_spheres, torso_points, LIMB_R
from draw3d import Camera
import b2a, b3, b4b, b4d, b6a, b6b, b7a, b8a
from b2a import X, Y, Z, chk, deg_, palm, aim, keep, solve, no_shrug, STAND_Q, seat_gap
from b4b import side_spheres, low, SHOULDER_W
from b4c import neutral_neck, flat_spine
from b4d import lean_fwd
from b5a import SIDE34
from b6a import torso_spheres, FRONT34, shrug_chk
from b7a import cached, rearm, rearm_all, wrist_lock, wrist_chk, bar_line, OBL, FIST, BACK_SEED, back_bar_terms, back_pos, bar_checks, flat_back_chk
from b8a import FRAME, PAD, LEVER, GRIPC, grip_axis, spec, column

OUT = os.path.join(OUT_ROOT, "batch8b")
FOOTPLATE = "#4A515C"
SIDECAM = lambda: Camera([-0.22, -0.10, -1])       # a little off true side, so both legs show

def S2(a):
    """Unit vector in the sagittal plane at angle a (deg) above +x (forward)."""
    r = math.radians(a)
    return np.array([math.cos(r), math.sin(r), 0.0])

def ball(P, s):
    """Ball of the foot (where the forefoot pivots on a step edge)."""
    return P["heel" + s] + (0.13 / 0.165) * (P["toe" + s] - P["heel" + s])

def leg_spheres(P, sides="NF"):
    return [x for s in sides for k in ("th", "sh", "foot") for x in side_spheres(P, s, k)]

def trunk(P):
    """Torso, head and hips: what pads press against."""
    return list(torso_spheres(P)) + [(c, 0.0) for c in torso_points(P, 10)] + [(P["headC"], 0.064)]

def pad_against(items, d, n, centre, half_len, half_w=0.15, H=0.03, color=PAD):
    """A flat pad whose face (normal n, toward the body) just touches the given spheres; long axis d."""
    off = min(float((c - centre) @ n) - r for c, r in items)
    face = centre + off * n
    return dict(c=face - H * n, ax=np.column_stack([d * half_len, n * H, Z * half_w]), color=color)

def pen_of(items, boxes):
    return max([box_pen(c, r, b) for b in boxes for c, r in items] or [0.0])

def handles_at(T):
    """Both hands on side handles; T(P, s) is the grip centre."""
    return [(4, lambda P, s=s: list((dumbbell(P, s)[0] - T(P, s)) * 100)) for s in "NF"] + grip_axis(X) + wrist_lock()

def grip_rods(T, back=None):
    def rods(P):
        out = []
        for s in "NF":
            c = T(P, s)
            out.append((c - 0.05 * X, c + 0.05 * X, 0.012, GRIPC))
            if back is not None:
                out.append((c - 0.05 * X, back(P, s), 0.012, FRAME))
        return out
    return rods

# ---------------- 45° leg press family ----------------
RECLINE = 50          # torso leans back 50° from upright on the back pad
SLED = S2(45)          # the sled runs up and forward at 45°
SLED_T = S2(135)       # across the footplate (toward the top of the plate)

def press_seat():
    """Pelvis on the seat, torso reclined on the back pad; the start pose for the leg press family."""
    q = q_from(**dict(STAND_Q, px=0.0, py=0.36, h_flexN=95, h_flexF=95, kneeN=90, kneeF=90, dorsiN=10, dorsiF=10))
    q[PI["rz"]] = math.radians(RECLINE)
    return q

def torso_hold(w=6):
    up = S2(90 + RECLINE)
    return [(w, lambda P: list((P.pelvis - np.array([0.0, 0.36, 0.0])) * 100)),
            (w, lambda P: aim(P, unit(P["neck"] - P.pelvis), up) / 3),
            (3, lambda P: float(P.lat_p() @ Y) * 100), (3, lambda P: float(P.lat_p() @ X) * 100)] + flat_spine(4) + neutral_neck(3) + no_shrug(3)

def hip_handles():
    T = lambda P, s: P.pelvis + 0.06 * SLED + np.array([0, 0, 0.27 if s == "N" else -0.27])
    return T

def leg_press_pose(knee, sides="NF", foot_t=0.03, z=0.10, free=None, calf=None, q0=None, ex=None):
    """Feet flat on the sled plate (or, for calf raises, the balls of the feet on its bottom edge).
    foot_t: where the ankles sit across the plate; the plate only slides along SLED, so this stays the same in every still."""
    t = torso_hold() + handles_at(hip_handles())
    for s in sides:
        zz = (z if s == "N" else -z) if len(sides) == 2 else 0.05
        t += [(3, lambda P, s=s: (P.knee(s) - knee) / 4),
              (4, lambda P, s=s, zz=zz: (P["ankle" + s][2] - zz) * 100),
              (3, lambda P, s=s: (P["knee" + s][2] - P["ankle" + s][2]) * 60)]
        if calf is None:
            t += [(5, lambda P, s=s: float((P["toe" + s] - P["heel" + s]) @ SLED) * 100),          # sole flat on the plate
                  (4, lambda P, s=s: (float((P["ankle" + s] - P.pelvis) @ SLED_T) - foot_t) * 100),
                  (2, lambda P, s=s: float((P["toe" + s] - P["heel" + s]) @ Z) * 100)]
        else:
            t += [(4, lambda P, s=s: (float((ball(P, s) - P.pelvis) @ SLED_T) - foot_t) * 100),     # ball on the plate's bottom edge
                  (3, lambda P, s=s: (deg_(P, "dorsi" + s) - calf) / 3),
                  (2, lambda P, s=s: float((P["toe" + s] - P["heel" + s]) @ Z) * 100)]
    if len(sides) == 2:
        t += [(4, lambda P: float((P["ankleN"] - P["ankleF"]) @ SLED) * 100)] if calf is None else \
             [(4, lambda P: float((ball(P, "N") - ball(P, "F")) @ SLED) * 100)]
    if free:
        t += free
    q = press_seat() if q0 is None else q0.copy()
    return solve(q, t, ex or dict(grip=FIST))

def plate_at(P, sides="NF", calf=False):
    """Sled footplate placed against the soles (or the forefoot for calf raises)."""
    pts = []
    for s in sides:
        pts += [ball(P, s), P["toe" + s]] if calf else [P["heel" + s], P["toe" + s]]
    D = max(float((p - P.pelvis) @ SLED) for p in pts)
    tc = float(np.mean([(p - P.pelvis) @ SLED_T for p in pts]))
    if calf:     # the bottom edge of the plate sits under the balls of the feet
        edge = float(np.mean([(ball(P, s) - P.pelvis) @ SLED_T for s in sides])) - 0.01
        tc = edge + 0.20
    c = P.pelvis + (D + 0.014) * SLED + tc * SLED_T
    c[2] = 0.0
    return dict(c=c, ax=np.column_stack([SLED * 0.012, SLED_T * 0.21, Z * 0.24]), color=FOOTPLATE), D, tc

def press_machine(P0, stills, sides="NF", calf=False):
    """Seat, back pad, headrest, sled rails and the moving plate."""
    back = pad_against(trunk(P0), S2(90 + RECLINE), S2(RECLINE), P0.pelvis + 0.26 * S2(90 + RECLINE), 0.24)
    head = pad_against([(P0["headC"], 0.064)], S2(90 + RECLINE), S2(RECLINE), P0["headC"], 0.06, half_w=0.09, H=0.025)
    pan_d = S2(RECLINE); pan_n = S2(90 + RECLINE)        # seat pan square to the back pad, under the buttocks
    seat = pad_against([(c, r) for c, r in trunk(P0) if float((c - P0.pelvis) @ pan_n) < 0.05 and float((c - P0.pelvis) @ pan_d) < 0.03],
                       pan_d, pan_n, P0.pelvis - 0.05 * pan_d, 0.08, H=0.03)
    pads = [back, head, seat]
    plates = {n: plate_at(P, sides, calf) for n, P in stills}
    Ds = [v[1] for v in plates.values()]
    tc = list(plates.values())[0][2]
    base0 = P0.pelvis + (min(Ds) - 0.05) * SLED + (tc - 0.24) * SLED_T
    rail_a, rail_b = base0, P0.pelvis + (max(Ds) + 0.30) * SLED + (tc - 0.24) * SLED_T
    def rods(P):
        pl, D, _ = plate_at(P, sides, calf)
        out = []
        for g in (0.26, -0.26):
            a = rail_a + g * Z; b = rail_b + g * Z
            out += [(a, b, 0.018, FRAME), (np.array([b[0], 0.0, b[2]]), b, 0.02, FRAME),
                    (np.array([a[0], 0.0, a[2]]), a, 0.02, FRAME),
                    (pl["c"] + 0.012 * SLED + g * 0.8 * Z, P.pelvis + (D + 0.02) * SLED + (tc - 0.24) * SLED_T + g * Z, 0.014, LEVER)]
        # seat post and handles
        out += [(np.array([seat["c"][0], 0.0, 0.0]), seat["c"] - 0.03 * pan_n, 0.03, FRAME),
                (back["c"] - 0.03 * S2(RECLINE), np.array([back["c"][0] - 0.10, 0.0, 0.0]), 0.025, FRAME)]
        T = hip_handles()
        for s in "NF":
            c = T(P, s)
            out += [(c - 0.05 * X, c + 0.05 * X, 0.012, GRIPC), (c - 0.05 * X, np.array([c[0] - 0.05, seat["c"][1] - 0.02, c[2]]), 0.012, FRAME)]
        return out
    floor_pts = [np.array([rail_a[0], 0.0, 0.0]), np.array([rail_b[0], 0.0, 0.0]), rail_b + 0.05 * Y, back["c"] - 0.24 * S2(90 + RECLINE)] + \
                [v[0]["c"] + g * 0.23 * SLED_T for v in plates.values() for g in (1, -1)]
    return pads, rods, plates, floor_pts

def press_checks(stills, sides, plates, P0):
    tcs = [v[2] for v in plates.values()]
    return [chk("LG1", "all", "Hips stay down on the seat (they don't roll up off it)", lambda P: float(np.linalg.norm(P.pelvis - P0.pelvis)), 0, 0.01, " H"),
            chk("LG2", "all", "Back flat against the pad (lower back doesn't round)", lambda P: abs(deg_(P, "l_flex")) + abs(deg_(P, "t_flex") * 0.3), 0, 8),
            chk("LG3", "all", "Knees in line with the feet (not caving in)", lambda P: max(abs(P["knee" + s][2] - P["ankle" + s][2]) for s in sides), 0, 0.03, " H"),
            chk("LG4", "all", "Sled moves along its rail (plate keeps the same place across)", lambda P: max(tcs) - min(tcs), 0, 0.01, " H"),
            chk("LG5", "all", "Toes point the same way as the knees (not turned in or far out)", lambda P: max(b3.foot_turn_body(P, s) for s in sides), 0, 20),
            wrist_chk()]

def leg_press():
    ex = dict(grip=FIST)
    bottom = leg_press_pose(88, ex=ex); mid = leg_press_pose(130, q0=bottom.q, ex=ex); top = leg_press_pose(165, q0=mid.q, ex=ex)
    stills = [("bottom", bottom), ("middle", mid), ("top", top)]
    pads, rods, plates, fp = press_machine(bottom, stills)
    sole = lambda P: max(abs(float((P["heel" + s] - P["toe" + s]) @ SLED)) for s in "NF")
    checks = press_checks(stills, "NF", plates, bottom) + [
        chk("LP1", "bottom", "Knees bent to about 90° at the bottom", lambda P: max(P.knee("N"), P.knee("F")), 78, 100),
        chk("LP2", "top", "Legs pressed out almost straight, knees not locked", lambda P: min(P.knee("N"), P.knee("F")), 155, 172),
        chk("LP3", "all", "Whole foot flat on the plate (heels down)", sole, 0, 0.008, " H"),
        chk("LP4", "all", "Feet about hip width", lambda P: abs(P["ankleN"][2] - P["ankleF"][2]) / SHOULDER_W, 0.6, 1.0, "x")]
    ex = dict(ex, boxes=pads, rods=rods, draw_boxes=lambda P: [plate_at(P)[0]])
    return spec("leg-press", "Leg press", stills, checks, SIDECAM, [("bottom", 550), ("middle", 350), ("top", 600), ("middle", 350)], ex,
                pins=["hipN", "hipF"], pin_from="bottom", skip=("0.10",), turn_feet="",
                frame_pts=fp)

def single_leg_leg_press():
    ex = dict(grip=FIST)
    # the resting leg: foot flat on a footrest at the front of the seat, knee bent
    REST = np.array([0.27, 0.13, -0.12])
    free = [(4, lambda P: list((P["ankleF"] - REST) * 100)), (4, lambda P: (P["heelF"][1] - P["toeF"][1]) * 100),
            (2, lambda P: float((P["toeF"] - P["heelF"]) @ Z) * 100)]
    bottom = leg_press_pose(88, sides="N", free=free, ex=ex)
    mid = leg_press_pose(130, sides="N", free=free, q0=bottom.q, ex=ex)
    top = leg_press_pose(165, sides="N", free=free, q0=mid.q, ex=ex)
    stills = [("bottom", bottom), ("middle", mid), ("top", top)]
    pads, rods, plates, fp = press_machine(bottom, stills, sides="N")
    rest_top = min(float(c[1] - r) for c, r in side_spheres(bottom, "F", "foot"))
    rest_box = dict(c=np.array([REST[0] + 0.03, rest_top / 2, -0.12]), ax=np.diag([0.09, rest_top / 2, 0.07]), color=FRAME)
    free_clear = lambda P: pen_of(leg_spheres(P, "F"), [plate_at(P, "N")[0]])
    checks = press_checks(stills, "N", plates, bottom) + [
        chk("SL1", "bottom", "Working knee bent to about 90° at the bottom", lambda P: P.knee("N"), 78, 100),
        chk("SL2", "top", "Working leg pressed out almost straight, knee not locked", lambda P: P.knee("N"), 155, 172),
        chk("SL3", "all", "Working foot flat on the plate, in the middle, under the hip", lambda P: max(abs(float((P["heelN"] - P["toeN"]) @ SLED)), abs(P["ankleN"][2] - 0.05)), 0, 0.012, " H"),
        chk("SL4", "all", "Resting foot flat on the footrest, out of the sled's way", lambda P: abs(P["heelF"][1] - P["toeF"][1]) + free_clear(P), 0, 0.012, " H"),
        chk("SL5", "all", "Resting leg doesn't move", lambda P: float(np.linalg.norm(P["kneeF"] - bottom["kneeF"])), 0, 0.01, " H")]
    ex = dict(ex, boxes=pads + [rest_box], rods=rods, draw_boxes=lambda P: [plate_at(P, "N")[0]])
    return spec("single-leg-leg-press", "Single-leg leg press", stills, checks, SIDECAM,
                [("bottom", 550), ("middle", 350), ("top", 600), ("middle", 350)], ex, pins=["hipN", "hipF", "heelF", "toeF"], pin_from="bottom",
                skip=("0.10",), turn_feet="", frame_pts=fp, one_side=True)

def leg_press_calf_raise():
    ex = dict(grip=FIST)
    down = leg_press_pose(166, calf=15, foot_t=0.02, ex=ex)
    up = leg_press_pose(166, calf=-32, foot_t=0.02, q0=down.q, ex=ex)
    stills = [("heels down", down), ("on toes", up)]
    pads, rods, plates, fp = press_machine(down, stills, calf=True)
    def heel_off(P):    # heels must be off (below) the plate's bottom edge
        return min(float((P["heel" + s] - P.pelvis) @ SLED_T) for s in "NF")
    checks = press_checks(stills, "NF", plates, down) + [
        chk("PC1", "all", "Legs almost straight and still, knees soft", lambda P: max(abs(P.knee(s) - 166) for s in "NF"), 0, 6),
        chk("PC2", "heels down", "Heels drop toward the shins (calf stretch)", lambda P: min(deg_(P, "dorsi" + s) for s in "NF"), 8, 25),
        chk("PC3", "on toes", "Pushes up onto the toes", lambda P: max(deg_(P, "dorsi" + s) for s in "NF"), -45, -22),
        chk("PC4", "all", "Only the balls of the feet on the plate's bottom edge, heels off it", lambda P: heel_off(P) - (plate_at(P, calf=True)[2] - 0.20), -1, -0.02, " H")]
    ex = dict(ex, boxes=pads, rods=rods, draw_boxes=lambda P: [plate_at(P, calf=True)[0]])
    return spec("leg-press-calf-raise", "Leg press calf raise", stills, checks, SIDECAM, [("heels down", 600), ("on toes", 650)], ex,
                pins=["hipN", "hipF"], pin_from="heels down", skip=("0.10",), turn_feet="", frame_pts=fp)

# ---------------- hack squat ----------------
RAIL = S2(125)            # the hack squat sled runs up and back at 55° to the floor; back stays on it
RAIL_N = S2(35)           # square to the rail, toward the body
HS_PLATE = 0.06           # foot plate height

def hack_squat(feet_ahead=0.25):
    """feet_ahead: how far the ankles sit in front of the hips at the top. Set so the knees never pass the toes."""
    ex = dict(grip=FIST)
    ant = lambda P: P.ant_t()
    T = lambda P, s: P["shoulder" + s] + 0.075 * P.ant_t() + 0.05 * P.up_t() + (0.05 if s == "N" else -0.05) * P.lat_s()
    hands = [(4, lambda P, s=s: list((dumbbell(P, s)[0] - T(P, s)) * 100)) for s in "NF"] + \
            [(3, lambda P, s=s: float(np.linalg.norm(np.cross(dumbbell(P, s)[1], P.ant_t()))) * 10) for s in "NF"] + wrist_lock()
    feet = [(5, lambda P, s=s, k=k: (P[k + s][1] - HS_PLATE) * 100) for s in "NF" for k in ("heel", "toe")] + \
           [(4, lambda P, s=s: (P["ankle" + s][2] - (0.10 if s == "N" else -0.10)) * 100) for s in "NF"] + \
           [(3, lambda P, s=s: float((P["toe" + s] - P["heel" + s]) @ Z) * 100) for s in "NF"] + \
           [(5, lambda P, s=s: (P["knee" + s][2] - P["ankle" + s][2]) * 100) for s in "NF"]
    body = [(6, lambda P: aim(P, unit(P["neck"] - P.pelvis), RAIL) / 3), (3, lambda P: float(P.lat_p() @ Y) * 100),
            (3, lambda P: float(P.lat_p() @ X) * 100), (3, lambda P: P.pelvis[2] * 100)] + flat_spine(4) + neutral_neck(3) + no_shrug(3)
    q = q_from(**dict(STAND_Q, py=0.535 + HS_PLATE))
    top = solve(q, body + feet + hands + [(4, lambda P: (P["ankleN"][0] - 0.0) * 100), (4, lambda P: (P["ankleF"][0] - 0.0) * 100),
                                          (4, lambda P: (P.pelvis[0] + feet_ahead) * 100)] + [(3, lambda P, s=s: (P.knee(s) - 172) / 4) for s in "NF"], ex)
    P0 = top.pelvis.copy()
    on_rail = [(6, lambda P: float((P.pelvis - P0) @ RAIL_N) * 100), (3, lambda P: P.pelvis[2] * 100)]
    feet_keep = keep(top, ["heelN", "toeN", "heelF", "toeF", "ankleN", "ankleF"], 20)
    mid = solve(top.q, body + feet_keep + hands + on_rail + [(3, lambda P, s=s: (P.knee(s) - 130) / 4) for s in "NF"], ex)
    bottom = solve(mid.q, body + feet_keep + hands + on_rail + [(3, lambda P, s=s: (P.knee(s) - 90) / 4) for s in "NF"], ex)
    stills = [("top", top), ("middle", mid), ("bottom", bottom)]
    back = lambda P: pad_against(trunk(P), RAIL, RAIL_N, P.pelvis + 0.25 * RAIL, 0.25)
    def sh_pads(P):
        out = []
        for s in "NF":
            sh = P["shoulder" + s]
            out.append(dict(c=sh + (0.037 + 0.02) * P.up_t() + 0.01 * P.ant_t(), ax=np.column_stack([P.ant_t() * 0.075, P.up_t() * 0.02, P.lat_s() * 0.05]), color=PAD))
        return out
    plate = dict(c=np.array([0.03, HS_PLATE / 2, 0.0]), ax=np.diag([0.22, HS_PLATE / 2, 0.26]), color=FOOTPLATE)
    b0 = back(top)
    rail_base = b0["c"] - 0.08 * RAIL_N
    lo = rail_base - (rail_base[1] / RAIL[1]) * RAIL
    hi = rail_base + 0.55 * RAIL
    def rods(P):
        out = []
        b = back(P)
        for g in (0.14, -0.14):
            out += [(lo + g * Z, hi + g * Z, 0.02, FRAME),
                    (b["c"] - 0.03 * RAIL_N + g * Z, b["c"] - 0.08 * RAIL_N + g * Z, 0.014, LEVER)]
        for s in "NF":
            c = T(P, s)
            out += [(c - 0.05 * P.ant_t(), c + 0.05 * P.ant_t(), 0.012, GRIPC), (c - 0.05 * P.ant_t(), P["shoulder" + s] + 0.04 * P.up_t() - 0.07 * P.ant_t(), 0.012, FRAME)]
        out += [(np.array([lo[0], 0.0, g]), np.array([plate["c"][0] - 0.22, 0.0, g]), 0.02, FRAME) for g in (0.14, -0.14)]
        return out
    gap_back = lambda P: max(abs(float(P.lat_p() @ Y)), 0.0)
    checks = [chk("HS1", "bottom", "Knees bent to about 90° at the bottom", lambda P: max(P.knee("N"), P.knee("F")), 78, 102),
              chk("HS2", "top", "Standing up almost straight, knees not locked", lambda P: min(P.knee("N"), P.knee("F")), 162, 178),
              chk("HS3", "all", "Heels down, whole foot on the plate", lambda P: max(abs(P[k + s][1] - HS_PLATE) for s in "NF" for k in ("heel", "toe")), 0, 0.006, " H"),
              chk("HS4", "all", "Back flat on the pad, which runs with the sled", lambda P: aim(P, unit(P["neck"] - P.pelvis), RAIL), 0, 4),
              chk("HS5", "all", "Hips travel along the sled's rail (straight line, not swinging)", lambda P: abs(float((P.pelvis - P0) @ RAIL_N)), 0, 0.01, " H"),
              chk("HS6", "all", "Knees in line with the feet", lambda P: max(abs(P["knee" + s][2] - P["ankle" + s][2]) for s in "NF"), 0, 0.03, " H"),
              chk("HS7", "all", "Feet out in front: knees never pass the toes, even at the bottom", lambda P: max(P["knee" + s][0] - P["toe" + s][0] for s in "NF"), -0.5, -0.01, " H"),
              flat_back_chk(), wrist_chk()]
    ex = dict(ex, boxes=[plate], draw_boxes=lambda P: [back(P)] + sh_pads(P), rods=rods)
    return spec("hack-squat", "Hack squat", stills, checks, SIDECAM, [("top", 550), ("middle", 350), ("bottom", 600), ("middle", 350)], ex,
                skip=("0.10",), frame_pts=[hi + 0.05 * Y, lo, np.array([plate["c"][0] + 0.22, 0.0, 0.0])])

# ---------------- Smith machine split squat ----------------
def smith_split_squat():
    base = cached("batch6b", "band-split-squat")
    ex = dict(grip=FIST)
    first = rearm_all(base, lambda n, P0: back_bar_terms(), ex, seed=BACK_SEED)
    RX, RZ = float(np.mean([bar_line(P)[0][0] for _, P in first])), 0.335
    # the rails fix the bar's path: let the hips and torso settle (feet stay put) so the bar sits on the same vertical line
    FEET = ["heelN", "toeN", "heelF", "toeF", "ankleN", "ankleF"]
    REST = ["headC", "neck", "chest", "waist", "hipN", "hipF", "kneeN", "kneeF"]
    stills = []
    for (n, P), (_, B) in zip(first, base):
        t = keep(B, FEET, 20) + keep(B, REST, 3) + back_bar_terms() + flat_spine(3) + neutral_neck(3) + \
            [(6, lambda P: (bar_line(P)[0][0] - RX) * 100), (4, lambda P: bar_line(P)[0][2] * 100), (2, lambda P: max(0.0, lean_fwd(P) - 12) / 3)]
        stills.append((n, solve(P.q, t, ex)))
    checks = [chk("SM1", "all", "Bar sits on the upper back, below the neck", lambda P: float(np.linalg.norm(bar_line(P)[0] - back_pos(P))), 0, 0.03, " H"),
              chk("SM2", "all", "Bar moves straight up and down in the rails", lambda P: abs(bar_line(P)[0][0] - RX) + abs(bar_line(P)[0][2]), 0, 0.015, " H"),
              chk("SM3", "all", "Torso upright", lean_fwd, -3, 15), flat_back_chk()] + bar_checks(width=(1.6, 2.3), wrists=15, bb1=17, bb2=0.015)
    sp = b7a.spec("smith-machine-split-squat", "Smith machine split squat", stills, checks, OBL, [("top", 550), ("bottom", 650)], ex, pins=[], one_side=True)
    bar_rods = sp["extras"]["rods"]
    def rods(P):
        out = bar_rods(P)
        for g in (RZ, -RZ):
            out += [(np.array([RX, 0.0, g]), np.array([RX, 1.30, g]), 0.016, FRAME),
                    (np.array([RX - 0.12, 0.0, g]), np.array([RX + 0.12, 0.0, g]), 0.02, FRAME)]
        out += [(np.array([RX, 1.30, RZ]), np.array([RX, 1.30, -RZ]), 0.02, FRAME)]
        c, ax = bar_line(P)
        for g in (RZ, -RZ):          # the bar's sliding collars on the rails
            out.append((np.array([RX, c[1] - 0.03, g]), np.array([RX, c[1] + 0.03, g]), 0.026, LEVER))
        return out
    sp["extras"] = dict(sp["extras"], rods=rods)
    sp["frame_pts"] = sp["frame_pts"] + [np.array([RX, 1.32, RZ]), np.array([RX, 0.0, -RZ])]
    return sp

# ---------------- lying leg curl machine ----------------
BENCH_H = 0.36

def lying_leg_curl_machine():
    base = cached("batch6b", "lying-band-leg-curl")
    ex = dict(grip=FIST)
    lifted = []
    for n, P in base:
        q = P.q.copy(); q[PI["py"]] += BENCH_H
        lifted.append((n, fk(q) if False else solve(q, [], ex)))
    P0 = lifted[0][1]
    top = min(min(float(c[1] - r) for c, r in trunk(P) + [x for s in "NF" for x in side_spheres(P, s, "th")] if c[0] > P0["kneeN"][0] + 0.04) for _, P in lifted)
    x0, x1 = P0["kneeN"][0] + 0.05, P0["shoulderN"][0] + 0.02
    bench = dict(c=np.array([(x0 + x1) / 2, top - 0.03, 0.0]), ax=np.diag([(x1 - x0) / 2, 0.03, 0.15]), color=PAD)
    HT = lambda P, s: np.array([x1 + 0.08, top - 0.10, 0.22 if s == "N" else -0.22])
    stills = []
    for n, P in lifted:
        stills.append((n, rearm(P, handles_at(HT) + [(2, lambda P: self_collision(P))], ex)))
    PIV = np.array([P0["kneeN"][0], P0["kneeN"][1], 0.21])
    RR = 0.034
    def roller(P):
        cs = []
        for s in "NF":
            k, a = P["knee" + s], P["ankle" + s]
            d = unit(a - k)
            post = P["heel" + s] - P["toe" + s]; post = unit(post - (post @ d) * d)
            r_sh = LIMB_R["sh"][0] + (LIMB_R["sh"][1] - LIMB_R["sh"][0]) * 0.85
            cs.append((k + 0.85 * (a - k) + (r_sh + RR) * post, post))
        c = (cs[0][0] + cs[1][0]) / 2; c[2] = 0.0
        return fit_roller(c, unit(cs[0][1] + cs[1][1]), P, RR)
    def ells(P):
        c = roller(P)
        return [(c, np.column_stack([X * RR, Y * RR, Z * 0.15]), PAD)]
    def rods(P):
        c = roller(P)
        out = [(PIV, c + 0.16 * Z, 0.013, LEVER), (c - 0.16 * Z, c + 0.16 * Z, 0.01, FRAME)]
        yb = top - 0.065
        out.append((np.array([x0 + 0.02, yb, 0.0]), np.array([x1 - 0.02, yb, 0.0]), 0.025, FRAME))
        for xx in (x0 + 0.05, x1 - 0.05):
            out += [(np.array([xx, 0.0, 0.0]), np.array([xx, yb, 0.0]), 0.025, FRAME), (np.array([xx, 0.012, 0.2]), np.array([xx, 0.012, -0.2]), 0.02, FRAME)]
        out.append((PIV, np.array([PIV[0], yb, 0.21]), 0.016, FRAME))
        for s in "NF":
            h = HT(P, s)
            out += [(h - 0.05 * X, h + 0.05 * X, 0.012, GRIPC), (h - 0.05 * X, np.array([x1 - 0.04, yb, h[2]]), 0.012, FRAME)]
        return out
    def roll_gap(P):
        c = roller(P)
        return min(float(np.linalg.norm(np.array([cc[0] - c[0], cc[1] - c[1]]))) - rr - RR for s in "NF" for cc, rr in side_spheres(P, s, "sh"))
    checks = [chk("LC1", "straight", "Starts with the legs long", lambda P: min(P.knee("N"), P.knee("F")), 160, 180),
              chk("LC2", "curl", "Curls the heels up toward the glutes", lambda P: max(P.knee("N"), P.knee("F")), 55, 85),
              chk("LC3", "all", "Hips stay down on the bench", lambda P: float(np.linalg.norm(P.pelvis - P0.pelvis)), 0, 0.012, " H"),
              chk("LC4", "all", "Roller sits on the backs of the lower legs, above the heels", lambda P: abs(roll_gap(P)), 0, 0.012, " H"),
              wrist_chk()]
    ex = dict(ex, boxes=[bench], rods=rods, ellipsoids=ells)
    return spec("leg-curl-machine", "Lying leg curl machine", stills, checks, SIDECAM,
                [("straight", 550), ("middle", 350), ("curl", 600), ("middle", 350)], ex, pins=["hipN", "hipF"], pin_from="straight", stand=False, skip=("0.10",), turn_feet="",
                frame_pts=[np.array([x0, 0.0, 0.0]), np.array([x1, 0.0, 0.0])])

# ---------------- leg extension machine ----------------
LX_SEAT = dict(c=np.array([-0.07, 0.17, 0.0]), ax=np.diag([0.16, 0.17, 0.16]), color="#8E8578")

def seated_base(seat, lean=-6, knee=90, kz=0.08, extra=(), q0=None, ex=None):
    top = seat["c"][1] + seat["ax"][1, 1]; front = seat["c"][0] + seat["ax"][0, 0]
    t = [(5, lambda P: seat_gap(P, seat) * 100), (2, lambda P: (lean_fwd(P) - lean) / 3), (2, lambda P: P.pelvis[2] * 100),
         (2, lambda P: (P["kneeN"][0] - (front + 0.04)) * 100), (2, lambda P: float(P.lat_p() @ Y) * 100), (2, lambda P: float(P.lat_p() @ X) * 100)]
    t += [(2, lambda P, s=s: (P["knee" + s][1] - P["hip" + s][1] + 0.01) * 100) for s in "NF"]
    t += [(2, lambda P, s=s: (P["knee" + s][2] - (kz if s == "N" else -kz)) * 100) for s in "NF"]
    t += [(2, lambda P, s=s: (P["ankle" + s][2] - P["knee" + s][2]) * 100) for s in "NF"]
    t += flat_spine(3) + neutral_neck(3) + no_shrug() + [(3, lambda P: self_collision(P))] + list(extra)
    q = q0 if q0 is not None else q_from(**dict(STAND_Q, px=front - 0.30, py=top + 0.06, h_flexN=88, h_flexF=88, kneeN=knee, kneeF=knee))
    return t, q

def seat_handles(seat):
    top = seat["c"][1] + seat["ax"][1, 1]
    return lambda P, s: np.array([seat["c"][0] + 0.03, top + 0.035, (seat["ax"][2, 2] + 0.09) * (1 if s == "N" else -1)])

def fit_roller(c, n, P, RR, sides="NF"):
    """Slide a roller (axis along Z) along n until it just touches the lower legs."""
    for _ in range(4):
        g = min(float(np.linalg.norm(np.array([cc[0] - c[0], cc[1] - c[1]]))) - rr - RR for s in sides for cc, rr in side_spheres(P, s, "sh"))
        c = c - (g - 0.002) * n
    return c

def leg_extension_machine():
    ex = dict(grip=FIST, boxes=[LX_SEAT])
    HT = seat_handles(LX_SEAT)
    def pose(k, q0=None, pins=()):
        t, q = seated_base(LX_SEAT, q0=q0, extra=handles_at(HT) + [(3, lambda P, s=s: (P.knee(s) - k) / 4) for s in "NF"] +
                           [(1, lambda P, s=s: (deg_(P, "dorsi" + s) - 5) / 6) for s in "NF"] +
                           [(3, lambda P, s=s: b3.foot_turn_body(P, s) / 4) for s in "NF"] + list(pins))
        return solve(q, t, ex)
    bent = pose(92); bent = pose(92, bent.q)
    pins = keep(bent, ["hipN", "hipF", "kneeN", "kneeF", "neck", "headC"], 12)
    mid = pose(130, bent.q, pins); straight = pose(170, mid.q, pins)
    stills = [("bent", bent), ("middle", mid), ("straight", straight)]
    PIV = np.array([bent["kneeN"][0], bent["kneeN"][1], 0.21])
    RR = 0.034
    def roller(P):
        cs = []
        for s in "NF":
            k, a = P["knee" + s], P["ankle" + s]
            d = unit(a - k)
            fr = P["toe" + s] - P["heel" + s]; fr = unit(fr - (fr @ d) * d)
            r_sh = LIMB_R["sh"][0] + (LIMB_R["sh"][1] - LIMB_R["sh"][0]) * 0.8
            cs.append((k + 0.8 * (a - k) + (r_sh + RR) * fr, fr))
        c = (cs[0][0] + cs[1][0]) / 2; c[2] = 0.0
        return fit_roller(c, unit(cs[0][1] + cs[1][1]), P, RR)
    def ells(P):
        return [(roller(P), np.column_stack([X * RR, Y * RR, Z * 0.15]), PAD)]
    back = pad_against(trunk(bent), unit(bent["neck"] - bent.pelvis), bent.ant_t(), bent.pelvis + 0.20 * unit(bent["neck"] - bent.pelvis), 0.22)
    def rods(P):
        c = roller(P)
        out = [(PIV, c + 0.16 * Z, 0.013, LEVER), (c - 0.16 * Z, c + 0.16 * Z, 0.01, FRAME),
               (back["c"] - 0.03 * bent.ant_t(), np.array([back["c"][0] - 0.06, LX_SEAT["c"][1], 0.0]), 0.022, FRAME),
               (PIV, np.array([PIV[0] - 0.05, 0.0, 0.21]), 0.02, FRAME)]
        for s in "NF":
            h = HT(P, s)
            out += [(h - 0.05 * X, h + 0.05 * X, 0.012, GRIPC), (h - 0.05 * X, np.array([h[0] - 0.05, h[1] - 0.04, h[2]]), 0.012, FRAME)]
        return out
    def roll_gap(P):
        c = roller(P)
        return min(float(np.linalg.norm(np.array([cc[0] - c[0], cc[1] - c[1]]))) - rr - RR for s in "NF" for cc, rr in side_spheres(P, s, "sh"))
    checks = [chk("LX1", "bent", "Starts with the knees bent about 90°", lambda P: max(P.knee("N"), P.knee("F")), 82, 100),
              chk("LX2", "straight", "Kicks the legs out almost straight", lambda P: min(P.knee("N"), P.knee("F")), 160, 178),
              chk("LX3", "all", "Thighs stay down on the seat", lambda P: abs(seat_gap(P, LX_SEAT)), 0, 0.01, " H"),
              chk("LX4", "all", "Knees stay lined up with the machine's pivot", lambda P: max(float(np.linalg.norm(P["knee" + s][:2] - bent["knee" + s][:2])) for s in "NF"), 0, 0.012, " H"),
              chk("LX5", "all", "Roller pad on the front of the lower shins, above the ankles", lambda P: abs(roll_gap(P)), 0, 0.012, " H"),
              chk("LX6", "all", "Back against the pad, sitting tall", lean_fwd, -12, 2),
              chk("LX7", "all", "Toes point up the same way as the knees (not turned out)", lambda P: max(b3.foot_turn_body(P, s) for s in "NF"), 0, 20), wrist_chk()]
    ex = dict(ex, boxes=[LX_SEAT, back], rods=rods, ellipsoids=ells)
    return spec("leg-extension-machine", "Leg extension machine", stills, checks, SIDECAM,
                [("bent", 550), ("middle", 350), ("straight", 600), ("middle", 350)], ex, pins=["hipN", "hipF"], pin_from="bent", skip=("0.10",), turn_feet="")

# ---------------- standing calf raise machine ----------------
STEP_H = 0.15

def standing_calf_raise_machine():
    ex = dict(grip=FIST)
    BX = 0.0
    T = lambda P, s: P["shoulder" + s] + 0.09 * X + 0.06 * Y + (0.05 if s == "N" else -0.05) * Z
    def pose(dorsi, q0=None, toe_at=None):
        if toe_at is None:     # heels down: the foot pivots on the ball of the foot at the step edge
            contact = [(6, lambda P, s=s: list((ball(P, s) - np.array([BX, STEP_H, 0.09 if s == "N" else -0.09])) * 100)) for s in "NF"]
        else:                  # up on the toes: the toes carry the weight (the rig's foot has no toe joint)
            contact = [(6, lambda P, s=s: list((P["toe" + s] - toe_at[s]) * 100)) for s in "NF"]
        t = contact + \
            [(3, lambda P, s=s: (deg_(P, "dorsi" + s) - dorsi) / 3) for s in "NF"] + \
            [(3, lambda P, s=s: (P.knee(s) - 176) / 4) for s in "NF"] + \
            [(3, lambda P, s=s: float((P["toe" + s] - P["heel" + s]) @ Z) * 100) for s in "NF"] + \
            [(3, lambda P: (P.com()[0] - BX - (0.012 if toe_at is not None else 0.0)) * 100), (3, lambda P: lean_fwd(P) / 3), (2, lambda P: P.pelvis[2] * 100),
             (2, lambda P: float(P.lat_p() @ Y) * 100), (2, lambda P: float(P.lat_p() @ X) * 100)] + flat_spine(3) + neutral_neck(3) + no_shrug(3) + \
            [(4, lambda P, s=s: list((dumbbell(P, s)[0] - T(P, s)) * 100)) for s in "NF"] + grip_axis(X) + wrist_lock() + [(2, lambda P: self_collision(P))]
        q = q_from(**dict(STAND_Q, py=0.535 + STEP_H)) if q0 is None else q0
        return solve(q, t, ex)
    down = pose(24); down = pose(24, down.q)
    TOE = {s: np.array([down["toe" + s][0], STEP_H, down["toe" + s][2]]) for s in "NF"}
    up = pose(-30, down.q, TOE)
    stills = [("heels down", down), ("on toes", up)]
    step = dict(c=np.array([BX + 0.12, STEP_H / 2, 0.0]), ax=np.diag([0.12, STEP_H / 2, 0.24]), color=FOOTPLATE)
    RXX = down["shoulderN"][0] - 0.24
    def pads(P):
        return [dict(c=P["shoulder" + s] + 0.058 * Y + 0.01 * X, ax=np.diag([0.075, 0.02, 0.055]), color=PAD) for s in "NF"]
    def rods(P):
        out = []
        y = P["shoulderN"][1] + 0.058
        for g in (0.16, -0.16):
            out += [(np.array([RXX, 0.0, g * 1.5]), np.array([RXX, 1.35, g * 1.5]), 0.02, FRAME)]
        for s in "NF":
            sh = P["shoulder" + s]
            out += [(np.array([RXX, y, (0.24 if s == "N" else -0.24)]), np.array([sh[0] - 0.06, y, sh[2]]), 0.016, LEVER)]
            c = T(P, s)
            out += [(c - 0.05 * X, c + 0.05 * X, 0.012, GRIPC), (c - 0.05 * X, np.array([sh[0] + 0.02, y, c[2]]), 0.012, FRAME)]
        out += [(np.array([RXX, 1.35, 0.24]), np.array([RXX, 1.35, -0.24]), 0.02, FRAME)]
        return out
    def pad_fit(P):     # shoulder pads rest on the shoulders, not in them and not floating
        return max(abs(pen_of([(P["shoulder" + s], 0.037)], [p]) - 0.0) for s, p in zip("NF", pads(P)))
    checks = [chk("SC1", "all", "Front of the feet stay planted on the step (on it, not in it or sliding)",
                  lambda P: max(abs(min(ball(P, s)[1], P["toe" + s][1]) - STEP_H) + abs(P["toe" + s][0] - TOE[s][0]) for s in "NF"), 0, 0.012, " H"),
              chk("SC2", "heels down", "Heels drop below the step (calf stretch)", lambda P: max(P["heel" + s][1] for s in "NF") - STEP_H, -0.08, -0.015, " H"),
              chk("SC3", "on toes", "Rises high onto the toes", lambda P: min(P["heel" + s][1] for s in "NF") - STEP_H, 0.05, 0.2, " H"),
              chk("SC4", "all", "Knees straight but soft, body tall", lambda P: min(P.knee("N"), P.knee("F")), 168, 180),
              chk("SC5", "all", "Body stacked over the balls of the feet", lambda P: abs(P.com()[0] - BX), 0, 0.035, " H"),
              chk("SC6", "all", "Heels off the back edge of the step", lambda P: max(P["heel" + s][0] for s in "NF") - (BX - 0.005), -0.3, -0.03, " H"),
              wrist_chk()]
    ex = dict(ex, boxes=[step], draw_boxes=pads, rods=rods)
    return spec("standing-calf-raise-machine", "Standing calf raise machine", stills, checks, SIDECAM, [("heels down", 600), ("on toes", 650)], ex,
                pins=[], stand=False, skip=("0.10",), frame_pts=[np.array([RXX, 1.37, 0.0]), np.array([BX + 0.24, -0.02, 0.24]), np.array([RXX, -0.02, 0.24])])

# ---------------- seated calf raise machine ----------------
SC_SEAT = dict(c=np.array([-0.07, 0.192, 0.0]), ax=np.diag([0.16, 0.192, 0.16]), color="#8E8578")
SC_STEP = 0.14

def seated_calf_raise_machine():
    ex = dict(grip=FIST, boxes=[SC_SEAT])
    FOOT_Z = 0.09
    TOPY = SC_SEAT["c"][1] + SC_SEAT["ax"][1, 1]
    tb, q0 = seated_base(SC_SEAT, lean=0, kz=FOOT_Z, extra=[(5, lambda P: lean_fwd(P) / 3)] + [(3, lambda P, s=s: (P.knee(s) - 90) / 4) for s in "NF"] +
                         [(4, lambda P: (P.pelvis[1] - TOPY - 0.05) * 100), (3, lambda P: (P.pelvis[0] - SC_SEAT["c"][0] + 0.03) * 100)])
    sit0 = solve(q0, tb, ex); sit0 = solve(sit0.q, tb, ex)                 # sitting, feet hanging (as on the leg extension)
    t0 = tb + [(4, lambda P, s=s: (ball(P, s)[1] - SC_STEP) * 100) for s in "NF"] + [(2, lambda P, s=s: (deg_(P, "dorsi" + s) - 12) / 4) for s in "NF"]
    sit = solve(sit0.q, t0, ex)                                             # then the balls of the feet onto the plate
    BALL = {s: np.array([ball(sit, s)[0], SC_STEP, ball(sit, s)[2]]) for s in "NF"}
    def pad(P):
        cs = []
        for s in "NF":
            h, k = P["hip" + s], P["knee" + s]
            d = unit(k - h)
            up = unit(Y - (Y @ d) * d)
            r = LIMB_R["th"][0] + (LIMB_R["th"][1] - LIMB_R["th"][0]) * 0.8
            cs.append(h + 0.8 * (k - h) + (r + 0.022) * up)
        c = (cs[0] + cs[1]) / 2; c[2] = 0.0
        d = unit(P["kneeN"] - P["hipN"]); up = unit(Y - (Y @ d) * d)
        b = dict(c=c, ax=np.column_stack([d * 0.05, up * 0.022, Z * 0.17]), color=PAD)
        g = pen_of([x for s in "NF" for x in side_spheres(P, s, "th")], [b])
        b["c"] = b["c"] + g * up
        return b
    HT = lambda P, s: pad(P)["c"] + 0.035 * Y + (0.21 if s == "N" else -0.21) * Z
    HOLD = ["hipN", "hipF", "neck", "headC", "elbowN", "elbowF", "wristN", "wristF"]
    def pose(dorsi, q, toe_at=None):
        if toe_at is None:
            contact = [(6, lambda P, s=s: list((ball(P, s) - BALL[s]) * 100)) for s in "NF"]
        else:
            contact = [(6, lambda P, s=s: list((P["toe" + s] - toe_at[s]) * 100)) for s in "NF"]
        t = keep(sit, HOLD, 15) + flat_spine(5) + contact + \
            [(3, lambda P, s=s: (deg_(P, "dorsi" + s) - dorsi) / 3) for s in "NF"] + \
            [(1, lambda P, s=s: float(unit(P["toe" + s] - P["heel" + s]) @ Z) * 30) for s in "NF"] + \
            [(3, lambda P, s=s: (P.knee(s) - 92) / 4) for s in "NF"]
        L = solve(q, t, ex)
        hs = {s: HT(L, s) for s in "NF"}
        return rearm(L, [(4, lambda P, s=s: list((dumbbell(P, s)[0] - hs[s]) * 100)) for s in "NF"] + grip_axis(X) + wrist_lock() +
                     [(3, lambda P: self_collision(P))], ex)
    down = pose(18, sit.q)
    TOE = {s: np.array([down["toe" + s][0], SC_STEP, down["toe" + s][2]]) for s in "NF"}
    up = pose(-28, down.q, TOE)
    stills = [("heels down", down), ("heels up", up)]
    bx = min(b[0] for b in BALL.values())
    step = dict(c=np.array([bx + 0.12, SC_STEP / 2, 0.0]), ax=np.diag([0.12, SC_STEP / 2, 0.22]), color=FOOTPLATE)
    PIV = np.array([bx + 0.32, 0.40, 0.0])
    def rods(P):
        p = pad(P)
        out = [(p["c"] + 0.05 * X, PIV, 0.02, LEVER), (PIV, np.array([PIV[0], 0.0, 0.0]), 0.025, FRAME)]
        for s in "NF":
            h = HT(P, s)
            out += [(h - 0.04 * X, h + 0.04 * X, 0.012, GRIPC), (h, h - 0.035 * Y, 0.01, FRAME)]
        return out
    checks = [chk("SR1", "all", "Front of the feet stay planted on the footplate (on it, not in it or sliding)",
                  lambda P: max(abs(min(ball(P, s)[1], P["toe" + s][1]) - SC_STEP) + abs(P["toe" + s][0] - TOE[s][0]) for s in "NF"), 0, 0.012, " H"),
              chk("SR2", "heels down", "Heels drop below the plate (calf stretch)", lambda P: max(P["heel" + s][1] for s in "NF") - SC_STEP, -0.08, -0.012, " H"),
              chk("SR3", "heels up", "Heels lift high", lambda P: min(P["heel" + s][1] for s in "NF") - SC_STEP, 0.04, 0.2, " H"),
              chk("SR4", "all", "Knees bent about 90°", lambda P: max(abs(P.knee(s) - 90) for s in "NF"), 0, 12),
              chk("SR5", "all", "Sitting tall", lean_fwd, -6, 8),
              chk("SR6", "all", "Knee pad rests on the thighs, not pressing into them", lambda P: pen_of([x for s in "NF" for x in side_spheres(P, s, "th")], [pad(P)]), 0, 0.008, " H"),
              wrist_chk()]
    ex = dict(ex, boxes=[SC_SEAT, step], draw_boxes=lambda P: [pad(P)], rods=rods)
    return spec("seated-calf-raise-machine", "Seated calf raise machine", stills, checks, SIDECAM, [("heels down", 600), ("heels up", 650)], ex,
                pins=["hipN", "hipF"], pin_from="heels down", skip=("0.10",), frame_pts=[np.array([PIV[0], -0.02, 0.22]), np.array([SC_SEAT["c"][0] - 0.16, -0.02, 0.16])])

# ---------------- hip abduction / adduction machines ----------------
AB_SEAT = dict(c=np.array([-0.07, 0.19, 0.0]), ax=np.diag([0.16, 0.19, 0.19]), color="#8E8578")

def thigh_foot(P, s):
    """Angle (deg) between the foot and the thigh seen from above: on these machines the feet ride on the moving arms."""
    f = P["toe" + s] - P["heel" + s]; f[1] = 0
    t = P["knee" + s] - P["hip" + s]; t[1] = 0
    return math.degrees(math.acos(max(-1, min(1, float(unit(f) @ unit(t))))))

def hip_machine(slug, name, kind):
    ex = dict(grip=FIST, boxes=[AB_SEAT])
    HT = seat_handles(AB_SEAT)
    def pose(kz, q0=None, pins=()):
        t, q = seated_base(AB_SEAT, lean=-4, kz=kz, q0=q0, extra=handles_at(HT) + [(3, lambda P, s=s: (P.knee(s) - 92) / 4) for s in "NF"] +
                           [(3, lambda P, s=s: (P["ankle" + s][0] - P["knee" + s][0] + 0.02) * 100) for s in "NF"] +
                           [(3, lambda P, s=s: (P["heel" + s][1] - P["toe" + s][1]) * 100) for s in "NF"] +
                           [(3, lambda P, s=s: thigh_foot(P, s) / 4) for s in "NF"] +
                           [(4, lambda P, s=s: (P["knee" + s][2] - (kz if s == "N" else -kz)) * 100) for s in "NF"] +
                           [(4, lambda P, s=s: (P["ankle" + s][2] - P["knee" + s][2]) * 100) for s in "NF"] + list(pins))
        return solve(q, t, ex)
    closed = pose(0.075); closed = pose(0.075, closed.q)
    pins = keep(closed, ["hipN", "hipF", "neck", "headC", "chest"], 30)
    open_ = pose(0.235, closed.q, pins)
    stills = [("knees together", closed), ("knees apart", open_)] if kind == "abd" else [("knees apart", open_), ("knees together", closed)]
    def pads(P):
        out = []
        for s in "NF":
            k = P["knee" + s]; h = P["hip" + s]
            d = unit(k - h); d[1] = 0; d = unit(d)
            lat = unit(np.cross(Y, d)) * (1 if s == "N" else -1)       # outward from the body midline
            lat = lat if float(lat @ Z) * (1 if s == "N" else -1) > 0 else -lat
            side = lat if kind == "abd" else -lat
            r = LIMB_R["th"][1] + 0.004
            out.append(dict(c=k - 0.05 * d + (r + 0.018) * side, ax=np.column_stack([d * 0.07, Y * 0.06, side * 0.018]), color=PAD))
        return out
    def rods(P):
        out = []
        for s, p in zip("NF", pads(P)):
            piv = np.array([AB_SEAT["c"][0] + AB_SEAT["ax"][0, 0] - 0.02, AB_SEAT["c"][1] + AB_SEAT["ax"][1, 1] - 0.10, 0.0])
            out += [(p["c"] - 0.06 * Y, np.array([p["c"][0], piv[1], p["c"][2]]), 0.014, LEVER),
                    (np.array([p["c"][0], piv[1], p["c"][2]]), piv, 0.014, LEVER)]
            fr = (P["heel" + s] + P["toe" + s]) / 2 - 0.015 * Y
            out += [(fr - 0.08 * X, fr + 0.08 * X, 0.012, FRAME), (fr, np.array([p["c"][0], piv[1], p["c"][2]]), 0.01, LEVER)]
            h = HT(P, s)
            out += [(h - 0.05 * X, h + 0.05 * X, 0.012, GRIPC), (h - 0.05 * X, np.array([h[0] - 0.05, h[1] - 0.04, h[2]]), 0.012, FRAME)]
        return out
    back = pad_against(trunk(closed), unit(closed["neck"] - closed.pelvis), closed.ant_t(), closed.pelvis + 0.20 * unit(closed["neck"] - closed.pelvis), 0.22)
    gap = lambda P: max(abs(-0.0 + min(box_pen(c, r, p) for c, r in side_spheres(P, s, "th")[-2:]) ) for s, p in zip("NF", pads(P)))
    checks = [chk("HM1", "knees apart", "Knees pushed wide apart", lambda P: abs(P["kneeN"][2] - P["kneeF"][2]), 0.38, 0.6, " H"),
              chk("HM2", "knees together", "Knees brought together", lambda P: abs(P["kneeN"][2] - P["kneeF"][2]), 0.12, 0.18, " H"),
              chk("HM3", "all", "Shins upright, feet on the footrests under the knees", lambda P: max(abs(P["ankle" + s][2] - P["knee" + s][2]) for s in "NF"), 0, 0.02, " H"),
              chk("HM4", "all", "Sitting tall with the back on the pad, hips still", lambda P: float(np.linalg.norm(P.pelvis - closed.pelvis)), 0, 0.01, " H"),
              chk("HM5", "all", "Thighs stay on the seat", lambda P: abs(seat_gap(P, AB_SEAT)), 0, 0.01, " H"),
              chk("HM6", "all", "Feet point the same way as the knees (they ride on the machine's arms)", lambda P: max(thigh_foot(P, s) for s in "NF"), 0, 10),
              wrist_chk()]
    ex = dict(ex, boxes=[AB_SEAT, back], draw_boxes=pads, rods=rods)
    loop = [(n, 650) for n, _ in stills]
    return spec(slug, name, stills, checks, FRONT34, loop, ex, pins=["hipN", "hipF"], pin_from=stills[0][0], skip=("0.10", "0.11"))

EX = {
    "leg-press": leg_press, "single-leg-leg-press": single_leg_leg_press, "hack-squat": hack_squat,
    "smith-machine-split-squat": smith_split_squat, "leg-curl-machine": lying_leg_curl_machine,
    "leg-extension-machine": leg_extension_machine, "standing-calf-raise-machine": standing_calf_raise_machine,
    "leg-press-calf-raise": leg_press_calf_raise, "seated-calf-raise-machine": seated_calf_raise_machine,
    "hip-abduction-machine": lambda: hip_machine("hip-abduction-machine", "Hip abduction machine", "abd"),
    "hip-adduction-machine": lambda: hip_machine("hip-adduction-machine", "Hip adduction machine", "add"),
}
ONE_SIDE = ["single-leg-leg-press", "smith-machine-split-squat"]

def evaluate(sp): return b4d.evaluate(sp)

def render(sp):
    os.makedirs(os.path.join(OUT, sp["slug"]), exist_ok=True)
    old = b2a.OUT; b2a.OUT = OUT
    try:
        return b2a.render(sp)
    finally:
        b2a.OUT = old

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for slug in sys.argv[1:] or list(EX):
        t = time.time()
        try:
            sp = EX[slug](); rows = evaluate(sp); files = render(sp)
        except Exception:
            print("ERROR", slug); traceback.print_exc(); continue
        bad = [x for x in rows if not x["ok"]]
        print(f"{slug:28} {len(rows)-len(bad):3}/{len(rows)}  {time.time()-t:6.1f}s  " + "; ".join(f'{b["id"]}@{b["still"]} {b["text"][:30]}={b["value"]:.3g}' for b in bad), flush=True)
        json.dump(dict(slug=slug, name=sp["name"], rows=rows, files=files), open(os.path.join(OUT, slug, "result.json"), "w"), default=float)
