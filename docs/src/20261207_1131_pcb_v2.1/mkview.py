"""silk (black) over mask openings (pink) and the board edge (grey), for checking the silkscreen by eye.
usage: python3 mkview.py board.kicad_pcb outdir"""
import sys, subprocess, os
from PIL import Image
import numpy as np
pcb, od = sys.argv[1:3]
os.makedirs(od, exist_ok=True)
for s in ("F", "B"):
    imgs = {}
    for name, lay in (("silk", f"{s}.Silkscreen"), ("mask", f"{s}.Mask"), ("edge", "Edge.Cuts")):
        pdf = f"{od}/{s}_{name}.pdf"
        cmd = ["kicad-cli", "pcb", "export", "pdf", "--mode-single", "--black-and-white", "--layers", lay, "-o", pdf, pcb]
        if s == "B":
            cmd.insert(4, "-m")
        subprocess.run(cmd, check=True, capture_output=True)
        subprocess.run(["pdftoppm", "-r", "400", "-png", "-singlefile", pdf, f"{od}/{s}_{name}"], check=True)
        imgs[name] = np.array(Image.open(f"{od}/{s}_{name}.png").convert("L")) < 128
    e = imgs["edge"]; ys, xs = np.where(e)
    y0, y1, x0, x1 = ys.min() - 4, ys.max() + 5, xs.min() - 4, xs.max() + 5
    out = np.full((y1 - y0, x1 - x0, 3), 255, np.uint8)
    out[imgs["mask"][y0:y1, x0:x1]] = (255, 190, 220)
    out[e[y0:y1, x0:x1]] = (140, 140, 140)
    out[imgs["silk"][y0:y1, x0:x1]] = (0, 0, 0)
    Image.fromarray(out).save(f"{od}/view_{s}.png")
    h = out.shape[0]
    Image.fromarray(out[: h // 2 + 40]).save(f"{od}/view_{s}_top.png")
    Image.fromarray(out[h // 2 - 40:]).save(f"{od}/view_{s}_bot.png")
    print(s, out.shape)
