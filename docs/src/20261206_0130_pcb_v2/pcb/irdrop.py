"""DC voltage drop and current density in the copper of one net, from the manufacturing data (Gerber + drill).

usage: python3 irdrop.py <gerber dir> <board .kicad_pcb> <name> "<src pads>:<A>" "<sink pads>:<A>" [...]
  pads are comma separated "REF.PIN"; the current of a group is shared equally by its pads (positive = fed in, negative = taken out);
  the sum over all groups must be 0.  Example:
  python3 irdrop.py out/gerber pcb.kicad_pcb mdm "U4.7,U4.8:2.0" "J1.2,J1.39,J1.41,J1.52:-2.0"
Model: copper of the island group that holds the first source pad, on a CELL grid (mm); sheet resistance RHO / t per layer;
plated holes as copper tubes (drill d, wall PLATE) between neighbouring layers (layer spacing from the 4-layer stack below).
Values that are estimates: copper thickness 35 um on all layers (finished), hole wall 20 um, copper at 20 C (+0.39 %/K).
"""
import sys, os
import numpy as np
os.environ["G_DIR"], os.environ["G_PCB"] = sys.argv[1], sys.argv[2]
os.environ.setdefault("G_DPI", "1270")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gload import *
import scipy.sparse as sp
import scipy.sparse.linalg as spl

name = sys.argv[3]
groups = []
for g in sys.argv[4:]:
    p, a = g.rsplit(":", 1)
    groups.append((p.split(","), float(a)))
assert abs(sum(a for _, a in groups)) < 1e-9, "currents must add up to 0"
RHO = 1.72e-8                     # ohm m, 20 C
import os
_tin = float(os.environ.get("CU_INNER_UM", "35")) * 1e-6     # inner layers: 35 um (1 oz) or 17.5 um (0.5 oz, common default of fabs)
TCU = {"F": 35e-6, "In1": _tin, "In2": _tin, "B": 35e-6}
ZL = {"F": 0.0, "In1": 0.21, "In2": 1.28, "B": 1.49}        # mm from the top copper (0.2 / 1.07 / 0.2 dielectric, estimate)
PLATE, CELL = 20e-6, float(os.environ.get("CELL", "0.1"))
f = max(int(round(CELL / PX)), 1)
CELL = f * PX

