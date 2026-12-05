"""Pad geometry of a placed footprint (asked from pcbnew): positions and boxes in board coordinates (mm, origin = board corner)."""
import os, sys, functools
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mkboard import libdir, read_netlist

PROJ = os.environ.get("LTE_PROJ", "/home/user/lte-/docs/kicad/20261204_1327_lte-module_schematic_v3")
COMPS, NETS = read_netlist(os.path.join(PROJ, "lte-module.net"))
PINNET = {}
for _n, _nodes in NETS.items():
    for _r, _p in _nodes:
        PINNET[(_r, _p)] = _n
_board = pcbnew.CreateEmptyBoard()
_keep = []
T = pcbnew.ToMM


@functools.lru_cache(maxsize=None)
def local(fpid, rot, side):
    """{pad number: [(cx, cy, x0, y0, x1, y1, drill, kind)]} and courtyard box, relative to the footprint origin"""
    lib, name = fpid.split(":")
    fp = pcbnew.FootprintLoad(libdir(lib, PROJ), name)
    _board.Add(fp); _keep.append(fp)
    o = pcbnew.VECTOR2I(0, 0)
    fp.SetPosition(o)
    if side == "B":
        fp.Flip(o, pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(rot)
    pads = {}
    for p in fp.Pads():
        b = p.GetBoundingBox()
        a = p.GetAttribute()
        kind = "npth" if a == pcbnew.PAD_ATTRIB_NPTH else ("tht" if a == pcbnew.PAD_ATTRIB_PTH else "smd")
        pads.setdefault(p.GetNumber(), []).append((T(p.GetPosition().x), T(p.GetPosition().y), T(b.GetLeft()), T(b.GetTop()),
                                                   T(b.GetRight()), T(b.GetBottom()), T(p.GetDrillSize().x), kind))
    xs, ys = [], []
    for g in fp.GraphicalItems():
        if g.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
            b = g.GetBoundingBox()
            xs += [b.GetLeft(), b.GetRight()]; ys += [b.GetTop(), b.GetBottom()]
    box = (T(min(xs)), T(min(ys)), T(max(xs)), T(max(ys))) if xs else None
    return pads, box


def pads_of(ref, x, y, rot, side):
    pads, box = local(COMPS[ref]["fp"], rot, side)
    return {k: [(x + c[0], y + c[1], x + c[2], y + c[3], x + c[4], y + c[5], c[6], c[7]) for c in v] for k, v in pads.items()}


def origin_for(ref, pad, px, py, rot, side):
    """footprint origin that puts the centre of `pad` at (px, py)"""
    pads, box = local(COMPS[ref]["fp"], rot, side)
    c = pads[pad][0]
    return round(px - c[0], 3), round(py - c[1], 3)


def find_rot(ref, side, cond):
    """first rotation for which cond({pad: (x, y)}) holds (pad positions relative to the origin)"""
    for rot in (0, 90, 180, 270):
        pads, box = local(COMPS[ref]["fp"], rot, side)
        if cond({k: (v[0][0], v[0][1]) for k, v in pads.items()}):
            return rot
    raise SystemExit(f"no rotation of {ref} fits the condition")
