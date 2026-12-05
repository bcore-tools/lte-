"""Quick open-circuit check of a route json (before KiCad): for every net without a supply plane / GND pour, are all its
pads joined by the routed tracks, vias and the hand-made copper of board.json?
usage: python3 conncheck.py board.json route.json"""
import sys, json, math, collections

b = json.load(open(sys.argv[1])); r = json.load(open(sys.argv[2]))
E = 0.02


def dps(p, a, c):
    dx, dy = c[0] - a[0], c[1] - a[1]; n = dx * dx + dy * dy
    t = 0 if n == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def inbox(p, bx, m=0.0):
    return bx[0] - m <= p[0] <= bx[2] + m and bx[1] - m <= p[1] <= bx[3] + m


def inside(p, poly):
    x, y = p; s = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            s = not s
    return s


plane_nets = {z["net"] for z in b["zones"] if z["layer"] in ("In1.Cu", "In2.Cu")} | {"GND"}
LAY = {"F.Cu": "F", "B.Cu": "B", "In1.Cu": "I1", "In2.Cu": "I"}
items = collections.defaultdict(list)       # net -> [(kind, data)]
for p in b["pads"]:
    if p["net"]:
        items[p["net"]].append(("pad", p))
for t in r["tracks"] + b.get("tracks", []):
    items[t["net"]].append(("trk", t))
for v in r["vias"] + b["vias"]:
    items[v["net"]].append(("via", v))
for z in b["zones"]:
    if z["layer"] in ("F.Cu", "B.Cu"):
        items[z["net"]].append(("zone", dict(layer=LAY[z["layer"]], pts=[tuple(q) for q in z["pts"]])))


def players(p):
    if p["kind"] in ("tht", "npth"):
        return {"F", "B", "I", "I1"}
    return set(p["lay"]) if isinstance(p["lay"], list) else {p["lay"]}


def touch(x, y):
    (k1, a), (k2, c) = x, y
    if k1 > k2:
        (k1, a), (k2, c) = (k2, c), (k1, a)
    if k1 == "pad" and k2 == "pad":
        return False
    if k1 == "pad" and k2 == "trk":
        if c["layer"] not in players(a):
            return False
        n = max(2, int(math.dist(c["a"], c["b"]) / 0.05) + 1)       # any point of the track on the pad
        return any(inbox((c["a"][0] + (c["b"][0] - c["a"][0]) * k / (n - 1), c["a"][1] + (c["b"][1] - c["a"][1]) * k / (n - 1)), a["box"], E)
                   for k in range(n))
    if k1 == "pad" and k2 == "via":
        return inbox(c["c"], a["box"], c.get("d", 0.45) / 2)
    if k1 == "pad" and k2 == "zone":
        x0, y0, x1, y1 = a["box"]
        return c["layer"] in players(a) and (any(inside(q, c["pts"]) for q in [a["c"], (x0, y0), (x1, y0), (x1, y1), (x0, y1)])
                                              or any(inbox(q, a["box"]) for q in c["pts"]))
    if k1 == "trk" and k2 == "trk":
        if a["layer"] != c["layer"]:
            return False
        # as KiCad: an end of one track lying on the copper of the other
        return min(dps(a["a"], c["a"], c["b"]), dps(a["b"], c["a"], c["b"])) < c["w"] / 2 or min(dps(c["a"], a["a"], a["b"]), dps(c["b"], a["a"], a["b"])) < a["w"] / 2
    if k1 == "trk" and k2 == "via":
        return dps(c["c"], a["a"], a["b"]) < c.get("d", 0.45) / 2
    if k1 == "trk" and k2 == "zone":
        return a["layer"] == c["layer"] and (inside(a["a"], c["pts"]) or inside(a["b"], c["pts"]))
    if k1 == "via" and k2 == "via":
        return math.dist(a["c"], c["c"]) < E
    if k1 == "via" and k2 == "zone":
        return inside(a["c"], c["pts"])
    if k1 == "zone" and k2 == "zone":
        if a["layer"] != c["layer"]:
            return False
        def samp(P):                       # points along the outline every 0.05 mm (crossing shapes share no corner)
            out = []
            for p, q in zip(P, P[1:] + P[:1]):
                k = max(1, int(math.dist(p, q) / 0.05))
                out += [(p[0] + (q[0] - p[0]) * i / k + 1e-4, p[1] + (q[1] - p[1]) * i / k + 1e-4) for i in range(k)]
            return out
        return any(inside(q, c["pts"]) for q in samp(a["pts"])) or any(inside(q, a["pts"]) for q in samp(c["pts"]))
    return False


bad = 0
for net, its in sorted(items.items()):
    if net in plane_nets:
        continue
    pads = [i for i, (k, _) in enumerate(its) if k == "pad"]
    if len(pads) < 2:
        continue
    par = list(range(len(its)))

    def f(i):
        while par[i] != i:
            par[i] = par[par[i]]; i = par[i]
        return i
    for i in range(len(its)):
        for j in range(i + 1, len(its)):
            if f(i) != f(j) and touch(its[i], its[j]):
                par[f(i)] = f(j)
    groups = collections.defaultdict(list)
    for i in pads:
        p = its[i][1]; groups[f(i)].append(f"{p['ref']}.{p['num']}")
    if len(groups) > 1:
        bad += 1
        print(f"OPEN {net}: " + " | ".join(",".join(g) for g in groups.values()))
print(f"nets with an open: {bad}")
