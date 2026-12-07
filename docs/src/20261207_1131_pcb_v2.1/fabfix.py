"""Shrink the reference texts on the assembly layers (F.Fab / B.Fab) that overlap each other, so that every
reference can be read on the assembly drawing.  Only F.Fab / B.Fab change (not in the manufacturing data).
usage: python3 fabfix.py board.kicad_pcb   (edits the file in place: run it on a copy)"""
import sys, pcbnew, itertools
b = pcbnew.LoadBoard(sys.argv[1])
MM = pcbnew.FromMM
def texts():
    out = []
    for fp in b.GetFootprints():
        for t in fp.GraphicalItems():
            if isinstance(t, pcbnew.PCB_TEXT) and t.GetLayer() in (pcbnew.F_Fab, pcbnew.B_Fab) and 'REFERENCE' in t.GetText() and t.IsVisible():
                out.append((fp, t))
    return out
def box(t, g=0.05):
    bb = t.GetBoundingBox()
    return (pcbnew.ToMM(bb.GetLeft()) - g, pcbnew.ToMM(bb.GetTop()) - g, pcbnew.ToMM(bb.GetRight()) + g, pcbnew.ToMM(bb.GetBottom()) + g)
def hit(a, c):
    return a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]
STEPS = [0.8, 0.6, 0.5, 0.4, 0.35]
changed = {}
for it in range(40):
    T = texts()
    pairs = [(p, q) for p, q in itertools.combinations(T, 2) if p[1].GetLayer() == q[1].GetLayer() and hit(box(p[1]), box(q[1]))]
    if not pairs:
        break
    for p, q in pairs:
        # shrink the bigger text one step
        fp, t = max((p, q), key=lambda x: (x[1].GetTextHeight(), x[0].GetReference().startswith("TP")))
        h = pcbnew.ToMM(t.GetTextHeight())
        nxt = [s for s in STEPS if s < h - 1e-6]
        if not nxt:
            fp, t = min((p, q), key=lambda x: x[1].GetTextHeight())
            h = pcbnew.ToMM(t.GetTextHeight())
            nxt = [s for s in STEPS if s < h - 1e-6]
            if not nxt:
                continue
        s = nxt[0]
        t.SetTextSize(pcbnew.VECTOR2I(MM(s), MM(s)))
        t.SetTextThickness(MM(max(0.05, s * 0.15)))
        changed[fp.GetReference()] = s
T = texts()
left = [(p[0].GetReference(), q[0].GetReference()) for p, q in itertools.combinations(T, 2) if p[1].GetLayer() == q[1].GetLayer() and hit(box(p[1], 0), box(q[1], 0))]
b.Save(sys.argv[1])
print('shrunk:', sorted(changed.items()))
print('still overlapping:', left)
