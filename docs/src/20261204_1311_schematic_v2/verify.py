"""Compare the netlist KiCad extracts from the schematic with the intended one (by pin sets)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, find, first
out = sys.argv[1]
tree = parse(open(os.path.join(out, "lte-module.net"), encoding="utf-8").read())
got = {}
for net in find(first(tree, "nets"), "net"):
    name = str(first(net, "name")[1])
    for node in find(net, "node"):
        got.setdefault(name, set()).add((str(first(node, "ref")[1]), str(first(node, "pin")[1])))
want = {}
for line in open(os.path.join(out, "intended_nets.txt"), encoding="utf-8"):
    name, pins = line.rstrip("\n").split(": ")
    want[name] = {tuple(p.rsplit(".", 1)) for p in pins.split()}
comps = find(first(tree, "components"), "comp")
gotsets = {frozenset(v): k for k, v in got.items() if not k.startswith("unconnected-")}
bad = 0
named = 0
for n in sorted(want):
    fs = frozenset(want[n])
    if fs in gotsets:
        if gotsets[fs].split("/")[-1] == n:
            named += 1
        continue
    bad += 1
    hit = sorted({k for k, v in got.items() if v & want[n]})
    print("MISMATCH", n, "intended:", sorted(want[n]), "KiCad nets touching these pins:",
          {k: sorted(got[k]) for k in hit})
wantsets = {frozenset(v) for v in want.values()}
for fs, k in gotsets.items():
    if fs not in wantsets:
        bad += 1
        print("EXTRA NET in KiCad", k, sorted(fs))
unc = sorted(n for n in got if n.startswith("unconnected-"))
print(f"components {len(comps)}  nets intended {len(want)}  nets extracted {len(gotsets)}  mismatches {bad}  "
      f"nets carrying the intended name {named}  no-connect pins {len(unc)}")
sys.exit(1 if bad else 0)
