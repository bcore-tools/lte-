"""Pin positions of a part in grid units relative to its position.
usage: python3 pins.py <ref> [rotation] [mirror x|y]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lte_design as L
from wired import xf, U
ref = sys.argv[1]
rot = int(sys.argv[2]) if len(sys.argv) > 2 else 0
mir = sys.argv[3] if len(sys.argv) > 3 else None
p = L.d.refs[ref]
x0, y0, x1, y1 = p.sym.bbox
cs = [xf(rot, mir, x0, y0), xf(rot, mir, x1, y1)]
print(ref, p.value, p.sym.lib_id, "body x %.1f..%.1f  y %.1f..%.1f (grid units)" % (
    min(c[0] for c in cs) / U, max(c[0] for c in cs) / U, min(c[1] for c in cs) / U, max(c[1] for c in cs) / U))
for q in sorted(p.sym.pins, key=lambda q: (len(q["num"]), q["num"])):
    ox, oy = xf(rot, mir, q["x"], q["y"])
    print(f"  {q['num']:>4} {q['name']:<14} ({ox / U:+.0f}, {oy / U:+.0f})  net {p.pinnet.get(q['num'], 'NC')}")
