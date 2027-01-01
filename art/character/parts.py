"""Cuts an exported drawing into parts a phone can move cheaply (ADR 0064).

A phone paints an SVG in one go: if one arm moves, all ~450 shapes and their ~20 masks are
painted again, for every single frame. So the drawing is cut wherever something moves:

    draw   shapes that never move against each other, painted ONCE into a small picture
           {"draw": [nodes], "box": [x, y, w, h], "outline": true?}
    group  parts that move together, on keyframes ("layer", turning on ox, oy) or standing
           still at an angle ("pose"): {"layer": "head", "ox": 150, "oy": 90, "parts": [...]}

In painting order, back to front, so stacking them up gives the same picture. After that
only the pictures move, which is what a phone's graphics chip is good at.
`box` is around what's drawn (never smaller): small pictures, little memory.
"""

import math
import re

INK_OUTLINE = {"stroke": "#3A2A20", "strokeWidth": 6}  # the outline pass (chibi.py)


def _has_layer(node: list) -> bool:
    return "layer" in node[1] or any(_has_layer(c) for c in _kids(node))


def _kids(node: list) -> list:
    return node[2] if len(node) > 2 else []


# --- where a shape is ---------------------------------------------------------------------

Matrix = tuple[float, float, float, float, float, float]
SAME: Matrix = (1, 0, 0, 1, 0, 0)


def _times(m: Matrix, n: Matrix) -> Matrix:
    a, b, c, d, e, f = m
    g, h, i, j, k, l = n  # noqa: E741
    return (a * g + c * h, b * g + d * h, a * i + c * j, b * i + d * j, a * k + c * l + e, b * k + d * l + f)


def matrix(transform: str) -> Matrix:
    out = SAME
    for name, inside in re.findall(r"(\w+)\(([^)]*)\)", transform):
        v = [float(n) for n in re.findall(r"-?[\d.]+(?:e-?\d+)?", inside)]
        if name == "translate":
            out = _times(out, (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0))
        elif name == "scale":
            out = _times(out, (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0))
        elif name == "rotate":
            r = math.radians(v[0])
            x, y = v[1:3] if len(v) > 1 else (0, 0)
            turn = (math.cos(r), math.sin(r), -math.sin(r), math.cos(r), 0, 0)
            out = _times(_times(_times(out, (1, 0, 0, 1, x, y)), turn), (1, 0, 0, 1, -x, -y))
        else:
            raise ValueError(f"unknown transform {name}")
    return out


def _points(d: str) -> list[tuple[float, float]]:
    """A path's points and handles: the curve is always inside them."""
    out: list[tuple[float, float]] = []
    x = y = sx = sy = 0.0
    for cmd, inside in re.findall(r"([MCZQLlqcz])([^A-Za-z]*)", d):
        v = [float(n) for n in re.findall(r"-?(?:\d+\.?\d*|\.\d+)", inside)]
        if cmd in "Zz":
            x, y = sx, sy
            continue
        size = {"m": 2, "l": 2, "q": 4, "c": 6}[cmd.lower()]
        assert v and len(v) % size == 0, f"odd path: {cmd}{inside}"
        for i in range(0, len(v), size):
            step = v[i:i + size]
            if cmd.islower():
                step = [n + (x if j % 2 == 0 else y) for j, n in enumerate(step)]
            out += list(zip(step[::2], step[1::2], strict=True))
            x, y = step[-2:]
            if cmd == "M" and i == 0:
                sx, sy = x, y
    assert not re.search(r"[^MCZQLlqcz\d\s,.\-]", d), f"unknown path command in {d}"
    return out


