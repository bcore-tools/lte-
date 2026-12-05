"""pads of a board region with labels (ref, and pin for small parts), F red / B blue / through grey; In2 zones outlined
usage: python3 viewpads.py board.json out.png x0 y0 x1 y1 [px per mm]"""
import sys, json, collections
from PIL import Image, ImageDraw, ImageFont
b = json.load(open(sys.argv[1]))
x0, y0, x1, y1 = map(float, sys.argv[3:7]); S = float(sys.argv[7]) if len(sys.argv) > 7 else 40
im = Image.new("RGB", (int((x1 - x0) * S), int((y1 - y0) * S)), "white")
d = ImageDraw.Draw(im, "RGBA")
X = lambda x: (x - x0) * S
Y = lambda y: (y - y0) * S
f = ImageFont.load_default()
COL = {"F": (220, 40, 40), "B": (40, 80, 220)}
for z in b["zones"]:
    if z["layer"] == "In2.Cu" and z.get("net") not in (None, "GND"):
        d.polygon([(X(p[0]), Y(p[1])) for p in z["pts"]], outline=(230, 150, 0, 255))
for k in b.get("keep", []):
    d.rectangle([X(k["box"][0]), Y(k["box"][1]), X(k["box"][2]), Y(k["box"][3])], outline=(0, 0, 0, 90))
cen = collections.defaultdict(list)
for p in b["pads"]:
    bx = p["box"]
    if p["kind"] == "npth":
        d.ellipse([X(bx[0]), Y(bx[1]), X(bx[2]), Y(bx[3])], outline=(0, 0, 0, 255)); continue
    c = (120, 120, 120, 160) if p["lay"] == "FB" else COL[p["lay"]] + (90,)
    d.rectangle([X(bx[0]), Y(bx[1]), X(bx[2]), Y(bx[3])], fill=c, outline=c[:3] + (255,))
    cen[(p["ref"], p["lay"])].append(p["c"])
for v in b["vias"]:
    d.ellipse([X(v["c"][0] - 0.225), Y(v["c"][1] - 0.225), X(v["c"][0] + 0.225), Y(v["c"][1] + 0.225)], fill=(0, 130, 0, 255))
for (ref, lay), pts in cen.items():
    cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts)
    if x0 <= cx <= x1 and y0 <= cy <= y1:
        d.text((X(cx) - 8, Y(cy) - 5), ref, fill=(0, 0, 0, 255) if lay != "B" else (0, 0, 120, 255), font=f)
im.save(sys.argv[2]); print(im.size)
