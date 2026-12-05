import sys, json
import pcbnew
pcb, js = sys.argv[1], sys.argv[2]
B = pcbnew.LoadBoard(pcb)
s = json.load(open(js))
net = B.FindNet("GND")
for x, y in s["vias"]:
    v = pcbnew.PCB_VIA(B)
    v.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x + 100.0), pcbnew.FromMM(y + 60.0)))
    v.SetWidth(pcbnew.FromMM(s["d"])); v.SetDrill(pcbnew.FromMM(s["drill"]))
    v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetNet(net)
    B.Add(v)
pcbnew.ZONE_FILLER(B).Fill(B.Zones())
B.Save(pcb)
print("added", len(s["vias"]))
