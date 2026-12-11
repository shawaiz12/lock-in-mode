"""Front-view batch: side lunge, archer push-up, plank shoulder taps (3D engine, camera in front /
at the head end) + bicycle crunch (2D side view). Same shared checks as batch 1."""
from paths import OUT_ROOT
import os, sys, json, math, time, traceback
import numpy as np
from PIL import Image
import batch1
from model import solve
from model3d import lift, solve3, y3, at3, keep3, unit, ang, Pose3, structure
from draw3d import Canvas3, FRONT_CAM, HIGH_FRONT, HIGH_34, fit_frame, coverage3, penetration3
from draw import render_png, W, HH

OUT = os.path.join(OUT_ROOT, "batch1")

def chk(cid, still, text, fn, lo, hi, unit_="°"):
    return dict(id=cid, still=still, text=text, fn=fn, lo=lo, hi=hi, unit=unit_)

def lean(P):                        # torso lean from vertical (3D)
    return math.degrees(math.acos(max(-1, min(1, float(P.up_t() @ np.array([0, 1.0, 0]))))))

def foot_turn(P, s):                # toes turned out from straight ahead (+x), degrees
    f = unit(P["toe" + s] - P["heel" + s])
    return math.degrees(math.atan2(abs(f[2]), f[0]))

def body_line3(P, end="ankle"):
    a = (P[end + "N"] + P[end + "F"]) / 2
    return ang(a, P.pelvis, P["neck"])

def hips_level(P):
    return abs(P["hipN"][1] - P["hipF"][1])

def lerp3(A, B, t=0.5):
    return Pose3(A.X + (B.X - A.X) * t)

