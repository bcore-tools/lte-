"""Figure of the sheet current on the In2 supply planes (maps written by irdrop.py with MAP=...).
usage: python3 jmapfig.py <res dir> <out.png>
Map pixels: 4 px per 0.1 mm cell; pixel (0, 0) is board (-0.5, -0.5) mm (the Gerber window starts 0.5 mm outside the outline)."""
import sys, os
from PIL import Image, ImageDraw, ImageFont

R, OUT = sys.argv[1:3]
K = 40.0                                   # px per mm in the maps
FONT = "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"
f1, f2 = ImageFont.truetype(FONT, 26), ImageFont.truetype(FONT, 20)
fa = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 19)   # IPA Gothic draws no visible "_" at this size


def label(d, xy, txt, fill="black"):
    """Japanese text in IPA Gothic, but "_" in DejaVu Sans"""
    x, y = xy
    for i, part in enumerate(txt.split("_")):
        if i:
            d.text((x, y + 1), "_", font=fa, fill=fill); x += fa.getlength("_")
        d.text((x, y), part, font=f2, fill=fill); x += f2.getlength(part)
PANELS = [("jmap_vin_l_In2.png", (24.0, 48.5, 53.0, 68.5), "VIN_L（12V）：L3 → 降圧 B（U2）、最大 3.4 A"),
          ("jmap_mdm_In2.png", (43.0, 36.0, 65.3, 63.5), "+3V3_MDM（モデム）：R93・R94 → ソケット、2.0 A")]
SC = 0.5                                   # 20 px per mm in the figure
tiles = []
for fn, (x0, y0, x1, y1), title in PANELS:
    im = Image.open(os.path.join(R, fn)).convert("RGB")
    c = im.crop((int((x0 + 0.5) * K), int((y0 + 0.5) * K), int((x1 + 0.5) * K), int((y1 + 0.5) * K)))
    c = c.resize((int(c.width * SC), int(c.height * SC)), Image.LANCZOS)
    tiles.append((c, title, (x0, y0, x1, y1)))
W = max(sum(t[0].width for t in tiles) + 40 * (len(tiles) + 1), 1240)
H = max(t[0].height for t in tiles) + 262
fig = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(fig)
d.text((40, 16), "内層 2 の電源の面に流れる電流（1 mm 幅あたり。銅の厚さ 0.035 mm、製造データから計算）", font=f1, fill="black")
x = 40
for c, title, (x0, y0, x1, y1) in tiles:
    fig.paste(c, (x, 70))
    d.rectangle([x - 1, 69, x + c.width, 70 + c.height], outline="black")
    label(d, (x, 76 + c.height), title)
    d.text((x, 108 + c.height), f"範囲 x {x0:g}〜{x1:g} mm、y {y0:g}〜{y1:g} mm", font=f2, fill="#444444")
    x += c.width + 40
# colour scale (same mapping as irdrop.py)
def col(t):
    r = 255 if t < .5 else int(255 - (t - .5) * 2 * 255)
    g = 255 if t < .25 else (int(255 - (t - .25) * 4 * 55) if t < .5 else int(max(0, 200 - (t - .5) * 4 * 200)))
    b = int(255 - t * 4 * 255) if t < .25 else 0
    return (r, g, b)
y = H - 92; x0 = 40
for i in range(400):
    d.line([(x0 + i, y), (x0 + i, y + 18)], fill=col(i / 399))
d.rectangle([x0 - 1, y - 1, x0 + 400, y + 19], outline="black")
for v in (0, 2, 4, 6, 8):
    d.text((x0 + v / 8 * 400 - 6, y + 22), str(v), font=f2, fill="black")
d.text((x0 + 420, y), "A/mm（8 以上は黒）", font=f2, fill="black")
d.text((x0, y + 52), "灰色＝そのネットの銅がない所（穴、ほかのネットのビアのまわりのすき間）。座標は基板の左上が原点", font=f2, fill="black")
fig.save(OUT)
print("written", OUT, fig.size)
