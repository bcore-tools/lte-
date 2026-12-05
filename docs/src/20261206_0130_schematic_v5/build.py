"""Build the wired schematic: python3 build.py <output directory>

Each sheet is drawn by draw_<sheet>.py (function draw(c)).  A sheet without such a file
is written in label style (every pin gets a stub and a net name).
"""
import sys, os, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lte_design as L
from wired import Canvas, netcheck, write, U

POWER = {"GND", "+3V3", "+5V", "+5V2", "+3V3_MDM", "VIN_P", "VIN_L", "VA_IN", "+1V1", "+3V3_PI"}

def build(out, only=None):
    d = L.d
    cans = []
    for sh in d.sheets:
        c = Canvas(d, sh, POWER)
        mod = None
        if only is None or sh.name in only:
            try:
                mod = importlib.import_module("draw_" + sh.name)
            except ModuleNotFoundError:
                mod = None
        if mod:
            mod.draw(c)
        else:
            for p in sh.parts:
                c.place(p.ref, round(p.x / U), round(p.y / U), p.rot)
            for t in sh.texts:
                c.txt.append((t[0], t[1] / U, t[2] / U, t[3], t[4]))
        auto = c.finish()
        if mod:
            print(f"{sh.name}: {len(sh.parts)} parts, parked {c.parked}, auto-labelled pins {auto}")
        cans.append(c)
    probs = netcheck(d, cans)
    for p in probs:
        print("PROBLEM", p)
    print("drawing check:", "OK" if not probs else f"{len(probs)} problems")
    write(d, cans, out)
    L.write_tables(out)
    return probs

if __name__ == "__main__":
    # optional second argument: comma separated sheet names to draw (the others stay in label style)
    sys.exit(1 if build(sys.argv[1], sys.argv[2].split(",") if len(sys.argv) > 2 else None) else 0)
