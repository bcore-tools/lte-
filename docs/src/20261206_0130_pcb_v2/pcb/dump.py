"""Read the board with pcbnew and write what the router needs (pads, hand-made copper areas, vias, holes) as JSON.
Coordinates: mm, origin = top-left corner of the board.   usage: python3 dump.py <board> <out json>"""
import sys, json
import pcbnew
from mkboard import OX, OY
T = pcbnew.ToMM


def main(pcb, out):
    b = pcbnew.LoadBoard(pcb)
    pads = []
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        for p in fp.Pads():
            a = p.GetAttribute()
            kind = "npth" if a == pcbnew.PAD_ATTRIB_NPTH else ("tht" if a == pcbnew.PAD_ATTRIB_PTH else "smd")
            bb = p.GetBoundingBox()
            ls = p.GetLayerSet()
            lay = "FB" if kind != "smd" else ("F" if ls.Contains(pcbnew.F_Cu) else ("B" if ls.Contains(pcbnew.B_Cu) else ""))
            if kind == "smd" and not lay:
                continue                                   # paste-only / mask-only helper pads
            sh = p.GetShape(pcbnew.F_Cu if "F" in lay else pcbnew.B_Cu)
            pads.append(dict(ref=ref, num=p.GetNumber(), net=p.GetNetname(), kind=kind, lay=lay,
                             c=[round(T(p.GetPosition().x) - OX, 4), round(T(p.GetPosition().y) - OY, 4)],
                             box=[round(T(bb.GetLeft()) - OX, 4), round(T(bb.GetTop()) - OY, 4), round(T(bb.GetRight()) - OX, 4), round(T(bb.GetBottom()) - OY, 4)],
                             drill=[T(p.GetDrillSize().x), T(p.GetDrillSize().y)], round=int(sh in (pcbnew.PAD_SHAPE_CIRCLE, pcbnew.PAD_SHAPE_OVAL))))
    zones = []
    for z in b.Zones():
        if z.GetIsRuleArea():
            continue
        bb = z.GetBoundingBox()
        o = z.Outline()
        pts = [[round(T(o.CVertex(i).x) - OX, 4), round(T(o.CVertex(i).y) - OY, 4)] for i in range(o.TotalVertices())]
        zones.append(dict(net=z.GetNetname(), layer=b.GetLayerName(z.GetLayer()), pts=pts, prio=z.GetAssignedPriority()))
    keep = []                                             # rule areas inside footprints (no tracks / no vias)
    for fp in b.GetFootprints():
        for z in fp.Zones():
            if not z.GetIsRuleArea():
                continue
            bb = z.GetBoundingBox()
            ls = z.GetLayerSet()
            keep.append(dict(ref=fp.GetReference(), name=z.GetZoneName(), F=bool(ls.Contains(pcbnew.F_Cu)), B=bool(ls.Contains(pcbnew.B_Cu)),
                             inner=bool(ls.Contains(pcbnew.In1_Cu) or ls.Contains(pcbnew.In2_Cu)),
                             tracks=bool(z.GetDoNotAllowTracks()), vias=bool(z.GetDoNotAllowVias()), pour=bool(z.GetDoNotAllowCopperPour()),
                             box=[round(T(bb.GetLeft()) - OX, 4), round(T(bb.GetTop()) - OY, 4), round(T(bb.GetRight()) - OX, 4), round(T(bb.GetBottom()) - OY, 4)]))
    try:                                                  # router-only keep-out areas of the board plan
        import cells
        keep += getattr(cells, "ROUTE_KEEP", [])
    except ImportError:
        pass
    vias, tracks = [], []
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            vias.append(dict(net=t.GetNetname(), c=[round(T(t.GetPosition().x) - OX, 4), round(T(t.GetPosition().y) - OY, 4)], d=T(t.GetWidth(pcbnew.F_Cu)), drill=T(t.GetDrill())))
        else:
            tracks.append(dict(net=t.GetNetname(), layer=b.GetLayerName(t.GetLayer()), w=T(t.GetWidth()),
                               a=[round(T(t.GetStart().x) - OX, 4), round(T(t.GetStart().y) - OY, 4)], b=[round(T(t.GetEnd().x) - OX, 4), round(T(t.GetEnd().y) - OY, 4)]))
    bb = b.GetBoardEdgesBoundingBox()
    size = [round(T(bb.GetWidth()) - 0.1, 2), round(T(bb.GetHeight()) - 0.1, 2)]        # the outline is drawn with a 0.1 mm line
    json.dump(dict(size=size, pads=pads, zones=zones, vias=vias, tracks=tracks, keep=keep), open(out, "w"))
    print("board size", size)
    print(len(pads), "pads", len(zones), "zones", len(vias), "vias", len(tracks), "tracks")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
