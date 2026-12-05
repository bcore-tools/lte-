"""Where GND stitching vias can be added to a filled board without moving anything.
A site is allowed when a via (diameter D) lies wholly inside the filled GND copper on F, B and In2 (In1 is solid GND;
the fill is made with the cut-off pieces kept, see below),
keeps hole-to-hole spacing to every existing hole, stays off every pad, and is >= 0.6 mm from the board edge.
Greedy: always take the allowed site farthest from any existing GND via/pad, keep new vias >= SP apart, stop when no
GND pour is farther than TARGET from a tie.  usage: python3 stitch.py board.kicad_pcb D DRILL SP TARGET [out.json]"""
import sys, json, math
import numpy as np
import pcbnew
from PIL import Image, ImageDraw
B = pcbnew.LoadBoard(sys.argv[1])
# A piece of GND pour that tracks have cut off from everything is removed by KiCad's fill (island removal), and then no
# via could be placed there - but a stitching via is exactly what ties such a piece. So look for sites in a fill made
# WITHOUT island removal (only in memory; the board file is not changed). addvias.py fills again with the board's own
# setting, and the pieces that got a via are then kept.
for z in B.Zones():
    if z.GetNetname() == "GND" and not z.GetIsRuleArea():
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)
pcbnew.ZONE_FILLER(B).Fill(B.Zones())
D, DR, SP, TARGET = map(float, sys.argv[2:6])
OX, OY, G = 100.0, 60.0, 0.05
W, H = 65.0, 85.5
NX, NY = int(W / G) + 1, int(H / G) + 1
mm = pcbnew.ToMM
def poly(draw, chain, fill):
    draw.polygon([((mm(chain.CPoint(i).x) - OX) / G, (mm(chain.CPoint(i).y) - OY) / G) for i in range(chain.PointCount())], fill=fill)
def gnd_mask(lname):
    lid = B.GetLayerID(lname)
    img = Image.new("L", (NX, NY), 0); dr = ImageDraw.Draw(img)
    for z in B.Zones():
        if z.GetNetname() != "GND" or not z.IsOnLayer(lid): continue
        ps = z.GetFilledPolysList(lid)
        for k in range(ps.OutlineCount()):
            poly(dr, ps.Outline(k), 1)
            for h in range(ps.HoleCount(k)):
                poly(dr, ps.Hole(k, h), 0)
    return np.array(img, bool)
def erode(m, r):
    n = int(math.ceil(r / G)); out = m.copy()
    for dy in range(-n, n + 1):
        for dx in range(-n, n + 1):
            if dx * dx + dy * dy > (r / G) ** 2: continue
            s = np.zeros_like(m)
            ys = slice(max(dy, 0), NY + min(dy, 0)); yd = slice(max(-dy, 0), NY + min(-dy, 0))
            xs = slice(max(dx, 0), NX + min(dx, 0)); xd = slice(max(-dx, 0), NX + min(-dx, 0))
            s[yd, xd] = m[ys, xs]
            out &= s
    return out
r = D / 2 + 0.06                        # 0.01 mm + one grid cell: the masks are drawn on a 0.05 mm grid
ok = erode(gnd_mask("F.Cu"), r) & erode(gnd_mask("B.Cu"), r) & erode(gnd_mask("In2.Cu"), r)
yy, xx = np.mgrid[0:NY, 0:NX]; px, py = xx * G, yy * G
edge = 0.6 + D / 2
ok &= (px > edge) & (px < W - edge) & (py > edge) & (py < H - edge)
RC = 3.0                                                 # corner radius of the outline
for cx, cy in ((RC, RC), (W - RC, RC), (RC, H - RC), (W - RC, H - RC)):
    inq = (np.abs(px - cx) <= RC) & (np.abs(py - cy) <= RC) & (((px < RC) | (px > W - RC)) & ((py < RC) | (py > H - RC)))
    ok &= ~(inq & (np.hypot(px - cx, py - cy) > RC - edge))
holes, ties = [], []
for v in B.GetTracks():
    if v.GetClass() == "PCB_VIA":
        p = v.GetPosition(); c = (mm(p.x) - OX, mm(p.y) - OY)
        holes.append((*c, mm(v.GetDrill())))
        if v.GetNetname() == "GND": ties.append(c)
padimg = Image.new("L", (NX, NY), 0); pdr = ImageDraw.Draw(padimg)
for fp in B.GetFootprints():
    for pad in fp.Pads():
        p = pad.GetPosition(); c = (mm(p.x) - OX, mm(p.y) - OY)
        if pad.GetDrillSize().x > 0:
            holes.append((*c, mm(max(pad.GetDrillSize().x, pad.GetDrillSize().y))))
            if pad.GetNetname() == "GND": ties.append(c)
        bb = pad.GetBoundingBox()
        m = 0.15 + D / 2
        pdr.rectangle([((mm(bb.GetLeft()) - OX - m) / G, (mm(bb.GetTop()) - OY - m) / G), ((mm(bb.GetRight()) - OX + m) / G, (mm(bb.GetBottom()) - OY + m) / G)], fill=1)
ok &= ~np.array(padimg, bool)
# rule areas that forbid vias (e.g. under the SIM contact tips): keep the whole via outside them
kimg = Image.new("L", (NX, NY), 0); kdr = ImageDraw.Draw(kimg)
for z in list(B.Zones()) + [z for fp in B.GetFootprints() for z in fp.Zones()]:     # board and footprint rule areas
    if z.GetIsRuleArea() and z.GetDoNotAllowVias():
        ol = z.Outline()
        for k in range(ol.OutlineCount()):
            poly(kdr, ol.Outline(k), 1)
ok &= erode(~np.array(kimg, bool), D / 2 + 0.05)      # keep the whole via (and 0.05 mm) outside the no-via areas
for x, y, d in holes:
    ok &= np.hypot(px - x, py - y) >= 0.25 + d / 2 + DR / 2
pourF = gnd_mask("F.Cu") | gnd_mask("B.Cu")
dist = np.full((NY, NX), 1e9)
for x, y in ties:
    dist = np.minimum(dist, np.hypot(px - x, py - y))
def stats(tag):
    print(tag, " ".join(f">{l}mm:{(pourF & (dist > l)).sum() * G * G:.0f}mm2" for l in (3, 5, 8)))
stats("before  (F|B GND pour area far from a GND via/pad)")
new = []
avail = ok.copy()
while True:
    cand = np.where(avail, dist, -1)
    k = np.argmax(cand)
    if cand.flat[k] <= TARGET: break
    y, x = divmod(k, NX)
    c = (x * G, y * G); new.append(c)
    d = np.hypot(px - c[0], py - c[1])
    dist = np.minimum(dist, d)
    avail &= d >= SP
stats(f"after   +{len(new)} vias D{D}/{DR}, spacing>={SP}, target {TARGET} mm")
CARD = (7.1, 13.25, 58.0, 43.25)
print("new vias under the card:", sum(1 for x, y in new if CARD[0] <= x <= CARD[2] and CARD[1] <= y <= CARD[3]),
      " within 2 mm of edge:", sum(1 for x, y in new if min(x, y, W - x, H - y) < 2))
if len(sys.argv) > 6:
    json.dump(dict(d=D, drill=DR, vias=[list(map(lambda v: round(v, 3), c)) for c in new]), open(sys.argv[6], "w"))
