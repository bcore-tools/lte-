"""Hand-made placement of the power stage (option B, 65 x 78.5 mm) and its copper areas.

Result (module level):
  PLACE   {ref: (x, y, rot, side)}        parts fixed by hand
  ZONES   [dict(net, layer, rect | pts, prio)]   copper areas (filled by KiCad)
  VIAS    [(net, x, y)]                    vias placed by hand (0.6 / 0.3 mm)
  KEEP    [(side, x0, y0, x1, y1)]         areas the automatic placement must leave free
Coordinates: origin = top-left corner of the board seen from the top, x right, y down, mm.
"""
from padlib import pads_of, origin_for, find_rot, PINNET, COMPS

PLACE, ZONES, VIAS, KEEP = {}, [], [], []
W, H = 65.0, 85.5
DYA = 8.7                     # buck A (back side) sits this much lower than in the 78.5 mm trial: clear of the MCU above it


def place(ref, x, y, rot, side="F"):
    PLACE[ref] = (round(x, 3), round(y, 3), rot, side)


def put(ref, pad, px, py, cond, side="F"):
    """place `ref` so that the centre of `pad` is at (px, py); the rotation is the first one that fulfils cond"""
    rot = find_rot(ref, side, cond)
    x, y = origin_for(ref, pad, px, py, rot, side)
    place(ref, x, y, rot, side)


def centre(ref, x, y, cond, side="F"):
    place(ref, x, y, find_rot(ref, side, cond), side)


def pd(spec):
    ref, num = spec.split(".")
    x, y, rot, side = PLACE[ref]
    return pads_of(ref, x, y, rot, side)[num]


def pc(spec):
    p = pd(spec)[0]
    return p[0], p[1]


def bbox(*specs, grow=0.0):
    bs = [b for s in specs for b in pd(s)]
    return (min(b[2] for b in bs) - grow, min(b[3] for b in bs) - grow, max(b[4] for b in bs) + grow, max(b[5] for b in bs) + grow)


def zone(net, layer, rect, prio=10, keep=True):
    x0, y0, x1, y1 = rect
    ZONES.append(dict(net=net, layer=layer, rect=(round(x0, 3), round(y0, 3), round(x1, 3), round(y1, 3)), prio=prio + len(ZONES)))
    if keep and layer in ("F.Cu", "B.Cu"):
        KEEP.append((layer[0], x0, y0, x1, y1))


def poly(net, layer, pts, prio=5):
    ZONES.append(dict(net=net, layer=layer, pts=[(round(x, 3), round(y, 3)) for x, y in pts], prio=prio))


def via(net, x, y):
    VIAS.append((net, round(x, 3), round(y, 3)))
    for s in "FB":
        KEEP.append((s, x - 0.45, y - 0.45, x + 0.45, y + 0.45))


def vias(net, xs, ys):
    for x in xs:
        for y in ys:
            via(net, x, y)


def net(spec):
    ref, num = spec.split(".")
    return PINNET[(ref, num)]


def buck(U, X, Y, side, sx, chf, cin, cboot, cvcc, L, Ly, lay):
    """Place a buck converter cell.  sx = +1: input capacitors to the right of the IC (seen from the top), -1: to the left.
    Returns the pad positions that the caller needs."""
    centre(U, X, Y, lambda p: (p["1"][0] > 0) == (sx > 0), side)
    p1, p2, p7, p8, p6 = pc(U + ".1"), pc(U + ".2"), pc(U + ".7"), pc(U + ".8"), pc(U + ".6")
    ym = (p1[1] + p2[1]) / 2
    up = 1 if p1[1] > ym else -1                    # GND pin is below (+1) or above (-1) the VIN pin
    vert_gnd = lambda p: abs(p["2"][0]) < 0.01 and (p["2"][1] > 0) == (up > 0)
    x = p1[0] + sx * 1.90
    centre(chf, x, ym, vert_gnd, side)
    x += sx * 2.6
    for i, c in enumerate(cin):
        centre(c, x, ym, vert_gnd, side)
        x += sx * 3.4
    vin, gnd = net(U + ".2"), "GND"
    zone(vin, lay, bbox(U + ".2", chf + ".1"))                     # two areas: pin 3 (EN) next to the VIN pin stays free
    zone(vin, lay, bbox(chf + ".1", *[c + ".1" for c in cin]))
    zone(gnd, lay, bbox(U + ".1", chf + ".2", *[c + ".2" for c in cin]))
    # switch node side
    yb = (p7[1] + p8[1]) / 2
    upb = 1 if p8[1] > yb else -1
    xb = p8[0] - sx * 1.90
    centre(cboot, xb, yb, lambda p: abs(p["2"][0]) < 0.01 and (p["2"][1] > 0) == (upb > 0), side)
    yv = yb - upb * 3.05
    centre(cvcc, xb, yv, lambda p: abs(p["1"][0]) < 0.01 and (p["1"][1] > 0) == (upb > 0), side)
    lp = pads_of(L, 0, 0, 0, side)["1"][0]
    half = (lp[4] - lp[2]) / 2
    put(L, "1", xb - sx * (0.475 + 0.85 + half), Ly, lambda p: (p["1"][0] > 0) == (sx > 0) and abs(p["1"][1]) < 0.01, side)
    sw = bbox(U + ".8", cboot + ".2")
    l1 = bbox(L + ".1")
    zone(net(U + ".8"), lay, (min(sw[0], l1[0]), sw[1], max(sw[2], l1[2]), sw[3]))
    e = bbox(U + ".9", grow=0.35)
    KEEP.append(("B" if side == "F" else "F", e[0], e[1], e[2], e[3]))
    return dict(ym=ym, up=up, yb=yb, upb=upb)


