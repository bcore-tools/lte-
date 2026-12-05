"""Clearance of a few new track pieces to the other nets' copper on the same layer (own check before KiCad's DRC).
usage: python3 clrcheck.py board.json route.json <net> <layer F|B|I> <w> x,y x,y ...   (polyline)
Prints the smallest edge-to-edge gaps (mm). Hand-made copper areas count as their polygon."""
import sys, json, math
b = json.load(open(sys.argv[1])); r = json.load(open(sys.argv[2]))
NET, L, W = sys.argv[3], sys.argv[4], float(sys.argv[5])
pts = [tuple(map(float, p.split(","))) for p in sys.argv[6:]]
segs = list(zip(pts, pts[1:]))
LN = {"F": "F.Cu", "B": "B.Cu", "I": "In2.Cu"}[L]


def dps(p, a, c):
    dx, dy = c[0] - a[0], c[1] - a[1]; n = dx * dx + dy * dy
    t = 0 if n == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def cross(a, c, p, q):
    o = lambda u, v, w: (v[0] - u[0]) * (w[1] - u[1]) - (v[1] - u[1]) * (w[0] - u[0])
    return o(a, c, p) * o(a, c, q) < 0 and o(p, q, a) * o(p, q, c) < 0


def dss(a, c, p, q):
    return 0.0 if cross(a, c, p, q) else min(dps(a, p, q), dps(c, p, q), dps(p, a, c), dps(q, a, c))


def inside(p, poly):
    x, y = p; s = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            s = not s
    return s


def dpoly(poly):
    if any(inside(p, poly) for p in pts):
        return 0.0
    return min(dss(a, c, p, q) for a, c in segs for p, q in zip(poly, poly[1:] + poly[:1]))


dl = lambda p, q: min(dss(a, c, p, q) for a, c in segs)
out = []
for t in r["tracks"] + b.get("tracks", []):
    if t["layer"] == L and t["net"] != NET:
        out.append((dl(t["a"], t["b"]) - W / 2 - t["w"] / 2, "track", t["net"], t["a"], t["b"]))
for v in r["vias"] + b["vias"]:
    if v["net"] != NET:
        out.append((dl(v["c"], v["c"]) - W / 2 - v.get("d", 0.45) / 2, "via", v["net"], v["c"]))
for p in b["pads"]:
    if (L in p["lay"] or (L == "I" and p["kind"] == "tht")) and p["net"] != NET:
        x0, y0, x1, y1 = p["box"]
        if p.get("round"):
            g = dl(p["c"], p["c"]) - (x1 - x0) / 2
        else:
            g = dpoly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
        out.append((g - W / 2, "pad", p["ref"] + "." + p["num"], p["net"]))
for z in b["zones"]:
    if z["layer"] == LN and z["net"] != NET:
        out.append((dpoly([tuple(q) for q in z["pts"]]) - W / 2, "zone", z["net"], z["layer"]))
out.sort(key=lambda o: o[0])
for o in out[:6]:
    print(round(o[0], 3), *o[1:])
