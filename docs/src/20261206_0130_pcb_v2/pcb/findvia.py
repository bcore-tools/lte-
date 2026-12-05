"""Places for one via of NET near a point, with a straight track (layer TL, width TW) from the pad centre to it.
usage: python3 findvia.py board.json route.json NET px,py TL TW x0,y0,x1,y1"""
import sys, json, math
b = json.load(open(sys.argv[1])); r = json.load(open(sys.argv[2]))
NET = sys.argv[3]; P = tuple(map(float, sys.argv[4].split(","))); TL = sys.argv[5]; TW = float(sys.argv[6])
X0, Y0, X1, Y1 = map(float, sys.argv[7].split(","))
VD, CLR = 0.45, 0.127 + 0.03
W, H = b["size"]
LN = {"F": "F.Cu", "B": "B.Cu", "I": "In2.Cu"}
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
def obs(L):
    o = []
    for t in r["tracks"] + b.get("tracks", []):
        if t["layer"] == L and t["net"] != NET:
            o.append(("seg", tuple(t["a"]), tuple(t["b"]), t["w"] / 2))
    for v in r["vias"] + b["vias"]:
        if v["net"] != NET:
            o.append(("seg", tuple(v["c"]), tuple(v["c"]), v.get("d", 0.45) / 2))
    for p in b["pads"]:
        if p["net"] == NET or not (L in p["lay"] or p["kind"] in ("npth", "tht")):
            continue
        x0, y0, x1, y1 = p["box"]
        if p.get("round") or p["kind"] in ("npth", "tht"):
            o.append(("seg", tuple(p["c"]), tuple(p["c"]), (x1 - x0) / 2))
        else:
            o.append(("poly", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]))
    for z in b["zones"]:
        if z["layer"] == LN[L] and z["net"] not in (NET, "GND") and L != "I":     # In2 areas are poured planes: a via cuts its own hole
            o.append(("poly", [tuple(q) for q in z["pts"]]))
    return o
def gap(segs, hw, o):
    g = 9
    for it in o:
        if it[0] == "seg":
            d = min(dss(a, c, it[1], it[2]) for a, c in segs) - it[3] - hw
        else:
            pl = it[1]
            d = -1 if any(inside(a, pl) for a, c in segs) else min(dss(a, c, p, q) for a, c in segs for p, q in zip(pl, pl[1:] + pl[:1])) - hw
        g = min(g, d)
    return g
O = {L: obs(L) for L in "FBI"}
import os
IGN = os.environ.get("IGNORE_KEEP", "")
keeps = [k["box"] for k in b.get("keep", []) if k.get("vias") and not (IGN and IGN in k.get("name", ""))]
res = []
y = Y0
while y <= Y1 + 1e-9:
    x = X0
    while x <= X1 + 1e-9:
        c = (round(x, 3), round(y, 3))
        if VD / 2 + 0.3 <= c[0] <= W - VD / 2 - 0.3 and VD / 2 + 0.3 <= c[1] <= H - VD / 2 - 0.3 and \
           not any(k[0] - VD / 2 <= c[0] <= k[2] + VD / 2 and k[1] - VD / 2 <= c[1] <= k[3] + VD / 2 for k in keeps):
            gv = min(gap([(c, c)], VD / 2, O[L]) for L in "FBI")
            if gv >= CLR:
                gt = gap([(P, c)], TW / 2, O[TL])
                if gt >= CLR:
                    res.append((math.dist(P, c), c, round(gv, 3), round(gt, 3)))
        x += 0.05
    y += 0.05
res.sort()
EX = [float(v) for v in os.environ.get("EXCL", "").split(",") if v]       # keep the via off this box (e.g. the pad itself)
if EX:
    res = [q for q in res if not (EX[0] - VD / 2 - 0.1 <= q[1][0] <= EX[2] + VD / 2 + 0.1 and EX[1] - VD / 2 - 0.1 <= q[1][1] <= EX[3] + VD / 2 + 0.1)]
for q in res[:8]:
    print(f"via {q[1]}  track {q[0]:.2f} mm  gap via {q[2]}  track {q[3]}")
print(len(res), "places")
