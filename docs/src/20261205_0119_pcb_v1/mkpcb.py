"""Build the KiCad board for option B: footprints from the netlist at the fitted positions, power copper areas, hand-placed vias.
usage: python3 mkpcb.py <fit json> <out project dir>"""
import os, sys, json, shutil
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from padlib import PROJ
import mkboard
from mkboard import V, MM, OX, OY
import cells

RULES = dict(track_min=0.127, clearance=0.127, via_min=0.45, drill_min=0.2, annular_min=0.1, edge=0.3, hole_clearance=0.2, hole_hole=0.25)
CLASS = dict(clearance=0.127, track=0.15, via=0.45, drill=0.25)


def add_zone(board, netobj, z):
    zone = pcbnew.ZONE(board)
    zone.SetLayer(board.GetLayerID(z["layer"]))
    zone.SetNet(netobj[z["net"]])
    zone.SetAssignedPriority(z.get("prio", 0))
    zone.SetLocalClearance(MM(z.get("clearance", 0.2)))
    zone.SetMinThickness(MM(z.get("min_width", 0.2)))
    inner = z["layer"].startswith("In")
    zone.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL if (inner or z.get("pour")) else pcbnew.ZONE_CONNECTION_FULL)
    zone.SetThermalReliefGap(MM(0.25))
    zone.SetThermalReliefSpokeWidth(MM(0.4))
    zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    ol = zone.Outline()
    ol.NewOutline()
    pts = z.get("pts")
    if not pts:
        x0, y0, x1, y1 = z["rect"]
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for (x, y) in pts:
        ol.Append(MM(OX + x), MM(OY + y))
    board.Add(zone)
    return zone


def add_via(board, netobj, net, x, y, d=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(V(x, y))
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetWidth(pcbnew.F_Cu, MM(d))
    v.SetDrill(MM(drill))
    v.SetNet(netobj[net])
    board.Add(v)
    return v


def fill(board):
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())


def write_pro(path):
    d = json.load(open(path)) if os.path.exists(path) else {}
    b = d.setdefault("board", {})
    ds = b.setdefault("design_settings", {})
    r = ds.setdefault("rules", {})
    r.update(min_clearance=RULES["clearance"], min_track_width=RULES["track_min"], min_via_diameter=RULES["via_min"],
             min_through_hole_diameter=RULES["drill_min"], min_via_annular_width=RULES["annular_min"],
             min_copper_edge_clearance=RULES["edge"], min_hole_clearance=RULES["hole_clearance"], min_hole_to_hole=RULES["hole_hole"],
             min_connection=0.0, min_silk_clearance=0.0, min_text_height=0.5, min_text_thickness=0.08, solder_mask_to_copper_clearance=0.0)
    ns = d.setdefault("net_settings", {})
    ns["classes"] = [dict(name="Default", clearance=CLASS["clearance"], track_width=CLASS["track"], via_diameter=CLASS["via"], via_drill=CLASS["drill"],
                          microvia_diameter=0.3, microvia_drill=0.1, diff_pair_width=0.2, diff_pair_gap=0.2, diff_pair_via_gap=0.25,
                          bus_width=12, wire_width=6, line_style=0, pcb_color="rgba(0, 0, 0, 0.000)", schematic_color="rgba(0, 0, 0, 0.000)",
                          priority=2147483647)]
    ns.setdefault("meta", {"version": 4})
    json.dump(d, open(path, "w"), indent=2)


def main(fitjson, out):
    if os.path.exists(out):
        shutil.rmtree(out)
    shutil.copytree(PROJ, out)
    fit = json.load(open(fitjson))
    place = os.path.join(out, "_place.py")
    with open(place, "w") as f:
        f.write(f"BOARD = dict(w={fit['W']}, h={fit['H']}, r=3.0)\nRULES = {RULES!r}\nPLACE = {{\n")
        for r, v in sorted(fit["place"].items()):
            f.write(f"    {r!r}: ({v[0]}, {v[1]}, {v[2]}, {v[3]!r}),\n")
        f.write("}\n")
    pcb = os.path.join(out, "lte-module.kicad_pcb")
    missing, comps, nets = mkboard.build(out, place, pcb)
    os.remove(place)
    assert not missing, missing
    write_pro(os.path.join(out, "lte-module.kicad_pro"))
    board = pcbnew.LoadBoard(pcb)
    board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
    board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
    netobj = {n.GetNetname(): n for n in board.GetNetInfo().NetsByName().values()}
    netobj = {str(k): v for k, v in board.GetNetInfo().NetsByName().items()}
    for z in cells.ZONES:
        add_zone(board, netobj, z)
    for (net, x, y) in cells.VIAS:
        add_via(board, netobj, net, x, y)
    fill(board)
    pcbnew.SaveBoard(pcb, board)
    write_pro(os.path.join(out, "lte-module.kicad_pro"))
    print("board written:", pcb, "| footprints", len(board.GetFootprints()), "zones", board.GetAreaCount(), "vias", len(cells.VIAS))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
