"""Side lunge, archer push-up and plank shoulder taps on the constrained IK rig."""
from paths import OUT_ROOT
import os, sys, json, math, time, traceback
import numpy as np
from PIL import Image
from rig import hand_turn, keep_hands, fk, q_from, solve_rig, mirror_q, deg, PI, self_collision, LO, HI
from model3d import unit, ang
from draw3d import FRONT_CAM, TOP, Camera, fit_frame, penetration3
from zdraw import render_z, coverage_z

def HIGH34():                     # raised side three-quarter view (near side, a little toward the head)
    return Camera([-0.55, -0.45, -1], dist=3.0)
from draw import render_png
import front as F

OUT = os.path.join(OUT_ROOT, "batch1")
Y = np.array([0, 1.0, 0])

def y_(name, y, w=2):
    return (w, lambda P: (P[name][1] - y) * 100)

def at_(name, xyz, w=3):
    xyz = np.asarray(xyz, float).copy()
    return (w, lambda P: list((P[name] - xyz) * 100))

def keep(P, names, w=4):
    return [at_(n, P[n], w) for n in names]

def toe_out(P, s):           # toes turned out from straight ahead, degrees
    f = unit(P["toe" + s] - P["heel" + s]); f[1] = 0; f = unit(f)
    return math.degrees(math.atan2(abs(f[2]), f[0]))

def knee_over_toes(P, s):    # sideways distance of the knee from the line heel->toe (seen from above)
    h, t, k = P["heel" + s].copy(), P["toe" + s].copy(), P["knee" + s].copy()
    h[1] = t[1] = k[1] = 0
    d = unit(t - h)
    v = k - h
    return float(np.linalg.norm(v - (v @ d) * d))

def lean(P):
    return math.degrees(math.acos(max(-1, min(1, float(P.up_t() @ Y)))))

def clasp_terms():
    def wrist_spot(P, s, g):
        c = P["neck"] - 0.13 * P.up_t() + 0.20 * P.ant_t() + g * 0.045 * P.lat_s()
        return list((P["wrist" + s] - c) * 100)
    return [(1, lambda P: wrist_spot(P, "N", 1)), (1, lambda P: wrist_spot(P, "F", -1)),
            (0.7, lambda P: list((unit(P["handN"] - P["wristN"]) - unit(-P.lat_s() + 0.3 * P.up_t())) * 5)),
            (0.7, lambda P: list((unit(P["handF"] - P["wristF"]) - unit(P.lat_s() + 0.3 * P.up_t())) * 5)),
            (0.5, lambda P: (P["elbowN"][1] - P["wristN"][1] + 0.03) * 100), (0.5, lambda P: (P["elbowF"][1] - P["wristF"][1] + 0.03) * 100)]

def side_tilt(P):            # torso tilt to the side, seen from the front (degrees)
    u = P.up_t()
    return math.degrees(math.atan2(abs(u[2]), u[1]))

def head_roll(P):            # head tipped toward a shoulder (degrees)
    f = unit(P["headF"] - P["headC"]); up = unit(P["headC"] - P["neck"])
    lat = np.cross(up, f)
    return abs(math.degrees(math.asin(max(-1, min(1, float(lat @ Y))))))

def hips_square():
    """Hips and chest face straight ahead: no turning or tilting sideways (forward lean is allowed)."""
    return [(2, lambda P: float(P.lat_p() @ np.array([1.0, 0, 0])) * 100), (2, lambda P: float(P.lat_p() @ Y) * 100),
            (2, lambda P: side_tilt(P) / 3), (2, lambda P: head_roll(P) / 3)]

