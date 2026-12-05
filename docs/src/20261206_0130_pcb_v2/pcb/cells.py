"""Board v2: hand-made placement of the power stage, the modem supply decoupling and the crystal, and their copper areas.

Result (module level):
  PLACE   {ref: (x, y, rot, side)}        parts fixed by hand
  ZONES   [dict(net, layer, rect | pts, prio)]   copper areas (filled by KiCad)
  VIAS    [(net, x, y)]                    vias placed by hand (0.6 / 0.3 mm)
  KEEP    [(side, x0, y0, x1, y1)]         areas the automatic placement must leave free
Coordinates: origin = top-left corner of the board seen from the top, x right, y down, mm.
"""
import os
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



def cbox(ref):
    """courtyard of a placed part"""
    from padlib import local
    x, y, rot, side = PLACE[ref]
    b = local(COMPS[ref]["fp"], rot, side)[1]
    return (x + b[0], y + b[1], x + b[2], y + b[3])


horiz = lambda pad, right: (lambda p: (p[pad][0] > 0) == right and abs(p[pad][1]) < 0.01)
vert = lambda pad, below: (lambda p: (p[pad][1] > 0) == below and abs(p[pad][0]) < 0.01)

# =================================================================================== buck B (LMR51450, 5.2 V / 4 A), top side
# Row under the card (y 44.6 .. 56.5), pushed to the right end of the row: away from the antenna end of the card
# (MAIN terminal at about (9.2, 34.9)).  Order from the right: input capacitors, IC, coil, output capacitors, eFuse.
# Arrangement of TI's layout example (LMR51450 data sheet SLUSEP7, 9.5.2): C_IN-HF across the VIN pins and the exposed pad
# (extended upwards), C_IN next to it, C_BOOT beside the SW pins; here the coil sits left of the SW pins (row height).
UX, UY = 43.0, 50.4
place("U2", UX, UY, 0)                                        # pins 1-3 (SW) upper left, 10-12 (VIN) upper right
centre("C5", 43.61, 47.8, horiz("1", True))                   # C_IN-HF: pad 1 (VIN) above pin 12, pad 2 (GND) above the pad
centre("C3", 47.4, 48.1, vert("2", False))                    # C_IN: GND pad on top, VIN pad below
centre("C4", 50.65, 48.1, vert("2", False))
zone("GND", "F.Cu", (42.35, 44.95, 43.65, 51.65))            # exposed pad extended upwards to C5
zone("GND", "F.Cu", (42.35, 44.95, 52.2, 47.1))              # C5 / C3 / C4 ground
vias("GND", [42.95], [45.4, 46.3])
vias("GND", [44.6, 45.6, 49.0, 51.6], [45.4])
zone("VIN_L", "F.Cu", (43.95, 47.3, 45.25, 50.4))            # VIN pins and C5
zone("VIN_L", "F.Cu", (45.25, 48.95, 52.2, 52.3))            # to C3 / C4 and the vias into In2
vias("VIN_L", [46.3, 47.5, 48.7, 49.9, 51.1], [51.1, 51.9])
put("L1", "1", 37.41, UY - 0.75, horiz("1", True))   # coil left of the SW pins, pad 1 (SW) towards the IC
centre("C7", 40.25, 50.7, vert("2", False))                   # C_BOOT: pad 2 (SW) up in the SW copper, pad 1 (BOOT) down
l1 = bbox("L1.1")
zone(net("U2.1"), "F.Cu", (l1[2] - 1.7, 49.0, 41.95, 50.35))  # SW copper, as small as possible
zone(net("U2.4"), "F.Cu", (39.78, 50.6, 41.92, 50.8), keep=False)      # BOOT: pin 4 to C7 pad 1, under the SW copper
zone(net("U2.4"), "F.Cu", (39.78, 50.6, 40.72, 51.93), keep=False)
e = bbox("U2.13", grow=0.35)
KEEP.append(("B", e[0], e[1], e[2], e[3]))
# output capacitors: 2 x 2, pad 1 (+5V2) to the right (towards the coil); corridor between the rows towards the eFuse
xl = cbox("L1")[0]
for ref, cx, cy in (("C8", xl - 2.43, 47.0), ("C9", xl - 2.43, 53.4), ("C10", xl - 7.23, 47.0), ("C11", xl - 7.23, 53.4)):
    centre(ref, cx, cy, horiz("1", True))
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