# =================================================================================== buck B (5.2 V / 4 A), top side
b = buck("U2", 39.7, 50.5, "F", +1, "C5", ["C3", "C4"], "C7", "C6", "L1", 50.2, "F.Cu")
# input: VIN_P comes through In2; vias above the input capacitors, GND vias below
r = bbox("C3.1", "C4.1")
zone("VIN_P", "F.Cu", (r[0] - 0.9, r[1] - 2.4, r[2], r[1] + 0.2))
vias("VIN_P", [45.5, 46.7, 47.9, 49.1, 50.3, 51.2], [r[1] - 1.9, r[1] - 0.95])
r = bbox("C5.2", "C3.2", "C4.2")
zone("GND", "F.Cu", (r[0], r[3] - 0.2, r[2], r[3] + 1.25))
vias("GND", [44.4, 46.6, 48.8, 51.0], [r[3] + 0.75])           # wide gaps: the VIN_P area of In2 passes between them
# output capacitors: 2 x 2, pad 1 (+5V2) towards the coil
lx = bbox("L1.2")
horiz_p1_right = lambda p: p["1"][0] > 0 and abs(p["1"][1]) < 0.01
for ref, cx, cy in (("C8", 18.7, 47.0), ("C9", 18.7, 53.4), ("C10", 13.9, 47.0), ("C11", 13.9, 53.4)):
    centre(ref, cx, cy, horiz_p1_right)
a = bbox("L1.2", "C8.1", "C9.1")
zone("+5V2", "F.Cu", a)
c2 = bbox("C10.1", "C11.1")
zone("+5V2", "F.Cu", c2)
for ref in ("C8", "C10"):                                # GND vias above the upper capacitors
    g = bbox(ref + ".2")
    zone("GND", "F.Cu", (g[0] - 0.05, g[1] - 1.25, g[2] + 0.05, g[1] + 0.2))
    vias("GND", [(g[0] + g[2]) / 2 - 0.31, (g[0] + g[2]) / 2 + 0.31], [g[1] - 0.75])
for ref in ("C9", "C11"):                                # ... and below the lower ones
    g = bbox(ref + ".2")
    zone("GND", "F.Cu", (g[0] - 0.05, g[3] - 0.2, g[2] + 0.05, g[3] + 1.25))
    vias("GND", [(g[0] + g[2]) / 2 - 0.31, (g[0] + g[2]) / 2 + 0.31], [g[3] + 0.75])

# =================================================================================== eFuse U3 and the +5V output
centre("U3", 9.6, 50.2, lambda p: abs(p["5"][1] - p["6"][1]) > 0.3)       # IN / OUT strips horizontal
i5, o6 = bbox("U3.5"), bbox("U3.6")
ycor = (48.85, 51.55)                                                      # corridor between the capacitor rows
zone("+5V2", "F.Cu", (i5[2] - 0.25, ycor[0], a[0] + 0.1, ycor[1]))
centre("C13", 8.3, 46.6, lambda p: p["1"][0] < 0 and abs(p["1"][1]) < 0.01)
c13 = bbox("C13.1")
zone("+5V", "F.Cu", (6.7, ycor[0], o6[0] + 0.25, ycor[1]))
zone("+5V", "F.Cu", (5.0, c13[1], 8.0, 49.9))
vias("+5V", [5.5, 6.4, 7.3], [48.75, 49.6])
vias("+5V", [7.2], [50.5, 51.2])                                           # also feeds D4 on the back
g = bbox("C13.2")
zone("GND", "F.Cu", (g[0] - 0.05, g[1] - 1.25, g[2] + 0.05, g[1] + 0.2))
vias("GND", [(g[0] + g[2]) / 2 - 0.31, (g[0] + g[2]) / 2 + 0.31], [g[1] - 0.75])

