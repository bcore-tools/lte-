"""Add length to one line of a USB pair with a meander (serpentine) on its own layer, where there is room.

usage: python3 meander.py board.json route.json out.json NET ADD_MM [x,y]
  NET     the shorter line of the pair (exact net name)
  ADD_MM  length to add (mm)
  x,y     optional: prefer straight pieces near this point (TI SPRAAR7J 2.3: match the length close to the end where the
          mismatch comes from)
The meander: legs at right angles to the track, PITCH mm apart (centre to centre), 45-degree chamfers of CH mm at every
corner, bump height chosen so that the added length is ADD_MM.  A place is taken only if every new piece keeps
CLR + MARGIN from all copper of other nets on that layer (tracks, vias, pads, hand-made areas), 0.3 mm from the board
edge, and stays out of the router's keep-out boxes for that layer.  Prints what it did; KiCad's DRC is the final check.
"""
import sys, json, math

b = json.load(open(sys.argv[1])); r = json.load(open(sys.argv[2])); OUT = sys.argv[3]
NET, ADD = sys.argv[4], float(sys.argv[5])
NEAR = tuple(map(float, sys.argv[6].split(","))) if len(sys.argv) > 6 else None
CLR, MARGIN, PITCH, CH, EDGE = 0.127, 0.03, 1.2, 0.15, 0.3
HMIN, HMAX = 0.45, 1.4
W, H = b["size"]
LN = {"F": "F.Cu", "B": "B.Cu"}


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


def obstacles(layer):
    """(kind, geometry, half width) of every other-net copper on the layer"""
    obs = []
    for t in r["tracks"] + b.get("tracks", []):
        if t["layer"] == layer and t["net"] != NET:
            obs.append(("seg", (tuple(t["a"]), tuple(t["b"])), t["w"] / 2))
    for v in r["vias"] + b["vias"]:
        if v["net"] != NET:
            obs.append(("seg", (tuple(v["c"]), tuple(v["c"])), v.get("d", 0.45) / 2))
    for p in b["pads"]:
        if p["net"] == NET or not (layer in p["lay"] or p["kind"] == "npth"):
            continue
        x0, y0, x1, y1 = p["box"]
        if p.get("round") or p["kind"] == "npth":
            obs.append(("seg", (tuple(p["c"]), tuple(p["c"])), (x1 - x0) / 2))
        else:
            obs.append(("poly", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 0.0))
    for z in b["zones"]:
        if z["layer"] == LN[layer] and z["net"] != NET:
            obs.append(("poly", [tuple(q) for q in z["pts"]], 0.0))
    keeps = [k["box"] for k in b.get("keep", []) if k.get(layer) and k.get("tracks")]
    return obs, keeps


def bbox_of(o):
    if o[0] == "seg":
        (a, c), hw = o[1], o[2]
        return min(a[0], c[0]) - hw, min(a[1], c[1]) - hw, max(a[0], c[0]) + hw, max(a[1], c[1]) + hw
    xs = [q[0] for q in o[1]]; ys = [q[1] for q in o[1]]
    return min(xs), min(ys), max(xs), max(ys)


def clear(poly, w, obs, keeps):
    """smallest gap of the new polyline (width w) to the obstacles, or -1 if it leaves the board / enters a keep-out"""
    segs = list(zip(poly, poly[1:]))
    xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
    if min(xs) < EDGE + w / 2 or min(ys) < EDGE + w / 2 or max(xs) > W - EDGE - w / 2 or max(ys) > H - EDGE - w / 2:
        return -1
    for k in keeps:
        for a, c in segs:
            # a piece inside or crossing a keep box
            box = [(k[0], k[1]), (k[2], k[1]), (k[2], k[3]), (k[0], k[3])]
            if inside(a, box) or inside(c, box) or any(dss(a, c, p, q) < w / 2 for p, q in zip(box, box[1:] + box[:1])):
                return -1
    bx = (min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 2)
    g = 9.0
    for o in obs:
        ox = bbox_of(o)
        if ox[2] < bx[0] or ox[0] > bx[2] or ox[3] < bx[1] or ox[1] > bx[3]:
            continue
        if o[0] == "seg":
            (p, q), hw = o[1], o[2]
            d = min(dss(a, c, p, q) for a, c in segs) - hw
        else:
            pl = o[1]
            d = 0.0 if any(inside(p, pl) for p in poly) else min(dss(a, c, p, q) for a, c in segs for p, q in zip(pl, pl[1:] + pl[:1]))
        g = min(g, d - w / 2)
        if g < CLR + MARGIN:
            return g
    return g


