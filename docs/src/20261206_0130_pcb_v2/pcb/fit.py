"""Fit study: put every footprint of the netlist on the board with its real courtyard, without overlaps.

The board is described by a plan file (python) that defines
  W, H              board size (mm); origin = top-left corner, x right, y down, seen from the top side
  KEEPOUT           [(side, x0, y0, x1, y1, label)]   areas where no part may sit
  FIXED             {ref: (x, y, rot, side)}           parts placed by hand
  BLOCKS            [(name, [refs in placement order], [(side, x0, y0, x1, y1), ...])]
  PARENT            {ref: (parent ref, net)}           where a part with only supply pins belongs
  TARGET            {ref: (x, y)}                      optional wish position of a part
The result is a placement table (same form as mkboard.py wants) and a report.
"""
import sys, os, math, json, runpy, collections
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from geom import geom
from mkboard import read_netlist

RES = 0.1
POWER = {"GND", "+3V3", "+5V", "+5V2", "+3V3_MDM", "VIN_P", "VIN_L", "VA_IN", "+1V1", "+3V3_PI"}


class Fit:
    def __init__(self, proj, W, H, gap=0.15):
        self.proj, self.W, self.H, self.gap = proj, W, H, gap
        self.comps, self.nets = read_netlist(os.path.join(proj, "lte-module.net"))
        self.nx, self.ny = int(round(W / RES)), int(round(H / RES))
        self.occ = {s: np.zeros((self.ny, self.nx), np.int32) for s in "FB"}
        self.sat = {}
        self.place, self.box, self.padpos = {}, {}, {}
        self.netof, self.netpads = {}, collections.defaultdict(list)
        for name, nodes in self.nets.items():
            for ref, pin in nodes:
                self.netof[(ref, pin)] = name
                self.netpads[name].append((ref, pin))
        self.pins = collections.defaultdict(list)
        for (ref, pin), n in self.netof.items():
            self.pins[ref].append((pin, n))
        self.failed, self.rr = [], collections.Counter()
        self.keepouts = []
        for s in "FB":
            self._sat(s)

    # ---- occupancy -------------------------------------------------------------------------
    def _cells(self, x0, y0, x1, y1):
        ix0 = max(0, int(math.floor(x0 / RES + 1e-6))); ix1 = min(self.nx, int(math.ceil(x1 / RES - 1e-6)))
        iy0 = max(0, int(math.floor(y0 / RES + 1e-6))); iy1 = min(self.ny, int(math.ceil(y1 / RES - 1e-6)))
        return ix0, iy0, ix1, iy1

    def _sat(self, side):
        s = np.zeros((self.ny + 1, self.nx + 1), np.int64)
        s[1:, 1:] = (self.occ[side] > 0).cumsum(0).cumsum(1)
        self.sat[side] = s

    def block(self, side, x0, y0, x1, y1, label=""):
        for s in (side if side in "FB" else "FB"):
            ix0, iy0, ix1, iy1 = self._cells(x0, y0, x1, y1)
            self.occ[s][iy0:iy1, ix0:ix1] += 1
            self._sat(s)
        if label is not None:
            self.keepouts.append((side, x0, y0, x1, y1, label))

    def _mark(self, ref, x, y, rot, side):
        fpid = self.comps[ref]["fp"]
        box, pads, holes = geom(self.proj, fpid, rot, side)
        b = (x + box[0], y + box[1], x + box[2], y + box[3])
        ix0, iy0, ix1, iy1 = self._cells(*b)
        self.occ[side][iy0:iy1, ix0:ix1] += 1
        other = "B" if side == "F" else "F"
        for h in holes:                                   # drilled holes also take room on the other side
            jx0, jy0, jx1, jy1 = self._cells(x + h[0] - 0.3, y + h[1] - 0.3, x + h[2] + 0.3, y + h[3] + 0.3)
            self.occ[other][jy0:jy1, jx0:jx1] += 1
        self._sat("F"); self._sat("B")
        self.place[ref] = (round(x, 3), round(y, 3), rot, side)
        self.box[ref] = b + (side,)
        for num, pts in pads.items():
            self.padpos[(ref, num)] = (x + sum(p[0] for p in pts) / len(pts), y + sum(p[1] for p in pts) / len(pts))

    def overlap(self, ref, x, y, rot, side):
        box, pads, holes = geom(self.proj, self.comps[ref]["fp"], rot, side)
        ix0, iy0, ix1, iy1 = self._cells(x + box[0], y + box[1], x + box[2], y + box[3])
        return int((self.occ[side][iy0:iy1, ix0:ix1] > 0).sum())

    def put(self, ref, x, y, rot, side, quiet=False):
        n = self.overlap(ref, x, y, rot, side)
        if n and not quiet:
            print(f"  note: fixed part {ref} overlaps an occupied area ({n} cells of 0.1 mm)")
        self._mark(ref, x, y, rot, side)

    # ---- automatic placement ------------------------------------------------------------------
    def target(self, ref, parent, wish):
        if ref in wish:
            return wish[ref]
        if ref in parent:
            pref, net = parent[ref]
            cand = sorted(p for (r, p) in self.netpads.get(net, []) if r == pref and (r, p) in self.padpos)
            if cand:
                k = self.rr[(pref, net)] % len(cand)
                self.rr[(pref, net)] += 1
                return self.padpos[(pref, cand[k])]
            if pref in self.box:
                b = self.box[pref]
                return ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        pts = []
        for pin, net in self.pins[ref]:
            if net in POWER:
                continue
            pl = [self.padpos[k] for k in self.netpads[net] if k[0] != ref and k in self.padpos]
            if pl and len(pl) <= 8:
                pts.append((sum(p[0] for p in pl) / len(pl), sum(p[1] for p in pl) / len(pl)))
        if pts:
            return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        return None

    def auto(self, ref, regions, tgt, rots=(0, 90, 180, 270), prefer=None):
        fpid = self.comps[ref]["fp"]
        best = None
        g = self.gap
        for (side, rx0, ry0, rx1, ry1) in regions:
            for rot in rots:
                box, pads, holes = geom(self.proj, fpid, rot, side)
                wc = int(math.ceil((box[2] - box[0] + 2 * g) / RES - 1e-6))
                hc = int(math.ceil((box[3] - box[1] + 2 * g) / RES - 1e-6))
                ix0 = max(0, int(math.ceil(rx0 / RES - 1e-6))); ix1 = min(self.nx, int(math.floor(rx1 / RES + 1e-6))) - wc
                iy0 = max(0, int(math.ceil(ry0 / RES - 1e-6))); iy1 = min(self.ny, int(math.floor(ry1 / RES + 1e-6))) - hc
                if ix1 < ix0 or iy1 < iy0:
                    continue
                S = self.sat[side]
                sub = (S[iy0 + hc:iy1 + hc + 1, ix0 + wc:ix1 + wc + 1] - S[iy0:iy1 + 1, ix0 + wc:ix1 + wc + 1]
                       - S[iy0 + hc:iy1 + hc + 1, ix0:ix1 + 1] + S[iy0:iy1 + 1, ix0:ix1 + 1])
                free = sub == 0
                if holes:                                   # holes must be free on the other side too
                    other = "B" if side == "F" else "F"
                    So = self.sat[other]
                    for h in holes:
                        ox0 = int(round((h[0] - box[0] + g - 0.3) / RES)); oy0 = int(round((h[1] - box[1] + g - 0.3) / RES))
                        ow = int(math.ceil((h[2] - h[0] + 0.6) / RES)); oh = int(math.ceil((h[3] - h[1] + 0.6) / RES))
                        ys = np.clip(np.arange(iy0, iy1 + 1) + oy0, 0, self.ny - oh)
                        xs = np.clip(np.arange(ix0, ix1 + 1) + ox0, 0, self.nx - ow)
                        Y, X = np.meshgrid(ys, xs, indexing="ij")
                        subo = So[Y + oh, X + ow] - So[Y, X + ow] - So[Y + oh, X] + So[Y, X]
                        free &= subo == 0
                if not free.any():
                    continue
                cx = (np.arange(ix0, ix1 + 1) + wc / 2) * RES
                cy = (np.arange(iy0, iy1 + 1) + hc / 2) * RES
                tx, ty = tgt if tgt else ((rx0 + rx1) / 2, (ry0 + ry1) / 2)
                d = np.sqrt((cx[None, :] - tx) ** 2 + (cy[:, None] - ty) ** 2)
                d[~free] = 1e9
                k = np.unravel_index(np.argmin(d), d.shape)
                cost = d[k] + (0.0 if prefer in (None, side) else 2.0) + 0.001 * rots.index(rot)
                if best is None or cost < best[0]:
                    x = (ix0 + k[1]) * RES + g - box[0]
                    y = (iy0 + k[0]) * RES + g - box[1]
                    best = (cost, x, y, rot, side)
        if best is None:
            self.failed.append(ref)
            return False
        self._mark(ref, best[1], best[2], best[3], best[4])
        return best[0]

    def has_target(self, ref, parent, wish):
        if ref in wish:
            return True
        if ref in parent:
            return parent[ref][0] in self.place
        for pin, net in self.pins[ref]:
            if net not in POWER and any(k[0] != ref and k in self.padpos for k in self.netpads[net]) \
                    and sum(1 for k in self.netpads[net] if k in self.padpos) <= 8:
                return True
        return False

    def run(self, plan):
        for ref, (x, y, rot, side) in plan.get("FIXED", {}).items():
            self.put(ref, x, y, rot, side)
        for (side, x0, y0, x1, y1, label) in plan.get("KEEPOUT", []):
            self.block(side, x0, y0, x1, y1, label)
        parent, wish = plan.get("PARENT", {}), plan.get("TARGET", {})
        self.blockof = {}
        far = []
        for name, refs, regions in plan["BLOCKS"]:
            for ref in refs:
                if ref not in self.comps:
                    raise SystemExit(f"{name}: unknown part {ref}")
                self.blockof[ref] = name
            todo = [r for r in refs if r not in self.place]
            while todo:
                ref = next((r for r in todo if self.has_target(r, parent, wish)), todo[0])
                todo.remove(ref)
                t = self.target(ref, parent, wish)
                pref = None
                if ref in parent and parent[ref][0] in self.place:
                    pref = self.place[parent[ref][0]][3]
                c = self.auto(ref, regions, t, prefer=pref)
                if c is not False and t and c > 12:
                    far.append((ref, round(float(c), 1)))
        for ref in plan.get("FIXED", {}):
            self.blockof.setdefault(ref, "fixed")
        missing = [r for r in self.comps if r not in self.place and r not in self.failed and self.comps[r]["fp"]]
        return missing, far

    def stats(self):
        out = {}
        for s in "FB":
            used = 0.0
            for ref, b in self.box.items():
                if b[4] == s:
                    used += (b[2] - b[0]) * (b[3] - b[1])
            out[s] = round(used, 1)
        return out


def load_plan(path, **kw):
    return runpy.run_path(path, init_globals=kw)


if __name__ == "__main__":
    proj, planfile, outjson = sys.argv[1:4]
    plan = load_plan(planfile)
    f = Fit(proj, plan["W"], plan["H"], gap=plan.get("GAP", 0.15))
    missing, far = f.run(plan)
    print("placed", len(f.place), "of", len([c for c in f.comps.values() if c["fp"]]), "| could not be placed:", f.failed, "| not in any block:", missing)
    print("courtyard area used  top:", f.stats()["F"], " back:", f.stats()["B"])
    print("far from the wished position (mm):", far)
    json.dump(dict(W=f.W, H=f.H, place=f.place, box=f.box, block=f.blockof, keepout=f.keepouts, failed=f.failed,
                   missing=missing, value={r: c["value"] for r, c in f.comps.items()}), open(outjson, "w"))
