"""Clean-up of a router result before it goes into KiCad.
1. Two vias of the same net closer than (drill + hole-to-hole spacing): the later one is removed and, on every layer where
   tracks ended on it, a short track joins its place to the kept via.  Only done when they are closer than the via
   diameter, so the new track lies inside the copper of the two vias (no new clearance problem); otherwise reported.
2. A track end (or via) lying inside another track of the same net and layer (T-junction): that track is split there,
   so that KiCad sees two ends meeting.
usage: python3 fixup.py in.json out.json"""
import sys, json, math

r = json.load(open(sys.argv[1]))
tracks, vias = r["tracks"], r["vias"]
E = 1e-6


def d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


# 1 ------------------------------------------------------------------ vias too close
removed, joined, left = set(), 0, []
for i, v in enumerate(vias):
    if i in removed:
        continue
    lim = v.get("drill", 0.25) + 0.25
    for j in range(i + 1, len(vias)):
        w = vias[j]
        if j in removed or w["net"] != v["net"] or d(v["c"], w["c"]) >= lim - E:
            continue
        if d(v["c"], w["c"]) > v.get("d", 0.45) + E:
            left.append((v["net"], v["c"], w["c"]))
            continue
        for lay in "FBI":
            ws = [t["w"] for t in tracks if t["layer"] == lay and t["net"] == v["net"] and (d(t["a"], w["c"]) < E or d(t["b"], w["c"]) < E)]
            if ws:
                tracks.append(dict(net=v["net"], layer=lay, w=max(ws), a=list(w["c"]), b=list(v["c"])))
        removed.add(j)
        joined += 1
r["vias"] = [v for i, v in enumerate(vias) if i not in removed]

# 2 ------------------------------------------------------------------ T-junctions
def inside(p, t):
    ax, ay = t["a"]; bx, by = t["b"]
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 < E:
        return False
    s = ((p[0] - ax) * dx + (p[1] - ay) * dy) / l2
    if s <= 1e-4 or s >= 1 - 1e-4:
        return False
    return math.hypot(ax + s * dx - p[0], ay + s * dy - p[1]) < 1e-4


splits = 0
changed = True
while changed:
    changed = False
    pts = {}
    for t in tracks:
        for p in (t["a"], t["b"]):
            pts.setdefault((t["net"], t["layer"]), []).append(p)
    for v in r["vias"]:
        for lay in "FBI":
            pts.setdefault((v["net"], lay), []).append(v["c"])
    out = []
    for t in tracks:
        cut = None
        for p in pts.get((t["net"], t["layer"]), []):
            if inside(p, t):
                cut = p
                break
        if cut is None:
            out.append(t)
        else:
            out.append(dict(t, b=list(cut)))
            out.append(dict(t, a=list(cut)))
            splits += 1
            changed = True
    tracks = out
r["tracks"] = tracks
json.dump(r, open(sys.argv[2], "w"))
print(f"vias joined {joined}, left as they were (too far apart to join safely) {left}; tracks split at T-junctions {splits}")