# =================================================================================== eFuse U3 and the +5V output (as in v1)
centre("U3", 9.6, 50.2, lambda p: abs(p["5"][1] - p["6"][1]) > 0.3)       # IN / OUT strips horizontal
i5, o6 = bbox("U3.5"), bbox("U3.6")
ycor = (48.85, 51.55)                                                      # corridor between the capacitor rows
zone("+5V2", "F.Cu", (i5[2] - 0.25, ycor[0], a[0] + 0.1, ycor[1]))
centre("C13", 8.3, 46.6, horiz("1", False))
c13 = bbox("C13.1")
zone("+5V", "F.Cu", (6.7, ycor[0], o6[0] + 0.25, ycor[1]))
zone("+5V", "F.Cu", (5.0, c13[1], 8.0, 49.9))
vias("+5V", [5.5, 6.4, 7.3], [48.75, 49.6])
vias("+5V", [7.2], [50.5, 51.2])                                           # also feeds D4 on the back
g = bbox("C13.2")
zone("GND", "F.Cu", (g[0] - 0.05, g[1] - 1.25, g[2] + 0.05, g[1] + 0.2))
vias("GND", [(g[0] + g[2]) / 2 - 0.31, (g[0] + g[2]) / 2 + 0.31], [g[1] - 0.75])

# =================================================================================== 12 V input and its filter (top side, bottom left)
PLACE["J7"] = (3.6, 72.2, 0, "F")
centre("F1", 4.5, 62.0, vert("1", True))                       # pad 1 (VIN_RAW) towards J7
centre("Q1", 10.6, 60.3, lambda p: p["1"][0] > 0)             # source pins to the right, drain pad towards F1
centre("L3", 25.9, 60.5, horiz("1", False))                   # filter coil: pad 1 (VIN_P) left, pad 2 (VIN_L) right
centre("D2", 16.94, 60.4, vert("1", True))                    # TVS between Q1 and L3: cathode (VIN_P) down
centre("C1", 15.6, 69.6, horiz("1", False))                   # 47 uF: pad 1 (VIN_P) left
centre("C67", 28.7, 71.25, vert("1", False))                  # 220 uF (filter damping): pad 1 (VIN_L) up
zone(net("F1.1"), "F.Cu", bbox("J7.1", "F1.1"))
zone(net("F1.2"), "F.Cu", bbox("F1.2", "Q1.5", "Q1.6", "Q1.7", "Q1.8"))
s = bbox("Q1.1", "Q1.2", "Q1.3")
d2 = bbox("D2.1"); l3a = bbox("L3.1"); c1 = bbox("C1.1")
zone("VIN_P", "F.Cu", (s[0], s[1], s[2] + 0.9, s[3]))
zone("VIN_P", "F.Cu", (s[0], 60.0, l3a[2], max(d2[3], s[3])))
zone("VIN_P", "F.Cu", (s[0], s[3] - 0.1, s[0] + 2.0, c1[3]))
for spec in ("D2.2",):
    g = bbox(spec)
    zone("GND", "F.Cu", (g[0], g[1] - 1.25, g[2], g[1] + 0.2))
    vias("GND", [g[0] + 0.5, g[2] - 0.5], [g[1] - 0.75])
g = bbox("C1.2")
zone("GND", "F.Cu", (g[2] - 0.2, g[1], g[2] + 1.25, g[3]))
vias("GND", [g[2] + 0.75], [(g[1] + g[3]) / 2 - 0.4, (g[1] + g[3]) / 2 + 0.4])
l3b = bbox("L3.2"); c67 = bbox("C67.1")
zone("VIN_L", "F.Cu", (l3b[0], l3b[1], l3b[2], 67.0))
zone("VIN_L", "F.Cu", (c67[0], 63.4, l3b[2], c67[3]))
vias("VIN_L", [29.4, 30.4, 31.4], [64.4, 65.4, 66.4])         # into In2 (VIN_L) and to D3 on the back
g = bbox("C67.2")
zone("GND", "F.Cu", (g[0], g[3] - 0.2, g[2], g[3] + 1.25))
vias("GND", [g[0] + 0.4, (g[0] + g[2]) / 2, g[2] - 0.4], [g[3] + 0.75])

