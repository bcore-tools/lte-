"""Noise-related checks of a routed board (v1: noise/antenna document chapter 4; v2: board v2 document).
usage: python3 checks.py board.kicad_pcb"""
import sys, math, re, collections
import pcbnew
B = pcbnew.LoadBoard(sys.argv[1])
mm = pcbnew.ToMM
def P(p): return (mm(p.x) - 100.0, mm(p.y) - 60.0)
fps = {f.GetReference(): f for f in B.GetFootprints()}
# 1. modem supply capacitors -> socket VCC pins (J1 2, 39, 41, 52)
vcc = {p.GetNumber(): P(p.GetPosition()) for p in fps["J1"].Pads() if p.GetNumber() in ("2", "39", "41", "52")}
print("1. +3V3_MDM capacitors, distance to the nearest socket VCC pin")
for f in fps.values():
    if not f.GetReference().startswith("C"): continue
    pads = [P(p.GetPosition()) for p in f.Pads() if p.GetNetname() == "+3V3_MDM"]
    if not pads: continue
    d, k = min((math.dist(pads[0], v), k) for k, v in vcc.items())
    print(f"   {f.GetReference():4s} {f.GetValue():6s} {'B' if f.IsFlipped() else 'F'}  pin {k:2s} {d:5.1f} mm")
# 2. lengths / vias of crystal and USB nets, and how much of each pair runs side by side
segs = collections.defaultdict(list); vias = collections.Counter()
for t in B.GetTracks():
    if t.GetClass() == "PCB_VIA": vias[t.GetNetname()] += 1
    else: segs[t.GetNetname()].append((t.GetLayer(), P(t.GetStart()), P(t.GetEnd())))
def length(n): return sum(math.dist(a, b) for _, a, b in segs[n])
print("2. crystal nets")
for n in segs:
    if re.search(r"XIN|XOUT|C51-Pad1", n): print(f"   {n:24s} {length(n):5.1f} mm, vias {vias[n]}")
def dseg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; l2 = dx * dx + dy * dy
    s = 0 if l2 == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.hypot(a[0] + s * dx - p[0], a[1] + s * dy - p[1])
print("3. USB pairs: share of the D+ length within 0.6 mm (centre to centre) of D- on the same layer")
for n in sorted(segs):
    if "USB" not in n.upper() or not re.search(r"DP", n): continue
    m = n.replace("DP", "DM")
    if m not in segs: continue
    tot = near = 0.0
    for lay, a, b in segs[n]:
        L = math.dist(a, b); k = max(1, int(L / 0.1))
        for i in range(k):
            q = (a[0] + (b[0] - a[0]) * (i + .5) / k, a[1] + (b[1] - a[1]) * (i + .5) / k)
            d = min([dseg(q, c, e) for l2, c, e in segs[m] if l2 == lay] or [99])
            tot += L / k; near += L / k if d < 0.6 else 0
    print(f"   {n:24s} {tot:5.1f} mm, side by side {near / tot * 100:3.0f}%, vias {vias[n]}")
# 4. buck input loops: VIN pin -> nearest VIN/GND capacitor -> PGND pin
print("4. buck input capacitor loops (VIN pin -> cap -> PGND pin)")
PINS = {"U1": ("2", "1"), "U2": ("12", "13") if fps["U2"].GetValue().startswith("LMR514") else ("2", "1")}   # (VIN pin, PGND pin)
for ref in ("U1", "U2"):
    pins = {p.GetNumber(): (p.GetNetname(), P(p.GetPosition())) for p in fps[ref].Pads()}
    vin, vp, gp = pins[PINS[ref][0]][0], pins[PINS[ref][0]][1], pins[PINS[ref][1]][1]
    best = []
    for f in fps.values():
        ns = {p.GetNetname(): P(p.GetPosition()) for p in f.Pads()}
        if f.GetReference().startswith("C") and vin in ns and "GND" in ns:
            best.append((math.dist(ns[vin], vp) + math.dist(ns["GND"], gp), f.GetReference(), f.GetValue()))
    for d, r, v in sorted(best)[:3]:
        print(f"   {ref}: {r:4s} {v:6s} {d:5.1f} mm")
# 5. distance from the card's antenna connectors (Quectel fig. 20) to noise sources
ants = {"MAIN": (9.155, 34.90), "GNSS": (9.155, 28.51), "DIV": (9.155, 22.12)}
print("5. nearest antenna connector (estimated positions) to each part's courtyard")
for ref in ("L1", "U2", "U1", "L2", "L3", "U9", "Y1", "U14", "U6", "U7", "J7", "J4", "J5", "J6"):
    if ref not in fps: continue
    f = fps[ref]; bb = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd).BBox()
    x0, y0, x1, y1 = mm(bb.GetLeft()) - 100, mm(bb.GetTop()) - 60, mm(bb.GetRight()) - 100, mm(bb.GetBottom()) - 60
    d, k = min((math.hypot(max(x0 - ax, 0, ax - x1), max(y0 - ay, 0, ay - y1)), k) for k, (ax, ay) in ants.items())
    print(f"   {ref:4s} {'B' if f.IsFlipped() else 'F'} {d:5.1f} mm ({k})")