def side_lunge():
    flat = lambda: [y_("heelN", 0), y_("toeN", 0), y_("heelF", 0), y_("toeF", 0)]
    turn = lambda a: [(1, lambda P, s=s: (toe_out(P, s) - a) / 5) for s in "NF"]
    q0 = q_from(py=0.535, h_rotN=12, h_rotF=12, s_flexN=40, s_flexF=40, s_abdN=20, s_abdF=20, elbowN=110, elbowF=110)
    stand = solve_rig(q0, flat() + turn(15) + clasp_terms() + hips_square() + [(1, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.13) * 100),
                                                              (1, lambda P: (P.knee("N") - 179) / 10), (1, lambda P: (P.knee("F") - 179) / 10)])
    q1 = stand.q.copy(); q1[PI["h_abdN"]] = math.radians(22)
    step = solve_rig(q1, flat() + turn(22) + clasp_terms() + hips_square() + [(2, lambda P: (P["ankleN"][2] - P["ankleF"][2] - 0.50) * 100),
                                                             (2, lambda P: (P["ankleF"][2] - stand["ankleF"][2]) * 100),
                                                             (1, lambda P: (P.knee("N") - 178) / 10), (1, lambda P: (P.knee("F") - 178) / 10),
                                                             (1, lambda P: (P.pelvis[2] - (P["ankleN"][2] + P["ankleF"][2]) / 2) * 100),
                                                             (1, lambda P: lean(P) / 5)])
    pins = keep(step, ["heelN", "toeN", "heelF", "toeF"], w=14)
    hx = (step["heelN"][0] + step["toeN"][0]) / 2
    def bottom_terms(t):
        return pins + clasp_terms() + hips_square() + [(2, lambda P: (P.knee("N") - (178 - 88 * t)) / 8), (1, lambda P: (P.knee("F") - 178) / 10),
                                       (2, lambda P: (P.pelvis[1] - (step.pelvis[1] + (P["kneeN"][1] + 0.075 - step.pelvis[1]) * t)) * 100),
                                       (2, lambda P: float(unit(P["headF"] - P["headC"]) @ Y) * 100),          # eyes level, looking ahead
                                       (2, lambda P: knee_over_toes(P, "N") * 100), (1, lambda P: (lean(P) - 22 * t) / 6),
                                       (2, lambda P: (P.com()[2] - (step.com()[2] + (P["ankleN"][2] - 0.08 - step.com()[2]) * t)) * 100),
                                       (1, lambda P: (P.com()[0] - hx) * 100)]
    q = step.q.copy()
    for t in np.linspace(0.25, 1.0, 4):
        P = solve_rig(q, bottom_terms(t)); q = P.q
    bottom = P
    middle = solve_rig((step.q + bottom.q) / 2, pins + clasp_terms() + hips_square() + [(2, lambda P: (P.pelvis[1] - (step.pelvis[1] + bottom.pelvis[1]) / 2) * 100),
                                                                         (2, lambda P: knee_over_toes(P, "N") * 100), (1, lambda P: (P.knee("F") - 178) / 10),
                                                                         (1, lambda P: (lean(P) - 11) / 6)])
    checks = [F.chk("SL1", "stand", "Feet together (ankle gap)", lambda P: abs(P["ankleN"][2] - P["ankleF"][2]), 0.08, 0.18, " H"),
              F.chk("SL2", "step", "Big step out (ankle gap)", lambda P: abs(P["ankleN"][2] - P["ankleF"][2]), 0.40, 0.56, " H"),
              F.chk("SL3", "bottom", "Bent knee about 90°", lambda P: P.knee("N"), 75, 105),
              F.chk("SL4", "bottom", "Thigh close to parallel (hip above knee)", lambda P: P.pelvis[1] - P["kneeN"][1], -0.02, 0.10, " H"),
              F.chk("SL5", "middle", "Knee travels over the toes (sideways gap)", lambda P: knee_over_toes(P, "N"), 0, 0.035, " H"),
              F.chk("SL5", "bottom", "Knee travels over the toes (sideways gap)", lambda P: knee_over_toes(P, "N"), 0, 0.035, " H"),
              F.chk("SL6", "bottom", "Other leg straight", lambda P: P.knee("F"), 165, 180),
              F.chk("SL7", "bottom", "Chest up (torso lean)", lean, 8, 35),
              F.chk("SL8", "all", "Feet flat", lambda P: max(abs(P[k][1]) for k in ("heelN", "toeN", "heelF", "toeF")), 0, 0.006, " H"),
              F.chk("SL9", "all", "Toes turned out a little", lambda P: max(toe_out(P, "N"), toe_out(P, "F")), 5, 35),
              F.chk("SL10", "bottom", "Weight shifted toward the bent leg (COM sideways from its ankle; reference photo ~0.12 H)", lambda P: abs(P.com()[2] - P["ankleN"][2]), 0, 0.12, " H"),
              F.chk("SL11", "all", "Hands together in front of the chest", lambda P: float(np.linalg.norm(P["wristN"] - P["wristF"])), 0.04, 0.12, " H"),
              F.chk("SL13", "all", "Torso upright side to side", side_tilt, 0, 8),
              F.chk("SL14", "all", "Head level (not tipped to a shoulder)", head_roll, 0, 8),
              F.chk("SL12", "all", "Hips square to the front (no turn or tilt)", lambda P: math.degrees(math.asin(min(1, math.hypot(float(P.lat_p()[0]), float(P.lat_p()[1]))))), 0, 8)]
    loop = [("stand", 500), ("step", 400), ("middle", 300), ("bottom", 650), ("middle", 300), ("step", 400), ("stand", 500),
            ("step*", 400), ("middle*", 300), ("bottom*", 650), ("middle*", 300), ("step*", 400)]
    return dict(extras=dict(grip={"N": "fist", "F": "fist"}), camera=FRONT_CAM, slug="side-lunge", name="Side lunge", stills=[("stand", stand), ("step", step), ("middle", middle), ("bottom", bottom)],
                pins=["heelN", "toeN", "heelF", "toeF"], pin_from="step", checks=checks, loop=loop)

