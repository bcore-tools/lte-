"""Narrowest place of a supply area between two points (after KiCad filled the zones).
The filled copper of the net on the layer is drawn on a 0.05 mm grid; for a width t the copper is shrunk by t/2 and it is
checked whether the two points are still joined.  The largest such t is the width of the narrowest neck on the best way.
usage: python3 neck.py board.kicad_pcb NET LAYER x0,y0 x1,y1      (board coordinates in mm, origin = board corner)"""
import sys
import numpy as np
import pcbnew
from PIL import Image, ImageDraw

G = 0.05
OX, OY = 100.0, 60.0
pcb, net, layer = sys.argv[1], sys.argv[2], sys.argv[3]
a = [float(v) for v in sys.argv[4].split(",")]
b = [float(v) for v in sys.argv[5].split(",")]
board = pcbnew.LoadBoard(pcb)
lid = board.GetLayerID(layer)
W, H = 66.0, 87.0
NX, NY = int(W / G), int(H / G)
img = Image.new("L", (NX, NY), 0)
dr = ImageDraw.Draw(img)


def pts(chain):
    return [((pcbnew.ToMM(chain.CPoint(i).x) - OX) / G, (pcbnew.ToMM(chain.CPoint(i).y) - OY) / G) for i in range(chain.PointCount())]


for z in board.Zones():
    if z.GetNetname() != net or not z.IsOnLayer(lid):
        continue
    ps = z.GetFilledPolysList(lid)
    for k in range(ps.OutlineCount()):
        dr.polygon(pts(ps.Outline(k)), fill=1)
        for h in range(ps.HoleCount(k)):
            dr.polygon(pts(ps.Hole(k, h)), fill=0)
m0 = np.array(img, bool)


def erode(m, r):
    m = m.copy()
    for i in range(r):
        n = m.copy()
        n[1:, :] &= m[:-1, :]; n[:-1, :] &= m[1:, :]; n[:, 1:] &= m[:, :-1]; n[:, :-1] &= m[:, 1:]
        if i % 2:                                          # alternate square / cross: close to a disc
            n[1:, 1:] &= m[:-1, :-1]; n[:-1, :-1] &= m[1:, 1:]; n[1:, :-1] &= m[:-1, 1:]; n[:-1, 1:] &= m[1:, :-1]
        m = n
    return m


def joined(t):
    m = erode(m0, int(round(t / 2 / G)))
    ax, ay, bx, by = int(a[0] / G), int(a[1] / G), int(b[0] / G), int(b[1] / G)
    # the two points may sit in holes of vias: take the nearest copper cell left after shrinking
    def near(x, y):
        ys, xs = np.nonzero(m[max(y - 40, 0):y + 41, max(x - 40, 0):x + 41])
        if not len(xs):
            return None
        k = np.argmin((xs + max(x - 40, 0) - x) ** 2 + (ys + max(y - 40, 0) - y) ** 2)
        return int(xs[k] + max(x - 40, 0)), int(ys[k] + max(y - 40, 0))
    pa, pb = near(ax, ay), near(bx, by)
    if pa is None or pb is None:
        return False
    reach = np.zeros_like(m)
    reach[pa[1], pa[0]] = True
    while True:                                            # grow inside the copper until nothing changes
        n = reach.copy()
        n[1:, :] |= reach[:-1, :]; n[:-1, :] |= reach[1:, :]; n[:, 1:] |= reach[:, :-1]; n[:, :-1] |= reach[:, 1:]
        n &= m
        if n[pb[1], pb[0]]:
            return True
        if (n == reach).all():
            return False
        reach = n


print("copper area of", net, "on", layer, f"{m0.sum() * G * G:.0f} mm2")
lo, hi = 0.0, 4.0
if not joined(0.0):
    print("the two points are not joined at all")
    sys.exit()
while hi - lo > 0.1:
    t = (lo + hi) / 2
    if joined(t):
        lo = t
    else:
        hi = t
print(f"narrowest neck on the best way between {a} and {b}: about {lo:.1f} mm (copper shrunk in 0.05 mm steps)")
