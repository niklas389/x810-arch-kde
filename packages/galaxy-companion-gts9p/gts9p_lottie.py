# SPDX-License-Identifier: MIT
"""A small renderer for the vector animations (Lottie files) Android draws its
fingerprint symbols with: shape layers with groups, paths, rounded
rectangles, fills, strokes, trims and transforms, animated or not.  Nothing
else of the format is supported; load() refuses a file that needs more.
"""
import json

import cairo

SHAPES = {"gr", "sh", "rc", "st", "fl", "tm", "tr"}


def _ease(o, i, x):
    """The key frame's bezier easing: progress at time x (both 0..1)."""
    def first(value):
        return value[0] if isinstance(value, list) else value
    x1, y1, x2, y2 = first(o["x"]), first(o["y"]), first(i["x"]), first(i["y"])
    low, high = 0.0, 1.0
    for _ in range(24):
        t = (low + high) / 2
        if 3 * (1 - t) ** 2 * t * x1 + 3 * (1 - t) * t * t * x2 + t ** 3 < x:
            low = t
        else:
            high = t
    t = (low + high) / 2
    return 3 * (1 - t) ** 2 * t * y1 + 3 * (1 - t) * t * t * y2 + t ** 3


def _mix(a, b, f):
    if isinstance(a, dict):
        return {key: _mix(a[key], b[key], f) if key != "c" else a[key] for key in a}
    if isinstance(a, list):
        return [_mix(p, q, f) for p, q in zip(a, b)]
    return a + (b - a) * f


def value(prop, frame, default=None):
    """A property's value at a frame; scalars come out as numbers."""
    if prop is None:
        return default
    k = prop["k"]
    if prop.get("a") == 1 or (isinstance(k, list) and k and isinstance(k[0], dict) and "t" in k[0]):
        keys = k
        if frame <= keys[0]["t"]:
            out = keys[0]["s"]
        else:
            out = keys[-1].get("s") or keys[-2].get("e") or keys[-2]["s"]
            for here, after in zip(keys, keys[1:]):
                if here["t"] <= frame < after["t"]:
                    out = here["s"]
                    end = here.get("e") or after.get("s")
                    if end is not None and here.get("h") != 1:
                        x = (frame - here["t"]) / (after["t"] - here["t"])
                        if "o" in here and "i" in here:
                            x = _ease(here["o"], here["i"], x)
                        out = _mix(out, end, x)
                    break
    else:
        out = k
    if isinstance(out, list) and len(out) == 1:
        out = out[0]
    return out


def _transform(cr, tr, frame):
    """Applies a transform; returns its opacity."""
    px, py = (value(tr.get("p"), frame, [0, 0]) + [0, 0])[:2]
    ax, ay = (value(tr.get("a"), frame, [0, 0]) + [0, 0])[:2]
    scale = value(tr.get("s"), frame, [100, 100])
    sx, sy = scale[0] / 100, scale[1] / 100
    cr.translate(px, py)
    cr.rotate(value(tr.get("r"), frame, 0) * 3.141592653589793 / 180)
    # a scale of zero has no inverse and stops cairo
    cr.scale(sx or 1e-4, sy or 1e-4)
    cr.translate(-ax, -ay)
    return value(tr.get("o"), frame, 100) / 100


def _path(cr, item, frame):
    if item["ty"] == "rc":
        x, y = value(item["p"], frame)[:2]
        w, h = value(item["s"], frame)[:2]
        r = min(value(item["r"], frame), w / 2, h / 2)
        x, y, q = x - w / 2, y - h / 2, 1.5707963267948966
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -q, 0)
        cr.arc(x + w - r, y + h - r, r, 0, q)
        cr.arc(x + r, y + h - r, r, q, 2 * q)
        cr.arc(x + r, y + r, r, 2 * q, 3 * q)
        cr.close_path()
        return
    shape = value(item["ks"], frame)
    points, ins, outs = shape["v"], shape["i"], shape["o"]
    if not points:
        return
    cr.move_to(*points[0][:2])
    count = len(points)
    for n in range(count if shape.get("c") else count - 1):
        a, b = n, (n + 1) % count
        cr.curve_to(points[a][0] + outs[a][0], points[a][1] + outs[a][1],
                    points[b][0] + ins[b][0], points[b][1] + ins[b][1],
                    points[b][0], points[b][1])
    if shape.get("c"):
        cr.close_path()


