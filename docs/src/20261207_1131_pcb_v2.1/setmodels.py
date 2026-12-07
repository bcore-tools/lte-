"""Point the footprints without a usable 3D model to the models in the project's 3d/ folder.
usage: python3 setmodels.py board.kicad_pcb  (edits the file in place; run on a copy)"""
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
M = "${KIPRJMOD}/3d/"
# ref(s) -> list of (file, offset xyz mm, rotation xyz deg)
SET = {}
def put(refs, models):
    for r in refs.split():
        SET[r] = models
put("J1", [("minipcie_socket_h59.step", (0, 0, 0), (0, 0, 0)), ("ec25j_minipcie_card.step", (0, 0, 0), (0, 0, 0))])
put("J2 J3", [("nanosim_samesky_nsim12a.step", (0, 0, 0), (0, 0, 0))])
put("J7", [("jst_vh_b2p_vh.step", (0, 0, 0), (0, 0, 0))])
put("F1", [("fuse_nano2.step", (0, 0, 0), (0, 0, 0))])
put("J4 J5 J6", [("USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal.step", (0, 1.075, 0), (0, 0, 0))])
put("U1", [("HSOP-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.1mm.step", (0, 0, 0), (0, 0, 0))])
put("U5", [("QFN-16-1EP_3x3mm_P0.5mm_EP1.8x1.8mm.step", (0, 0, 0), (0, 0, 0))])
put("U2", [("DFN-12-1EP_3x3mm_P0.45mm_EP1.65x2.38mm.step", (0, 0, 0), (0, 0, 0))])
put("U3", [("Texas_DSQ0010A_WSON-10-1EP_2x2mm_P0.4mm_EP0.9x1.5mm.step", (0, 0, 0), (0, 0, 0))])
put("Q1", [("TDSON-8-1.step", (0, 0, 0), (0, 0, 0))])
put("L2", [("L_Coilcraft_XAL7030-472.step", (0, 0, 0), (0, 0, 0))])
put("FL1 FL2 FL3", [("L_CommonModeChoke_Coilank_ACM2012.step", (0, 0, 0), (0, 0, 0))])
done = []
for fp in b.GetFootprints():
    r = fp.GetReference()
    if r not in SET:
        continue
    ms = fp.Models()
    ms.clear()
    for fn, off, rot in SET[r]:
        m = pcbnew.FP_3DMODEL()
        m.m_Filename = M + fn
        m.m_Offset = pcbnew.VECTOR3D(*off); m.m_Rotation = pcbnew.VECTOR3D(*rot); m.m_Scale = pcbnew.VECTOR3D(1, 1, 1)
        m.m_Show = True
        ms.push_back(m)
    done.append(r)
b.Save(sys.argv[1])
print("models set:", len(done), sorted(done))