def meander(a, u, n, nb, h):
    """polyline from a along u with nb rectangular bumps of height h to the side n (chamfered corners)"""
    P = lambda s, t: (round(a[0] + u[0] * s + n[0] * t, 4), round(a[1] + u[1] * s + n[1] * t, 4))
    pts = [P(0, 0)]
    s = 0.0
    for i in range(nb):
        pts += [P(s + PITCH / 2 - CH, 0), P(s + PITCH / 2, CH), P(s + PITCH / 2, h - CH), P(s + PITCH / 2 + CH, h),
                P(s + 1.5 * PITCH - CH, h), P(s + 1.5 * PITCH, h - CH), P(s + 1.5 * PITCH, CH), P(s + 1.5 * PITCH + CH, 0)]
        s += 2 * PITCH
    pts.append(P(s, 0))
    return pts


def plen(pts):
    return sum(math.dist(p, q) for p, q in zip(pts, pts[1:]))


corner_loss = 4 * CH * (2 - math.sqrt(2))                    # per bump: 4 chamfers shorten the path


def place(rem):
    """best single meander on one straight piece of NET adding at most rem mm; returns (track index, polyline, gap, nb, h)"""
    cands = []
    for i, t in enumerate(r["tracks"]):
        if t["net"] != NET or t["layer"] not in ("F", "B") or t.get("meander"):
            continue
        L = math.dist(t["a"], t["b"])
        if L < 2 * PITCH + 0.6:
            continue
        mid = ((t["a"][0] + t["b"][0]) / 2, (t["a"][1] + t["b"][1]) / 2)
        cands.append((math.dist(mid, NEAR) if NEAR else -L, i))
    cands.sort()
    for _, i in cands:
        t = r["tracks"][i]; L = math.dist(t["a"], t["b"]); w = t["w"]
        u = ((t["b"][0] - t["a"][0]) / L, (t["b"][1] - t["a"][1]) / L)
        obs, keeps = obstacles(t["layer"])
        nbmax = int((L - 0.6) / (2 * PITCH))
        for nb in range(nbmax, 0, -1):
            x = min(rem, nb * (2 * HMAX - corner_loss))
            h = (x + nb * corner_loss) / (2 * nb)
            if h < HMIN:
                continue
            for hh in [h] + [v for v in (1.0, 0.8, 0.6) if v < h]:   # lower bumps if the high ones do not fit
                span = 2 * PITCH * nb
                starts = [0.3 + k * 0.1 for k in range(int((L - 0.6 - span) / 0.1) + 1)]
                if NEAR:
                    starts.sort(key=lambda s0: math.dist((t["a"][0] + u[0] * (s0 + span / 2), t["a"][1] + u[1] * (s0 + span / 2)), NEAR))
                for side in (1, -1):
                    n = (-u[1] * side, u[0] * side)
                    for s0 in starts:
                        a0 = (t["a"][0] + u[0] * s0, t["a"][1] + u[1] * s0)
                        m = meander(a0, u, n, nb, hh)
                        g = clear(m, w, obs, keeps)
                        if g >= CLR + MARGIN:
                            return i, m, g, nb, hh
    return None


def plen(pts):
    return sum(math.dist(p, q) for p, q in zip(pts, pts[1:]))


rem, added, log = ADD, 0.0, []
while rem > 0.05:
    got = place(rem)
    if not got:
        break
    i, m, g, nb, h = got
    t = r["tracks"][i]
    pts = [tuple(t["a"])] + m + [tuple(t["b"])]
    pts = [p for k, p in enumerate(pts) if k == 0 or math.dist(p, pts[k - 1]) > 1e-6]
    d = plen(pts) - math.dist(t["a"], t["b"])
    r["tracks"].pop(i)
    for a, c in zip(pts, pts[1:]):
        r["tracks"].append(dict(net=NET, layer=t["layer"], a=list(a), b=list(c), w=t["w"], meander=1))
    rem -= d; added += d
    log.append(f"  {t['layer']} at ({m[0][0]:.2f}, {m[0][1]:.2f}): {nb} bumps of {h:.2f} mm, +{d:.2f} mm, smallest gap {g:.3f} mm")
for t in r["tracks"]:
    t.pop("meander", None)
json.dump(r, open(OUT, "w"))
print(f"{NET}: asked +{ADD:.2f} mm, added +{added:.2f} mm" + ("" if rem <= 0.05 else f"  (NOT enough room: {rem:.2f} mm missing)"))
print("\n".join(log))
