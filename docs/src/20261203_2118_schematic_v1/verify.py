"""Compare the netlist KiCad extracts from the schematic with the intended one."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, find, first
out = sys.argv[1]
tree = parse(open(os.path.join(out, "lte-module.net"), encoding="utf-8").read())
got = {}
for net in find(first(tree, "nets"), "net"):
    name = str(first(net, "name")[1]).split("/")[-1]
    for node in find(net, "node"):
        got.setdefault(name, set()).add((str(first(node, "ref")[1]), str(first(node, "pin")[1])))
want = {}
for line in open(os.path.join(out, "intended_nets.txt"), encoding="utf-8"):
    name, pins = line.rstrip("\n").split(": ")
    want[name] = {tuple(p.rsplit(".", 1)) for p in pins.split()}
comps = find(first(tree, "components"), "comp")
bad = 0
for n in sorted(set(want) | set(got)):
    if n.startswith("unconnected-"):
        continue
    if want.get(n, set()) != got.get(n, set()):
        bad += 1
        print("MISMATCH", n, "missing:", sorted(want.get(n, set()) - got.get(n, set())), "extra:", sorted(got.get(n, set()) - want.get(n, set())))
unc = sorted(n for n in got if n.startswith("unconnected-"))
print(f"components {len(comps)}  nets intended {len(want)}  nets extracted {len([n for n in got if not n.startswith('unconnected-')])}  mismatches {bad}  no-connect pins {len(unc)}")