# =================================================================================== buck A (3.37 V / 3 A), back side (as in v1)
centre("D4", 11.0, 52.6, horiz("2", False), "B")            # anode (+5V) to the left
zone("+5V", "B.Cu", (6.8, 50.1, bbox("D4.2")[2], bbox("D4.2")[3]))
centre("D3", 26.4, 65.4, horiz("2", True), "B")             # anode (VIN_L) to the right, under the VIN_L vias
d3a = bbox("D3.2")
zone("VIN_L", "B.Cu", (d3a[0], 63.9, 31.9, 66.9))
a2 = buck("U1", 30.4, 64.5 + DYA, "B", -1, "C18", ["C16", "C17"], "C20", "C19", "L2", 65.0 + DYA, "B.Cu")
va = bbox("C16.1")
d3k, d4k = bbox("D3.1"), bbox("D4.1")
zone("VA_IN", "B.Cu", (d3k[0], d4k[1], d3k[2], va[3]))      # D4 level down through the D3 cathode to the input capacitors
zone("VA_IN", "B.Cu", (d4k[0], d4k[1], d3k[2], d4k[3]))     # from the D4 cathode across
r = bbox("C18.2", "C16.2", "C17.2")
yg = r[3] + 0.75 if a2["up"] > 0 else r[1] - 0.75
zone("GND", "B.Cu", (r[0], min(r[1], yg - 0.5), r[2], max(r[3], yg + 0.5)))
vias("GND", [19.2, 22.0, 24.8], [yg])                        # not under C67's ground pad on the top side; 2.8 mm pitch so that
                                                             # USB pairs (0.30 mm) can pass between them on the top side
ys = [60.9 + DYA, 63.3 + DYA, 65.7 + DYA, 68.1 + DYA]
for ref, cy in zip(("C21", "C22", "C23", "C24"), ys):
    centre(ref, 47.3, cy, horiz("1", False), "B")
o = bbox("L2.2", "C21.1", "C22.1", "C23.1", "C24.1")
zone("+3V3", "B.Cu", o)
V3PLANE = os.environ.get("V3PLANE", "1") == "1"            # 0: +3V3 has no In2 area; it is routed with tracks like a signal
if V3PLANE:
    vias("+3V3", [44.5], [v + DYA for v in (61.8, 63.0, 64.2, 65.4, 66.6, 67.8)])
g = bbox("C21.2", "C22.2", "C23.2", "C24.2")
zone("GND", "B.Cu", (g[0], g[1], g[2] + 1.3, g[3]))
vias("GND", [g[2] + 0.8], ys)
KEEP.append(("F", 32.5, 68.1, 51.0, 75.6))                  # top side above buck A: room for its vias (C67, Y1 are placed by hand)

# =================================================================================== modem supply switch U4: on the back, next to buck A's output
# v1 fed U4 through In2, and signal tracks cut that copper to 0.3 mm.  Now buck A's output copper (B.Cu) runs straight to U4's inputs,
# and U4's output reaches the socket through the +3V3_MDM area of In2 (right column).
cy4 = ys[0] - 1.175 - 1.625 - 0.1
centre("U4", 45.3, cy4, lambda p: p["1"][1] > 0.5 and p["1"][0] > p["4"][0], "B")   # inputs (1, 2) down onto C21's pad, outputs (7, 8) up
u12 = bbox("U4.1", "U4.2")
zone("+3V3", "B.Cu", (u12[0] - 0.02, u12[1], o[2], o[1] + 0.3))
u78 = bbox("U4.7", "U4.8")
yr = u78[1] - 0.8 - 2.305 - 0.12
centre("R93", 45.2, yr, vert("1", True), "B")              # two 0R in parallel (remove both to feed the modem from J12)
centre("R94", 47.52, yr, vert("1", True), "B")
r1 = bbox("R93.1", "R94.1")
zone(net("U4.8"), "B.Cu", r1)
zone(net("U4.8"), "B.Cu", (u78[0], r1[1], u78[2] + 0.02, u78[3]))
r2 = bbox("R93.2", "R94.2")
zone("+3V3_MDM", "B.Cu", (r2[0], r2[1] - 1.0, r2[2], r2[3]))
vias("+3V3_MDM", [45.3, 46.3, 47.3, 48.2], [r2[1] - 0.5])
e = bbox("U4.9", grow=0.3)
KEEP.append(("F", e[0] - 0.5, e[1] - 0.5, e[2] + 0.5, e[3] + 0.5))
PLACE["J12"] = (63.0, 73.9, 0, "F")                          # external 3.3 V for tests (not fitted)
j = bbox("J12.1", "J12.2", grow=0.4)
KEEP.append(("B", *j))

# =================================================================================== modem supply decoupling at the socket (EC25 Mini PCIe)
# Quectel reference: 10 pF, 33 pF, 100 nF, 22 uF next to the 3.3 V pins.  Pin 2 (left row, bottom end): below the socket.
# Pins 39 / 41 (right row): 10 pF and 33 pF between the pins and the board edge (1.5 mm).  Pin 52 (left row, top end): above.
PLACE["J1"] = (58.0, 28.25, 90, "F")
yc = cbox("J1")[3] + 0.485 + 0.15
for ref, k in (("C32", 0), ("C31", 1), ("C30", 2)):
    centre(ref, 53.98, yc + k * 1.0, horiz("1", False))