PRONE = dict(rz=-math.pi / 2 + math.radians(17))      # body horizontal, face down, head toward +x, ~17° incline

def prone_q(**kw):
    base = dict(px=0.0, py=0.30, rz=PRONE["rz"], s_flexN=85, s_flexF=85, dorsiN=0, dorsiF=0, pronN=160, pronF=160)
    base.update(kw)
    return q_from(**base)

def body_line(P):
    a = (P["ankleN"] + P["ankleF"]) / 2
    return ang(a, P.pelvis, P["neck"])

def straight_body():
    return [(2, lambda P: (body_line(P) - 180) / 5), (2, lambda P: abs(P["hipN"][1] - P["hipF"][1]) * 100),
            (1, lambda P: (P.knee("N") - 180) / 10), (1, lambda P: (P.knee("F") - 180) / 10)]

def flat_hand(s, out_dir):
    return [y_("wrist" + s, 0.03), y_("hand" + s, 0.012, 1),
            (1, lambda P: list((unit(P["hand" + s] - P["wrist" + s]) * np.array([1, 0, 1]) - np.asarray(out_dir)) * 5)),
            (1, lambda P: (1 + float(P.frames["hand" + s] @ np.array([1.0, 0, 0]) @ np.array([0, 1.0, 0]))) * 10)]     # palm flat on the floor

def tuck(P, s):              # upper arm vs the body axis seen from above the back (0 = along the body toward the feet)
    v = P["elbow" + s] - P["shoulder" + s]
    axis = -P.up_t()
    lat = P.lat_s()
    return math.degrees(math.atan2(abs(v @ lat), max(1e-6, v @ axis)))

ARCHER_YAW = {"N": 20, "F": 75}     # fingers turned out from straight ahead, degrees: working hand nearly
                                    # forward (elbow can point back), straight-arm hand turned out (arm ends low
                                    # and out to the side). Loop shows one side so the hands never have to turn.

