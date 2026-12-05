import sys, json, math, re, ctypes, time, collections, os
"""Grid router for the LTE module board (routing layers F.Cu and B.Cu; In1 = GND plane, In2 = supply areas).

usage: python3 router.py <board.json from dump.py> <out.json> [seed]

Method (details in README):
  - 0.05 mm grid.  For every track width there is an "ownership" map per layer: which net may put a track centre on a cell.
    Copper of other nets is grown by clearance + half track width, so a legal cell is legal for the whole track.
  - Supply nets with an area on an inner layer: every pad gets a short track and a via into its area ("plane job").
  - Other nets: pads are joined one by one to the copper that is already connected ("tree job").
  - If a connection finds no way, it is searched again allowing it to cross routed tracks; the crossed ones are removed and queued again.
"""
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
G = 0.05                      # grid (mm)
CLR = float(os.environ.get("CLR", "0.15"))   # copper clearance (mm)
VIA_D, VIA_DRILL = float(os.environ.get("VIA_D", "0.6")), float(os.environ.get("VIA_DRILL", "0.3"))
EDGE = 0.3                    # copper to board edge
HOLE_CLR, HOLE_HOLE = 0.2, 0.25
WIDTHS = [0.15, 0.30]         # track width classes
BW, BH, BR = 65.0, 78.5, float(os.environ.get("BR", "3.0"))
NX = NY = N = 0
ALL = (0, 0, 0, 0)
VIACOST, PLANEVIA, SOFT, HINC = 500, 150, 250, 60


SOFTFIRST = os.environ.get("MODE", "hard") == "soft"
NEIGH = os.environ.get("NEIGH", "1") == "1"
SHAKE = os.environ.get("SHAKE", "0") == "1"
THINFAR = os.environ.get("THINFAR", "0") == "1"
STALLEND = int(os.environ.get("STALLEND", "10"))
IN2PWR = set(filter(None, os.environ.get("IN2PWR", "").split(",")))   # small supplies that may still take short In2 hops
PRAD = int(os.environ.get("PRAD", "12"))                   # repair: neighbours within this many cells of a crossing are taken out too
RTRIES = int(os.environ.get("RTRIES", "10"))
PRES0, PMUL, PADD = int(os.environ.get("PRES0", "30")), float(os.environ.get("PMUL", "1.4")), int(os.environ.get("PADD", "10"))


def set_size(w, h):
    global BW, BH, NX, NY, N, ALL
    BW, BH = w, h
    NX, NY = int(round(BW / G)) + 1, int(round(BH / G)) + 1
    N = NX * NY
    ALL = (0, 0, NX - 1, NY - 1)
POWER = re.compile(r"^(GND|\+.*|VIN_P|VIN_L|VA_IN|VBUS_PC|/1 Power/VIN_RAW|/3 USB/VBUS_PIA|/2 Modem and SIM/USIM_VDD|/4 Host interface/J8_3V3|"
                   r"Net-\((F1-Pad2|J6-VBUS-PadA4|Q7-D|U[12]-(SW|BOOT|VCC)|C7-Pad2|R93-Pad1|D5-A)\))$")
CRIT = re.compile(r"XIN|XOUT|USB.*_D[MP]C?$|USB_D[MP]|-FB\)|-BOOT\)|-VCC\)|-ILM\)|-DVDT\)|-CT\)|U14-")
XTAL = re.compile(r"U9-XIN\)|U9-XOUT\)|C51-Pad1\)")      # crystal nets: top layer only, no vias (RP2040 hardware design; noise study A4)
c_i16 = np.ctypeslib.ndpointer(np.int16, flags="C_CONTIGUOUS")
c_u8 = np.ctypeslib.ndpointer(np.uint8, flags="C_CONTIGUOUS")
c_i32 = np.ctypeslib.ndpointer(np.int32, flags="C_CONTIGUOUS")
c_u16 = np.ctypeslib.ndpointer(np.uint16, flags="C_CONTIGUOUS")
lib = ctypes.CDLL(os.path.join(HERE, "libroute_n.so"))
I, D = ctypes.c_int, ctypes.c_double
lib.stamp_seg.argtypes = [c_i16, I, I, D, D, D, D, D, I, I, I, I, I]
lib.stamp_rect.argtypes = [c_i16, I, I, D, D, D, D, D, I, I, I, I, I]
lib.mark_disc.argtypes = [c_u8, I, I, D, D, D, I, I, I, I]
lib.route_search.argtypes = [I, I, c_i16, c_i16, c_i16, c_i16, c_i16, c_i16, c_i16, c_i16, c_u8, c_u8, c_i16, c_i16, ctypes.c_void_p, I, I, c_i32,
                             I, I, I, I, I, c_i32, I, I, c_u16, c_u16, c_i32, I, c_i32]
lib.route_search.restype = I
PP = ctypes.POINTER(ctypes.c_void_p)
lib.route_search_n.argtypes = [I, I, I, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, c_u8, c_u8, ctypes.c_void_p,
                               ctypes.c_void_p, I, I, c_i32, I, I, I, I, I, c_i32, I, ctypes.c_void_p, c_i32, c_i32, I, c_i32]
lib.route_search_n.restype = I
lib.smooth_path.argtypes = [c_i16, c_i16, I, I, I, c_i32, c_i32, I]
lib.smooth_path.restype = I
LAY = {"F": 0, "B": 1, "I": 2}                    # "I": In2 (only for cut ends of a local re-route, localfix.py)
NL = 3 if os.environ.get("IN2", "0") == "1" else 2        # routing layers: F, B (and In2 for short hops)
L2COST = int(os.environ.get("L2COST", "30"))             # step cost factor on In2 (10 = as on F/B)
PAIR_PITCH = float(os.environ.get("PAIR_PITCH", "0.50"))  # USB pair: centre-to-centre (0.30 track + 0.20 gap)
PAIR_PEN = int(os.environ.get("PAIR_PEN", "8"))          # extra cost per cell off the pair band (base step cost is 10)
PAIR_PENB = int(os.environ.get("PAIR_PENB", "30"))       # extra cost per cell on B.Cu for USB lines
PAIR_FREE = float(os.environ.get("PAIR_FREE", "0.8"))    # mm around the pads of the pair without the band rule


def parr(arrs):
    """C array of pointers to the numpy arrays"""
    return (ctypes.c_void_p * len(arrs))(*[a.ctypes.data for a in arrs])


def i16():
    return np.zeros((NY, NX), np.int16)


