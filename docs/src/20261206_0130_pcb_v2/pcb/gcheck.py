"""Continuity check from the manufacturing data only (independent of KiCad's own connectivity).

usage: python3 gcheck.py <gerber dir> <board .kicad_pcb> <intended_nets.txt> [dpi] [allowed short pairs "NETA=NETB,..."]
(method: see gload.py)
"""
import sys, os, collections
os.environ["G_DIR"], os.environ["G_PCB"] = sys.argv[1], sys.argv[2]
os.environ["G_DPI"] = sys.argv[4] if len(sys.argv) > 4 else "1270"
netf = sys.argv[3]
ALLOW = set()
if len(sys.argv) > 5 and sys.argv[5]:
    for pr in sys.argv[5].split(","):
        a, b = pr.split("=")
        ALLOW.add(frozenset((a, b)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gload import *
# ------------------------------------------------------------------ compare with the intended nets
nets = {}
for line in open(netf):
    if ":" not in line:
        continue
    n, rest = line.split(":", 1)
    nets[n.strip()] = rest.split()
opens, owner, nopad, bare = [], collections.defaultdict(set), [], []
for n, nodes in nets.items():
    groups = collections.defaultdict(list)
    for nd in nodes:
        if nd not in pads:
            nopad.append((n, nd)); continue
        ids = pad_ids(nd)
        if not ids:
            bare.append((n, nd)); continue
        for i in ids:
            owner[i].add(n)
        groups[min(ids)].append(nd)
    if len(groups) > 1 and len(nodes) > 1:
        opens.append((n, list(groups.values())))
shorts = []
for i, ns in owner.items():
    if len(ns) > 1:
        ns = sorted(ns)
        if len(ns) == 2 and frozenset(ns) in ALLOW:
            continue
        shorts.append(ns)
print(f"layers {[n for n, _ in LAYERS]}, bitmap {W} x {H} px at {PX * 1000:.0f} um, plated holes {nh}, pads {len(pads)}, nets {len(nets)}")
print(f"OPEN nets: {len(opens)}")
for n, g in opens[:40]:
    print("  ", n, " | ".join(" ".join(x) for x in g))
print(f"SHORTS: {len(shorts)}")
for s in shorts[:40]:
    print("  ", " + ".join(s))
print(f"pads of the netlist not found on the board: {len(nopad)} {nopad[:10]}")
print(f"pads with no copper under their centre in the Gerbers: {len(bare)} {bare[:10]}")
