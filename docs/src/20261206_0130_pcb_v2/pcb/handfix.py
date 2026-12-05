"""Hand change of a few routed track pieces (written down, so the change can be read and re-done).
usage: python3 handfix.py <route in.json> <route out.json> <edits.json>
edits.json: [{"net": ..., "layer": "F"|"B"|"I", "remove": [[ax, ay, bx, by], ...], "add": [[x, y], [x, y], ...], "w": 0.15,
              "remove_vias": [[x, y], ...], "add_vias": [[x, y], ...]}, ...]
  remove:      track pieces of that net and layer whose two ends match (either direction, 0.001 mm)
  add:         a polyline of new pieces (may be empty)
  remove_vias: routed vias of that net at these centres
  add_vias:    new vias of that net (diameter 0.45, hole 0.25 mm as the router's)
The result has its conflict lists emptied: KiCad's DRC (final.sh, 03/05) is the check of the new copper."""
import sys, json
r = json.load(open(sys.argv[1])); E = json.load(open(sys.argv[3]))
same = lambda p, q: abs(p[0] - q[0]) < 1e-3 and abs(p[1] - q[1]) < 1e-3
for e in E:
    for ax, ay, bx, by in e["remove"]:
        hit = [t for t in r["tracks"] if t["net"] == e["net"] and t["layer"] == e["layer"] and
               ((same(t["a"], (ax, ay)) and same(t["b"], (bx, by))) or (same(t["b"], (ax, ay)) and same(t["a"], (bx, by))))]
        assert len(hit) == 1, (e["net"], ax, ay, bx, by, len(hit))
        r["tracks"].remove(hit[0])
    for x, y in e.get("remove_vias", []):
        hit = [v for v in r["vias"] if v["net"] == e["net"] and same(v["c"], (x, y))]
        assert len(hit) == 1, (e["net"], x, y, len(hit))
        r["vias"].remove(hit[0])
    for x, y in e.get("add_vias", []):
        r["vias"].append(dict(net=e["net"], c=[x, y], d=0.45, drill=0.25))
    pts = e["add"]
    for a, b in zip(pts, pts[1:]):
        r["tracks"].append(dict(net=e["net"], layer=e["layer"], a=list(a), b=list(b), w=e["w"]))
    print("net", e["net"], e["layer"], "removed", len(e["remove"]), "added", max(len(pts) - 1, 0), "vias removed", len(e.get("remove_vias", [])), "added", len(e.get("add_vias", [])))
r["conflict_nets"], r["conflict_points"] = [], []
json.dump(r, open(sys.argv[2], "w"))
print("written", sys.argv[2])
