"""Local re-route of the places where routed connections still run into each other.

usage: python3 localfix.py board.json route.json out.json [x0,y0,x1,y1 ...]
       (run with the same environment as the routing run: IN2, L2COST, VIA_D, CLR, IN2PWR ...)

For each window (given, or made around the conflict points of route.json):
  - core  = the window. Every routed track piece and routed via inside it is taken out.
  - sub-board = core + MARGIN mm. Everything else in it stays as it is (fixed copper = obstacles).
  - where a taken-out track crossed the core edge, a small pad ("CUT") is put on the edge, so the new route joins the
    kept part there. Copper groups that were joined only through the taken-out copper get one terminal each
    (found with a union-find over all kept copper of the board: tracks, vias, pads, hand-made areas, supply planes).
  - router3.py routes the sub-board (corner radius 0, its edge acts as a board edge 0.3 mm away from all new copper).
  - if the sub-board has no conflict left, the new tracks and vias are moved back and merged.
Windows that fail are tried again larger (GROW mm steps).
"""
import sys, os, json, math, subprocess, collections, copy

HERE = os.path.dirname(os.path.abspath(__file__))
G = 0.05
MARGIN = float(os.environ.get("LF_MARGIN", "1.0"))
RADII = [float(v) for v in os.environ.get("LF_RADII", "1.5,2.5,3.5,5.0").split(",")]
SUBENV = dict(BR="0", FIXVIA_TARGET="0", ROUNDS=os.environ.get("LF_ROUNDS", "60"), TMAX=os.environ.get("LF_TMAX", "600"),
              REPAIR=os.environ.get("LF_REPAIR", "3"), TIDY="2", STALLEND=os.environ.get("LF_STALL", "12"))


# ---------------------------------------------------------------------------------------------- geometry
def clip_seg(a, b, r):
    """parameter interval [t0, t1] of segment a-b inside rectangle r (x0, y0, x1, y1), or None"""
    t0, t1 = 0.0, 1.0
    dx, dy = b[0] - a[0], b[1] - a[1]
    for p, q in ((-dx, a[0] - r[0]), (dx, r[2] - a[0]), (-dy, a[1] - r[1]), (dy, r[3] - a[1])):
        if abs(p) < 1e-12:
            if q < 0:
                return None
        else:
            t = q / p
            if p < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
    return (t0, t1) if t1 - t0 > 1e-9 else None


def lerp(a, b, t):
    return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]


def pseg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = dx * dx + dy * dy
    t = 0 if L < 1e-12 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(a[0] + t * dx - p[0], a[1] + t * dy - p[1])


def inbox(p, box, e=0.0):
    return box[0] - e <= p[0] <= box[2] + e and box[1] - e <= p[1] <= box[3] + e


def inrect(p, r):
    return r[0] < p[0] < r[2] and r[1] < p[1] < r[3]


def boxes_meet(a, b, e=0.0):
    return a[0] - e <= b[2] and b[0] - e <= a[2] and a[1] - e <= b[3] and b[1] - e <= a[3]


def inpoly(p, poly):
    x, y = p
    ins = False
    for i in range(len(poly)):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            ins = not ins
    return ins


def seg_box(t, e=0.0):
    return [min(t["a"][0], t["b"][0]) - e, min(t["a"][1], t["b"][1]) - e, max(t["a"][0], t["b"][0]) + e, max(t["a"][1], t["b"][1]) + e]


def pad_on(p, layer):
    return p["kind"] == "tht" or layer in p["lay"]


