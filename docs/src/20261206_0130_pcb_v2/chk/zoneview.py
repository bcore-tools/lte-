"""Picture of the filled zones of one copper layer, one colour per net, with the tracks and vias of that layer.
usage: python3 zoneview.py board.kicad_pcb LAYER out.png [px per mm]"""
import sys
import pcbnew
from PIL import Image, ImageDraw
B = pcbnew.LoadBoard(sys.argv[1]); lname = sys.argv[2]; out = sys.argv[3]; S = float(sys.argv[4]) if len(sys.argv) > 4 else 12
OX, OY, W, H = 100.0, 60.0, 65.0, 85.5
mm = pcbnew.ToMM
lid = B.GetLayerID(lname)
im = Image.new("RGB", (int(W * S), int(H * S)), "white"); d = ImageDraw.Draw(im, "RGBA")
COL = {"GND": (150, 150, 150), "+3V3": (230, 120, 0), "+3V3_MDM": (200, 0, 200), "VIN_L": (220, 30, 30), "+5V": (30, 120, 220),
       "VIN_P": (120, 60, 0), "VA_IN": (0, 160, 0)}
for z in B.Zones():
    if not z.IsOnLayer(lid): continue
    poly = z.GetFilledPolysList(lid)
    c = COL.get(z.GetNetname(), (0, 0, 0))
    for i in range(poly.OutlineCount()):
        o = poly.Outline(i)
        d.polygon([((mm(o.CPoint(k).x) - OX) * S, (mm(o.CPoint(k).y) - OY) * S) for k in range(o.PointCount())], fill=c + (160,))
        for h in range(poly.HoleCount(i)):
            hh = poly.Hole(i, h)
            d.polygon([((mm(hh.CPoint(k).x) - OX) * S, (mm(hh.CPoint(k).y) - OY) * S) for k in range(hh.PointCount())], fill=(255, 255, 255, 255))
for t in B.GetTracks():
    if t.GetClass() == "PCB_VIA":
        p = t.GetPosition(); r = mm(t.GetWidth(lid)) / 2 if hasattr(t, "GetWidth") else 0.225
        d.ellipse([(mm(p.x) - OX - r) * S, (mm(p.y) - OY - r) * S, (mm(p.x) - OX + r) * S, (mm(p.y) - OY + r) * S], outline=(0, 100, 0, 255))
    elif t.GetLayer() == lid:
        a, b = t.GetStart(), t.GetEnd()
        d.line([((mm(a.x) - OX) * S, (mm(a.y) - OY) * S), ((mm(b.x) - OX) * S, (mm(b.y) - OY) * S)], fill=(0, 0, 0, 255), width=max(1, int(mm(t.GetWidth()) * S)))
im.save(out); print(out, im.size)