# ---------------- side lunge ----------------
def side_lunge():
    st2 = solve(batch1.STAND, batch1.stand_terms())
    P0 = lift(st2)
    flat = lambda: [(2, y3("heelN", 0)), (2, y3("toeN", 0)), (2, y3("heelF", 0)), (2, y3("toeF", 0))]
    def on_hip(P, s, g):
        side = P.pelvis + g * 0.105 * P.lat_p() + 0.05 * P.up_l()          # the side of the hip
        return list((P.p("palm" + s) - side) * 100) + list((unit(P["hand" + s] - P["wrist" + s]) - (-P.up_l() * 0.5 + P.ant_p() * 0.85)) * 5)
    clasp = lambda: [(1, lambda P: on_hip(P, "N", 1)), (1, lambda P: on_hip(P, "F", -1)),
                     (1, lambda P: (P["elbowN"] - P["shoulderN"]) @ P.lat_p() * -100 + 6 if (P["elbowN"] - P["shoulderN"]) @ P.lat_p() < 0.06 else 0.0),
                     (1, lambda P: (P["elbowF"] - P["shoulderF"]) @ P.lat_p() * 100 + 6 if (P["elbowF"] - P["shoulderF"]) @ P.lat_p() > -0.06 else 0.0)]
    straight = lambda s: (1, lambda P: (P.knee(s) - 178) / 10)
    toes_fwd = lambda: [(1, lambda P, s=s: foot_turn(P, s) / 10 if foot_turn(P, s) > 15 else 0.0) for s in "NF"]
    stand = solve3(P0, flat() + clasp() + toes_fwd() + [straight("N"), straight("F"), (1, lambda P: (P["ankleN"][2] - 0.05) * 100),
                                                        (1, lambda P: (P["ankleF"][2] + 0.05) * 100), (1, lambda P: lean(P) / 5)])
    # step: feet wide, pelvis centred between them
    step0 = Pose3(stand.X.copy())
    step = solve3(step0, flat() + clasp() + toes_fwd() + [straight("N"), straight("F"), (2, lambda P: (P["ankleN"][2] - 0.36) * 100),
                                                          (2, lambda P: (P["ankleF"][2] + 0.05) * 100), (1, lambda P: lean(P) / 5),
                                                          (1, lambda P: (P.pelvis[2] - (P["ankleN"][2] + P["ankleF"][2]) / 2) * 100)])
    pins = keep3(step, ["heelN", "toeN", "heelF", "toeF"], w=6)
    hx, tx = step["heelN"][0], step["toeN"][0]
    sit = lambda: [(2, lambda P: (P.knee("N") - 90) / 10), straight("F"), (1, lambda P: (lean(P) - 25) / 8),
                   (2, lambda P: (P["kneeN"][2] - P["ankleN"][2]) * 100),                 # knee tracks over the foot
                   (2, lambda P: max(0, P.com()[0] - (hx + 0.65 * (tx - hx))) * 100 + max(0, (hx + 0.25 * (tx - hx)) - P.com()[0]) * 100),
                   (2, lambda P: (P.com()[2] - (P["ankleN"][2] - 0.03)) * 100),
                   (2, lambda P: max(0, P.pelvis[0] - (P["heelN"][0] - 0.05)) * 100)]          # hips sit back behind the heel
    cur = step
    for t in np.linspace(0.3, 1.0, 4):          # sink in steps
        k = 178 - (178 - 90) * t
        cur = solve3(cur, pins + clasp() + [(2, lambda P, k=k: (P.knee("N") - k) / 10), straight("F"), (1, lambda P, t=t: (lean(P) - 25 * t) / 8),
                                            (2, lambda P: (P["kneeN"][2] - P["ankleN"][2]) * 100),
                                            (1, lambda P, t=t: (P.com()[2] - ((P["ankleN"][2] - 0.03) * t + step.com()[2] * (1 - t))) * 100),
                                            (1, lambda P, t=t: max(0, P.pelvis[0] - (step.pelvis[0] + (P["heelN"][0] - 0.05 - step.pelvis[0]) * t)) * 100)])
    bottom = solve3(cur, pins + clasp() + sit())
    middle = solve3(lerp3(step, bottom), pins + clasp() + [straight("F"), (2, lambda P: (P.pelvis[1] - (step.pelvis[1] + bottom.pelvis[1]) / 2) * 100),
                                                         (2, lambda P: (P["kneeN"][2] - P["ankleN"][2]) * 100), (1, lambda P: (lean(P) - 12) / 8)])
    checks = [chk("SL1", "stand", "Feet together", lambda P: abs(P["ankleN"][2] - P["ankleF"][2]), 0.06, 0.14, " H"),
              chk("SL2", "step", "Big step out (feet apart)", lambda P: abs(P["ankleN"][2] - P["ankleF"][2]), 0.36, 0.48, " H"),
              chk("SL3", "bottom", "Bent knee about 90°", lambda P: P.knee("N"), 80, 105),
              chk("SL4", "bottom", "Other leg straight", lambda P: P.knee("F"), 165, 180),
              chk("SL5", "middle", "Knee tracks over the foot (no caving in)", lambda P: abs(P["kneeN"][2] - P["ankleN"][2]), 0, 0.04, " H"),
              chk("SL5", "bottom", "Knee tracks over the foot (no caving in)", lambda P: abs(P["kneeN"][2] - P["ankleN"][2]), 0, 0.04, " H"),
              chk("SL6", "bottom", "Hips sit back behind the heel", lambda P: P["heelN"][0] - P.pelvis[0], 0.03, 0.4, " H"),
              chk("SL7", "bottom", "Chest up (torso lean)", lean, 10, 40),
              chk("SL8", "all", "Feet flat", lambda P: max(abs(P[k][1]) for k in ("heelN", "toeN", "heelF", "toeF")), 0, 0.006, " H"),
              chk("SL9", "all", "Toes point forward (turn-out)", lambda P: max(foot_turn(P, "N"), foot_turn(P, "F")), 0, 20),
              chk("SL10", "bottom", "Weight over the bent leg (COM over its foot)", lambda P: abs(P.com()[2] - P["ankleN"][2]), 0, 0.07, " H"),
              chk("SL11", "all", "Hands resting on the hips", lambda P: max(float(np.linalg.norm(P.p("palmN") - (P.pelvis + 0.105 * P.lat_p() + 0.05 * P.up_l()))),
                                                                        float(np.linalg.norm(P.p("palmF") - (P.pelvis - 0.105 * P.lat_p() + 0.05 * P.up_l())))), 0, 0.04, " H")]
    stills = [("stand", stand), ("step", step), ("middle", middle), ("bottom", bottom)]
    loop = [("stand", 500), ("step", 400), ("middle", 300), ("bottom", 600), ("middle", 300), ("step", 400), ("stand", 500),
            ("step*", 400), ("middle*", 300), ("bottom*", 600), ("middle*", 300), ("step*", 400)]
    return dict(camera=FRONT_CAM, slug="side-lunge", name="Side lunge", stills=stills, pins=["heelN", "toeN", "heelF", "toeF"], pin_from="step",
                checks=checks, loop=loop)