zone("+3V3_MDM", "F.Cu", (52.9, 39.35, 53.85, 48.0), keep=False)        # from pin 2 straight down along the caps
zone("GND", "F.Cu", (54.15, yc - 0.45, 55.75, yc + 2.45))
vias("GND", [55.25], [yc, yc + 1.0, yc + 2.0])
centre("C29", 53.5, 50.1, vert("1", False))                   # 22 uF: pad 1 up
centre("C27", 60.3, 47.1, horiz("1", False))                  # 330 uF: pad 1 left
c27 = bbox("C27.1")
zone("+3V3_MDM", "F.Cu", (52.9, 47.9, c27[2], 49.2))
zone("+3V3_MDM", "F.Cu", (54.8, 47.9, c27[2], 50.2))
vias("+3V3_MDM", [55.4, 56.4, 57.4], [49.6])
centre("C70", 64.3, 19.83, vert("1", True))                   # 33 pF: pad 1 (MDM) down, next to pin 41
centre("C71", 64.3, 21.80, vert("1", False))                  # 10 pF: pad 1 (MDM) up, next to pin 39
zone("+3V3_MDM", "F.Cu", (62.6, 20.55, 63.4, 21.95), keep=False)       # pins 39 and 41
zone("+3V3_MDM", "F.Cu", (63.25, 20.0, 64.65, 21.65))
vias("+3V3_MDM", [63.7], [20.9, 21.6])                         # into the In2 area (v2 first draft had none: pins 39/41 were cut off)
zone("GND", "F.Cu", (63.9, 18.25, 64.65, 19.63))
via("GND", 64.3, 18.55)
zone("GND", "F.Cu", (63.9, 22.0, 64.65, 23.55))
via("GND", 64.3, 23.25)
centre("C69", 53.98, 11.42, horiz("1", False))                # 100 nF above pin 52
centre("C68", 55.6, 9.4, horiz("1", False))                   # 22 uF
centre("C28", 47.5, 9.5, horiz("1", True))                    # 330 uF in the strip between the header and the card
zone("+3V3_MDM", "F.Cu", (52.9, 8.5, 53.85, 16.75), keep=False)        # pin 52 up to C69 / C68
c28 = bbox("C28.1")
zone("+3V3_MDM", "F.Cu", (c28[0], 8.5, 53.85, 10.3))
vias("+3V3_MDM", [52.35], [8.9, 9.9])

# =================================================================================== crystal (RP2040 hardware design guide: short, top layer, no vias)
PLACE["U9"] = (38.0, 62.3, 0, "F")
centre("Y1", 37.4, 69.9, lambda p: p["1"][0] < 0 and p["1"][1] < 0)    # pad 1 (XIN) upper left, pad 3 lower right
centre("R81", 40.0, 68.9, vert("1", False))                   # XOUT series resistor: pad 1 (XOUT) up
centre("C50", 35.0, 69.2, vert("1", False))                   # XIN load capacitor
centre("C51", 40.0, 71.1, vert("1", False))

# =================================================================================== inner layers
# In1: GND everywhere.  In2: supply areas (one polygon per net: the router knows one area per net), GND elsewhere.
poly("GND", "In1.Cu", [(0.4, 0.4), (W - 0.4, 0.4), (W - 0.4, H - 0.4), (0.4, H - 0.4)], prio=0)
poly("+5V", "In2.Cu", [(6.9, 1.3), (12.3, 1.3), (12.3, 9.5), (8.2, 9.5), (8.2, 51.8), (6.6, 51.8), (6.6, 49.9), (1.0, 49.9), (1.0, 8.5), (6.9, 8.5)])
# VIN_L: a 4 mm band from buck B's input vias to the filter (3.4 A: about 9 mV, estimate); the rest of that area of In2 is GND
# where signals may hop (the larger area of the first v2 draft, together with the modem column, closed In2 along x = 52)
poly("VIN_L", "In2.Cu", [(26.0, 50.4), (52.2, 50.4), (52.2, 54.4), (32.4, 54.4), (32.4, 67.2), (26.0, 67.2)])
# +3V3 (about 0.25 A without the modem; U4 is fed on the back side) only from buck A's output vias up under the MCU.
# Signals may not cross it on In2 (router3 blocks it), so it stays in one piece.  The rest of the bottom of In2 is GND,
# where signals may hop.  (A first try with the large area of v1 left the area cut into many pieces by In2 hops.)
if V3PLANE:
    poly("+3V3", "In2.Cu", [(32.9, 56.9), (52.2, 56.9), (52.2, 58.7), (44.0, 58.7), (44.0, 61.7), (52.2, 61.7), (52.2, 78.0),
                            (40.0, 78.0), (40.0, 67.7), (32.9, 67.7)])
