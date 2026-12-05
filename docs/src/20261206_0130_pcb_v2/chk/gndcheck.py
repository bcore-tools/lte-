"""GND pour pieces on F/B: how many GND vias / through-hole GND pads tie each piece to In1, and how far pour copper is from the nearest tie."""
import sys, math
import numpy as np
import pcbnew
from PIL import Image, ImageDraw
B = pcbnew.LoadBoard(sys.argv[1])
OX, OY, G = 100.0, 60.0, 0.1
W, H = 65.0, 85.5
NX, NY = int(W / G) + 1, int(H / G) + 1
mm = pcbnew.ToMM
ties = []      # (x, y) of GND vias and GND through-hole pads (connect all layers)
reach = {}     # tie index -> radius (mm) within which the pour must touch a through-hole pad (its spokes reach the pad copper)
for v in B.GetTracks():
    if v.GetClass() == "PCB_VIA" and v.GetNetname() == "GND":
        p = v.GetPosition(); ties.append((mm(p.x) - OX, mm(p.y) - OY))
        reach[len(ties) - 1] = mm(v.GetWidth(pcbnew.F_Cu)) / 2 + G         # the fill may leave a hole at the drill; touching the via copper is enough
for fp in B.GetFootprints():
    for pad in fp.Pads():
        if pad.GetNetname() == "GND" and pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            p = pad.GetPosition(); ties.append((mm(p.x) - OX, mm(p.y) - OY))
            reach[len(ties) - 1] = max(mm(pad.GetSize().x), mm(pad.GetSize().y)) / 2 + G    # thermal-relief pads sit in a hole of the fill
ties = np.array(ties)
print("GND ties (vias + PTH pads):", len(ties))
yy, xx = np.mgrid[0:NY, 0:NX]
px, py = xx * G, yy * G
dist = np.full((NY, NX), 1e9)
for x, y in ties:
    dist = np.minimum(dist, np.hypot(px - x, py - y))
for lname in ("F.Cu", "B.Cu"):
    lid = B.GetLayerID(lname)
    img = Image.new("L", (NX, NY), 0); dr = ImageDraw.Draw(img)
    pieces = []
    for z in B.Zones():
        if z.GetNetname() != "GND" or not z.IsOnLayer(lid):
            continue
        ps = z.GetFilledPolysList(lid)
        for k in range(ps.OutlineCount()):
            o = ps.Outline(k)
            pts = [((mm(o.CPoint(i).x) - OX) / G, (mm(o.CPoint(i).y) - OY) / G) for i in range(o.PointCount())]
            one = Image.new("L", (NX, NY), 0); d1 = ImageDraw.Draw(one)
            d1.polygon(pts, fill=1)
            for h in range(ps.HoleCount(k)):
                hh = ps.Hole(k, h)
                d1.polygon([((mm(hh.CPoint(i).x) - OX) / G, (mm(hh.CPoint(i).y) - OY) / G) for i in range(hh.PointCount())], fill=0)
            m = np.array(one, bool)
            dr.polygon(pts, fill=1)
            def touch(i, x, y):
                r = int(np.ceil(reach.get(i, 0) / G)); cx, cy = int(x / G), int(y / G)
                if not (0 <= cy < NY and 0 <= cx < NX): return False
                if r == 0: return bool(m[cy, cx])
                yy0, xx0 = np.mgrid[max(cy - r, 0):min(cy + r + 1, NY), max(cx - r, 0):min(cx + r + 1, NX)]
                return bool((m[yy0, xx0] & ((yy0 - cy) ** 2 + (xx0 - cx) ** 2 <= r * r)).any())
            n_ties = sum(1 for i, (x, y) in enumerate(ties) if touch(i, x, y))
            ys, xs = np.nonzero(m)
            if len(xs):
                pieces.append((m.sum() * G * G, n_ties, xs.mean() * G, ys.mean() * G, (xs.max() - xs.min()) * G, (ys.max() - ys.min()) * G))
    pieces.sort(key=lambda p: -p[0])
    print(f"\n{lname}: {len(pieces)} GND pieces, total {sum(p[0] for p in pieces):.0f} mm2")
    weak = [p for p in pieces if p[1] <= 1 and p[0] >= 5]
    print(f"  pieces >= 5 mm2 tied by <= 1 via/pad: {len(weak)}")
    for p in weak[:25]:
        print(f"    area {p[0]:6.1f} mm2  ties {p[1]}  centre ({p[2]:.1f},{p[3]:.1f})  size {p[4]:.1f} x {p[5]:.1f} mm")
    # copper far from any tie
    full = np.zeros((NY, NX), bool)
    for z in B.Zones():
        if z.GetNetname() != "GND" or not z.IsOnLayer(lid): continue
    m = np.array(img, bool)
    for lim in (3, 5, 8, 12):
        print(f"  pour area farther than {lim} mm from a GND via/pad: {(m & (dist > lim)).sum() * G * G:.0f} mm2 ({(m & (dist > lim)).mean() / max(m.mean(),1e-9) * 100:.0f}%)")
# edge stitching
edge = [t for t in ties if min(t[0], t[1], W - t[0], H - t[1]) < 2.0]
print("\nGND ties within 2 mm of the board edge:", len(edge), " board perimeter ~", round(2 * (W + H)), "mm")
CARD = (7.1, 13.25, 58.0, 43.25)
print("GND ties under card:", sum(1 for x, y in ties if CARD[0] <= x <= CARD[2] and CARD[1] <= y <= CARD[3]))