# ---------------- archer push-up and shoulder taps (camera at the head end) ----------------
_PU = {}
def pushup_top():
    if "top" not in _PU:
        _PU["top"] = dict(batch1.EXERCISES["push-up"]()["stills"])["top"]
    return _PU["top"]

def archer():
    P0 = lift(pushup_top())
    base = [(2, y3("toeN", 0.0)), (2, y3("toeF", 0.0))]
    hands_floor = lambda: [(2, y3("wristN", 0.03)), (2, y3("wristF", 0.03)), (1, y3("handN", 0.012)), (1, y3("handF", 0.012))]
    line = lambda: [(2, lambda P: (body_line3(P) - 180) / 5), (2, lambda P: hips_level(P) * 100), (1, lambda P: (P.knee("N") - 180) / 10),
                    (1, lambda P: (P.knee("F") - 180) / 10)]
    fingers_out = lambda: [(1, lambda P, s=s, g=g: list((unit(P["hand" + s] - P["wrist" + s]) - unit(np.array([0.7, 0, 0.7 * g]))) * 10)) for s, g in (("N", 1), ("F", -1))]
    top = solve3(P0, base + hands_floor() + line() + fingers_out() +
                 [(2, lambda P: (P["wristN"][2] - 0.30) * 100), (2, lambda P: (P["wristF"][2] + 0.30) * 100),
                  (1, lambda P: (P["wristN"][0] - P["shoulderN"][0]) * 100), (1, lambda P: (P["wristF"][0] - P["shoulderF"][0]) * 100),
                  (1, lambda P: (P.elbow("N") - 175) / 10), (1, lambda P: (P.elbow("F") - 175) / 10),
                  (1, lambda P: (P["toeN"][2] - 0.07) * 100), (1, lambda P: (P["toeF"][2] + 0.07) * 100)])
    pins = keep3(top, ["wristN", "wristF", "handN", "handF", "toeN", "toeF"])
    low = lambda d: [(2, lambda P, d=d: (P["chest"][1] - d) * 100), (2, lambda P: (P.elbow("F") - 176) / 10),
                     (1, lambda P: (P["chest"][2] - 0.55 * P["wristN"][2]) * 100)]
    cur = top
    for t in np.linspace(0.3, 1.0, 4):
        d = top["chest"][1] + (0.055 - top["chest"][1]) * t
        cur = solve3(cur, pins + line() + low(d))
    bottom = cur
    middle = solve3(lerp3(top, bottom), pins + line() + [(2, lambda P: (P["chest"][1] - (top["chest"][1] + bottom["chest"][1]) / 2) * 100),
                                                         (1, lambda P: (P.elbow("F") - 176) / 10)])
    # show the side where the straight arm reaches toward the camera: working arm = F, straight arm = N
    top, middle, bottom = top.mirrored(), middle.mirrored(), bottom.mirrored()
    wk, sa = "F", "N"
    checks = [chk("A1", "top", "Hands much wider than shoulders (hand gap / shoulder gap)", lambda P: abs(P["wristN"][2] - P["wristF"][2]) / 0.2, 2.5, 3.6, "x"),
              chk("A2", "top", "Both arms straight", lambda P: min(P.elbow("N"), P.elbow("F")), 165, 180),
              chk("A3", "bottom", "Working elbow well bent", lambda P: P.elbow(wk), 50, 100),
              chk("A4", "all", "Other arm straight out to the side", lambda P: P.elbow(sa), 162, 180),
              chk("A5", "bottom", "Chest a fist from the floor", lambda P: P["chest"][1], 0.03, 0.08, " H"),
              chk("A6", "bottom", "Chest moves over the working hand (shift)", lambda P: P["chest"][2] / P["wrist" + wk][2], 0.35, 0.9, "x"),
              chk("A7", "all", "Body straight line", body_line3, 168, 180),
              chk("A8", "all", "Hips level", hips_level, 0, 0.02, " H")]
    loop = [("top", 600), ("middle", 300), ("bottom", 600), ("middle", 300), ("top", 600), ("middle*", 300), ("bottom*", 600), ("middle*", 300)]
    return dict(camera=HIGH_34, slug="archer-push-up", name="Archer push-up", stills=[("top", top), ("middle", middle), ("bottom", bottom)],
                pins=["wristN", "wristF", "toeN", "toeF"], pin_from="top", checks=checks, loop=loop)