# below y 61.2 only J12 (external 3.3 V for tests, not fitted) needs the area: a 2.2 mm strip along the right edge (no vias in it),
# so that signals can cross the rest of that column on In2
# modem column from x 55.0 (9.4 mm wide): the band along the socket's left row stays free for In2 hops
poly("+3V3_MDM", "In2.Cu", [(51.4, 6.5), (64.4, 6.5), (64.4, 61.2), (64.6, 61.2), (64.6, 77.8), (62.4, 77.8), (62.4, 61.2), (44.5, 61.2),
                            (44.5, 59.2), (55.0, 59.2), (55.0, 11.2), (51.4, 11.2)])
poly("GND", "In2.Cu", [(0.4, 0.4), (W - 0.4, 0.4), (W - 0.4, H - 0.4), (0.4, H - 0.4)], prio=0)

if __name__ == "__main__":
    for r_, v in sorted(PLACE.items()):
        print(r_, v)
    print(len(ZONES), "zones", len(VIAS), "vias", len(KEEP), "keep-outs")
    for spec in ("U2.1", "U2.4", "U2.12", "U2.13", "C5.1", "C5.2", "C3.1", "C3.2", "L1.1", "L1.2", "C7.1", "C7.2", "U3.5", "U3.6",
                 "Q1.1", "Q1.4", "Q1.5", "D2.1", "D2.2", "L3.1", "L3.2", "C1.1", "C67.1", "C67.2", "D3.1", "D3.2", "U1.1", "U1.2",
                 "U4.1", "U4.3", "U4.4", "U4.7", "U4.8", "U4.6", "U4.9", "R93.1", "R93.2", "C32.1", "C29.1", "C27.1", "C70.1", "C70.2",
                 "C71.1", "C71.2", "C69.1", "C68.1", "C28.1", "Y1.1", "Y1.3", "R81.1", "C50.1", "C51.1"):
        print(spec, net(spec), tuple(round(v, 2) for v in bbox(spec)))

# areas the router must leave free (added to board.json by dump.py)
# card: the top layer under the mini PCIe card carries GND only (Quectel; noise study A2).  The left socket row escapes
# through the band x 51.3 .. 52.9 next to its pads.
ROUTE_KEEP = [dict(ref="", name="card: top layer GND only", F=True, B=False, inner=False, tracks=True, vias=True, pour=False,
                   box=[0.4, 13.0, 51.3, 43.5]),
              # the In2 strip that carries the modem supply to J12 (2 A when the modem is fed from outside): no vias through it
              dict(ref="", name="J12 strip: no vias", F=False, B=False, inner=True, tracks=True, vias=True, pour=False,
                   box=[62.2, 61.4, 64.6, 73.0]),
              # supply planes on In2: a 2 mm channel without vias of other nets (board 13 had vias there that left necks of
              # about 0.3 mm: VIN_L 8.9 A/mm at 3.4 A).  Vias next to a channel still cut 0.2 mm (pour clearance) from each side.
              dict(ref="", name="VIN_L channel (along)", F=False, B=False, inner=True, tracks=True, vias=True, pour=False,
                   box=[26.0, 51.4, 52.2, 53.4]),
              dict(ref="", name="VIN_L channel (down)", F=False, B=False, inner=True, tracks=True, vias=True, pour=False,
                   box=[28.2, 50.4, 30.2, 67.2]),
              # +3V3_MDM: R93/R94 -> along y 59.2..61.2 (on to the J12 strip at the right edge) -> up beside the mounting hole H4
              # to the socket.  Board 14 still had vias left of H4 that left a 0.53 mm neck at (56.5, 55.4).
              dict(ref="", name="+3V3_MDM strip from R93/R94 to J12", F=False, B=False, inner=True, tracks=True, vias=True, pour=False,
                   box=[44.5, 59.2, 64.4, 61.2]),
              dict(ref="", name="+3V3_MDM column beside H4", F=False, B=False, inner=True, tracks=True, vias=True, pour=False,
                   box=[55.0, 47.8, 57.4, 61.2])]          # starts above the hand GND via at (55.25, 47.21)