def inpoly_mask(poly, shrink):
    """cells inside the polygon and at least `shrink` mm away from its edges (negative: the polygon grown by -shrink mm)"""
    ys, xs = np.mgrid[0:NY, 0:NX]
    x, y = xs * G, ys * G
    ins = np.zeros((NY, NX), bool)
    dmin = np.full((NY, NX), 1e9)
    for i in range(len(poly)):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % len(poly)]
        if y1 != y2:
            cond = ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1)
            ins ^= cond
        dx, dy = x2 - x1, y2 - y1
        t = np.clip(((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy), 0, 1)
        dmin = np.minimum(dmin, np.hypot(x1 + t * dx - x, y1 + t * dy - y))
    return ins & (dmin >= shrink) if shrink >= 0 else ins | (dmin < -shrink)


def edge_dist():
    """distance of every cell centre to the board outline (rounded rectangle), negative outside"""
    ys, xs = np.mgrid[0:NY, 0:NX]
    x, y = xs * G, ys * G
    d = np.minimum(np.minimum(x, BW - x), np.minimum(y, BH - y))
    for cx, cy, sx, sy in ((BR, BR, -1, -1), (BW - BR, BR, 1, -1), (BR, BH - BR, -1, 1), (BW - BR, BH - BR, 1, 1)):
        m = ((x - cx) * sx > 0) & ((y - cy) * sy > 0)
        d = np.where(m, BR - np.hypot(x - cx, y - cy), d)
    return d


class Router:
    def __init__(self, board):
        self.b = board
        set_size(*board["size"])
        self.HS = [np.zeros((NY, NX), np.uint16) for _ in range(NL)]
        names = sorted({p["net"] for p in board["pads"] if p["net"]} | {z["net"] for z in board["zones"]} | {v["net"] for v in board["vias"]}
                       | {t["net"] for t in board.get("tracks", [])} | {"GND"})
        self.nid = {n: i + 1 for i, n in enumerate(names)}
        self.nname = {i: n for n, i in self.nid.items()}
        self.pads = [p for p in board["pads"]]
        for i, p in enumerate(self.pads):
            p["id"] = i
            p["n"] = self.nid.get(p["net"], 0)
            p["layers"] = [LAY[c] for c in p["lay"]] + ([2] if NL == 3 and p["kind"] == "tht" else [])
        self.planes = {}                                   # net id -> polygon (None = everywhere)
        for z in board["zones"]:
            if z["layer"] == "In2.Cu" and z["net"] != "GND":
                self.planes[self.nid[z["net"]]] = z["pts"]
        self.planes[self.nid["GND"]] = None
        self.hz = [z for z in board["zones"] if z["layer"] in ("F.Cu", "B.Cu")]
        for z in self.hz:
            z["l"] = LAY[z["layer"][0]]
            z["n"] = self.nid[z["net"]]
            xs = [p[0] for p in z["pts"]]; ys = [p[1] for p in z["pts"]]
            z["rect"] = (min(xs), min(ys), max(xs), max(ys))
        self.build_static()
        self.conns = {}
        self.cid = 0
        self.anch = {}                                     # pad id -> conn id (0 = static)
        self.cur2 = False                                  # the job being laid may use In2
        self.in2_jobs = set()                              # jobs allowed on In2 (only in the last steps)
        self.log = []

    # ------------------------------------------------------------------ static maps
    def build_static(self):
        t0 = time.time()
        b = self.b
        K = len(WIDTHS)
        ed = edge_dist()
        Z = [[i16() for _ in range(NL)] for _ in range(K)]
        P = [[i16() for _ in range(NL)] for _ in range(K)]
        Zv, Pv = [i16() for _ in range(NL)], [i16() for _ in range(NL)]
        self.VHS = np.zeros((NY, NX), np.uint8)
        self.VHD = np.zeros((NY, NX), np.uint8)
        for z in self.hz:
            x0, y0, x1, y1 = [v / G for v in z["rect"]]
            if x1 - x0 < 1e-6 or y1 - y0 < 1e-6:
                continue
            for k in range(K):
                lib.stamp_rect(Z[k][z["l"]], NX, NY, x0, y0, x1, y1, (CLR + WIDTHS[k] / 2) / G, z["n"], *ALL)
            lib.stamp_rect(Zv[z["l"]], NX, NY, x0, y0, x1, y1, (CLR + VIA_D / 2) / G, z["n"], *ALL)
        # only +5V vias inside the narrow +5V area of In2 (other vias would cut it up)
        n5 = self.nid.get("+5V")
        m5 = inpoly_mask(self.planes[n5], -0.3) if n5 in self.planes else np.zeros((NY, NX), bool)
        for l in range(NL):
            Zv[l][m5 & (Zv[l] == 0)] = n5
            Zv[l][m5 & (Zv[l] != n5)] = -1
        for p in self.pads:
            x0, y0, x1, y1 = [v / G for v in p["box"]]
            cx, cy = p["c"][0] / G, p["c"][1] / G
            if p["kind"] == "npth":
                dx, dy = p["drill"]
                grow = HOLE_CLR - CLR                      # so that copper keeps HOLE_CLR from the hole wall
                for l in range(NL):
                    for k in range(K):
                        lib.stamp_rect(P[k][l], NX, NY, cx - dx / 2 / G + min(dx, dy) / 2 / G, cy - dy / 2 / G + min(dx, dy) / 2 / G,
                                       cx + dx / 2 / G - min(dx, dy) / 2 / G, cy + dy / 2 / G - min(dx, dy) / 2 / G,
                                       (min(dx, dy) / 2 + grow + CLR + WIDTHS[k] / 2) / G, -1, *ALL)
                    lib.stamp_rect(Pv[l], NX, NY, cx - dx / 2 / G + min(dx, dy) / 2 / G, cy - dy / 2 / G + min(dx, dy) / 2 / G,
                                   cx + dx / 2 / G - min(dx, dy) / 2 / G, cy + dy / 2 / G - min(dx, dy) / 2 / G,
                                   (min(dx, dy) / 2 + max(grow + CLR + VIA_D / 2, HOLE_HOLE + VIA_DRILL / 2)) / G, -1, *ALL)
                continue
            net = p["n"] if p["n"] else -1
            circ = p["round"] and abs((x1 - x0) - (y1 - y0)) < 1e-6
            for l in p["layers"]:
                for k in range(K):
                    r = (CLR + WIDTHS[k] / 2) / G
                    if circ:
                        lib.stamp_seg(P[k][l], NX, NY, cx, cy, cx, cy, (x1 - x0) / 2 + r, net, *ALL)
                    else:
                        lib.stamp_rect(P[k][l], NX, NY, x0, y0, x1, y1, r, net, *ALL)
                r = (CLR + VIA_D / 2) / G
                if circ:
                    lib.stamp_seg(Pv[l], NX, NY, cx, cy, cx, cy, (x1 - x0) / 2 + r, net, *ALL)
                else:
                    lib.stamp_rect(Pv[l], NX, NY, x0, y0, x1, y1, r, net, *ALL)
            # no via may touch a pad (own net included); holes keep their distance
            e = VIA_D / 2 / G
            if p["kind"] == "tht":
                e = max(e, (HOLE_HOLE + VIA_DRILL / 2) / G - (min(x1 - x0, y1 - y0) - max(p["drill"]) / G) / 2)
            ax, ay, bx, by = int(math.ceil(x0 - e + 1e-6)), int(math.ceil(y0 - e + 1e-6)), int(math.floor(x1 + e - 1e-6)), int(math.floor(y1 + e - 1e-6))
            self.VHS[max(ay, 0):by + 1, max(ax, 0):bx + 1] = 1
        for kp in b.get("keep", []):                       # keep-out areas of footprints (e.g. under the SIM contacts)
            x0, y0, x1, y1 = [v / G for v in kp["box"]]
            for l, on in ((0, kp["F"]), (1, kp["B"]), (2, kp.get("inner", False))):
                if l >= NL:
                    continue
                if on and kp["tracks"]:
                    for k in range(K):
                        lib.stamp_rect(P[k][l], NX, NY, x0, y0, x1, y1, WIDTHS[k] / 2 / G + 0.2, -1, *ALL)
            if kp["vias"]:
                e = VIA_D / 2 / G + 0.2
                self.VHS[max(int(math.ceil(y0 - e)), 0):int(math.floor(y1 + e)) + 1, max(int(math.ceil(x0 - e)), 0):int(math.floor(x1 + e)) + 1] = 1
        for t in b.get("tracks", []):                       # fixed tracks (the parts kept around a local re-route, localfix.py)
            n = self.nid[t["net"]]
            l = "FBI".index(t["layer"])
            if l >= NL:
                continue
            ax, ay, bx, by = t["a"][0] / G, t["a"][1] / G, t["b"][0] / G, t["b"][1] / G
            for k in range(K):
                lib.stamp_seg(P[k][l], NX, NY, ax, ay, bx, by, (t["w"] / 2 + CLR + WIDTHS[k] / 2) / G, n, *ALL)
            lib.stamp_seg(Pv[l], NX, NY, ax, ay, bx, by, (t["w"] / 2 + CLR + VIA_D / 2) / G, n, *ALL)
        for v in b["vias"]:
            n = self.nid[v["net"]]
            cx, cy = v["c"][0] / G, v["c"][1] / G
            for l in range(NL):
                for k in range(K):
                    lib.stamp_seg(P[k][l], NX, NY, cx, cy, cx, cy, (v["d"] / 2 + CLR + WIDTHS[k] / 2) / G, n, *ALL)
                lib.stamp_seg(Pv[l], NX, NY, cx, cy, cx, cy, (v["d"] / 2 + CLR + VIA_D / 2) / G, n, *ALL)
            lib.mark_disc(self.VHS, NX, NY, cx, cy, (v["drill"] / 2 + HOLE_HOLE + VIA_DRILL / 2) / G, *ALL)
        self.ST, self.DY = [], []
        for k in range(K):
            row = []
            for l in range(NL):
                m = np.where(P[k][l] != 0, P[k][l], Z[k][l])
                m[ed < EDGE + WIDTHS[k] / 2 - 1e-6] = -1
                row.append(np.ascontiguousarray(m))
            self.ST.append(row)
            self.DY.append([i16() for _ in range(NL)])
        if NL == 3:
            blk = np.zeros((NY, NX), bool)
            for nm in ("VIN_L", "+5V", "+3V3_MDM", "+3V3"):        # supply areas: no signal hops on In2 (they would cut the area apart)
                if self.planes.get(self.nid.get(nm)) is not None:   # (+3V3 may have no area: board variant V3PLANE=0)
                    blk |= inpoly_mask(self.planes[self.nid[nm]], -0.3)
            for k in range(K):
                self.ST[k][2][blk] = -1
        self.SV, self.DV = [], [i16() for _ in range(NL)]
        for l in range(NL):
            m = np.where(Pv[l] != 0, Pv[l], Zv[l])
            m[ed < EDGE + VIA_D / 2 - 1e-6] = -1
            self.SV.append(np.ascontiguousarray(m))
        # where a via reaches the supply area of the net
        self.VT = {}
        for n, poly in self.planes.items():
            self.VT[n] = None if poly is None else np.ascontiguousarray(inpoly_mask(poly, 0.55).astype(np.uint8))
        self.VT[self.nid["GND"]] = np.ones((NY, NX), np.uint8)
        # anchored copper (static): hand-made areas, their vias, pads lying on them, through-hole pads in their supply area
        self.TGS = [i16() for _ in range(NL)]
        for z in self.hz:
            x0, y0, x1, y1 = z["rect"]
            ax, ay, bx, by = int(math.ceil((x0 + 0.1) / G)), int(math.ceil((y0 + 0.1) / G)), int(math.floor((x1 - 0.1) / G)), int(math.floor((y1 - 0.1) / G))
            if bx < ax or by < ay:
                continue
            sub = self.TGS[z["l"]][ay:by + 1, ax:bx + 1]
            sub[self.ST[0][z["l"]][ay:by + 1, ax:bx + 1] == z["n"]] = z["n"]
        # fixed vias count as already-connected copper of their net (hand-made vias of the full board).  localfix.py
        # turns this off (FIXVIA_TARGET=0): in a cut-out window the kept vias of one net may belong to different groups.
        for v in (b["vias"] if os.environ.get("FIXVIA_TARGET", "1") == "1" else []):
            for l in range(NL):
                self.TGS[l][int(round(v["c"][1] / G)), int(round(v["c"][0] / G))] = self.nid[v["net"]]
        self.static_anchor = set()
        self.zone_nets = {z["n"] for z in self.hz}
        for p in self.pads:
            if not p["n"] or p["kind"] == "npth":
                continue
            ok = False
            for z in self.hz:
                if z["n"] == p["n"] and z["l"] in p["layers"]:
                    x0, y0, x1, y1 = z["rect"]
                    if min(x1, p["box"][2]) - max(x0, p["box"][0]) >= 0.2 and min(y1, p["box"][3]) - max(y0, p["box"][1]) >= 0.2:
                        ok = True
            if not ok and p["kind"] == "tht" and p["n"] in self.planes:
                poly = self.planes[p["n"]]
                ok = poly is None or bool(self.VT[p["n"]][int(round(p["c"][1] / G)), int(round(p["c"][0] / G))])
            if ok:
                self.static_anchor.add(p["id"])
        print(f"static maps built in {time.time() - t0:.1f} s; grid {NX} x {NY}; {len(self.static_anchor)} pads already connected by hand-made copper or planes")

    def core(self, p):
        """cells in the middle of the pad: {layer: [(ix, iy)]}"""
        x0, y0, x1, y1 = p["box"]
        s = 0.25 * min(x1 - x0, y1 - y0)
        ax, ay, bx, by = int(math.ceil((x0 + s) / G - 1e-6)), int(math.ceil((y0 + s) / G - 1e-6)), int(math.floor((x1 - s) / G + 1e-6)), int(math.floor((y1 - s) / G + 1e-6))
        cells = [(ix, iy) for iy in range(ay, by + 1) for ix in range(ax, bx + 1)]
        if not cells:
            cells = [(int(round(p["c"][0] / G)), int(round(p["c"][1] / G)))]
        return cells

    def set_pad_target(self, p, tg, own=None, cid=0):
        for (ix, iy) in self.core(p):
            for l in p["layers"]:
                tg[l][iy, ix] = p["n"]
                if own is not None:
                    own[l][iy, ix] = cid

    # ------------------------------------------------------------------ jobs
    def make_jobs(self):
        bynet = collections.defaultdict(list)
        for p in self.pads:
            if p["n"] and p["kind"] != "npth" and not p.get("obst"):     # obst: copper kept as it is (localfix.py: pads beside the window)
                if any(q["ref"] == p["ref"] and abs(q["c"][0] - p["c"][0]) < 0.01 and abs(q["c"][1] - p["c"][1]) < 0.01
                       and q["layers"] == p["layers"] for q in bynet[p["n"]]):
                    continue                               # stacked pad (USB-C A4/B9 etc.): the same copper as the one kept
                bynet[p["n"]].append(p)
        self.bynet = bynet
        jobs = []
        self.seed = {}
        for n, pads in bynet.items():
            if len(pads) < 2:
                continue
            if n in self.planes:
                poly = self.planes[n]
                for p in pads:
                    if p["id"] in self.static_anchor:
                        continue
                    inreg = poly is None or bool(self.VT[n][int(round(p["c"][1] / G)), int(round(p["c"][0] / G))])
                    if inreg:
                        est = 0.0
                    else:
                        est = min(math.hypot(max(q[0] - p["c"][0], 0, p["c"][0] - q[2]), max(q[1] - p["c"][1], 0, p["c"][1] - q[3]))
                                  for q in [self.polybox(poly)])
                    jobs.append(dict(kind="plane", net=n, pad=p, prio=3 if inreg else 4, est=est if not inreg else min(p["box"][2] - p["box"][0], p["box"][3] - p["box"][1]),
                                     rips=0, softs=0))
            else:
                if not any(p["id"] in self.static_anchor for p in pads) and n not in self.zone_nets:
                    cx = sum(p["c"][0] for p in pads) / len(pads); cy = sum(p["c"][1] for p in pads) / len(pads)
                    s = min(pads, key=lambda p: math.hypot(p["c"][0] - cx, p["c"][1] - cy))
                    self.seed[n] = s["id"]
                xs = [p["c"][0] for p in pads]; ys = [p["c"][1] for p in pads]
                est = (max(xs) - min(xs)) + (max(ys) - min(ys))
                fine = any(min(p["box"][2] - p["box"][0], p["box"][3] - p["box"][1]) <= 0.31 for p in pads)
                jobs.append(dict(kind="tree", net=n, prio=0 if CRIT.search(self.nname[n]) else (1 if fine else 2), est=est, rips=0, softs=0))
        # static targets: seeds and statically anchored pads
        for p in self.pads:
            if p["id"] in self.static_anchor or self.seed.get(p["n"]) == p["id"]:
                self.set_pad_target(p, self.TGS)
                self.anch[p["id"]] = 0
        self.TG = [m.copy() for m in self.TGS]
        self.OWN = [np.zeros((NY, NX), np.int32) for _ in range(NL)]
        jobs.sort(key=lambda j: (j["prio"], j["est"]))
        return jobs

    @staticmethod
    def polybox(poly):
        xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
        return (min(xs), min(ys), max(xs), max(ys))

    def classes(self, n, job=None):
        if THINFAR and job is not None and job["kind"] == "plane" and job["prio"] == 4:
            return [0]                                     # branch of a supply far from its plane area: small loads only
        if POWER.match(self.nname[n]) or self.pair_of(n):
            return [1, 0]                                  # supplies and USB lines: 0.30 mm first (USB: about 90 ohm as a pair on 0.2 mm prepreg)
        return [0]

    # ------------------------------------------------------------------ USB pairs: keep the two lines side by side on F.Cu
    PAIR = re.compile(r"^(.*_D)([PM])(C?)(\)?)$")

    def pair_of(self, n):
        """net id of the other line of a USB pair, or 0"""
        if not hasattr(self, "_pair"):
            self._pair = {}
            for name, i in self.nid.items():
                m = self.PAIR.match(name)
                if m and "USB" in name:
                    other = m.group(1) + ("M" if m.group(2) == "P" else "P") + m.group(3) + m.group(4)
                    if other in self.nid:
                        self._pair[i] = self.nid[other]
        return self._pair.get(n, 0)

    def hs_for(self, n):
        """cost history for the search; for a USB line: extra cost on B.Cu, and on F.Cu everywhere except a band at the
        pair pitch (PAIR_PITCH, mm, centre to centre) beside the other line's F.Cu track (near the own pads: no extra cost)"""
        q = self.pair_of(n)
        if not q or PAIR_PEN <= 0:
            return self.HS
        from scipy import ndimage
        hs = [h.copy() for h in self.HS]
        np.minimum(hs[1].astype(np.int32) + PAIR_PENB, 60000, out=hs[1], casting="unsafe")
        cells = [c["cells"][0] for c in self.conns.values() if c["net"] == q and len(c["cells"][0])]
        if not cells:
            return hs
        m = np.ones(NY * NX, bool)
        m[np.concatenate(cells)] = False
        d = ndimage.distance_transform_edt(m.reshape(NY, NX))
        lo, hi = (PAIR_PITCH - 0.03) / G, (PAIR_PITCH + 0.10) / G
        out = (d < lo) | (d > hi)
        near = np.zeros((NY, NX), bool)                     # fan-out of the own pads and of the other line's pads
        for p in self.bynet.get(n, []) + self.bynet.get(q, []):
            x0, y0, x1, y1 = p["box"]
            r = PAIR_FREE
            near[max(int((y0 - r) / G), 0):int((y1 + r) / G) + 1, max(int((x0 - r) / G), 0):int((x1 + r) / G) + 1] = True
        pen = np.where(out & ~near, PAIR_PEN, 0).astype(np.int32)
        np.minimum(hs[0].astype(np.int32) + pen, 60000, out=hs[0], casting="unsafe")
        return hs

    # ------------------------------------------------------------------ search
    def search(self, n, k, pad, vt, rects, soft, maxexp=9000000, static_only=False, softcost=SOFT):
        src = []
        for (ix, iy) in self.core(pad):
            for l in pad["layers"]:
                src += [l, ix, iy]
        src = np.array(src, np.int32)
        if rects is None:
            ra, nr = np.zeros(4, np.int32), 0
        else:
            ra, nr = np.array(rects, np.int32).reshape(-1), len(rects)
        out = np.zeros(3 * 60000, np.int32)
        info = np.zeros(4, np.int32)
        vtp = vt.ctypes.data_as(ctypes.c_void_p) if vt is not None else None
        if static_only:
            if not hasattr(self, "Z16"):
                self.Z16, self.Z8 = i16(), np.zeros((NY, NX), np.uint8)
            dys = [self.Z16] * NL; dvs = [self.Z16] * NL; vhd = self.Z8
        else:
            dys, dvs, vhd = self.DY[k], self.DV, self.VHD
        name = self.nname[n]
        may2 = NL == 3 and self.cur2 and (not POWER.match(name) or name in IN2PWR) and not CRIT.search(name)
        lcost = np.array([10, -1 if XTAL.search(name) else 10, L2COST if may2 else -1], np.int32)     # vias are always checked on all NL layers
        cnt = lib.route_search_n(NX, NY, NL, parr(self.ST[k]), parr(dys), parr(self.SV), parr(dvs), self.VHS, vhd, parr(self.TG), vtp, n,
                                 len(src) // 3, src, 1 if soft else 0, softcost, VIACOST, PLANEVIA, nr, ra, maxexp, parr(self.hs_for(n)), lcost,
                                 out, 60000, info)
        if cnt == 0:
            return None
        path = out[:3 * cnt].reshape(-1, 3)[::-1]          # source ... end
        return path, int(info[0]), int(info[1])

    def tidy(self, n, k, l, pts, lead):
        """fewest straight pieces for a run of grid points on layer l (legal cells only); returns the corner points"""
        xy = np.array(pts, np.int32).reshape(-1)
        out = np.zeros(2 * len(pts) + 4, np.int32)
        m = lib.smooth_path(self.ST[k][l], self.DY[k][l], NX, n, len(pts), xy, out, 1 if lead else 0)
        return [(int(out[2 * i]), int(out[2 * i + 1])) for i in range(m)]

    @staticmethod
    def raster(pts):
        cells = []
        for i in range(len(pts) - 1):
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            sx = (x1 > x0) - (x1 < x0); sy = (y1 > y0) - (y1 < y0)
            x, y = x0, y0
            while (x, y) != (x1, y1):
                cells.append(y * NX + x)
                x += sx; y += sy
        cells.append(pts[-1][1] * NX + pts[-1][0])
        return cells

    def make_conn(self, n, k, pad, path, planevia, job):
        self.cid += 1
        c = dict(id=self.cid, net=n, k=k, pad=pad["id"], job=job, polys=[], vias=[], children=[], parent=0)
        runs = []                                          # [layer, [(x, y), ...]] between vias
        cur = [(int(path[0][1]), int(path[0][2]))]
        cl = int(path[0][0])
        for i in range(1, len(path)):
            l, x, y = int(path[i][0]), int(path[i][1]), int(path[i][2])
            if l != cl:
                runs.append((cl, cur))
                c["vias"].append((x, y))
                cur, cl = [(x, y)], l
            else:
                cur.append((x, y))
        runs.append((cl, cur))
        if planevia:
            c["vias"].append((int(path[-1][1]), int(path[-1][2])))
        cells = {l: [] for l in range(NL)}
        polys = []
        for ri, (l, pts) in enumerate(runs):
            if len(pts) > 1:
                q = self.tidy(n, k, l, pts, lead=(ri == 0))
                polys.append((l, [(float(a), float(b_)) for a, b_ in q]))
                cells[l] += self.raster(q)
            else:
                cells[l].append(pts[0][1] * NX + pts[0][0])
        # short piece from the exact pad centre to the first grid point (small pads only)
        pc = (pad["c"][0] / G, pad["c"][1] / G)
        pw = min(pad["box"][2] - pad["box"][0], pad["box"][3] - pad["box"][1])
        if pw < 0.8 and WIDTHS[k] <= pw + 1e-6:
            l0 = int(path[0][0]); p0 = (float(path[0][1]), float(path[0][2]))
            if abs(pc[0] - p0[0]) > 1e-3 or abs(pc[1] - p0[1]) > 1e-3:
                if polys and polys[0][0] == l0 and polys[0][1][0] == p0:
                    polys[0][1].insert(0, pc)
                else:
                    polys.insert(0, (l0, [pc, p0]))
        c["polys"] = polys
        c["cells"] = {l: np.array(v, np.int64) for l, v in cells.items()}
        xs = path[:, 1]; ys = path[:, 2]
        m = 25
        pb = pad["box"]
        c["bbox"] = (max(min(int(xs.min()), int(pb[0] / G)) - m, 0), max(min(int(ys.min()), int(pb[1] / G)) - m, 0),
                     min(max(int(xs.max()), int(pb[2] / G) + 1) + m, NX - 1), min(max(int(ys.max()), int(pb[3] / G) + 1) + m, NY - 1))
        c["end"] = (int(path[-1][0]), int(path[-1][1]), int(path[-1][2]))
        return c

    def stamp(self, c, clip):
        n, w = c["net"], WIDTHS[c["k"]]
        for l, pts in c["polys"]:
            for i in range(len(pts) - 1):
                (x0, y0), (x1, y1) = pts[i], pts[i + 1]
                for k in range(len(WIDTHS)):
                    lib.stamp_seg(self.DY[k][l], NX, NY, x0, y0, x1, y1, (w / 2 + CLR + WIDTHS[k] / 2) / G, n, *clip)
                lib.stamp_seg(self.DV[l], NX, NY, x0, y0, x1, y1, (w / 2 + CLR + VIA_D / 2) / G, n, *clip)
        for (x, y) in c["vias"]:
            for l in range(NL):
                for k in range(len(WIDTHS)):
                    lib.stamp_seg(self.DY[k][l], NX, NY, x, y, x, y, (VIA_D / 2 + CLR + WIDTHS[k] / 2) / G, n, *clip)
                lib.stamp_seg(self.DV[l], NX, NY, x, y, x, y, (VIA_D / 2 + CLR + VIA_D / 2) / G, n, *clip)
            lib.mark_disc(self.VHD, NX, NY, x, y, (VIA_DRILL / 2 + HOLE_HOLE + VIA_DRILL / 2) / G, *clip)
        for l in range(NL):
            if len(c["cells"][l]):
                self.TG[l].reshape(-1)[c["cells"][l]] = n
                self.OWN[l].reshape(-1)[c["cells"][l]] = c["id"]
        for (x, y) in c["vias"]:
            for l in range(NL):
                self.TG[l][y, x] = n
                self.OWN[l][y, x] = c["id"]
        self.set_pad_target(self.pads[c["pad"]], self.TG, self.OWN, c["id"])

    def commit(self, c):
        l, x, y = c["end"]
        par = int(self.OWN[l][y, x])
        if par and par in self.conns and self.conns[par]["net"] == c["net"]:
            c["parent"] = par
            self.conns[par]["children"].append(c["id"])
        self.conns[c["id"]] = c
        self.stamp(c, ALL)
        self.anch[c["pad"]] = c["id"]

    def victims(self, c):
        """routed connections of other nets that the new connection `c` runs into"""
        out = set()
        bx = c["bbox"]
        for o in self.conns.values():
            if o["net"] == c["net"]:
                continue
            ob = o["bbox"]
            if ob[0] > bx[2] or ob[2] < bx[0] or ob[1] > bx[3] or ob[3] < bx[1]:
                continue
            hit = False
            for l in range(NL):
                if len(o["cells"][l]) and (self.DY[o["k"]][l].reshape(-1)[o["cells"][l]] != o["net"]).any():
                    hit = True
            for (x, y) in o["vias"]:
                if any(self.DV[q][y, x] != o["net"] for q in range(NL)):
                    hit = True
            if hit:
                out.add(o["id"])
        return out

    def rip(self, ids):
        """remove connections (with everything that hangs on them); returns the jobs to queue again"""
        todo, gone = list(ids), set()
        while todo:
            i = todo.pop()
            if i in gone or i not in self.conns:
                continue
            c = self.conns[i]
            gone.add(i)
            todo += c["children"]
        jobs = []
        boxes = []
        self.last_gone = [self.conns[i] for i in sorted(gone)]
        for i in gone:
            c = self.conns.pop(i)
            boxes.append(c["bbox"])
            self.anch.pop(c["pad"], None)
            if c["parent"] in self.conns:
                self.conns[c["parent"]]["children"].remove(i)
            if not any(c["job"] is j for j in jobs):
                jobs.append(c["job"])
        for j in jobs:
            j["rips"] += 1
        for bx in boxes:
            ax, ay, cx, cy = bx
            for k in range(len(WIDTHS)):
                for l in range(NL):
                    self.DY[k][l][ay:cy + 1, ax:cx + 1] = 0
            for l in range(NL):
                self.DV[l][ay:cy + 1, ax:cx + 1] = 0
                self.TG[l][ay:cy + 1, ax:cx + 1] = self.TGS[l][ay:cy + 1, ax:cx + 1]
                self.OWN[l][ay:cy + 1, ax:cx + 1] = 0
            self.VHD[ay:cy + 1, ax:cx + 1] = 0
        for o in self.conns.values():
            ob = o["bbox"]
            for bx in boxes:
                if not (ob[0] > bx[2] or ob[2] < bx[0] or ob[1] > bx[3] or ob[3] < bx[1]):
                    self.stamp(o, bx)
        return jobs

    # ------------------------------------------------------------------ routing of one job
    def rects_for(self, n):
        rs = []
        for z in self.hz:
            if z["n"] == n:
                rs.append((int(z["rect"][0] / G), int(z["rect"][1] / G), int(z["rect"][2] / G) + 1, int(z["rect"][3] / G) + 1))
        for p in self.bynet[n]:
            if p["id"] in self.anch:
                rs.append((int(p["box"][0] / G), int(p["box"][1] / G), int(p["box"][2] / G) + 1, int(p["box"][3] / G) + 1))
        for c in self.conns.values():
            if c["net"] == n:
                m = 25
                rs.append((c["bbox"][0] + m, c["bbox"][1] + m, c["bbox"][2] - m, c["bbox"][3] - m))
        for v in self.b["vias"]:
            if self.nid[v["net"]] == n:
                rs.append((int(v["c"][0] / G), int(v["c"][1] / G), int(v["c"][0] / G) + 1, int(v["c"][1] / G) + 1))
        if len(rs) > 24:
            rs = [(min(r[0] for r in rs), min(r[1] for r in rs), max(r[2] for r in rs), max(r[3] for r in rs))]
        return rs

    def connect(self, job, pad, allow_soft):
        """returns (ok, jobs to queue again)"""
        n = job["net"]
        plane = n in self.planes
        vt = self.VT[n] if plane else None
        rects = None if plane else self.rects_for(n)
        if rects is not None and not rects:
            return False, []
        for k in self.classes(n):
            r = self.search(n, k, pad, vt, rects, False)
            if r:
                self.commit(self.make_conn(n, k, pad, r[0], r[2], job))
                return True, []
        if not allow_soft:
            return False, []
        k = 0
        r = self.search(n, k, pad, vt, rects, True)
        if not r:
            return False, []
        c = self.make_conn(n, k, pad, r[0], r[2], job)
        for l in range(NL):                                   # remember where it had to push others away: later searches avoid these places
            cells = c["cells"][l]
            if len(cells):
                d = self.DY[0][l].reshape(-1)[cells]
                for i in cells[(d != 0) & (d != n)][::3]:
                    y, x = divmod(int(i), NX)
                    sub = self.HS[l][max(y - 5, 0):y + 6, max(x - 5, 0):x + 6]
                    np.minimum(sub + HINC, 4000, out=sub, casting="unsafe")
        self.commit(c)
        vic = self.victims(c)
        again = self.rip(vic) if vic else []
        job["softs"] += 1
        return True, again

    def run(self, jobs, maxsoft=8, tmax=1500):
        q = collections.deque(jobs)
        failed = []
        t0 = time.time(); done = 0; nrip = 0
        while q:
            job = q.popleft()
            if time.time() - t0 > tmax:
                failed.append((job, None)); continue
            n = job["net"]
            soft_ok = job["softs"] < maxsoft and job["rips"] < 30
            if job["kind"] == "plane":
                if job["pad"]["id"] in self.anch:
                    continue
                ok, again = self.connect(job, job["pad"], soft_ok)
                if not ok:
                    failed.append((job, job["pad"]))
                for j in again:
                    q.appendleft(j); nrip += 1
            else:
                while True:
                    rest = [p for p in self.bynet[n] if p["id"] not in self.anch]
                    if not rest:
                        break
                    anc = [p for p in self.bynet[n] if p["id"] in self.anch]
                    zr = [z["rect"] for z in self.hz if z["n"] == n]

                    def dist(p):
                        d = [math.hypot(p["c"][0] - a["c"][0], p["c"][1] - a["c"][1]) for a in anc]
                        d += [math.hypot(max(r[0] - p["c"][0], 0, p["c"][0] - r[2]), max(r[1] - p["c"][1], 0, p["c"][1] - r[3])) for r in zr]
                        return min(d) if d else 0.0
                    rest.sort(key=dist)
                    okany = False
                    for p in rest:
                        ok, again = self.connect(job, p, soft_ok)
                        for j in again:
                            if j is not job:
                                q.appendleft(j); nrip += 1
                        if ok:
                            okany = True
                            break
                    if not okany:
                        for p in rest:
                            failed.append((job, p))
                        break
            done += 1
            if done % 100 == 0:
                print(f"  {done} jobs done, queue {len(q)}, connections {len(self.conns)}, removed-and-requeued {nrip}, failed {len(failed)}, {time.time() - t0:.0f} s", flush=True)
        self.nrip = nrip
        return failed

    # ------------------------------------------------------------------ all nets together: give way step by step
    def job_conns_id(self, jid):
        return [c["id"] for c in self.conns.values() if id(c["job"]) == jid]

    def job_conns(self, job):
        if job["kind"] == "plane":
            i = self.anch.get(job["pad"]["id"], 0)
            return [i] if i else []
        return [c["id"] for c in self.conns.values() if c["job"] is job]

    def route_job(self, job, pres, hard=False):
        """connect everything of the job that is not connected; other nets' tracks may be crossed at a price (pres per cell)
        unless hard.  Returns the pads that could not be connected."""
        n = job["net"]
        plane = n in self.planes
        vt = self.VT[n] if plane else None
        self.cur2 = id(job) in self.in2_jobs
        bad = []
        while True:
            if plane:
                rest = [] if job["pad"]["id"] in self.anch else [job["pad"]]
            else:
                rest = [p for p in self.bynet[n] if p["id"] not in self.anch and p["id"] not in [b_["id"] for b_ in bad]]
            if not rest:
                break
            if not plane:
                anc = [p for p in self.bynet[n] if p["id"] in self.anch]
                zr = [z["rect"] for z in self.hz if z["n"] == n]

                def dist(p):
                    d = [math.hypot(p["c"][0] - a["c"][0], p["c"][1] - a["c"][1]) for a in anc]
                    d += [math.hypot(max(r[0] - p["c"][0], 0, p["c"][0] - r[2]), max(r[1] - p["c"][1], 0, p["c"][1] - r[3])) for r in zr]
                    return min(d) if d else 0.0
                rest.sort(key=dist)
            pad = rest[0]
            rects = None if plane else self.rects_for(n)
            r = None
            kk = 0
            if (rects is None or rects) and SOFTFIRST and not hard:
                for kk in self.classes(n, job):                 # always weigh crossing against going round
                    r = self.search(n, kk, pad, vt, rects, True, softcost=pres)
                    if r:
                        break
            elif rects is None or rects:
                for kk in self.classes(n, job):
                    r = self.search(n, kk, pad, vt, rects, False)
                    if r:
                        break
                if not r and not hard:
                    kk = 0
                    r = self.search(n, kk, pad, vt, rects, True, softcost=pres)
            if not r:
                bad.append(pad)
                if plane:
                    break
                continue
            c = self.make_conn(n, kk, pad, r[0], r[2], job)
            for l in range(NL):                               # remember the contested places
                cells = c["cells"][l]
                if len(cells):
                    d = self.DY[kk][l].reshape(-1)[cells]
                    for i in cells[(d != 0) & (d != n)][::3]:
                        y, x = divmod(int(i), NX)
                        sub = self.HS[l][max(y - 4, 0):y + 5, max(x - 4, 0):x + 5]
                        np.minimum(sub + HINC, 3000, out=sub, casting="unsafe")
            self.commit(c)
        return bad

    def in_conflict(self):
        """jobs that have a connection running into another net's connection"""
        out = {}
        for o in self.conns.values():
            hit = False
            for l in range(NL):
                if len(o["cells"][l]) and (self.DY[o["k"]][l].reshape(-1)[o["cells"][l]] != o["net"]).any():
                    hit = True
            for (x, y) in o["vias"]:
                if any(self.DV[q][y, x] != o["net"] for q in range(NL)):
                    hit = True
            if hit:
                out[id(o["job"])] = o["job"]
        return list(out.values())

    def hot_jobs(self, jobs, rad=1):
        """jobs that run through the 1 mm squares (and their neighbours) where connections still collide"""
        B = 20
        cy, cx = (NY + B - 1) // B, (NX + B - 1) // B
        hot = np.zeros((cy, cx), bool)
        for o in self.conns.values():
            for l in range(NL):
                cells = o["cells"][l]
                if len(cells):
                    bad = cells[self.DY[o["k"]][l].reshape(-1)[cells] != o["net"]]
                    hot[bad // NX // B, bad % NX // B] = True
            for (x, y) in o["vias"]:
                if any(self.DV[q][y, x] != o["net"] for q in range(NL)):
                    hot[y // B, x // B] = True
        h2 = hot.copy()
        for dy in range(-rad, rad + 1):
            for dx in range(-rad, rad + 1):
                h2[max(dy, 0):cy + min(dy, 0), max(dx, 0):cx + min(dx, 0)] |= hot[max(-dy, 0):cy - max(dy, 0), max(-dx, 0):cx - max(dx, 0)]
        out = {}
        for o in self.conns.values():
            for l in range(NL):
                cells = o["cells"][l]
                if len(cells) and h2[cells // NX // B, cells % NX // B].any():
                    out[id(o["job"])] = o["job"]
                    break
        return list(out.values())

    def negotiate(self, jobs, iters=60, tmax=2400, save=None):
        t0 = time.time()
        if NL == 3 and os.environ.get("IN2NEG", "0") == "1":     # short In2 hops allowed from the start (not only in repair)
            self.in2_jobs = {id(j) for j in jobs}
        order = {id(j): i for i, j in enumerate(jobs)}
        todo = list(jobs)
        pres = PRES0
        best = None
        self.unroutable = {}
        rng = __import__("random").Random(1)
        stall, shake, stall_all = 0, False, 0
        for it in range(iters):
            if shake:                                      # stuck: take the whole neighbourhood out first, then lay it again in a new order
                more = []
                for job in todo:
                    ids = self.job_conns(job)
                    if ids:
                        more += self.rip(ids)
                todo = list({id(j): j for j in todo + more}.values())
                rng.shuffle(todo)
            q = collections.deque(todo)
            inq = {id(j) for j in todo}
            while q:
                job = q.popleft(); inq.discard(id(job))
                ids = self.job_conns(job)
                if ids:
                    for j in self.rip(ids):
                        if j is not job and id(j) not in inq:
                            q.append(j); inq.add(id(j))
                bad = self.route_job(job, pres)
                self.unroutable[id(job)] = (job, bad)
            conf = self.in_conflict()
            nun = sum(len(b_) for _, b_ in self.unroutable.values())
            print(f"  round {it}: price {pres}, re-routed {len(todo)} jobs, still in conflict {len(conf)}, walled-in pads {nun}, connections {len(self.conns)}, {time.time() - t0:.0f} s", flush=True)
            if save and (best is None or len(conf) < best):
                save(conf)
            if best is None or len(conf) < best:
                best, stall, stall_all = len(conf), 0, 0
            else:
                stall += 1
                stall_all += 1
            shake = SHAKE and stall >= 3
            if shake:
                stall = 0
            if not conf or time.time() - t0 > tmax or stall_all >= STALLEND:
                break
            nb = self.hot_jobs(jobs, rad=2 if shake else 1) if NEIGH else []
            todo = sorted({id(j): j for j in conf + nb}.values(), key=lambda j: order.get(id(j), 0))
            pres = min(int(pres * PMUL) + PADD, 30000)
        return conf

    def conflict_cells(self, job):
        """cells (per layer) where this job's connections run into others"""
        out = [[] for _ in range(NL)]
        for i in self.job_conns(job):
            o = self.conns[i]
            for l in range(NL):
                cells = o["cells"][l]
                if len(cells):
                    out[l] += list(cells[self.DY[o["k"]][l].reshape(-1)[cells] != o["net"]])
            for (x, y) in o["vias"]:
                if any(self.DV[q][y, x] != o["net"] for q in range(NL)):
                    for q in range(NL):
                        out[q].append(y * NX + x)
        return out

    def partners(self, job, rad=12):
        cc = self.conflict_cells(job)
        mask = np.zeros((NY, NX), bool)
        for l in range(NL):
            for i in cc[l]:
                y, x = divmod(int(i), NX)
                mask[max(y - rad, 0):y + rad + 1, max(x - rad, 0):x + rad + 1] = True
        out = {}
        for o in self.conns.values():
            if o["job"] is job:
                continue
            hit = any(len(o["cells"][l]) and mask.reshape(-1)[o["cells"][l]].any() for l in range(NL))
            hit = hit or any(mask[y, x] for (x, y) in o["vias"])
            if hit:
                out[id(o["job"])] = o["job"]
        return list(out.values())

    def restore(self, old):
        for c in old:
            c["children"], c["parent"] = [], 0
            self.commit(c)

    def repair(self, rounds=6, tries=None):
        """last step: for each job still crossing another, take it and its neighbours out and lay them again in several
        orders without any crossing; keep the result only if the number of crossing jobs went down"""
        rng = __import__("random").Random(int(os.environ.get("RSEED", "2")))
        tries = tries or RTRIES
        t0 = time.time()
        for rd in range(rounds):
            conf = self.in_conflict()
            if not conf:
                break
            fixed = 0
            for job in conf:
                if not any(self.conflict_cells(job)):
                    continue
                before = len(self.in_conflict())
                S = [job] + self.partners(job, rad=PRAD)
                ids = [i for j in S for i in self.job_conns(j)]
                more = self.rip(ids)
                old = list(self.last_gone)
                S = list({id(j): j for j in S + more}.values())
                added = {id(j) for j in S} - self.in2_jobs
                self.in2_jobs |= added
                ok = False
                for t in range(tries):
                    order = S[:]
                    if t:
                        rng.shuffle(order)
                    else:
                        order.sort(key=lambda j: 0 if j is job else 1)
                    bad = []
                    for j in order:
                        bad += self.route_job(j, 0, hard=True)
                        if bad:
                            break
                    if not bad and len(self.in_conflict()) < before:
                        ok = True
                        break
                    ids2 = [i for j in S for i in self.job_conns(j)]
                    if ids2:
                        self.rip(ids2)
                if ok:
                    fixed += 1
                else:
                    self.restore(old)
                self.in2_jobs -= {i for i in added if not any(len(self.conns[c]["cells"].get(2, [])) for c in self.job_conns_id(i))}
            print(f"  repair round {rd}: fixed {fixed}, still in conflict {len(self.in_conflict())}, {time.time() - t0:.0f} s", flush=True)

    def refine(self, jobs, passes=1):
        """take every job out once more and lay it again around the finished rest: removes detours that are no longer needed"""
        for ps in range(passes):
            better = worse = 0
            for job in jobs:
                ids = self.job_conns(job)
                if not ids:
                    continue
                old = [self.conns[i] for i in ids]
                if any(len(c["cells"].get(2, [])) for c in old):
                    self.in2_jobs.add(id(job))
                else:
                    self.in2_jobs.discard(id(job))
                olen = sum(len(c["cells"][0]) + len(c["cells"][1]) + 60 * len(c["vias"]) for c in old)
                deps = [j for j in self.rip(ids) if j is not job]
                bad = self.route_job(job, 0, hard=True)
                for j in deps:
                    bad += self.route_job(j, 0, hard=True)
                new = [self.conns[i] for i in self.job_conns(job)]
                nlen = sum(len(c["cells"][0]) + len(c["cells"][1]) + 60 * len(c["vias"]) for c in new)
                if bad:
                    worse += 1
                elif nlen < olen:
                    better += 1
            print(f"  tidy pass {ps}: {better} jobs shorter, {worse} jobs lost a connection", flush=True)

    # ------------------------------------------------------------------ result
    def result(self, failed):
        tracks, vias = [], []
        for c in self.conns.values():
            for l, pts in c["polys"]:
                for i in range(len(pts) - 1):
                    tracks.append(dict(net=self.nname[c["net"]], layer="FBI"[l], w=WIDTHS[c["k"]],
                                       a=[round(pts[i][0] * G, 4), round(pts[i][1] * G, 4)], b=[round(pts[i + 1][0] * G, 4), round(pts[i + 1][1] * G, 4)]))
            for (x, y) in c["vias"]:
                vias.append(dict(net=self.nname[c["net"]], c=[round(x * G, 4), round(y * G, 4)], d=VIA_D, drill=VIA_DRILL))
        fl = [dict(net=self.nname[j["net"]], pad=(f'{p["ref"]}.{p["num"]}' if p else None), at=(p["c"] if p else None)) for j, p in failed]
        return dict(tracks=tracks, vias=vias, failed=fl)


def write_out(r, path, conf, quiet=False):
    failed = []
    for n, pads in r.bynet.items():
        if len(pads) >= 2:
            for p in pads:
                if p["id"] not in r.anch:
                    failed.append((dict(net=n), p))
    res = r.result(failed)
    for (j, p), f in zip(failed, res["failed"]):
        n = j["net"]
        plane = n in r.planes
        rects = None if plane else r.rects_for(n)
        st = r.search(n, 0, p, r.VT[n] if plane else None, rects, False, static_only=True) if (rects is None or rects) else None
        src_ok = any(r.ST[0][l][iy, ix] in (0, n) for (ix, iy) in r.core(p) for l in p["layers"])
        f["why"] = ("pad itself is blocked" if not src_ok else "walled in by pads / hand-made copper") if st is None else "no room left between routed tracks"
    res["conflict_nets"] = sorted({r.nname[j["net"]] for j in conf})
    pts = []                                               # where connections still run into each other
    for o in r.conns.values():
        for l in range(NL):
            if len(o["cells"][l]):
                bad = o["cells"][l][r.DY[o["k"]][l].reshape(-1)[o["cells"][l]] != o["net"]]
                pts += [["FBI"[l], round(int(i) % NX * G, 2), round(int(i) // NX * G, 2), r.nname[o["net"]]] for i in bad[::4]]
        for (x, y) in o["vias"]:
            if any(r.DV[q][y, x] != o["net"] for q in range(NL)):
                pts.append(["V", round(x * G, 2), round(y * G, 2), r.nname[o["net"]]])
    res["conflict_points"] = pts
    res["rules"] = dict(clearance=CLR, via=VIA_D, drill=VIA_DRILL, widths=WIDTHS)
    json.dump(res, open(path, "w"))
    if quiet:
        return
    L = sum(math.hypot(t["a"][0] - t["b"][0], t["a"][1] - t["b"][1]) for t in res["tracks"])
    print(f"tracks {len(res['tracks'])} ({L:.0f} mm), vias {len(res['vias'])}, connections {len(r.conns)}, not connected pads {len(res['failed'])}, nets still in conflict {len(res['conflict_nets'])}")
    for f in res["failed"]:
        print("  not routed:", f)
    print("  in conflict:", res["conflict_nets"])


def main():
    board = json.load(open(sys.argv[1]))
    r = Router(board)
    jobs = r.make_jobs()
    print(len(jobs), "jobs:", collections.Counter((j["kind"], j["prio"]) for j in jobs))
    conf = r.negotiate(jobs, iters=int(os.environ.get("ROUNDS", "60")), tmax=int(os.environ.get("TMAX", "2400")),
                       save=lambda c: write_out(r, sys.argv[2] + ".best", c, quiet=True))
    import pickle
    pickle.dump((r, jobs), open(sys.argv[2] + ".pkl", "wb"))
    if conf:
        r.repair(rounds=int(os.environ.get("REPAIR", "6")))
        conf = r.in_conflict()
        write_out(r, sys.argv[2] + ".repaired", conf, quiet=True)
    if not conf:
        r.refine(jobs, passes=int(os.environ.get("TIDY", "2")))
        conf = r.in_conflict()
        print("after tidy passes: jobs in conflict", len(conf))
    write_out(r, sys.argv[2], conf)


if __name__ == "__main__":
    main()
