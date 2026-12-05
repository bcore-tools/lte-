"""Put the router result into a copy of the board: tracks, vias, GND fill on both outer layers; then fill all areas.
usage: python3 apply.py <project dir without tracks> <route json> <new project dir>"""
import os, sys, json, shutil
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mkboard import V, MM
import mkpcb
import cells


def main(src, route, out):
    if os.path.exists(out):
        shutil.rmtree(out)
    shutil.copytree(src, out)
    pcb = os.path.join(out, "lte-module.kicad_pcb")
    board = pcbnew.LoadBoard(pcb)
    netobj = {str(k): v for k, v in board.GetNetInfo().NetsByName().items()}
    r = json.load(open(route))
    lay = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu, "I": pcbnew.In2_Cu}
    for t in r["tracks"]:
        s = pcbnew.PCB_TRACK(board)
        s.SetStart(V(*t["a"])); s.SetEnd(V(*t["b"]))
        s.SetWidth(MM(t["w"])); s.SetLayer(lay[t["layer"]]); s.SetNet(netobj[t["net"]])
        board.Add(s)
    for v in r["vias"]:
        mkpcb.add_via(board, netobj, v["net"], v["c"][0], v["c"][1], v.get("d", 0.6), v.get("drill", 0.3))
    # The router treats a pad as its bounding box.  A custom-shaped pad (the L-shaped corner pads of U3, VQFN-HR) may not
    # cover the whole box: where a track ends inside the box of a pad of its net but off the copper, add a short track to
    # the pad's anchor.  It stays inside the box, so its clearance to other copper is that of the box.
    pads_by_net = {}
    for fp in board.GetFootprints():
        for p in fp.Pads():
            pads_by_net.setdefault(p.GetNetname(), []).append(p)
    added = 0
    for t in list(r["tracks"]):
        for end in (t["a"], t["b"]):
            pt = V(*end)
            for p in pads_by_net.get(t["net"], []):
                if not p.IsOnLayer(lay[t["layer"]]):
                    continue
                bb = p.GetBoundingBox()
                if bb.Contains(pt) and not p.HitTest(pt):
                    s = pcbnew.PCB_TRACK(board)
                    s.SetStart(pt); s.SetEnd(p.GetPosition())
                    s.SetWidth(MM(t["w"])); s.SetLayer(lay[t["layer"]]); s.SetNet(netobj[t["net"]])
                    board.Add(s); added += 1
    print("tracks added to reach custom-shaped pads:", added)
    W, H = cells.W, cells.H
    for layer in ("F.Cu", "B.Cu"):
        mkpcb.add_zone(board, netobj, dict(net="GND", layer=layer, prio=0, pour=True, clearance=0.2, min_width=0.2,
                                           pts=[(0.4, 0.4), (W - 0.4, 0.4), (W - 0.4, H - 0.4), (0.4, H - 0.4)]))
    for fp in board.GetFootprints():                       # USB-C shell pins: solid to the GND pours (thermal spokes were starved by tracks)
        if fp.GetReference() in ("J4", "J5", "J6"):
            for p in fp.Pads():
                if p.GetNumber() == "S1":
                    p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        if fp.GetReference() in ("J7", "J12"):             # through-hole GND pins of the 12 V input and the test jack: solid as well
            for p in fp.Pads():
                if p.GetNetname() == "GND":
                    p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        if fp.GetReference() in ("U1", "U2"):              # thermal vias under the exposed pads of the two bucks: solid to every GND plane
            for p in fp.Pads():                            # (heat spreading; with spokes, In2 tracks between the via rows starved them)
                if p.GetNetname() == "GND" and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                    p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    mkpcb.fill(board)
    pcbnew.SaveBoard(pcb, board)
    mkpcb.write_pro(os.path.join(out, "lte-module.kicad_pro"))
    print("routed board:", pcb, "| tracks", len(r["tracks"]), "vias", len(r["vias"]), "| not routed", len(r["failed"]))


if __name__ == "__main__":
    main(*sys.argv[1:4])
