"""Loader shared by gcheck.py and irdrop.py (set G_DIR, G_PCB, G_DPI before import).
Continuity check from the manufacturing data only (independent of KiCad's own connectivity).

usage: python3 gcheck.py <gerber dir> <board .kicad_pcb> <intended_nets.txt> [dpi] [allowed short pairs "NETA=NETB,..."]

- Every copper layer Gerber is rendered by gerbv to a bitmap (default 1270 dpi = 20 um per pixel).
- Copper islands are labelled per layer; the plated holes of the Excellon drill file(s) join the islands they pass through.
- Pad positions come from the board file (geometry only: reference, pad number, centre, layers).
- The intended nets come from the schematic netlist.  For every net: all its pads must lie on one island group (else: open).
  No island group may carry pads of two nets (else: short).
"""
import sys, os, re, glob, subprocess, tempfile, collections
import numpy as np
from PIL import Image
from scipy import ndimage

Image.MAX_IMAGE_PIXELS = None
gdir, pcbf = os.environ["G_DIR"], os.environ["G_PCB"]
DPI = int(os.environ.get("G_DPI", "1270"))
PX = 25.4 / DPI

# ------------------------------------------------------------------ files
def find(pat):
    f = sorted(glob.glob(os.path.join(gdir, pat)))
    return f[0] if f else None
LAYERS = [("F", find("*-F_Cu.g*")), ("In1", find("*-In1_Cu.g*")), ("In2", find("*-In2_Cu.g*")), ("B", find("*-B_Cu.g*"))]
LAYERS = [(n, f) for n, f in LAYERS if f]
EDGE = find("*-Edge_Cuts.g*")
DRL = [f for f in sorted(glob.glob(os.path.join(gdir, "*.drl"))) if "NPTH" not in os.path.basename(f)]
assert LAYERS and EDGE and DRL, (LAYERS, EDGE, DRL)

def gerber_coords(fn):
    """all X/Y coordinates (mm) of a Gerber file"""
    s = open(fn).read()
    m = re.search(r"%FSLAX(\d)(\d)Y(\d)(\d)\*%", s)
    dec = int(m.group(2))
    unit = 25.4 if "%MOIN*%" in s else 1.0
    xs, ys = [], []
    x = y = 0.0
    for mm in re.finditer(r"(?:X(-?\d+))?(?:Y(-?\d+))?(?:I-?\d+J-?\d+)?D0[123]\*", s):
        if mm.group(1) is not None: x = int(mm.group(1)) / 10 ** dec * unit
        if mm.group(2) is not None: y = int(mm.group(2)) / 10 ** dec * unit
        if mm.group(1) is not None or mm.group(2) is not None:
            xs.append(x); ys.append(y)
    return np.array(xs), np.array(ys)

ex, ey = gerber_coords(EDGE)
GX0, GY0, GX1, GY1 = ex.min() - 0.5, ey.min() - 0.5, ex.max() + 0.5, ey.max() + 0.5     # window (mm, Gerber axes: y up)
W, H = int(round((GX1 - GX0) / PX)), int(round((GY1 - GY0) / PX))

tmp = tempfile.mkdtemp(prefix="gcheck_")
def render(fn, name):
    out = os.path.join(tmp, name + ".png")
    subprocess.run(["gerbv", "-x", "png", "-D", str(DPI), "-B", "0", "-O", f"{GX0 / 25.4:.6f};{GY0 / 25.4:.6f}",
                    "-W", f"{(GX1 - GX0) / 25.4:.6f}x{(GY1 - GY0) / 25.4:.6f}", "-b", "#000000", "-f", "#FFFFFFFF", "-o", out, fn],
                   check=True, capture_output=True)
    a = np.array(Image.open(out).convert("L")) > 127
    return a

def to_px(gx, gy):
    """Gerber mm -> (row, col) of the bitmap"""
    c = int(round((gx - GX0) / PX - 0.5)); r = int(round((GY1 - gy) / PX - 0.5))
    return r, c