def _paths(cr, items, frame):
    """Adds the paths of the items; a fill or stroke beside a group holds for
    the group's paths too."""
    for item in items:
        if item["ty"] in ("sh", "rc"):
            _path(cr, item, frame)
        elif item["ty"] == "gr" and not item.get("hd"):
            cr.save()
            for inner in item["it"]:
                if inner["ty"] == "tr":
                    _transform(cr, inner, frame)
            _paths(cr, item["it"], frame)
            cr.restore()


def _trimmed(cr, start, end):
    """Replaces the current path by its part between two fractions."""
    flat, lines, total = cr.copy_path_flat(), [], 0.0
    here = first = (0.0, 0.0)
    for kind, pts in flat:
        if kind == cairo.PATH_MOVE_TO:
            here = first = pts
            continue
        to = first if kind == cairo.PATH_CLOSE_PATH else pts
        length = ((to[0] - here[0]) ** 2 + (to[1] - here[1]) ** 2) ** 0.5
        lines.append((here, to, total, length))
        total += length
        here = to
    cr.new_path()
    low, high, last = start * total, end * total, None
    for a, b, at, length in lines:
        if not length or at + length <= low or at >= high:
            continue
        f, g = max(0.0, (low - at) / length), min(1.0, (high - at) / length)
        p = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
        q = (a[0] + (b[0] - a[0]) * g, a[1] + (b[1] - a[1]) * g)
        if last is None or abs(last[0] - p[0]) + abs(last[1] - p[1]) > 1e-6:
            cr.move_to(*p)
        cr.line_to(*q)
        last = q


class Animation:
    def __init__(self, data):
        self.width, self.height = data["w"], data["h"]
        self.first, self.last, self.rate = data["ip"], data["op"], data["fr"]
        self.layers = data["layers"]
        self.seconds = (self.last - self.first) / self.rate
        for layer in self.layers:
            if layer["ty"] != 4 or {"masksProperties", "tt", "parent"} & set(layer):
                raise ValueError("unsupported layer")
            self._check(layer["shapes"])

    def _check(self, items):
        for item in items:
            if item["ty"] not in SHAPES:
                raise ValueError(f"unsupported shape {item['ty']}")
            if item["ty"] == "gr":
                self._check(item["it"])

    def draw(self, cr, seconds, colours):
        """Draws the picture at a time into 0..width x 0..height.  colours
        maps a layer's class to (r, g, b); None there leaves the layer out."""
        frame = self.first + min(max(seconds, 0.0) * self.rate, self.last - self.first - 0.01)
        for layer in reversed(self.layers):
            if not layer["ip"] <= frame < layer["op"]:
                continue
            colour = colours.get(layer.get("cl", ""), ())
            if colour is None:
                continue
            cr.save()
            opacity = _transform(cr, layer["ks"], frame)
            if opacity > 0:
                self._group(cr, layer["shapes"], frame, opacity, colour)
            cr.restore()

    def _group(self, cr, items, frame, opacity, colour, trims=()):
        cr.save()
        for item in items:
            if item["ty"] == "tr":
                opacity *= _transform(cr, item, frame)
        # A trim also holds for the paths of the groups beside it.
        trims = [item for item in items if item["ty"] == "tm"] + list(trims)
        # Later items lie below earlier ones.
        for at in range(len(items) - 1, -1, -1):
            item = items[at]
            if item.get("hd"):
                continue
            if item["ty"] == "gr":
                self._group(cr, item["it"], frame, opacity, colour, trims)
            elif item["ty"] in ("fl", "st"):
                cr.new_path()
                _paths(cr, items[:at], frame)
                for trim in trims:
                    start, end = value(trim["s"], frame) / 100, value(trim["e"], frame) / 100
                    _trimmed(cr, min(start, end), max(start, end))
                red, green, blue = colour or value(item["c"], frame)[:3]
                cr.set_source_rgba(red, green, blue,
                                   opacity * value(item.get("o"), frame, 100) / 100)
                if item["ty"] == "fl":
                    cr.fill()
                    continue
                width = value(item["w"], frame)
                if width > 0:
                    cr.set_line_width(width)
                    cr.set_line_cap({2: cairo.LINE_CAP_ROUND, 3: cairo.LINE_CAP_SQUARE}
                                    .get(item.get("lc"), cairo.LINE_CAP_BUTT))
                    cr.set_line_join({2: cairo.LINE_JOIN_ROUND, 3: cairo.LINE_JOIN_BEVEL}
                                     .get(item.get("lj"), cairo.LINE_JOIN_MITER))
                    cr.stroke()
        cr.restore()


def load(path):
    """The animation in a file, or None when there is none that can be drawn."""
    try:
        with open(path, encoding="utf-8") as handle:
            return Animation(json.load(handle))
    except (OSError, ValueError, KeyError, TypeError):
        return None
