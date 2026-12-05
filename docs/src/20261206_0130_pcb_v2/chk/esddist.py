"""distance from each ESD protection part to the connector it protects: for every net they share, the centre-to-centre
distance of the closest ESD pad / connector pad pair (mm).
usage: python3 esddist.py board.json"""
import sys, json, math, collections
b = json.load(open(sys.argv[1]))
PAIRS = [("U10", "J4"), ("U11", "J5"), ("U12", "J6"), ("D21", "J2"), ("D22", "J3"), ("D23", "J8"), ("D24", "J8")]
by = collections.defaultdict(list)
for p in b["pads"]:
    by[p["ref"]].append(p)
for e, j in PAIRS:
    rows = []
    for pe in by[e]:
        if not pe["net"] or pe["net"] == "GND" or pe["net"].startswith("unconnected"):
            continue
        pj = [q for q in by[j] if q["net"] == pe["net"]]
        if not pj:
            rows.append((pe["net"], pe["num"], None))
            continue
        d, q = min((math.hypot(pe["c"][0] - q["c"][0], pe["c"][1] - q["c"][1]), q) for q in pj)
        rows.append((pe["net"], pe["num"], (round(d, 2), q["num"], pe["lay"], q["lay"])))
    for r in rows:
        print(f"{e} -> {j}: {r[0]} ({e}.{r[1]})", "not on " + j if r[2] is None else f"{r[2][0]} mm to {j}.{r[2][1]} (layers {r[2][2]}/{r[2][3]})")