def archer():
    yN, yF = math.radians(ARCHER_YAW["N"]), math.radians(ARCHER_YAW["F"])
    on_toes = [y_("toeN", 0.0), y_("toeF", 0.0)]
    feet = [(1, lambda P: (P["toeN"][2] - 0.07) * 100), (1, lambda P: (P["toeF"][2] + 0.07) * 100)]
    hands = flat_hand("N", np.array([math.cos(yN), 0, math.sin(yN)])) + flat_hand("F", np.array([math.cos(yF), 0, -math.sin(yF)]))
    wide = [(2, lambda P: (P["wristN"][2] - 0.31) * 100), (2, lambda P: (P["wristF"][2] + 0.31) * 100),
            (1, lambda P: (P["wristN"][0] - P["shoulderN"][0]) * 100), (1, lambda P: (P["wristF"][0] - P["shoulderF"][0]) * 100)]
    straight_arms = [(1, lambda P: (P.elbow("N") - 176) / 8), (1, lambda P: (P.elbow("F") - 176) / 8)]
    top = solve_rig(prone_q(s_abdN=55, s_abdF=55), on_toes + feet + hands + wide + straight_body() + straight_arms)
    pins = keep(top, ["wristN", "wristF", "handN", "handF", "toeN", "toeF"]) + keep_hands(top, "NF", w=2) + \
           [(3, lambda P, n=n, v=top.q[PI[n]]: math.degrees(P.q[PI[n]] - v) / 4) for n in ("h_rotN", "h_rotF", "invN", "invF", "h_abdN", "h_abdF")]   # legs stay square; only the upper body shifts
    # working arm = N: elbow bends back toward the feet (~45° tuck), other arm (F) stays straight
    work = [(1, lambda P: (tuck(P, "N") - 45) / 8), (2, lambda P: (P.elbow("F") - 176) / 8),
            (1, lambda P: (P["chest"][2] - 0.55 * P["wristN"][2]) * 100)]
    q = top.q.copy(); q[PI["elbowN"]] = max(q[PI["elbowN"]], math.radians(20))     # start off the hinge stop so the solver can bend it
    for t in np.linspace(0.25, 1.0, 4):
        d = top["chest"][1] + (0.055 - top["chest"][1]) * t
        P = solve_rig(q, pins + straight_body() + work + [(2, lambda P, d=d: (P["chest"][1] - d) * 100)]); q = P.q
    bottom = P
    middle = solve_rig((top.q + bottom.q) / 2, pins + straight_body() + work[:2] +
                       [(2, lambda P: (P["chest"][1] - (top["chest"][1] + bottom["chest"][1]) / 2) * 100)])
    checks = [F.chk("A1", "top", "Hands much wider than shoulders (hand gap / shoulder gap)", lambda P: abs(P["wristN"][2] - P["wristF"][2]) / 0.2, 2.5, 3.6, "x"),
              F.chk("A2", "top", "Both arms straight", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              F.chk("A3", "bottom", "Working elbow well bent", lambda P: P.elbow("N"), 50, 100),
              F.chk("A3b", "bottom", "Working elbow points back toward the feet (tuck from body)", lambda P: tuck(P, "N"), 25, 65),
              F.chk("A4", "all", "Other arm straight out to the side", lambda P: P.elbow("F"), 162, 180),
              F.chk("A5", "bottom", "Chest a fist from the floor", lambda P: P["chest"][1], 0.03, 0.08, " H"),
              F.chk("A6", "bottom", "Chest moves over the working hand (shift)", lambda P: P["chest"][2] / P["wristN"][2], 0.35, 0.9, "x"),
              F.chk("A7", "all", "Body straight line", body_line, 168, 180),
              F.chk("A8", "all", "Hips level", lambda P: abs(P["hipN"][1] - P["hipF"][1]), 0, 0.02, " H")]
    loop = [("top", 600), ("middle", 300), ("bottom", 600), ("middle", 300)]
    return dict(camera=TOP, slug="archer-push-up", name="Archer push-up", stills=[("top", top), ("middle", middle), ("bottom", bottom)],
                pins=["wristN", "wristF", "toeN", "toeF"], pin_from="top", planted_hands="NF", loop_planted={"top": "NF", "middle": "NF", "bottom": "NF"}, checks=checks, loop=loop)

def shoulder_taps():
    on_toes = [y_("toeN", 0.0), y_("toeF", 0.0), (1, lambda P: (P["toeN"][2] - 0.13) * 100), (1, lambda P: (P["toeF"][2] + 0.13) * 100)]
    hands = flat_hand("N", np.array([1.0, 0, 0])) + flat_hand("F", np.array([1.0, 0, 0]))
    under = [(1, lambda P: (P["wristN"][2] - 0.12) * 100), (1, lambda P: (P["wristF"][2] + 0.12) * 100),
             (1, lambda P: (P["wristN"][0] - P["shoulderN"][0]) * 100), (1, lambda P: (P["wristF"][0] - P["shoulderF"][0]) * 100),
             (1, lambda P: (P.elbow("N") - 176) / 8), (1, lambda P: (P.elbow("F") - 176) / 8)]
    plank = solve_rig(prone_q(s_abdN=5, s_abdF=5), on_toes + hands + under + straight_body())
    pins = keep(plank, ["wristF", "handF", "toeN", "toeF"]) + keep_hands(plank, "F")
    def tap_point(P):        # front of the opposite shoulder (faces the floor in a plank), reached under the chin
        return P["shoulderF"] + 0.05 * P.ant_t() + 0.01 * P.lat_s()
    q0 = plank.q.copy(); q0[PI["elbowN"]] = math.radians(120); q0[PI["s_abdN"]] = math.radians(-10)
    tap = solve_rig(q0, pins + straight_body() + [(3, lambda P: abs(P["hipN"][1] - P["hipF"][1]) * 100), (2, lambda P: list((P.p("palmN") - tap_point(P)) * 100)), (2, lambda P: (P.elbow("F") - 176) / 8)])
    checks = [F.chk("ST1", "plank", "Hands under the shoulders (gap)", lambda P: abs(P["wristN"][0] - P["shoulderN"][0]), 0, 0.03, " H"),
              F.chk("ST2", "plank", "Feet a little wider than the hips", lambda P: abs(P["toeN"][2] - P["toeF"][2]), 0.18, 0.32, " H"),
              F.chk("ST3", "tap", "Palm on the front of the opposite shoulder", lambda P: float(np.linalg.norm(P.p("palmN") - tap_point(P))), 0, 0.03, " H"),
              F.chk("ST3b", "tap", "Hand clear of the head", lambda P: float(np.linalg.norm(P["handN"] - P["headC"])), 0.08, 1, " H"),
              F.chk("ST4", "all", "Supporting arm straight", lambda P: P.elbow("F"), 165, 180),
              F.chk("ST5", "all", "Hips level (no rocking)", lambda P: abs(P["hipN"][1] - P["hipF"][1]), 0, 0.015, " H"),
              F.chk("ST6", "all", "Body straight line", body_line, 168, 180)]
    loop = [("plank", 500), ("tap", 650), ("plank", 500), ("tap*", 650)]
    return dict(camera=HIGH34, slug="plank-shoulder-taps", name="Plank shoulder taps", stills=[("plank", plank), ("tap", tap)],
                pins=["wristF", "toeN", "toeF"], planted_hands="F", loop_planted={"plank": "NF", "tap": "F", "tap*": "N"}, pin_from="plank", checks=checks, loop=loop)

EX = {"side-lunge": side_lunge, "archer-push-up": archer, "plank-shoulder-taps": shoulder_taps}

def render(spec):
    d = os.path.join(OUT, spec["slug"]); os.makedirs(d, exist_ok=True)
    poses = dict(spec["stills"])
    for k in list(poses):
        poses[k + "*"] = fk(mirror_q(poses[k].q))
    cam = spec["camera"]()
    frame = fit_frame(list(poses.values()), cam)
    files = {}
    for name, P in poses.items():
        f = os.path.join(d, name.replace(" ", "_").replace("*", "_other") + ".png")
        render_z(P, cam, frame, f, extras=spec.get("extras"))
        files[name] = f
    frames = [Image.open(files[n]).convert("RGB") for n, _ in spec["loop"]]
    frames[0].save(os.path.join(d, spec["slug"] + ".gif"), save_all=True, append_images=frames[1:], duration=[t for _, t in spec["loop"]], loop=0)
    np.save(os.path.join(d, "q.npy"), np.array([P.q for _, P in spec["stills"]]))
    return {n: files[n] for n, _ in spec["stills"]}

def evaluate(spec):
    cam = spec["camera"]()
    poses = [P for _, P in spec["stills"]] + [fk(mirror_q(P.q)) for _, P in spec["stills"]]
    frame = fit_frame(poses, cam)
    F.COVERAGE = lambda P: coverage_z(P, cam, frame, f"/tmp/covz_{spec['slug']}.png")
    rows = F.evaluate3(spec)
    P0 = dict(spec["stills"])[spec["pin_from"]]
    St = dict(spec["stills"])
    get = lambda n: fk(mirror_q(St[n[:-1]].q)) if n.endswith("*") else St[n]
    ref = {}
    worst = 0.0
    for n, sides in spec.get("loop_planted", {}).items():     # over the whole loop, mirrored frames included
        for s in sides:
            if s not in ref:
                ref[s] = get(n)
            worst = max(worst, hand_turn(get(n), ref[s], s))
    if spec.get("loop_planted"):
        rows.append(dict(id="0.12b", still="loop", text="A hand on the floor never turns anywhere in the loop (mirrored side included)", value=worst, lo=0, hi=3, unit="°", ok=worst <= 3))
    for name, P in spec["stills"]:
        for s in spec.get("planted_hands", ""):
            t = hand_turn(P, P0, s)
            rows.append(dict(id="0.12", still=name, text=f"Planted hand ({s}) stays flat and doesn't turn", value=t, lo=0, hi=3, unit="°", ok=t <= 3))
        sc = max(self_collision(P)) / 300
        rows.append(dict(id="0.9", still=name, text="No body part passes through another", value=sc, lo=0, hi=0.004, unit=" H", ok=sc <= 0.004))
        lim = max(max(0, LO[i] - P.q[i]) + max(0, P.q[i] - HI[i]) for i in range(len(P.q)))
        rows.append(dict(id="0.1", still=name, text="Every joint inside its anatomical range (hard limits)", value=math.degrees(lim), lo=0, hi=0.01, unit="°", ok=lim <= 1e-6))
    return rows

if __name__ == "__main__":
    import run
    for slug in sys.argv[1:]:
        t = time.time()
        try:
            spec = EX[slug](); rows = evaluate(spec); files = render(spec)
        except Exception:
            print("ERROR", slug); traceback.print_exc(); continue
        bad = [x for x in rows if not x["ok"]]
        print(f"{slug:24} {len(rows)-len(bad):3}/{len(rows)}  {time.time()-t:6.1f}s  " + "; ".join(f'{b["id"]}@{b["still"]} {b["text"]}={b["value"]:.3g}' for b in bad))
        json.dump(dict(slug=slug, name=spec["name"], rows=rows, files=files), open(os.path.join(OUT, slug, "result.json"), "w"), default=float)
    res = [json.load(open(os.path.join(OUT, s, "result.json"))) for s in ["side-lunge", "archer-push-up", "plank-shoulder-taps", "bicycle-crunch"]]
    run.sheet(res, os.path.join(OUT, "sheet_5.png"), "Batch 1 · front-view moves (+ bicycle crunch)")
