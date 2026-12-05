"""Part heights from the KiCad 3D models (STEP) and from datasheet values for parts without a model.

usage: python3 -I heights.py <board .kicad_pcb> <3D model root> <out.json>
Height of a model = largest z of all CARTESIAN_POINTs after the footprint's model rotation/offset (a slight over-estimate:
B-spline control points can lie a little outside the surface).  The STEP files are read as text only.
"""
import sys, re, math, json, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pcb"))
from sexp import parse

pcb, root, out = sys.argv[1], sys.argv[2], sys.argv[3]
tree = parse(open(pcb).read())
CP = re.compile(r"CARTESIAN_POINT\s*\(\s*'[^']*'\s*,\s*\(\s*([-0-9.Ee+]+)\s*,\s*([-0-9.Ee+]+)\s*,\s*([-0-9.Ee+]+)\s*\)")
cache = {}


def pts(path):
    if path not in cache:
        try:
            txt = open(path, errors="ignore").read()
            cache[path] = [(float(a), float(b), float(c)) for a, b, c in CP.findall(txt)]
        except FileNotFoundError:
            cache[path] = None
    return cache[path]


def rot(p, r):
    x, y, z = p
    rx, ry, rz = (math.radians(-v) for v in r)        # KiCad model rotation is clockwise-positive
    y, z = y * math.cos(rx) - z * math.sin(rx), y * math.sin(rx) + z * math.cos(rx)
    x, z = x * math.cos(ry) + z * math.sin(ry), -x * math.sin(ry) + z * math.cos(ry)
    return x, y, z


def get(node, key):
    for c in node[1:]:
        if isinstance(c, list) and c and c[0] == key:
            return c
    return None


res = []
for fp in tree[1:]:
    if not (isinstance(fp, list) and fp and fp[0] == "footprint"):
        continue
    layer = get(fp, "layer")[1]
    at = get(fp, "at")
    ref = None
    for c in fp[1:]:
        if isinstance(c, list) and c and c[0] == "property" and c[1] == "Reference":
            ref = c[2]
    models = [c for c in fp[1:] if isinstance(c, list) and c and c[0] == "model"]
    h, src = None, None
    for m in models:
        path = m[1].replace("${KICAD9_3DMODEL_DIR}", root)
        p = pts(path)
        if not p:
            src = "model file missing: " + os.path.basename(path)
            continue
        off = [float(v) for v in get(get(m, "offset"), "xyz")[1:4]]
        sc = [float(v) for v in get(get(m, "scale"), "xyz")[1:4]]
        rr = [float(v) for v in get(get(m, "rotate"), "xyz")[1:4]]
        zs = [rot((a * sc[0], b * sc[1], c * sc[2]), rr)[2] + off[2] for a, b, c in p]
        h = max(zs); src = os.path.basename(path)
    if not models:
        src = "no model in footprint"
    res.append(dict(ref=ref, side="F" if layer.startswith("F") else "B", x=float(at[1]), y=float(at[2]), h=h, src=src, fp=fp[1]))
json.dump(res, open(out, "w"), indent=0)
for side in "FB":
    print(f"--- {side}: tallest 15 with a model")
    for r in sorted([r for r in res if r["side"] == side and r["h"] is not None], key=lambda r: -r["h"])[:15]:
        print(f"  {r['ref']:6s} {r['h']:5.2f} mm at ({r['x']:.1f},{r['y']:.1f})  {r['src']}")
    print(f"--- {side}: no height from a model")
    for r in [r for r in res if r["side"] == side and r["h"] is None]:
        print(f"  {r['ref']:6s} at ({r['x']:.1f},{r['y']:.1f})  {r['fp']}  ({r['src']})")
