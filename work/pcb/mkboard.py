"""Create the KiCad board from the schematic netlist and a placement table.

usage: python3 mkboard.py <project dir with lte-module.net> <placement.py> <out.kicad_pcb>

placement.py defines:
  BOARD   = dict(w=65.0, h=56.5, r=3.0)                      board outline (origin = top-left corner, y down)
  PLACE   = {ref: (x, y, rot, side)}                          side 'F' or 'B'; rot in degrees (as seen from the top side)
  ZONES   = [dict(net=..., layer=..., pts=[(x, y), ...], prio=0)]
  HOLES   = [(x, y, d)]                                       extra non-plated holes
"""
import sys, os, runpy
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "gen3"))
from sexp import parse, find, first

OX, OY = 100.0, 60.0            # position of the board corner on the KiCad sheet (mm)
MM = pcbnew.FromMM

def V(x, y):
    return pcbnew.VECTOR2I(MM(OX + x), MM(OY + y))

def read_netlist(path):
    tree = parse(open(path, encoding="utf-8").read())
    comps = {}
    for c in find(first(tree, "components"), "comp"):
        ref = str(first(c, "ref")[1])
        fp = first(c, "footprint")
        comps[ref] = dict(value=str(first(c, "value")[1]), fp=str(fp[1]) if fp else "",
                          dnp=any(str(p[1]) == "dnp" for p in find(c, "property") if len(p) > 1))
        ts = first(c, "tstamps")
        sp = first(c, "sheetpath")
        comps[ref]["tstamp"] = str(ts[1]) if ts else ""
        comps[ref]["sheet"] = str(first(sp, "tstamps")[1]) if sp and first(sp, "tstamps") else "/"
    nets = {}
    for n in find(first(tree, "nets"), "net"):
        name = str(first(n, "name")[1])
        for node in find(n, "node"):
            nets.setdefault(name, []).append((str(first(node, "ref")[1]), str(first(node, "pin")[1])))
    return comps, nets

def libdir(lib, proj):
    if lib == "LTE":
        return os.path.join(proj, "LTE.pretty")
    return f"/usr/share/kicad/footprints/{lib}.pretty"

def outline(board, w, h, r):
    def seg(a, b):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(*a)); s.SetEnd(V(*b))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1))
        board.Add(s)
    def arc(c, start, end):
        import math
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_ARC)
        mid_ang = (math.atan2(start[1] - c[1], start[0] - c[0]) + math.atan2(end[1] - c[1], end[0] - c[0])) / 2
        # corners: the mid point is on the diagonal away from the board centre
        mx = c[0] + (r * 0.70710678) * (1 if c[0] > w / 2 else -1)
        my = c[1] + (r * 0.70710678) * (1 if c[1] > h / 2 else -1)
        s.SetArcGeometry(V(*start), V(mx, my), V(*end))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1))
        board.Add(s)
    seg((r, 0), (w - r, 0)); seg((w, r), (w, h - r)); seg((w - r, h), (r, h)); seg((0, h - r), (0, r))
    arc((r, r), (0, r), (r, 0)); arc((w - r, r), (w - r, 0), (w, r))
    arc((w - r, h - r), (w, h - r), (w - r, h)); arc((r, h - r), (r, h), (0, h - r))

def build(proj, placement, out):
    P = runpy.run_path(placement)
    comps, nets = read_netlist(os.path.join(proj, "lte-module.net"))
    board = pcbnew.CreateEmptyBoard()
    board.SetCopperLayerCount(4)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(MM(1.6))
    rules = P.get("RULES", {})
    ds.m_TrackMinWidth = MM(rules.get("track_min", 0.127))
    ds.m_MinClearance = MM(rules.get("clearance", 0.127))
    ds.m_ViasMinSize = MM(rules.get("via_min", 0.45))
    ds.m_MinThroughDrill = MM(rules.get("drill_min", 0.2))
    ds.m_ViasMinAnnularWidth = MM(rules.get("annular_min", 0.1))
    ds.m_CopperEdgeClearance = MM(rules.get("edge", 0.3))
    ds.m_HoleClearance = MM(rules.get("hole_clearance", 0.2))
    ds.m_HoleToHoleMin = MM(rules.get("hole_hole", 0.25))
    b = P["BOARD"]
    outline(board, b["w"], b["h"], b["r"])
    netobj = {}
    for name in sorted(nets):
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        netobj[name] = ni
    padnet = {}
    for name, nodes in nets.items():
        for ref, pin in nodes:
            padnet[(ref, pin)] = netobj[name]
    missing = []
    for ref in sorted(comps):
        c = comps[ref]
        if not c["fp"]:
            continue
        lib, name = c["fp"].split(":")
        fp = pcbnew.FootprintLoad(libdir(lib, proj), name)
        if fp is None:
            raise SystemExit(f"footprint not found: {c['fp']} ({ref})")
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        if c["tstamp"]:
            fp.SetPath(pcbnew.KIID_PATH(f"/{c['sheet'].strip('/')}/{c['tstamp']}"))
        if c["dnp"]:
            fp.SetDNP(True)
        board.Add(fp)
        if ref in P["PLACE"]:
            x, y, rot, side = P["PLACE"][ref]
        else:
            missing.append(ref)
            i = len(missing) - 1
            x, y, rot, side = -60 + (i % 10) * 6, (i // 10) * 6, 0, "F"
        fp.SetPosition(V(x, y))
        if side == "B":
            fp.Flip(V(x, y), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(rot)
        for pad in fp.Pads():
            ni = padnet.get((ref, pad.GetNumber()))
            if ni is not None:
                pad.SetNet(ni)
        for k, v in P.get("PADNET", {}).get(ref, {}).items():       # pads that have no schematic pin
            for pad in fp.Pads():
                if pad.GetNumber() == k:
                    pad.SetNet(netobj[v])
    for (x, y, d) in P.get("HOLES", []):
        fp = pcbnew.FootprintLoad("/usr/share/kicad/footprints/MountingHole.pretty", "MountingHole_2.2mm_M2")
    for z in P.get("ZONES", []):
        zone = pcbnew.ZONE(board)
        zone.SetLayer(board.GetLayerID(z["layer"]))
        zone.SetNet(netobj[z["net"]])
        zone.SetAssignedPriority(z.get("prio", 0))
        zone.SetLocalClearance(MM(z.get("clearance", 0.2)))
        zone.SetMinThickness(MM(z.get("min_width", 0.2)))
        zone.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL if z.get("thermal", True) else pcbnew.ZONE_CONNECTION_FULL)
        zone.SetThermalReliefGap(MM(0.25))
        zone.SetThermalReliefSpokeWidth(MM(0.3))
        zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = zone.Outline()
        ol.NewOutline()
        for (x, y) in z["pts"]:
            ol.Append(MM(OX + x), MM(OY + y))
        board.Add(zone)
    pcbnew.SaveBoard(out, board)
    return missing, comps, nets

if __name__ == "__main__":
    missing, comps, nets = build(sys.argv[1], sys.argv[2], sys.argv[3])
    print("footprints", len(comps), "nets", len(nets), "not placed:", len(missing), missing[:20])
