from paths import OUT_ROOT
import sys, os, json, time, traceback
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from model import LIMITS, limit_of
from draw import Canvas, render_png, coverage_px, penetration, W, HH
import batch1, pickle

OUT = os.path.join(OUT_ROOT, "batch1")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONTB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def evaluate(spec):
    rows = []
    stills = dict(spec["stills"])
    for c in spec["checks"]:
        targets = stills.items() if c["still"] == "all" else [(c["still"], stills[c["still"]])]
        for name, P in targets:
            v = float(c["fn"](P))
            rows.append(dict(id=c["id"], still=name, text=c["text"], value=v, lo=c["lo"], hi=c["hi"], unit=c["unit"], ok=c["lo"] - 1e-9 <= v <= c["hi"] + 1e-9))
    for name, P in spec["stills"]:          # shared rules
        if not spec.get("curls"):
            v = abs(P.flex()["spine"])
            rows.append(dict(id="0.7", still=name, text="Back flat (lower vs upper back)", value=v, lo=0, hi=6, unit="°", ok=v <= 6))
        worst = max(((max(0, limit_of(k)[0] - v) + max(0, v - limit_of(k)[1])), k) for k, v in P.flex().items())
        rows.append(dict(id="0.1", still=name, text=f"Joints in a healthy range (worst: {worst[1]})", value=worst[0], lo=0, hi=1.0, unit="° over", ok=worst[0] <= 1.0))
        cv = Canvas(P, spec["props"])
        pen = penetration(cv)
        rows.append(dict(id="0.4", still=name, text="Nothing through the floor or props", value=pen, lo=0, hi=0.008, unit=" H", ok=pen <= 0.008))
        cov = coverage_px(cv, f"/tmp/cov_{spec['slug']}.png")
        rows.append(dict(id="0.5", still=name, text="Clothes cover hips and thighs", value=cov, lo=0, hi=0, unit=" px", ok=cov == 0))
    if spec["pins"]:
        P0 = spec["stills"][0][1]
        moved = max(np.linalg.norm(P.p(n) - P0.p(n)) for _, P in spec["stills"] for n in spec["pins"])
        rows.append(dict(id="0.2", still="all", text="Hands/feet don't slide between stills", value=moved, lo=0, hi=0.003, unit=" H", ok=moved <= 0.003))
    return rows

def render(spec):
    d = os.path.join(OUT, spec["slug"])
    os.makedirs(d, exist_ok=True)
    files = {}
    # one shared framing for all stills of an exercise
    xs = []
    for _, P in spec["stills"]:
        xs.append(Canvas(P, spec["props"]).cx)
    cx = float(np.mean(xs))
    for name, P in spec["stills"]:
        cv = Canvas(P, spec["props"])
        cv.cx = cx
        f = os.path.join(d, name.replace(" ", "_") + ".png")
        render_png(cv.svg(), f)
        files[name] = f
    frames = [Image.open(files[n]).convert("RGB") for n, _ in spec["loop"]]
    frames[0].save(os.path.join(d, spec["slug"] + ".gif"), save_all=True, append_images=frames[1:], duration=[t for _, t in spec["loop"]], loop=0)
    return files

def sheet(results, path, title):
    tw, th = 300, int(300 * HH / W)
    rowh = th + 70
    names_w = 0
    maxst = max(len(r["files"]) for r in results)
    im = Image.new("RGB", (tw * maxst + 40, 70 + rowh * len(results)), "#FFF6E2")
    dr = ImageDraw.Draw(im)
    fb, f = ImageFont.truetype(FONTB, 26), ImageFont.truetype(FONT, 15)
    dr.text((20, 18), title, font=fb, fill="#1A1410")
    y = 70
    for r in results:
        bad = [x for x in r["rows"] if not x["ok"]]
        status = "ALL CHECKS PASS" if not bad else f"{len(bad)} CHECK(S) FAIL"
        dr.text((20, y + 4), f'{r["name"]}  ·  {int(sum(bool(x["ok"]) for x in r["rows"]))}/{len(r["rows"])}  ·  {status}', font=ImageFont.truetype(FONTB, 17),
                fill="#1F7A8C" if not bad else "#C0262D")
        if bad:
            dr.text((20, y + 26), "; ".join(f'{b["id"]} {b["still"]}: {b["text"]} = {b["value"]:.3g}{b["unit"]}' for b in bad[:3])[:150], font=f, fill="#C0262D")
        for i, (n, fp) in enumerate(r["files"].items()):
            t = Image.open(fp).convert("RGB").resize((tw - 8, th - 6))
            im.paste(t, (20 + i * tw, y + 50))
            dr.text((26 + i * tw, y + 54), n.upper(), font=ImageFont.truetype(FONTB, 13), fill="#1A1410")
        y += rowh
    im.save(path)

def rerender(slug):
    """Re-draw an exercise from its cached poses (drawing changes only; checks unchanged)."""
    from model import Pose
    c = pickle.load(open(os.path.join(OUT, slug, "poses.pkl"), "rb"))
    spec = dict(c, stills=[(n, Pose(x, zW)) for n, x, zW in c["stills"]])
    return render(spec)

if __name__ == "__main__":
    which = sys.argv[1:] or list(batch1.EXERCISES)
    results = []
    for slug in which:
        t = time.time()
        try:
            spec = batch1.EXERCISES[slug]()
        except Exception:
            print("ERROR", slug); traceback.print_exc(); continue
        rows = evaluate(spec)
        files = render(spec)
        with open(os.path.join(OUT, spec["slug"], "poses.pkl"), "wb") as fh:   # cache: re-render without re-solving
            pickle.dump(dict(slug=spec["slug"], name=spec["name"], props=spec["props"], loop=spec["loop"],
                             stills=[(n, P.x, P.zW) for n, P in spec["stills"]]), fh)
        bad = [x for x in rows if not x["ok"]]
        print(f"{slug:26} {len(rows)-len(bad):3}/{len(rows)}  {time.time()-t:5.1f}s  " + "; ".join(f'{b["id"]}@{b["still"]} {b["text"]}={b["value"]:.3g}' for b in bad))
        results.append(dict(slug=slug, name=spec["name"], rows=rows, files=files))
        json.dump(dict(slug=slug, name=spec["name"], rows=rows, files=files), open(os.path.join(OUT, slug, "result.json"), "w"), default=float)
    # sheets and report always cover the whole batch, from each exercise's saved result
    results = [json.load(open(os.path.join(OUT, s, "result.json"))) for s in batch1.EXERCISES if os.path.exists(os.path.join(OUT, s, "result.json"))]
    json.dump([dict(slug=r["slug"], name=r["name"], rows=r["rows"]) for r in results], open(os.path.join(OUT, "report_all.json"), "w"), indent=1, default=float)
    for i in range(0, len(results), 8):
        sheet(results[i:i + 8], os.path.join(OUT, f"sheet_{i//8+1}.png"), f"Batch 1 · page {i//8+1}")
