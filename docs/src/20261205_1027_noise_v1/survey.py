import sys, math, collections
import pcbnew
B = pcbnew.LoadBoard(sys.argv[1])
OX, OY = 100.0, 60.0
mm = pcbnew.ToMM
def P(p): return (mm(p.x) - OX, mm(p.y) - OY)
CARD = (7.1, 13.25, 58.0, 43.25)    # card footprint on the board (x0,y0,x1,y1), from socket centre and card size
def inr(p, r): return r[0] <= p[0] <= r[2] and r[1] <= p[1] <= r[3]
L = {B.GetLayerID(n): n for n in ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")}
# nets of interest
nets = collections.Counter()
under = collections.defaultdict(float)
tot = collections.defaultdict(float)
for t in B.GetTracks():
    if t.GetClass() == "PCB_VIA":
        continue
    a, b = P(t.GetStart()), P(t.GetEnd())
    ln = math.dist(a, b)
    n = t.GetNetname(); lay = L.get(t.GetLayer(), "?")
    tot[(n, lay)] += ln
    # length inside card rect (sampled)
    k = max(1, int(ln / 0.1))
    inside = sum(inr((a[0] + (b[0] - a[0]) * (i + .5) / k, a[1] + (b[1] - a[1]) * (i + .5) / k), CARD) for i in range(k)) / k * ln
    if inside > 0:
        under[(lay, n)] += inside
vias = [v for v in B.GetTracks() if v.GetClass() == "PCB_VIA"]
print("vias total", len(vias), "GND", sum(v.GetNetname() == "GND" for v in vias))
cv = [v for v in vias if inr(P(v.GetPosition()), CARD)]
print("vias under card", len(cv), "of which GND", sum(v.GetNetname() == "GND" for v in cv), "card area mm2", (CARD[2]-CARD[0])*(CARD[3]-CARD[1]))
bylay = collections.defaultdict(float)
for (lay, n), v in under.items():
    bylay[lay] += v
print("track length under card by layer", {k: round(v, 1) for k, v in bylay.items()})
for (lay, n), v in sorted(under.items(), key=lambda x: -x[1])[:40]:
    print(f"  {lay:6s} {n:28s} {v:6.1f} mm")
# pads of footprints under the card (front)
for fp in B.GetFootprints():
    p = P(fp.GetPosition())
    if inr(p, CARD):
        print("footprint under card:", fp.GetReference(), fp.GetValue(), "bottom" if fp.IsFlipped() else "top", [round(c, 1) for c in p])
# zones
for z in B.Zones():
    for lid in z.GetLayerSet().Seq():
        if lid not in L: continue
        ps = z.GetFilledPolysList(lid)
        area = 0
        try:
            area = ps.Area() / 1e12
        except Exception:
            pass
        print("zone", z.GetNetname(), L[lid], "outlines", ps.OutlineCount(), f"area {area:.0f} mm2", "islands mode", z.GetIslandRemovalMode())