# =================================================================================== 12 V input (top side, bottom-left corner)
PLACE["J7"] = (3.6, 72.2, 0, "F")
centre("F1", 4.5, 62.5, lambda p: abs(p["1"][0]) < 0.01 and p["1"][1] > 0)   # pad 1 (VIN_RAW) towards J7
centre("Q1", 10.7, 60.5, lambda p: p["1"][0] > 0)                             # source pins to the right
zone(net("F1.1"), "F.Cu", bbox("J7.1", "F1.1"))
zone(net("F1.2"), "F.Cu", bbox("F1.2", "Q1.5", "Q1.6", "Q1.7", "Q1.8"))
centre("D2", 19.2, 61.0, lambda p: p["1"][0] < 0 and abs(p["1"][1]) < 0.01)
centre("C1", 18.0, 66.9, lambda p: p["1"][0] < 0 and abs(p["1"][1]) < 0.01)
s = bbox("Q1.1", "Q1.2", "Q1.3")
d2 = bbox("D2.1")
c1 = bbox("C1.1")
zone("VIN_P", "F.Cu", (s[0], s[1], d2[2], s[3]))
zone("VIN_P", "F.Cu", (c1[0], s[3] - 0.1, c1[2], c1[3]))
vias("VIN_P", [14.7, 15.6, 16.5], [63.5, 64.4, 65.3])
for spec in ("D2.2", "C1.2"):
    g = bbox(spec)
    zone("GND", "F.Cu", (g[2] - 0.2, g[1], g[2] + 1.25, g[3]))
    vias("GND", [g[2] + 0.75], [(g[1] + g[3]) / 2 - 0.4, (g[1] + g[3]) / 2 + 0.4])

# =================================================================================== buck A (3.37 V / 3 A), back side
centre("D4", 11.0, 52.6, lambda p: p["2"][0] < 0 and abs(p["2"][1]) < 0.01, "B")     # anode (+5V) to the left
zone("+5V", "B.Cu", (6.8, 50.1, bbox("D4.2")[2], bbox("D4.2")[3]))
centre("D3", 18.0, 58.2, lambda p: p["2"][0] < 0 and abs(p["2"][1]) < 0.01, "B")     # anode (VIN_P) to the left
d3a = bbox("D3.2")
zone("VIN_P", "B.Cu", (14.3, d3a[1], d3a[2], 65.75))
a2 = buck("U1", 30.4, 64.5 + DYA, "B", -1, "C18", ["C16", "C17"], "C20", "C19", "L2", 65.0 + DYA, "B.Cu")
va = bbox("C16.1", "C17.1")
d3k, d4k = bbox("D3.1"), bbox("D4.1")
zone("VA_IN", "B.Cu", (d3k[0], d3k[1], d3k[2], va[3]))                      # from D3 down to the input capacitors
zone("VA_IN", "B.Cu", (d4k[0], d4k[1], d3k[2], d4k[3]))                     # from D4 across to D3
zone("VA_IN", "B.Cu", (d3k[0], d4k[1], d3k[2], d3k[1] + 0.2))
r = bbox("C18.2", "C16.2", "C17.2")
yg = r[3] + 0.75 if a2["up"] > 0 else r[1] - 0.75
zone("GND", "B.Cu", (r[0], min(r[1], yg - 0.5), r[2], max(r[3], yg + 0.5)))
vias("GND", [19.2, 20.6, 22.0, 23.4, 24.8, 26.0], [yg])
# output capacitors: one column right of the coil, pad 1 (+3V3) towards the coil
ys = [60.9 + DYA, 63.3 + DYA, 65.7 + DYA, 68.1 + DYA]
for ref, cy in zip(("C21", "C22", "C23", "C24"), ys):
    centre(ref, 47.3, cy, lambda p: p["1"][0] < 0 and abs(p["1"][1]) < 0.01, "B")
o = bbox("L2.2", "C21.1", "C22.1", "C23.1", "C24.1")
zone("+3V3", "B.Cu", o)
vias("+3V3", [44.5], [v + DYA for v in (61.8, 63.0, 64.2, 65.4, 66.6, 67.8)])
g = bbox("C21.2", "C22.2", "C23.2", "C24.2")
zone("GND", "B.Cu", (g[0], g[1], g[2] + 1.3, g[3]))
vias("GND", [g[2] + 0.8], ys)