def shoulder_taps():
    P0 = lift(pushup_top())
    line = lambda: [(2, lambda P: (body_line3(P) - 180) / 5), (3, lambda P: hips_level(P) * 100), (1, lambda P: (P.knee("N") - 180) / 10),
                    (1, lambda P: (P.knee("F") - 180) / 10)]
    plank = solve3(P0, [(2, y3("toeN", 0)), (2, y3("toeF", 0)), (2, y3("wristN", 0.03)), (2, y3("wristF", 0.03)), (1, y3("handN", 0.012)),
                        (1, y3("handF", 0.012))] + line() +
                   [(2, lambda P: (P["wristN"][2] - 0.13) * 100), (2, lambda P: (P["wristF"][2] + 0.13) * 100),
                    (1, lambda P: (P["wristN"][0] - P["shoulderN"][0]) * 100), (1, lambda P: (P["wristF"][0] - P["shoulderF"][0]) * 100),
                    (1, lambda P: (P.elbow("N") - 175) / 10), (1, lambda P: (P.elbow("F") - 175) / 10),
                    (2, lambda P: (P["toeN"][2] - 0.12) * 100), (2, lambda P: (P["toeF"][2] + 0.12) * 100)])
    pins = keep3(plank, ["wristF", "handF", "toeN", "toeF"])
    tap_pt = lambda P: P["shoulderF"] + 0.045 * P.up_t() * 0 - 0.05 * P.ant_t() * -1 + 0.03 * unit(np.array([0, 1.0, 0]))
    tap = solve3(plank, pins + line() + [(2, lambda P: list((P.p("palmN") - (P["shoulderF"] + 0.05 * np.array([0, 1.0, 0]) + 0.02 * P.lat_s())) * 100)),
                                         (2, lambda P: (P.elbow("F") - 175) / 10)])
    checks = [chk("ST1", "plank", "Hands under the shoulders (gap)", lambda P: abs(P["wristN"][0] - P["shoulderN"][0]), 0, 0.03, " H"),
              chk("ST2", "plank", "Feet a little wider than the hips", lambda P: abs(P["toeN"][2] - P["toeF"][2]), 0.18, 0.32, " H"),
              chk("ST3", "tap", "Hand touches the opposite shoulder", lambda P: float(np.linalg.norm(P.p("palmN") - P["shoulderF"])), 0, 0.075, " H"),
              chk("ST4", "all", "Supporting arm straight", lambda P: P.elbow("F"), 165, 180),
              chk("ST5", "all", "Hips level (no rocking)", hips_level, 0, 0.015, " H"),
              chk("ST6", "all", "Body straight line", body_line3, 168, 180)]
    loop = [("plank", 500), ("tap", 600), ("plank", 500), ("tap*", 600)]
    return dict(camera=HIGH_34, slug="plank-shoulder-taps", name="Plank shoulder taps", stills=[("plank", plank), ("tap", tap)],
                pins=["wristF", "toeN", "toeF"], pin_from="plank", checks=checks, loop=loop)