# the island group of the first source pad
r0 = sorted(pad_ids(groups[0][0][0]))
assert len(r0) == 1, f"first pad touches {len(r0)} island groups"
r0 = r0[0]
names = [n for n, _ in LAYERS]
masks = {}
for n in names:
    l = lab[n]
    ids = np.unique(l)
    keep = np.array([i != 0 and root(off[n] + int(i)) == r0 for i in ids])
    m = keep[np.searchsorted(ids, l)]
    h, w = (m.shape[0] // f) * f, (m.shape[1] // f) * f
    masks[n] = m[:h, :w].reshape(h // f, f, w // f, f).mean(axis=(1, 3))      # copper fraction of each cell
nr, nc = masks[names[0]].shape
idx = {}
cnt = 0
for n in names:
    a = np.full((nr, nc), -1, np.int64)
    on = masks[n] >= 0.5
    a[on] = np.arange(cnt, cnt + on.sum())
    cnt += on.sum()
    idx[n] = a
rows, cols, vals = [], [], []
def add(i, j, g):
    rows.extend([i, j, i, j]); cols.extend([i, j, j, i]); vals.extend([g, g, -g, -g])
for n in names:
    a = idx[n]; gs = TCU[n] / RHO            # conductance of one square
    for (da, db) in ((0, 1), (1, 0)):
        A = a[:nr - da, :nc - db]; B = a[da:, db:]
        ok = (A >= 0) & (B >= 0)
        i, j = A[ok], B[ok]
        rows.extend(np.concatenate([i, j, i, j])); cols.extend(np.concatenate([i, j, j, i]))
        vals.extend(np.concatenate([np.full(len(i), gs), np.full(len(i), gs), np.full(len(i), -gs), np.full(len(i), -gs)]))
def cell_of(gx, gy):
    r, c = to_px(gx, gy)
    return r // f, c // f
nvia = 0
for x, y, d in HOLES:
    r, c = cell_of(x, y)
    if not (0 <= r < nr and 0 <= c < nc):
        continue
    on = [n for n in names if idx[n][r, c] >= 0]
    if len(on) < 2:
        continue
    for a_, b_ in zip(on, on[1:]):
        L = (ZL[b_] - ZL[a_]) * 1e-3
        R = RHO * L / (np.pi * d * 1e-3 * PLATE)
        add(int(idx[a_][r, c]), int(idx[b_][r, c]), 1.0 / R)
    nvia += 1
G = sp.csr_matrix((np.array(vals, float), (np.array(rows), np.array(cols))), shape=(cnt, cnt))
I = np.zeros(cnt)
padcells = {}
for pads_, amp in groups:
    cells = []
    for key in pads_:
        cs = []
        for (x0, y0, x1, y1, lays) in PADBOX[key]:
            ra, ca = cell_of(x0, y1); rb, cb = cell_of(x1, y0)
            for n in lays:
                sub = idx[n][min(ra, rb):max(ra, rb) + 1, min(ca, cb):max(ca, cb) + 1]
                cs += [int(v) for v in sub.ravel() if v >= 0]
        assert cs, f"no copper of the group under pad {key}"
        padcells[key] = cs
        cells.append(cs)
    for cs in cells:
        for v in cs:
            I[v] += amp / len(cells) / len(cs)
# fix the potential of the last sink pad
ref = padcells[groups[-1][0][-1]][0]
keep = np.ones(cnt, bool); keep[ref] = False
Gr = G[keep][:, keep]
V = np.zeros(cnt)
V[keep] = spl.spsolve(Gr.tocsc(), I[keep])
print(f"{name}: cell {CELL * 1000:.0f} um, {cnt} copper cells on {names}, {nvia} plated holes inside the copper")
vavg = {k: V[c].mean() for k, c in padcells.items()}
vmax = max(vavg[k] for k in groups[0][0])
for pads_, amp in groups:
    for k in pads_:
        print(f"  {k:10s} {amp / len(pads_):+6.2f} A   drop from the highest source pad {(vmax - vavg[k]) * 1000:7.1f} mV")
# sheet current density (A per mm of width) per layer
for n in names:
    a = idx[n]
    v = np.full((nr, nc), np.nan); v[a >= 0] = V[a[a >= 0]]
    gy, gx = np.gradient(v, CELL * 1e-3)
    J = np.hypot(gx, gy) * TCU[n] / RHO / 1000        # A / mm
    if np.all(np.isnan(J)):
        continue
    if os.environ.get("MAP"):                          # picture of the sheet current: white 0, yellow 2, red 4, black >= 8 A/mm
        from PIL import Image
        Jm = np.nan_to_num(J, nan=-1.0)
        rgb = np.full((nr, nc, 3), 200, np.uint8)            # grey = no copper of this net
        cu = Jm >= 0
        t = np.clip(Jm / 8.0, 0, 1)
        col = np.stack([np.where(t < .5, 255, 255 - (t - .5) * 2 * 255), np.where(t < .25, 255, np.where(t < .5, 255 - (t - .25) * 4 * 55, np.clip(200 - (t - .5) * 4 * 200, 0, 255))),
                        np.where(t < .25, 255 - t * 4 * 255, 0)], -1).astype(np.uint8)
        rgb[cu] = col[cu]
        Image.fromarray(rgb).resize((nc * 4, nr * 4), Image.NEAREST).save(f"{os.environ['MAP']}_{n}.png")
    k = np.nanargmax(J)
    r, c = divmod(int(k), nc)
    gxm = GX0 + (c + 0.5) * CELL; gym = GY1 - (r + 0.5) * CELL
    bx, by = gxm - dx - px0, -(gym - dy) - py0          # mm from the top-left corner of the outline
    print(f"  {n:4s} max sheet current {np.nanmax(J):5.2f} A/mm at board ({bx:.1f}, {by:.1f}) mm; "
          f"cells above 2 A/mm: {int(np.nansum(J > 2))}")
P = float(V @ (G @ V))
print(f"  copper loss {P * 1000:.1f} mW")