# ---------------------------------------------------------------------------------------------- union-find
class UF:
    def __init__(self):
        self.p = {}

    def f(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def u(self, a, b):
        a, b = self.f(a), self.f(b)
        if a != b:
            self.p[a] = b


def connectivity(board, tracks, vias, planes):
    """union-find over the kept copper. Items: ("p", i) pads, ("t", i) tracks, ("v", i) vias (route vias i, hand vias
    ("h", i)), ("z", i) hand-made F/B areas, ("P", net) supply plane / GND."""
    uf = UF()
    pads = board["pads"]
    hv = board["vias"]
    hz = [(i, z) for i, z in enumerate(board["zones"]) if z["layer"] in ("F.Cu", "B.Cu")]
    by = collections.defaultdict(lambda: dict(p=[], t=[], v=[], h=[], z=[]))
    for i, p in enumerate(pads):
        if p["net"] and p["kind"] != "npth":
            by[p["net"]]["p"].append(i)
    for i, t in enumerate(tracks):
        by[t["net"]]["t"].append(i)
    for i, v in enumerate(vias):
        by[v["net"]]["v"].append(i)
    for i, v in enumerate(hv):
        by[v["net"]]["h"].append(i)
    for i, z in hz:
        by[z["net"]]["z"].append(i)
    for net, d in by.items():
        for i in d["p"]:
            uf.f(("p", i))
        for i in d["t"]:
            uf.f(("t", i))
        vv = [(("v", i), vias[i]) for i in d["v"]] + [(("h", i), hv[i]) for i in d["h"]]
        for k, v in vv:
            uf.f(k)
        # tracks with tracks, pads, vias, areas
        for i in d["t"]:
            t = tracks[i]
            for e in (t["a"], t["b"]):
                for j in d["t"]:
                    if j != i and tracks[j]["layer"] == t["layer"] and pseg(e, tracks[j]["a"], tracks[j]["b"]) < min(t["w"], tracks[j]["w"]) / 2:
                        uf.u(("t", i), ("t", j))
                for j in d["p"]:
                    if pad_on(pads[j], t["layer"]) and inbox(e, pads[j]["box"], 0.01):
                        uf.u(("t", i), ("p", j))
                for k, v in vv:
                    if math.hypot(e[0] - v["c"][0], e[1] - v["c"][1]) < v["d"] / 2:
                        uf.u(("t", i), k)
                for j in d["z"]:
                    z = board["zones"][j]
                    if z["layer"][0] == t["layer"] and inbox(e, rect_of(z)):
                        uf.u(("t", i), ("z", j))
        for k, v in vv:
            for j in d["p"]:
                if inbox(v["c"], pads[j]["box"]):
                    uf.u(k, ("p", j))
            for j in d["z"]:
                if inbox(v["c"], rect_of(board["zones"][j])):
                    uf.u(k, ("z", j))
            if net == "GND" or (net in planes and inpoly(v["c"], planes[net])):
                uf.u(k, ("P", net))
        for a in range(len(d["p"])):
            pa = pads[d["p"][a]]
            for b in d["p"][a + 1:]:
                pb = pads[b]
                if boxes_meet(pa["box"], pb["box"]) and (pa["kind"] == "tht" or pb["kind"] == "tht" or set(pa["lay"]) & set(pb["lay"])):
                    uf.u(("p", d["p"][a]), ("p", b))
            for j in d["z"]:
                z = board["zones"][j]
                if pad_on(pa, z["layer"][0]) and boxes_meet(pa["box"], rect_of(z)):
                    uf.u(("p", d["p"][a]), ("z", j))
            if pa["kind"] == "tht" and (net == "GND" or (net in planes and inpoly(pa["c"], planes[net]))):
                uf.u(("p", d["p"][a]), ("P", net))
    return uf


def rect_of(z):
    xs = [p[0] for p in z["pts"]]; ys = [p[1] for p in z["pts"]]
    return [min(xs), min(ys), max(xs), max(ys)]


# ---------------------------------------------------------------------------------------------- one window
def snap_core(r):
    """core edges half a grid step off the grid, so that grid-aligned tracks never run along the edge"""
    return [math.floor(r[0] / G) * G + G / 2, math.floor(r[1] / G) * G + G / 2, math.ceil(r[2] / G) * G - G / 2, math.ceil(r[3] / G) * G - G / 2]


def fix_window(board, route, core, tag, wdir):
    W, H = board["size"]
    core = snap_core([max(core[0], 0.0), max(core[1], 0.0), min(core[2], W), min(core[3], H)])
    sub = [max(math.floor((core[0] - MARGIN) / G) * G, 0.0), max(math.floor((core[1] - MARGIN) / G) * G, 0.0),
           min(math.ceil((core[2] + MARGIN) / G) * G, W), min(math.ceil((core[3] + MARGIN) / G) * G, H)]
    for cx, cy in ((0, 0), (W, 0), (0, H), (W, H)):
        if abs(cx - (sub[0] if cx == 0 else sub[2])) < 1e-6 and abs(cy - (sub[1] if cy == 0 else sub[3])) < 1e-6:
            print(f"  [{tag}] window reaches a board corner (radius 3 mm not modelled); skipped")
            return None
    X0, Y0 = sub[0], sub[1]
    SW, SH = round(sub[2] - X0, 4), round(sub[3] - Y0, 4)
    sh = lambda p: [round(p[0] - X0, 4), round(p[1] - Y0, 4)]
    shb = lambda b: [round(b[0] - X0, 4), round(b[1] - Y0, 4), round(b[2] - X0, 4), round(b[3] - Y0, 4)]
    planes = {z["net"]: z["pts"] for z in board["zones"] if z["layer"] == "In2.Cu" and z["net"] != "GND"}

    # split the routed copper into kept / taken out
    kept_t, cuts, ripped_t = [], [], []
    for t in route["tracks"]:
        iv = clip_seg(t["a"], t["b"], core)
        if iv is None:
            kept_t.append(t)
            continue
        t0, t1 = iv
        ripped_t.append(dict(t, a=lerp(t["a"], t["b"], t0), b=lerp(t["a"], t["b"], t1)))
        if t0 > 1e-9:
            kept_t.append(dict(t, b=lerp(t["a"], t["b"], t0)))
            cuts.append(dict(net=t["net"], layer=t["layer"], w=t["w"], at=lerp(t["a"], t["b"], t0), ti=len(kept_t) - 1))
        if t1 < 1 - 1e-9:
            kept_t.append(dict(t, a=lerp(t["a"], t["b"], t1)))
            cuts.append(dict(net=t["net"], layer=t["layer"], w=t["w"], at=lerp(t["a"], t["b"], t1), ti=len(kept_t) - 1))
    kept_v = [v for v in route["vias"] if not inrect(v["c"], core)]
    ripped_v = [v for v in route["vias"] if inrect(v["c"], core)]
    if not ripped_t and not ripped_v:
        print(f"  [{tag}] nothing routed in the window")
        return None
    uf = connectivity(board, kept_t, kept_v, planes)

    pads = board["pads"]
    # terminals: pads in the core, pads touched by taken-out copper, cut points, touch points on hand-made areas / hand vias
    term_pad = set()
    for i, p in enumerate(pads):
        if p["net"] and p["kind"] != "npth" and inrect(p["c"], core):
            term_pad.add(i)
    taps = []
    hz = [(j, z) for j, z in enumerate(board["zones"]) if z["layer"] in ("F.Cu", "B.Cu")]
    for t in ripped_t:
        for e in (t["a"], t["b"]):
            for i, p in enumerate(pads):
                if p["net"] == t["net"] and pad_on(p, t["layer"]) and inbox(e, p["box"], 0.01):
                    term_pad.add(i)
            for j, z in hz:
                if z["net"] == t["net"] and z["layer"][0] == t["layer"] and inbox(e, rect_of(z)):
                    taps.append(dict(net=t["net"], layer=t["layer"], w=t["w"], at=e, key=("z", j)))
            for j, v in enumerate(board["vias"]):
                if v["net"] == t["net"] and math.hypot(e[0] - v["c"][0], e[1] - v["c"][1]) < v["d"] / 2:
                    taps.append(dict(net=t["net"], layer=t["layer"], w=t["w"], at=e, key=("h", j)))
    for v in ripped_v:
        for i, p in enumerate(pads):
            if p["net"] == v["net"] and inbox(v["c"], p["box"]):
                term_pad.add(i)
    groups = collections.defaultdict(list)              # (net, component) -> terminals
    for i in term_pad:
        groups[(pads[i]["net"], uf.f(("p", i)))].append(("pad", i))
    for c in cuts:
        groups[(c["net"], uf.f(("t", c["ti"])))].append(("cut", c))
    for c in taps:
        groups[(c["net"], uf.f(c["key"]))].append(("tap", c))
    sub_pads, extra = [], []
    for (net, comp), items in groups.items():
        plane_ok = comp == uf.f(("P", net)) if ("P", net) in uf.p else False
        if any(k == "pad" for k, _ in items):
            continue                                       # the pads themselves are the terminals
        if plane_ok:
            continue                                       # already on its supply plane / GND
        k, c = items[0]
        extra.append(c)
    # sub-board pads
    for i, p in enumerate(pads):
        bb = p["box"]
        if not boxes_meet(bb, sub):
            continue
        q = {k: copy.deepcopy(v) for k, v in p.items() if k not in ("id", "n", "layers")}
        if p["kind"] != "npth":
            cb = [max(bb[0], sub[0]), max(bb[1], sub[1]), min(bb[2], sub[2]), min(bb[3], sub[3])]
            if cb != bb:
                q["box"] = cb
                q["c"] = [(cb[0] + cb[2]) / 2, (cb[1] + cb[3]) / 2]
                q["round"] = 0
            if i not in term_pad:
                q["obst"] = True
        q["box"] = shb(q["box"]); q["c"] = sh(q["c"])
        sub_pads.append(q)
    for n, c in enumerate(extra):
        h = max(c["w"], 0.15) / 2
        x, y = c["at"]
        sub_pads.append(dict(ref="CUT", num=str(n + 1), net=c["net"], kind="smd", lay=c["layer"], c=sh([x, y]),
                             box=shb([x - h, y - h, x + h, y + h]), drill=[0.0, 0.0], round=0))
    zones = []
    for z in board["zones"]:
        if z["layer"] in ("F.Cu", "B.Cu"):
            r = rect_of(z)
            if not boxes_meet(r, sub):
                continue
            r = [max(r[0], sub[0]), max(r[1], sub[1]), min(r[2], sub[2]), min(r[3], sub[3])]
            zones.append(dict(z, pts=[sh([r[0], r[1]]), sh([r[2], r[1]]), sh([r[2], r[3]]), sh([r[0], r[3]])]))
        elif z["layer"] == "In2.Cu":
            zones.append(dict(z, pts=[sh(p) for p in z["pts"]]))
    svias = [dict(v, c=sh(v["c"])) for v in board["vias"] + kept_v if inbox(v["c"], sub)]
    stracks = [dict(t, a=sh(t["a"]), b=sh(t["b"])) for t in kept_t if boxes_meet(seg_box(t, t["w"]), sub)]
    keep = []
    for k in board.get("keep", []):
        if boxes_meet(k["box"], sub):
            b = k["box"]
            keep.append(dict(k, box=shb([max(b[0], sub[0] - 1), max(b[1], sub[1] - 1), min(b[2], sub[2] + 1), min(b[3], sub[3] + 1)])))
    sb = dict(size=[SW, SH], pads=sub_pads, zones=zones, vias=svias, tracks=stracks, keep=keep)
    bj, oj = os.path.join(wdir, f"sub_{tag}.json"), os.path.join(wdir, f"sub_{tag}_route.json")
    json.dump(sb, open(bj, "w"))
    env = dict(os.environ, **SUBENV)
    nterm = len(term_pad) + len(extra)
    print(f"  [{tag}] core {[round(v, 3) for v in core]}, sub-board {SW} x {SH} mm, taken out {len(ripped_t)} track pieces + {len(ripped_v)} vias,"
          f" terminals {len(term_pad)} pads + {len(extra)} cut/touch points", flush=True)
    with open(os.path.join(wdir, f"sub_{tag}.log"), "w") as lg:
        rc = subprocess.run([sys.executable, "-u", os.path.join(HERE, "router3.py"), bj, oj], env=env, stdout=lg, stderr=subprocess.STDOUT, cwd=HERE).returncode
    if rc != 0:
        print(f"  [{tag}] router failed (exit {rc}), see sub_{tag}.log")
        return None
    res = json.load(open(oj))
    bad_failed = [f for f in res["failed"] if f["pad"] and not any(f["pad"] == g["pad"] for g in route["failed"])]
    if res["conflict_nets"] or bad_failed:
        print(f"  [{tag}] still in conflict: {res['conflict_nets']}, not connected: {[f['pad'] for f in bad_failed]}")
        return None
    back = lambda p: [round(p[0] + X0, 4), round(p[1] + Y0, 4)]
    new_t = [dict(t, a=back(t["a"]), b=back(t["b"])) for t in res["tracks"]]
    new_v = [dict(v, c=back(v["c"])) for v in res["vias"]]
    # join each cut / touch point exactly to the new copper
    for c in extra:
        cand = [t for t in new_t if t["net"] == c["net"] and t["layer"] == c["layer"]]
        vc = [v for v in new_v if v["net"] == c["net"] and math.hypot(v["c"][0] - c["at"][0], v["c"][1] - c["at"][1]) <= 0.2]
        if vc:      # the new route left the cut point through a via placed on it (the via covers every layer)
            v = min(vc, key=lambda v: math.hypot(v["c"][0] - c["at"][0], v["c"][1] - c["at"][1]))
            if math.hypot(v["c"][0] - c["at"][0], v["c"][1] - c["at"][1]) > 0.005:
                new_t.append(dict(net=c["net"], layer=c["layer"], w=c["w"], a=[round(c["at"][0], 4), round(c["at"][1], 4)], b=list(v["c"])))
            continue
        if not cand:
            print(f"  [{tag}] no new track at the cut point {c['net']} {c['at']}")
            return None
        d, t = min(((pseg(c["at"], t["a"], t["b"]), t) for t in cand), key=lambda z: z[0])
        if d > 0.2:
            print(f"  [{tag}] new track {d:.3f} mm away from the cut point {c['net']} {c['at']}")
            return None
        if d > 0.005:
            e = min((t["a"], t["b"]), key=lambda e: math.hypot(e[0] - c["at"][0], e[1] - c["at"][1]))
            new_t.append(dict(net=c["net"], layer=c["layer"], w=c["w"], a=[round(c["at"][0], 4), round(c["at"][1], 4)], b=e))
    for t in kept_t:
        t["a"] = [round(t["a"][0], 4), round(t["a"][1], 4)]; t["b"] = [round(t["b"][0], 4), round(t["b"][1], 4)]
    L0 = sum(math.hypot(t["a"][0] - t["b"][0], t["a"][1] - t["b"][1]) for t in ripped_t)
    L1 = sum(math.hypot(t["a"][0] - t["b"][0], t["a"][1] - t["b"][1]) for t in new_t)
    print(f"  [{tag}] fixed: {len(ripped_t)} pieces {L0:.1f} mm / {len(ripped_v)} vias -> {len(new_t)} pieces {L1:.1f} mm / {len(new_v)} vias")
    out = dict(route, tracks=kept_t + new_t, vias=kept_v + new_v)
    out["conflict_points"] = [q for q in route["conflict_points"] if not inrect(q[1:3], core)]
    return out


def windows_from(route, gap=2.0):
    pts = [q[1:3] for q in route["conflict_points"]]
    cl = []
    for p in pts:
        for c in cl:
            if any(math.hypot(p[0] - q[0], p[1] - q[1]) < gap for q in c):
                c.append(p)
                break
        else:
            cl.append([p])
    return [[min(p[0] for p in c), min(p[1] for p in c), max(p[0] for p in c), max(p[1] for p in c)] for c in cl]


def main():
    board = json.load(open(sys.argv[1]))
    route = json.load(open(sys.argv[2]))
    outp = sys.argv[3]
    wdir = outp + ".lf"
    os.makedirs(wdir, exist_ok=True)
    wins = [[float(v) for v in a.split(",")] for a in sys.argv[4:]] or windows_from(route)
    print(f"{len(wins)} windows: {wins}")
    left = 0
    for wi, w in enumerate(wins):
        ok = None
        for R in RADII:
            core = [w[0] - R, w[1] - R, w[2] + R, w[3] + R]
            ok = fix_window(board, route, core, f"w{wi}_r{R}", wdir)
            if ok is not None:
                route = ok
                break
        if ok is None:
            left += 1
    route["conflict_nets"] = sorted({q[3] for q in route["conflict_points"]})
    json.dump(route, open(outp, "w"))
    print(f"windows not fixed: {left}; conflict points left {len(route['conflict_points'])}; written {outp}")


if __name__ == "__main__":
    main()
