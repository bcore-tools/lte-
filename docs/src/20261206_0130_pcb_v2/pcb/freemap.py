"""free room map for placement: courtyards of fit json + keepouts of planB, per side
usage: python3 freemap.py fit.json out.png x0 y0 x1 y1 [exclude refs comma]"""
import sys, json, os
os.environ.setdefault("V3PLANE", "0")
sys.path.insert(0, ".")
import planB
from PIL import Image, ImageDraw, ImageFont
f = json.load(open(sys.argv[1]))
x0, y0, x1, y1 = map(float, sys.argv[3:7])
ex = set(sys.argv[7].split(",")) if len(sys.argv) > 7 else set()
S = 30
W, H = int((x1 - x0) * S), int((y1 - y0) * S)
im = Image.new("RGB", (2 * W + 20, H), "white")
d = ImageDraw.Draw(im, "RGBA")
for si, side in enumerate("FB"):
    ox = si * (W + 20)
    X = lambda x: ox + (x - x0) * S
    Y = lambda y: (y - y0) * S
    for k in planB.KEEPOUT:
        if k[0] == side and not (k[3] < x0 or k[1] > x1 or k[4] < y0 or k[2] > y1):
            k = (k[0], max(k[1], x0), max(k[2], y0), min(k[3], x1), min(k[4], y1))
            d.rectangle([X(k[1]), Y(k[2]), X(k[3]), Y(k[4])], fill=(0, 0, 0, 40))
    for r, bx in f["box"].items():
        if r in ex or bx[2] < x0 or bx[0] > x1 or bx[3] < y0 or bx[1] > y1:
            continue
        bx = [max(bx[0], x0), max(bx[1], y0), min(bx[2], x1), min(bx[3], y1), bx[4]]
        if bx[4] == side or (r.startswith(("J4", "J5", "J6", "J7", "J11", "J12", "H")) and True):
            c = (220, 40, 40, 120) if bx[4] == side else (120, 120, 120, 60)
            d.rectangle([X(bx[0]), Y(bx[1]), X(bx[2]), Y(bx[3])], fill=c, outline=(0, 0, 0, 160))
            if bx[4] == side:
                d.text((X((bx[0] + bx[2]) / 2) - 8, Y((bx[1] + bx[3]) / 2) - 5), r, fill=(0, 0, 0, 255))
    for gx in range(int(x0), int(x1) + 1):
        d.line([X(gx), 0, X(gx), H], fill=(0, 0, 255, 40 if gx % 5 else 110))
    for gy in range(int(y0), int(y1) + 1):
        d.line([X(x0), Y(gy), X(x1), Y(gy)], fill=(0, 0, 255, 40 if gy % 5 else 110))
    d.text((ox + 4, 4), side, fill=(0, 0, 0, 255))
im.save(sys.argv[2]); print(im.size)
