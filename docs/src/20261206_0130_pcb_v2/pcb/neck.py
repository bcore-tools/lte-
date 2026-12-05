"""Narrowest place of a supply area between two points (after KiCad filled the zones).
The filled copper of the net on the layer is drawn on a 0.05 mm grid; for a width t the copper is shrunk by t/2 (exact
Euclidean distance to the copper edge) and it is checked whether the two points are still joined.  The largest such t is
the width of the narrowest neck on the best way; the place is where the two sides come closest just above that width.
(v2a shrank in square/cross steps, which reads diagonal gaps about 0.1 mm too narrow, and gave no place.)
usage: python3 neck.py board.kicad_pcb NET LAYER x0,y0 x1,y1      (board coordinates in mm, origin = board corner)"""
import sys
import numpy as np
import pcbnew
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree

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


dist = ndimage.distance_transform_edt(m0) * G         # mm from each copper cell to the nearest cell without copper


def sides(t):
    """labels of the copper left after shrinking by t/2, and the pieces that hold the two points"""
    m = dist >= t / 2
    lab, _ = ndimage.label(m)
    def near(p):                                          # the point may sit in a via hole: nearest copper within 2 mm
        x, y = int(p[0] / G), int(p[1] / G)
        ys, xs = np.nonzero(m[max(y - 40, 0):y + 41, max(x - 40, 0):x + 41])
        if not len(xs):
            return 0
        k = np.argmin((xs + max(x - 40, 0) - x) ** 2 + (ys + max(y - 40, 0) - y) ** 2)
        return lab[ys[k] + max(y - 40, 0), xs[k] + max(x - 40, 0)]
    return lab, near(a), near(b)


def joined(t):
    lab, ca, cb = sides(t)
    return bool(ca) and ca == cb


print("copper area of", net, "on", layer, f"{m0.sum() * G * G:.0f} mm2")
if not joined(0.0):
    print("the two points are not joined at all")
    sys.exit()
lo, hi = 0.0, 6.0
while hi - lo > 0.02:
    t = (lo + hi) / 2
    if joined(t):
        lo = t
    else:
        hi = t
lab, ca, cb = sides(hi)
where = ""
if ca and cb:
    ya, xa = np.nonzero(lab == ca); yb, xb = np.nonzero(lab == cb)
    d, k = cKDTree(np.c_[xb, yb]).query(np.c_[xa, ya]); i = int(np.argmin(d))
    where = f" near board ({(xa[i] + xb[k[i]]) / 2 * G:.1f}, {(ya[i] + yb[k[i]]) / 2 * G:.1f})"
print(f"narrowest neck on the best way between {a} and {b}: about {lo:.2f} mm{where} (exact shrink on a 0.05 mm grid)")