KEEP.append(("F", 18.0, 59.4 + DYA, 51.0, 69.4 + DYA))      # nothing on the top side above buck A: parts there could not get vias
# =================================================================================== modem supply switch U4 (top side)
PLACE["C27"] = (58.0, 47.2, 0, "F")
PLACE["C28"] = (58.5, 9.45, 0, "F")
PLACE["J1"] = (58.0, 28.25, 90, "F")
centre("U4", 54.9, 51.3, lambda p: p["8"][1] < 0 and p["1"][1] > 0)         # outputs up (towards C27), inputs down
m = bbox("U4.7", "U4.8", "C27.1")
KEEP.append(("F", *m))                                    # placement as before
u = bbox("U4.7", "U4.8")
zone("+3V3_MDM", "F.Cu", (u[0], bbox("C27.1")[3] - 0.1, u[2], u[3]), keep=False)   # only above pins 7/8: pin 6 (CT) must get out upwards
j2 = bbox("J1.2")
zone("+3V3_MDM", "F.Cu", (j2[0], j2[1], bbox("C27.1")[2], bbox("C27.1")[1] + 0.2))
i = bbox("U4.1", "U4.2")
zone("+3V3", "F.Cu", (i[0] - 0.9, i[1], i[2], i[3] + 2.3))             # not towards pin 3 (ON), which must get out downwards
vias("+3V3", [i[0] - 0.45, i[0] + 0.4], [i[3] + 0.8, i[3] + 1.7])
vias("+3V3_MDM", [53.3], [42.0, 43.0, 44.0, 45.0])
g = bbox("C27.2")
zone("GND", "F.Cu", (g[0], g[1] - 1.25, g[2], g[1] + 0.2))
vias("GND", [g[0] + 0.4, g[0] + 1.1, g[0] + 1.8], [g[1] - 0.75])
c28 = bbox("C28.1")
j52 = bbox("J1.52")
zone("+3V3_MDM", "F.Cu", (min(c28[0], j52[0]), c28[1], c28[2], j52[3]))
vias("+3V3_MDM", [53.3], [11.0, 12.0, 13.0, 14.0])
g = bbox("C28.2")
zone("GND", "F.Cu", (g[0], g[3] - 0.2, g[2], g[3] + 1.25))
vias("GND", [g[0] + 0.4, g[0] + 1.1, g[0] + 1.8], [g[3] + 0.75])

# =================================================================================== inner layers
poly("GND", "In1.Cu", [(0.4, 0.4), (W - 0.4, 0.4), (W - 0.4, H - 0.4), (0.4, H - 0.4)], prio=0)
poly("+5V", "In2.Cu", [(6.9, 1.3), (12.3, 1.3), (12.3, 9.5), (8.2, 9.5), (8.2, 51.8), (6.6, 51.8), (6.6, 49.9), (1.0, 49.9), (1.0, 8.5), (6.9, 8.5)])
poly("VIN_P", "In2.Cu", [(13.9, 52.5), (44.6, 52.5), (44.6, 46.5), (52.1, 46.5), (52.1, 56.9), (17.3, 56.9), (17.3, 66.0), (13.9, 66.0)])
poly("+3V3", "In2.Cu", [(17.9, 57.5), (52.7, 57.5), (52.7, 49.2), (58.3, 49.2), (58.3, 61.1), (64.4, 61.1), (64.4, H - 0.6), (17.9, H - 0.6)])
poly("+3V3_MDM", "In2.Cu", [(52.7, 6.5), (64.4, 6.5), (64.4, 48.6), (52.7, 48.6)])
poly("GND", "In2.Cu", [(0.4, 0.4), (W - 0.4, 0.4), (W - 0.4, H - 0.4), (0.4, H - 0.4)], prio=0)

if __name__ == "__main__":
    for r_, v in sorted(PLACE.items()):
        print(r_, v)
    print(len(ZONES), "zones", len(VIAS), "vias", len(KEEP), "keep-outs")
    for spec in ("U2.1", "U2.2", "U2.8", "U1.1", "U1.2", "U1.8", "L1.1", "L1.2", "L2.1", "L2.2", "U3.5", "U3.6", "U4.1", "U4.8", "J1.2", "J1.52",
                 "J1.39", "J1.41", "Q1.1", "Q1.4", "Q1.5", "F1.1", "D3.1", "D3.2", "D4.1", "D4.2", "C13.1"):
        print(spec, net(spec), tuple(round(v, 2) for v in bbox(spec)))
    j1 = pads_of("J1", *PLACE["J1"])
    print("J1 other pads:", {k: [tuple(round(c, 2) for c in p[:2]) + (p[7],) for p in v] for k, v in j1.items() if not k.isdigit()})
