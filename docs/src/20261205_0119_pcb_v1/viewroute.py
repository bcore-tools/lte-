"""Picture of a routing result: pads, hand-made copper areas, tracks, vias, pads that could not be connected.
usage: python3 viewroute.py board.json route.json out.png x0 y0 x1 y1 [px per mm]"""
import sys, json
from PIL import Image, ImageDraw
b = json.load(open(sys.argv[1])); r = json.load(open(sys.argv[2]))
x0, y0, x1, y1 = map(float, sys.argv[4:8]); S = float(sys.argv[8]) if len(sys.argv) > 8 else 40
im = Image.new("RGB", (int((x1 - x0) * S), int((y1 - y0) * S)), "white")
d = ImageDraw.Draw(im, "RGBA")
X = lambda x: (x - x0) * S
Y = lambda y: (y - y0) * S
COL = {"F": (220, 40, 40), "B": (40, 80, 220), "I": (230, 150, 0)}
for z in b["zones"]:
    if z["layer"] in ("F.Cu", "B.Cu"):
        xs = [p[0] for p in z["pts"]]; ys = [p[1] for p in z["pts"]]
        d.rectangle([X(min(xs)), Y(min(ys)), X(max(xs)), Y(max(ys))], fill=COL[z["layer"][0]] + (50,))
for k in b.get("keep", []):
    d.rectangle([X(k["box"][0]), Y(k["box"][1]), X(k["box"][2]), Y(k["box"][3])], outline=(0, 0, 0, 120))
for p in b["pads"]:
    bx = p["box"]
    if p["kind"] == "npth":
        d.ellipse([X(bx[0]), Y(bx[1]), X(bx[2]), Y(bx[3])], outline=(0, 0, 0, 255)); continue
    c = (120, 120, 120, 200) if p["lay"] == "FB" else COL[p["lay"]] + (110,)
    d.rectangle([X(bx[0]), Y(bx[1]), X(bx[2]), Y(bx[3])], fill=c)
for t in r["tracks"]:
    d.line([X(t["a"][0]), Y(t["a"][1]), X(t["b"][0]), Y(t["b"][1])], fill=COL[t["layer"]] + (255,), width=max(int(t["w"] * S), 1))
for v in b["vias"] + r["vias"]:
    d.ellipse([X(v["c"][0] - 0.3), Y(v["c"][1] - 0.3), X(v["c"][0] + 0.3), Y(v["c"][1] + 0.3)], fill=(0, 130, 0, 255))
for f in r["failed"]:
    if f.get("at"):
        x, y = f["at"]
        d.ellipse([X(x - 0.35), Y(y - 0.35), X(x + 0.35), Y(y + 0.35)], outline=(255, 0, 255, 255), width=3)
for c in r.get("conflict_points", []):
    d.rectangle([X(c[1]) - 3, Y(c[2]) - 3, X(c[1]) + 3, Y(c[2]) + 3], fill=(255, 200, 0, 255), outline=(0, 0, 0, 255))
im.save(sys.argv[3])
print(im.size)