# ------------------------------------------------------------------ copper islands
lab, nlab, off, BMP = {}, {}, {}, {}
total = 0
st = np.ones((3, 3), int)
for name, fn in LAYERS:
    a = render(fn, name)
    assert a.shape[0] >= H - 2 and a.shape[1] >= W - 2, (a.shape, H, W)
    l, n = ndimage.label(a, structure=st)
    lab[name] = l; nlab[name] = n; off[name] = total; BMP[name] = a
    total += n
parent = list(range(total + 1))
def root(i):
    while parent[i] != i:
        parent[i] = parent[parent[i]]; i = parent[i]
    return i
def union(a, b):
    ra, rb = root(a), root(b)
    if ra != rb: parent[rb] = ra

def ids_at(name, gx, gy, rad_mm=0.0):
    """global island ids on layer `name` within rad_mm of the point"""
    l = lab[name]
    r0, c0 = to_px(gx, gy)
    k = max(int(round(rad_mm / PX)), 0)
    sub = l[max(r0 - k, 0):r0 + k + 1, max(c0 - k, 0):c0 + k + 1]
    if k:
        yy, xx = np.mgrid[-k:k + 1, -k:k + 1]
        yy = yy[:sub.shape[0], :sub.shape[1]]; xx = xx[:sub.shape[0], :sub.shape[1]]
        sub = sub[(yy ** 2 + xx ** 2) <= k * k]
    v = set(int(x) for x in np.unique(sub) if x)
    return {off[name] + x for x in v}

# ------------------------------------------------------------------ plated holes
def excellon(fn):
    s = open(fn).read().splitlines()
    metric = any("METRIC" in l for l in s)
    unit = 1.0 if metric else 25.4
    tools, holes, cur = {}, [], None
    plated_file = True
    for l in s:
        if "NonPlated" in l or "NPTH" in l and "TA.AperFunction" in l:
            plated_file = False
        m = re.match(r"^T(\d+)C([\d.]+)", l)
        if m:
            tools[int(m.group(1))] = float(m.group(2)) * unit; continue
        m = re.match(r"^T(\d+)$", l)
        if m:
            cur = int(m.group(1)); continue
        m = re.match(r"^X(-?[\d.]+)Y(-?[\d.]+)", l)
        if m and cur is not None:
            holes.append((float(m.group(1)) * unit, float(m.group(2)) * unit, tools[cur]))
    return holes, plated_file
nh = 0
HOLES = []
for fn in DRL:
    holes, plated = excellon(fn)
    if not plated:
        continue
    for x, y, d in holes:
        ids = set()
        for name, _ in LAYERS:
            ids |= ids_at(name, x, y, d / 2 + 0.05)
        ids = sorted(ids)
        for i in ids[1:]:
            union(ids[0], i)
        nh += 1
        HOLES.append((x, y, d))

# ------------------------------------------------------------------ pads (geometry from the board file)
import pcbnew
brd = pcbnew.LoadBoard(pcbf)
T = pcbnew.ToMM
bb = brd.GetBoardEdgesBoundingBox()
px0, py0, px1, py1 = T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom())
# board -> Gerber: x' = x + dx, y' = -y + dy (fit the outline boxes)
dx = ex.min() - px0; dy = ey.max() + py0
pads = {}
PADBOX = {}
LMAP = {pcbnew.F_Cu: "F", pcbnew.B_Cu: "B", pcbnew.In1_Cu: "In1", pcbnew.In2_Cu: "In2"}
for fp in brd.GetFootprints():
    ref = fp.GetReference()
    for p in fp.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH or not p.GetNumber():
            continue
        c = p.GetPosition()
        lays = [LMAP[l] for l in LMAP if p.IsOnLayer(l) and LMAP[l] in lab]
        key = f"{ref}.{p.GetNumber()}"
        pads.setdefault(key, []).append((T(c.x) + dx, -T(c.y) + dy, lays))
        b = p.GetBoundingBox()
        PADBOX.setdefault(key, []).append((T(b.GetLeft()) + dx, -T(b.GetBottom()) + dy, T(b.GetRight()) + dx, -T(b.GetTop()) + dy, lays))

def pad_ids(key):
    ids = set()
    for gx, gy, lays in pads[key]:
        for name in lays:
            ids |= ids_at(name, gx, gy, 0.04)
    return {root(i) for i in ids}

