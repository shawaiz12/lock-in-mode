"""Exports the buddy's Home card states for the app (ADR 0038).

The rig (chibi*.py, the same code as the model sheet) draws each state as an animated SVG:
parts grouped into named layers with a pivot, moved by keyframes. The app can't play CSS, so
this turns every SVG into data it can draw with react-native-svg and move with RN's Animated:

    parts   the drawing, cut wherever something moves (parts.py, ADR 0064): small pictures
            {"draw": [[tag, props, children], ...], "box": [x, y, w, h]} and groups that move
            {"layer": name, "ox": pivot x, "oy": pivot y, "parts": [...]}
    layers  name -> [duration s, delay s, [[percent, tx, ty, rotate, sx, sy, opacity], ...]]
    still   name -> [tx, ty, rotate, sx, sy, opacity]: the pose for "reduce motion"
    once    one-shots only (ADR 0039): play once, then hold the end pose (also the still)

Files, him/her × body:
    ready, kept, asleep    the Home loops (ADR 0038), × slim/chubby/athletic/buff
    nod                    the set-tick nod, head-and-shoulders crop (ADR 0039)
    pump, level, back      fist pump, level-up, comeback (ADR 0039)
    stage                  the new-stage reveal FROM slim/chubby/athletic to the next stage
Run from the repo root:  python3 art/character/export_app.py
It rewrites mobile/src/features/buddy/art/*.json and art/index.ts. Never edit those by hand.
"""

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import chibi_anim as A  # noqa: E402
import parts as P  # noqa: E402

OUT = HERE.parent.parent / "mobile" / "src" / "features" / "buddy" / "art"
NS = "{http://www.w3.org/2000/svg}"
TAGS = {"g", "path", "circle", "ellipse", "rect", "mask"}
# SVG attribute -> react-native-svg prop
PROPS = {
    "d": "d", "cx": "cx", "cy": "cy", "r": "r", "rx": "rx", "ry": "ry", "x": "x", "y": "y",
    "width": "width", "height": "height", "fill": "fill", "stroke": "stroke",
    "stroke-width": "strokeWidth", "stroke-linejoin": "strokeLinejoin",
    "stroke-linecap": "strokeLinecap", "stroke-opacity": "strokeOpacity",
    "fill-opacity": "fillOpacity", "stroke-dasharray": "strokeDasharray", "opacity": "opacity",
    "transform": "transform", "mask": "mask", "id": "id", "maskUnits": "maskUnits",
}
NUMERIC = {"cx", "cy", "r", "rx", "ry", "x", "y", "width", "height", "strokeWidth",
           "strokeOpacity", "fillOpacity", "opacity"}
STATES = {"ready": (A.idle, A.KEYS_IDLE), "kept": (A.week_kept, A.KEYS_WEEK),
          "asleep": (A.asleep, A.KEYS_ASLEEP)}
# One-shots (ADR 0039): drawn once from the bare keyframes (no preview loop).
ONCE = {
    "nod": (lambda n, path, **kw: A.nod(n, path, loop=None, bust=True, **kw), A.KEYS_NOD),
    "pump": (lambda n, path, **kw: A.fist_pump(n, path, loop=None, **kw), A.KEYS_PUMP),
    "level": (lambda n, path, **kw: A.level_up(n, path, loop=None, **kw), A.KEYS_LEVEL),
    "back": (lambda n, path, **kw: A.comeback(n, path, loop=None, **kw), A.KEYS_BACK),
    "stage": (lambda n, path, **kw: A.stage_up(n, path, loop=None, **kw), A.KEYS_STAGE),
}
BODIES = {"slim": (1, "lean"), "chubby": (1, "chubby"), "athletic": (2, "lean"), "buff": (3, "lean")}
STILL_AT = 0.5  # seconds: the resting moment shown with "reduce motion" (same as css_from)


def _num(value: str) -> float | str:
    try:
        f = float(value)
    except ValueError:
        return value
    return int(f) if f.is_integer() else round(f, 2)


def _node(el: ET.Element, keys: dict) -> list | None:
    tag = el.tag.removeprefix(NS)
    if tag not in TAGS:
        return None
    props: dict = {}
    for name, value in el.attrib.items():
        prop = PROPS.get(name)
        if prop:
            if prop in ("d", "transform"):
                value = re.sub(r"(\d)\.0(?!\d)", r"\1", value)  # 113.0 -> 113: smaller files
            props[prop] = _num(value) if prop in NUMERIC else value
    cls = el.attrib.get("class")
    if cls in keys:
        m = re.search(r"transform-origin:([-\d.]+)px ([-\d.]+)px", el.attrib.get("style", ""))
        assert m, f"layer {cls} has no pivot"
        props.update(layer=cls, ox=_num(m.group(1)), oy=_num(m.group(2)))
    children = [c for c in (_node(child, keys) for child in el) if c is not None]
    if tag == "g" and not props and len(children) == 1:
        return children[0]  # a plain wrapper adds nothing
    return [tag, props, children] if children else [tag, props]


def _frames(frames: list) -> list:
    out = []
    for pct, v in frames:
        f = A._full(v)
        out.append([round(pct, 2), *(round(f[k], 3) for k in ("tx", "ty", "r", "sx", "sy", "o"))])
    return out


def export(who: str, body: str, state: str) -> dict:
    n, path = BODIES[body]
    once = state in ONCE
    fn, base = ONCE[state] if once else STATES[state]
    keys = A.for_who(base, who)
    svg = fn(n, path, uid=f"{who[0]}{body[:2]}{state[:2]}", shadow=True, who=who)
    svg = re.sub(r"<style>.*?</style>", "", svg, flags=re.S)
    root = ET.fromstring(svg)
    used = set(re.findall(r'class="(\w+)"', svg)) & set(keys)
    def at(k: str) -> float:  # one-shots rest on their end pose (css_from(still_t="end"))
        dur, delay, _ = keys[k]
        return delay + dur - 0.001 if once else STILL_AT

    data = {
        "viewBox": root.attrib["viewBox"],
        "parts": P.cut([c for c in (_node(child, keys) for child in root) if c is not None]),
        "layers": {k: [keys[k][0], keys[k][1], _frames(keys[k][2])] for k in sorted(used)},
        "still": {k: [round(A.sample(keys, k, at(k))[f], 3) for f in ("tx", "ty", "r", "sx", "sy", "o")]
                  for k in sorted(used)},
    }
    if once:
        data["once"] = True
    return data


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    names = []
    for who in ("him", "her"):
        for body in BODIES:
            for state in [*STATES, *ONCE]:
                if state == "stage" and body == "buff":
                    continue  # Buff is the last stage: nothing to reveal from it
                name = f"{who}-{body}-{state}"
                data = export(who, body, state)
                (OUT / f"{name}.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")
                names.append(name)
    lines = [
        "// Generated by art/character/export_app.py (ADR 0038, 0039, 0064). Don't edit: run the exporter.",
        "// Each drawing loads the first time it's shown (a require inside a function), so the",
        "// app doesn't parse ~3 MB of drawings when it starts.",
        "import type { BuddyArt } from '../types';",
        "",
        "export const ART: Record<string, () => BuddyArt> = {",
        *(f"  '{n}': () => require('./{n}.json') as BuddyArt," for n in names),
        "};",
        "",
    ]
    (OUT / "index.ts").write_text("\n".join(lines))
    total = sum((OUT / f"{n}.json").stat().st_size for n in names)
    print(f"{len(names)} files, {total / 1024:.0f} KB")


if __name__ == "__main__":
    main()
