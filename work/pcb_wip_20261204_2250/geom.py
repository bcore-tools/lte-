"""Courtyard box and pad positions of a footprint for a given rotation and side (asked from pcbnew itself)."""
import os, sys, functools
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mkboard import libdir

_board = pcbnew.CreateEmptyBoard()
_keep = []

@functools.lru_cache(maxsize=None)
def geom(proj, fpid, rot, side):
    lib, name = fpid.split(":")
    fp = pcbnew.FootprintLoad(libdir(lib, proj), name)
    _board.Add(fp)
    _keep.append(fp)
    o = pcbnew.VECTOR2I(0, 0)
    fp.SetPosition(o)
    if side == "B":
        fp.Flip(o, pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(rot)
    xs, ys = [], []
    for g in fp.GraphicalItems():
        if g.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
            b = g.GetBoundingBox()
            xs += [b.GetLeft(), b.GetRight()]; ys += [b.GetTop(), b.GetBottom()]
    if not xs:
        for p in fp.Pads():
            b = p.GetBoundingBox()
            xs += [b.GetLeft(), b.GetRight()]; ys += [b.GetTop(), b.GetBottom()]
    T = pcbnew.ToMM
    box = (T(min(xs)), T(min(ys)), T(max(xs)), T(max(ys)))
    pads = {}
    for p in fp.Pads():
        pads.setdefault(p.GetNumber(), []).append((T(p.GetPosition().x), T(p.GetPosition().y)))
    holes = []
    for p in fp.Pads():
        a = p.GetAttribute()
        if (a == pcbnew.PAD_ATTRIB_PTH and p.GetDrillSize().x > pcbnew.FromMM(0.5)) or a == pcbnew.PAD_ATTRIB_NPTH:
            b = p.GetBoundingBox()
            holes.append((T(b.GetLeft()), T(b.GetTop()), T(b.GetRight()), T(b.GetBottom())))
    return box, pads, tuple(holes)

if __name__ == "__main__":
    proj = sys.argv[1]
    for fpid, rot, side, pins in [
        ("Connector_PinSocket_2.54mm:PinSocket_2x20_P2.54mm_Vertical", 90, "B", ["1", "2", "3", "40"]),
        ("Connector_PinSocket_2.54mm:PinSocket_2x20_P2.54mm_Vertical", 270, "B", ["1", "2", "3", "40"]),
        ("Connector_PCBEdge:BUS_PCI_Express_Mini", 90, "F", ["1", "2", "51", "52", "MP"]),
        ("LTE:USB_C_Receptacle_Neltron_5077CR-16-SMC2", 0, "F", ["A1", "B1", "S1", "A6"]),
        ("LTE:nanoSIM_SameSky_NSIM-12-A", 0, "F", ["1", "C1", "CD", "7"]),
        ("Connector_JST:JST_VH_B2P-VH_1x02_P3.96mm_Vertical", 0, "F", ["1", "2"]),
        ("Connector_JST:JST_GH_BM08B-GHS-TBT_1x08-1MP_P1.25mm_Vertical", 0, "F", ["1", "8", "MP"]),
        ("Inductor_SMD:L_Vishay_IHLP-4040", 0, "F", ["1", "2"]),
        ("Package_SO:Texas_HSOP-8-1EP_3.9x4.9mm_P1.27mm_ThermalVias", 0, "F", ["1", "8", "9"]),
    ]:
        try:
            box, pads, holes = geom(proj, fpid, rot, side); th = len(holes)
        except Exception as e:
            print(fpid, "ERR", e); continue
        print(fpid.split(":")[1], rot, side, "box", tuple(round(v, 2) for v in box), "th", th,
              {k: [tuple(round(c, 2) for c in p) for p in pads[k]][:3] for k in pins if k in pads}, "padnames", sorted(pads)[:12])