# ---------------- bicycle crunch (2D side view) ----------------
def bicycle():
    from model import solve as s2, on_y, target, between
    B = batch1
    hands = [(2, lambda P: list((P.p("wristN") - P.p("ear") - 0.03 * P.dirs["aH"]) * 100)), (2, lambda P: list((P.p("wristF") - P.p("wristN")) * 100))]
    zW = {"N": 0.10, "F": 0.10}
    curl = [(2, lambda P: P.torso_pt(0.12, 1)[1] * 100), (2, on_y("sacrum", 0)), (2, on_y("upperback", 0.075)), (1, lambda P: (B.H180(P) + 10) / 4),
            (1, lambda P: (P.x["zEN"] - 0.27) * 20), (1, lambda P: (P.x["zEF"] - 0.27) * 20)]
    init = dict(B.LIE, aT=150, aH=142, thN=90, shN=0, foN=90, thF=90, shF=0, foF=90, uaN=110, faN=200, haN=180, uaF=110, faF=200, haF=180, zEN=0.26, zEF=0.26)
    centre = s2(init, curl + hands + [(1, target(lambda P: P.hip("N"), 90)), (1, target(lambda P: P.knee("N"), 90)),
                                      (1, target(lambda P: P.hip("F"), 90)), (1, target(lambda P: P.knee("F"), 90))], zW=zW, spine_free=True)
    twist = s2(dict(centre.x, thN=120, shN=20, thF=20, shF=20, foF=110), curl + hands +
               [(1, target(lambda P: P.hip("N"), 60)), (1, target(lambda P: P.knee("N"), 80)), (1, target(lambda P: P.knee("F"), 175)),
                (2, between(lambda P: P.p("heelF")[1], 0.10, 0.16))], zW=zW, spine_free=True)
    other = s2(dict(centre.x, thF=120, shF=20, thN=20, shN=20, foN=110), curl + hands +
               [(1, target(lambda P: P.hip("F"), 60)), (1, target(lambda P: P.knee("F"), 80)), (1, target(lambda P: P.knee("N"), 175)),
                (2, between(lambda P: P.p("heelN")[1], 0.10, 0.16))], zW=zW, spine_free=True)
    checks = [B.chk("BC1", "all", "Shoulder blades off the floor", lambda P: P.p("upperback")[1], 0.05, 0.12, " H"),
              B.chk("BC2", "all", "Lower back stays down", lambda P: max(abs(P.p("sacrum")[1]), abs(P.torso_pt(0.12, 1)[1])), 0, 0.01, " H"),
              B.chk("BC3", "centre", "Knees above the hips (hips and knees ~90°)", lambda P: max(abs(P.hip("N") - 90), abs(P.knee("N") - 90)), 0, 12),
              B.chk("BC4", "near knee in", "Pulled-in knee towards the chest (hip angle)", lambda P: P.hip("N"), 40, 75),
              B.chk("BC5", "near knee in", "Other leg straight", lambda P: P.knee("F"), 165, 180),
              B.chk("BC6", "near knee in", "Straight leg low but off the floor", lambda P: P.p("heelF")[1], 0.08, 0.2, " H"),
              B.chk("BC4", "far knee in", "Pulled-in knee towards the chest (hip angle)", lambda P: P.hip("F"), 40, 75),
              B.chk("BC5", "far knee in", "Other leg straight", lambda P: P.knee("N"), 165, 180),
              B.chk("BC7", "all", "Hands beside the head", lambda P: float(np.linalg.norm(P.p("wristN") - P.p("ear"))), 0, 0.07, " H")]
    return dict(curls=True, slug="bicycle-crunch", name="Bicycle crunch", stills=[("centre", centre), ("near knee in", twist), ("far knee in", other)],
                props=[], pins=[], checks=checks, loop=[("centre", 400), ("near knee in", 600), ("centre", 400), ("far knee in", 600)])

COVERAGE = None

EX3 = {"side-lunge": side_lunge, "archer-push-up": archer, "plank-shoulder-taps": shoulder_taps}

