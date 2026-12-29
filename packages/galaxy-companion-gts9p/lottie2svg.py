#!/usr/bin/python3 -I
# SPDX-License-Identifier: MIT
"""Static frame of a simple Lottie (shape layers, paths, strokes/fills) as SVG."""
import json, sys
def val(p):
    k = p.get("k")
    if isinstance(k, list) and k and isinstance(k[0], dict):
        k = [x for x in k if "s" in x][-1]["s"]
    return k
def path(k):
    v, i, o = k["v"], k["i"], k["o"]
    d = [f"M{v[0][0]:.3f},{v[0][1]:.3f}"]
    n = len(v)
    for a in range(n if k.get("c") else n - 1):
        b = (a + 1) % n
        d.append(f"C{v[a][0]+o[a][0]:.3f},{v[a][1]+o[a][1]:.3f} {v[b][0]+i[b][0]:.3f},{v[b][1]+i[b][1]:.3f} {v[b][0]:.3f},{v[b][1]:.3f}")
    return " ".join(d) + ("Z" if k.get("c") else "")
def tr(ks):
    p, a = val(ks.get("p", {"k": [0, 0]})), val(ks.get("a", {"k": [0, 0]}))
    s = val(ks.get("s", {"k": [100, 100]}))
    return f"translate({p[0]:.3f},{p[1]:.3f}) scale({s[0]/100:.4f},{s[1]/100:.4f}) translate({-a[0]:.3f},{-a[1]:.3f})"
def group(items, out):
    paths, style, t = [], {}, ""
    for it in items:
        ty = it["ty"]
        if ty == "gr":
            sub = []; group(it["it"], sub); paths.append("\n".join(sub))
        elif ty == "sh":
            paths.append(("d", path(val(it["ks"]))))
        elif ty == "st":
            style["stroke"] = "#fff"; w = val(it['w']); w = w[0] if isinstance(w, list) else w; style["stroke-width"] = f"{w:.3f}"
            style["stroke-linecap"] = {1: "butt", 2: "round", 3: "square"}.get(it.get("lc", 2))
            style["stroke-linejoin"] = {1: "miter", 2: "round", 3: "bevel"}.get(it.get("lj", 2))
        elif ty == "fl":
            style["fill"] = "#fff"
        elif ty == "tr":
            t = tr(it)
    style.setdefault("fill", "none")
    attrs = " ".join(f'{k}="{v}"' for k, v in style.items())
    out.append(f'<g transform="{t}" {attrs}>')
    for p in paths:
        out.append(f'<path d="{p[1]}"/>' if isinstance(p, tuple) else p)
    out.append("</g>")
d = json.load(open(sys.argv[1]))
out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{d["w"]}" height="{d["h"]}" viewBox="0 0 {d["w"]} {d["h"]}">']
for layer in reversed(d["layers"]):
    if layer.get("ty") != 4: continue
    out.append(f'<g transform="{tr(layer["ks"])}">'); group(layer["shapes"], out); out.append("</g>")
    if len(sys.argv) > 3: break
out.append("</svg>")
open(sys.argv[2], "w").write("\n".join(out))
