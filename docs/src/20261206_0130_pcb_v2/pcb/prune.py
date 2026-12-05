"""Remove dangling track pieces from a route json (left over where localfix.py joined new copper to the kept copper).
First every track is split where an end of another track of its net and layer (or a via of its net) lies on its centre
line, as fixup.py and KiCad see it.  Then a piece with an end that meets nothing of its net on that layer (no end of
another track within 0.005 mm, no via, pad or hand-made copper area around it) is taken out, again and again, and so is
a routed via that joins only one thing (one track end, or nothing).  GND is skipped (its track ends may end in the GND pour, which is not
in the json).  KiCad's DRC (track_dangling) is the check afterwards.
usage: python3 prune.py board.json route.json out.json"""
import sys, json, math, collections

b = json.load(open(sys.argv[1])); r = json.load(open(sys.argv[2])); OUT = sys.argv[3]
LAY = {"F.Cu": "F", "B.Cu": "B", "In2.Cu": "I"}


def dps(p, a, c):
    dx, dy = c[0] - a[0], c[1] - a[1]; n = dx * dx + dy * dy
    t = 0 if n == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def inside(p, poly):
    x, y = p; s = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            s = not s
    return s


def players(p):
    return {"F", "B", "I"} if p["kind"] in ("tht", "npth") else set(p["lay"])


pads = collections.defaultdict(list); zones = collections.defaultdict(list)
for p in b["pads"]:
    pads[p["net"]].append(p)
for z in b["zones"]:
    if z["layer"] in LAY:
        zones[z["net"]].append((LAY[z["layer"]], [tuple(q) for q in z["pts"]]))


def end_ok(e, t, tracks, vias):
    """is the end e of track t joined to something else of its net?"""
    n, L = t["net"], t["layer"]
    for u in tracks:
        if u is not t and u["net"] == n and u["layer"] == L and min(math.dist(e, u["a"]), math.dist(e, u["b"])) < E:
            return True
    for v in vias:
        if v["net"] == n and math.dist(e, v["c"]) < v.get("d", 0.45) / 2:
            return True
    for p in pads[n]:
        x0, y0, x1, y1 = p["box"]
        if L in players(p) and x0 - 1e-3 <= e[0] <= x1 + 1e-3 and y0 - 1e-3 <= e[1] <= y1 + 1e-3:
            return True
    return any(zl == L and inside(e, pl) for zl, pl in zones[n])


tracks = r["tracks"]; vias = r["vias"] + b["vias"]
E = 0.005
# 1. split at T-junctions (an end of another piece, or a via, on the centre line, not at the ends)
nsplit = 0
changed = True
while changed:
    changed = False
    byk = collections.defaultdict(list)
    for t in tracks:
        byk[(t["net"], t["layer"])].append(t)
    for t in list(tracks):
        pts = [u[k] for u in byk[(t["net"], t["layer"])] if u is not t for k in ("a", "b")] + [v["c"] for v in vias if v["net"] == t["net"]]
        for p in pts:
            if dps(p, t["a"], t["b"]) < E and math.dist(p, t["a"]) > E and math.dist(p, t["b"]) > E:
                tracks.remove(t)
                tracks += [dict(t, b=list(p)), dict(t, a=list(p))]
                nsplit += 1; changed = True
                break
        if changed:
            break
print("tracks split at T-junctions:", nsplit)
# 2. the same piece twice (a kept piece and localfix's join piece on top of it): keep one
seen, dup = set(), 0
for t in list(tracks):
    k = (t["net"], t["layer"]) + tuple(sorted([(round(t["a"][0], 3), round(t["a"][1], 3)), (round(t["b"][0], 3), round(t["b"][1], 3))]))
    if k in seen:
        tracks.remove(t); dup += 1
    seen.add(k)
print("pieces lying twice, one removed:", dup)
# 3. an end that meets no end but whose copper overlaps the end of another piece of the net (a join a few hundredths of
#    a mm off): join it explicitly with a short piece, so that it is not taken for a dangling end
nsnap = 0
for t in list(tracks):
    for k in ("a", "b"):
        e = t[k]
        if t["net"] == "GND" or end_ok(e, t, tracks, vias):
            continue
        cand = [(math.dist(e, u[q]), u[q]) for u in tracks if u is not t and u["net"] == t["net"] and u["layer"] == t["layer"]
                for q in ("a", "b") if math.dist(e, u[q]) < (t["w"] + u["w"]) / 2
                and math.dist(u[q], t["b" if k == "a" else "a"]) >= t["w"]]   # not back beside its own other end (a stub)
        if cand:
            d, q = min(cand)
            tracks.append(dict(t, a=list(e), b=list(q))); nsnap += 1
            print(f"  joined {t['net']} {t['layer']} {e} -> {q} ({d:.3f} mm)")
print("ends joined to an overlapping end:", nsnap)
def via_links(v, tracks):
    """how many things of its net a routed via joins: track ends, pads, hand-made areas and planes (any layer)"""
    n = v["net"]; c = v["c"]; rad = v.get("d", 0.45) / 2
    k = sum(1 for t in tracks if t["net"] == n for e in (t["a"], t["b"]) if math.dist(e, c) < rad)
    k += sum(1 for p in pads[n] if p["box"][0] - rad <= c[0] <= p["box"][2] + rad and p["box"][1] - rad <= c[1] <= p["box"][3] + rad)
    k += sum(1 for zl, pl in zones[n] if inside(c, pl))
    return k


gone, gone_v = [], []
while True:
    bad = [t for t in tracks if t["net"] != "GND" and not (end_ok(t["a"], t, tracks, vias) and end_ok(t["b"], t, tracks, vias))]
    badv = [v for v in r["vias"] if v["net"] != "GND" and via_links(v, tracks) <= 1]
    if not bad and not badv:
        break
    for t in bad:
        tracks.remove(t); gone.append(t)
    for v in badv:
        r["vias"].remove(v); vias.remove(v); gone_v.append(v)
r["tracks"] = tracks
json.dump(r, open(OUT, "w"))
for t in gone:
    print(f"  removed {t['net']} {t['layer']} {t['a']} -> {t['b']} ({math.dist(t['a'], t['b']):.3f} mm)")
for v in gone_v:
    print(f"  removed via {v['net']} {v['c']}")
print(f"dangling pieces removed: {len(gone)}, dangling vias removed: {len(gone_v)}; written {OUT}")