def _box(nodes: list, m: Matrix = SAME, stroke: tuple[bool, float] = (False, 1)) -> list[float] | None:
    """[left, top, right, bottom] of everything painted, strokes included."""
    found: list[list[float]] = []
    for tag, p, *kids in nodes:
        if tag == "mask":
            continue
        here = _times(m, matrix(p["transform"])) if "transform" in p else m
        on = p["stroke"] != "none" if "stroke" in p else stroke[0]
        wide = float(p.get("strokeWidth", stroke[1]))
        if tag == "g":
            inner = _box(kids[0] if kids else [], here, (on, wide))
            if inner:
                found.append(inner)
            continue
        if tag == "path":
            points = _points(p["d"])
        elif tag == "rect":
            x, y = p.get("x", 0), p.get("y", 0)
            points = [(x, y), (x + p["width"], y), (x, y + p["height"]), (x + p["width"], y + p["height"])]
        else:
            rx, ry = (p["r"], p["r"]) if tag == "circle" else (p["rx"], p["ry"])
            points = [(p.get("cx", 0) + i * rx, p.get("cy", 0) + j * ry) for i in (-1, 1) for j in (-1, 1)]
        if not points:
            continue
        a, b, c, d, e, f = here
        xs = [a * x + c * y + e for x, y in points]
        ys = [b * x + d * y + f for x, y in points]
        # A pointed corner reaches past half the line; 2 covers the rig's (round joins mostly).
        pad = (wide if on else 0) * max(math.hypot(a, b), math.hypot(c, d))
        found.append([min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad])
    if not found:
        return None
    return [min(f[0] for f in found), min(f[1] for f in found), max(f[2] for f in found), max(f[3] for f in found)]


# --- the cutting --------------------------------------------------------------------------


def _masks(nodes: list) -> dict:
    out = {}
    for n in nodes:
        if n[0] == "mask":
            out[n[1]["id"]] = n
        out.update(_masks(_kids(n)))
    return out


def _mask_ids(nodes: list) -> set[str]:
    out = set()
    for n in nodes:
        if "mask" in n[1]:
            out.add(re.search(r"#([^)]+)", n[1]["mask"]).group(1))
        out |= _mask_ids(_kids(n))
    return out


def _wrapped(nodes: list, wraps: list[dict]) -> list:
    for props in reversed(wraps):
        nodes = [["g", props, nodes]]
    return nodes


def _add_draw(out: list, nodes: list, wraps: list[dict]) -> None:
    if not any(n[0] != "mask" for n in nodes):
        return  # a mask by itself paints nothing; who needs it gets a copy
    outline = any(INK_OUTLINE.items() <= w.items() for w in wraps)
    nodes = _wrapped(nodes, wraps)
    last = out[-1] if out else None
    if last and "draw" in last and last.get("outline", False) == outline:
        last["draw"] += nodes
    else:
        out.append({"draw": nodes, **({"outline": True} if outline else {})})


def _cut(nodes: list, wraps: list[dict], out: list) -> list:
    still: list = []
    for node in nodes:
        if not _has_layer(node):
            still.append(node)
            continue
        _add_draw(out, still, wraps)
        still = []
        tag, props, *_ = node
        rest = {k: v for k, v in props.items() if k not in ("layer", "ox", "oy")}
        assert "mask" not in rest and "opacity" not in rest, "a mask or a fade around moving parts"
        if "layer" in props:
            assert "transform" not in rest
            group = {"layer": props["layer"], "ox": props["ox"], "oy": props["oy"]}
            inner = _cut([[tag, rest, *node[2:]]], wraps, []) if tag != "g" else _cut(_kids(node), wraps + ([rest] if rest else []), [])
            out.append({**group, "parts": inner})
        elif "transform" in rest:
            a, b, c, d, e, f = matrix(rest.pop("transform"))
            assert abs(a - d) < 1e-9 and abs(b + c) < 1e-9 and abs(a * a + b * b - 1) < 1e-9, "only moved and turned"
            pose = [round(e, 3), round(f, 3), round(math.degrees(math.atan2(b, a)), 3), 1, 1, 1]
            out.append({"pose": pose, "ox": 0, "oy": 0, "parts": _cut(_kids(node), wraps + ([rest] if rest else []), [])})
        else:
            _cut(_kids(node), wraps + ([rest] if rest else []), out)
    _add_draw(out, still, wraps)
    return out


def _finish(parts: list, masks: dict) -> list:
    done = []
    for part in parts:
        if "draw" in part:
            box = _box(part["draw"])
            if box is None:
                continue
            missing = sorted(_mask_ids(part["draw"]) - set(_masks(part["draw"])))
            left, top = math.floor(box[0]) - 1, math.floor(box[1]) - 1
            size = [math.ceil(box[2]) + 1 - left, math.ceil(box[3]) + 1 - top]
            done.append({**part, "draw": [masks[i] for i in missing] + part["draw"], "box": [left, top, *size]})
        else:
            inner = _finish(part["parts"], masks)
            if inner:
                done.append({**part, "parts": inner})
    return done


def cut(tree: list) -> list:
    return _finish(_cut(tree, [], []), _masks(tree))