def evaluate3(spec):
    rows = []
    st = dict(spec["stills"])
    for c in spec["checks"]:
        for name, P in (st.items() if c["still"] == "all" else [(c["still"], st[c["still"]])]):
            v = float(c["fn"](P))
            rows.append(dict(id=c["id"], still=name, text=c["text"], value=v, lo=c["lo"], hi=c["hi"], unit=c["unit"], ok=c["lo"] - 1e-9 <= v <= c["hi"] + 1e-9))
    for name, P in spec["stills"]:
        bones = max(abs(x) for x in structure(P)[:6]) / 300
        rows.append(dict(id="0.3", still=name, text="Bone lengths and frames hold", value=bones, lo=0, hi=0.003, unit=" H", ok=bones <= 0.003))
        hn = math.degrees(math.acos(max(-1, min(1, float(unit(P["headC"] - P["neck"]) @ P.up_t())))))
        turn = abs(math.degrees(math.asin(max(-1, min(1, float(unit(P["headF"] - P["headC"]) @ P.lat_s()))))))
        pitch = abs(math.degrees(math.asin(max(-1, min(1, float(unit(P["headF"] - P["headC"]) @ np.array([0, 1.0, 0])))))))
        hv = max(min(hn, pitch), turn)          # in line with the upper back, or eyes level looking ahead; never turned
        rows.append(dict(id="0.8", still=name, text="Head neutral or eyes level ahead (no turn)", value=hv, lo=0, hi=12, unit="°", ok=hv <= 12))
        sb = P.spine_bend()
        rows.append(dict(id="0.7", still=name, text="Back flat (lower vs upper back)", value=sb, lo=0, hi=6, unit="°", ok=sb <= 6))
        knees = min(P.knee("N"), P.knee("F"))
        rows.append(dict(id="0.1", still=name, text="Joints in range (smallest knee angle)", value=knees, lo=22, hi=180, unit="°", ok=knees >= 22))
        pen = penetration3(P)
        rows.append(dict(id="0.4", still=name, text="Nothing through the floor", value=pen, lo=0, hi=0.008, unit=" H", ok=pen <= 0.008))
        cov = COVERAGE(P) if COVERAGE else coverage3(Canvas3(P, spec["camera"]()), f"/tmp/cov3_{spec['slug']}.png")
        rows.append(dict(id="0.5", still=name, text="Clothes cover hips and thighs", value=cov, lo=0, hi=0, unit=" px", ok=cov == 0))
    P0 = st[spec["pin_from"]]
    moved = max(float(np.linalg.norm(P[n] - P0[n])) for nm, P in spec["stills"] if nm != "stand" for n in spec["pins"])
    rows.append(dict(id="0.2", still="all", text="Planted hands/feet don't slide", value=moved, lo=0, hi=0.003, unit=" H", ok=moved <= 0.003))
    return rows

def render3(spec):
    d = os.path.join(OUT, spec["slug"]); os.makedirs(d, exist_ok=True)
    poses = dict(spec["stills"])
    for k in list(poses):
        poses[k + "*"] = poses[k].mirrored()
    cam = spec["camera"]()
    frame = fit_frame(list(poses.values()), cam)
    files = {}
    for name, P in poses.items():
        cv = Canvas3(P, cam, frame=frame)
        f = os.path.join(d, name.replace(" ", "_").replace("*", "_other") + ".png")
        render_png(cv.svg(), f)
        files[name] = f
    frames = [Image.open(files[n]).convert("RGB") for n, _ in spec["loop"]]
    frames[0].save(os.path.join(d, spec["slug"] + ".gif"), save_all=True, append_images=frames[1:], duration=[t for _, t in spec["loop"]], loop=0)
    return {n: files[n] for n, _ in spec["stills"]}

if __name__ == "__main__":
    import run, model3d
    replay = "--replay" in sys.argv
    sys.argv = [a for a in sys.argv if a != "--replay"]
    which = sys.argv[1:] or ["side-lunge", "archer-push-up", "plank-shoulder-taps", "bicycle-crunch"]
    for slug in which:
        t = time.time()
        try:
            if slug == "bicycle-crunch":
                spec = bicycle(); rows = run.evaluate(spec); files = run.render(spec)
            else:
                cache = os.path.join(OUT, slug, "poses.npy")
                model3d.RECORD.clear(); model3d.REPLAY.clear()
                if replay and os.path.exists(cache):
                    model3d.REPLAY.extend(list(np.load(cache)))
                spec = EX3[slug](); rows = evaluate3(spec); files = render3(spec)
                np.save(cache, np.array(model3d.RECORD))
        except Exception:
            print("ERROR", slug); traceback.print_exc(); continue
        bad = [x for x in rows if not x["ok"]]
        print(f"{slug:24} {len(rows)-len(bad):3}/{len(rows)}  {time.time()-t:6.1f}s  " + "; ".join(f'{b["id"]}@{b["still"]} {b["text"]}={b["value"]:.3g}' for b in bad))
        for name, P in spec["stills"]:
            if getattr(P, "debug", None):
                print("     ", name, [(round(float(a), 2), l) for a, l in P.debug][:4])
        json.dump(dict(slug=slug, name=spec["name"], rows=rows, files=files), open(os.path.join(OUT, slug, "result.json"), "w"), default=float)
    res = [json.load(open(os.path.join(OUT, s, "result.json"))) for s in ["side-lunge", "archer-push-up", "plank-shoulder-taps", "bicycle-crunch"]
           if os.path.exists(os.path.join(OUT, s, "result.json"))]
    run.sheet(res, os.path.join(OUT, "sheet_5.png"), "Batch 1 · front-view moves (+ bicycle crunch)")
