import sys, pcbnew, itertools
b = pcbnew.LoadBoard(sys.argv[1])
items = []
for fp in b.GetFootprints():
    for t in fp.GraphicalItems():
        if isinstance(t, pcbnew.PCB_TEXT) and t.GetLayer() in (pcbnew.F_Fab, pcbnew.B_Fab) and 'REFERENCE' in t.GetText() and t.IsVisible():
            bb = t.GetBoundingBox()
            items.append((fp.GetReference(), t.GetLayer(), pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()), round(pcbnew.ToMM(t.GetTextHeight()), 2)))
    r = fp.Reference()
    if r.GetLayer() in (pcbnew.F_Fab, pcbnew.B_Fab):
        print('ref on fab', fp.GetReference())
print('fab ref texts', len(items))
ov = []
for a, c in itertools.combinations(items, 2):
    if a[1] != c[1]: continue
    if a[2] < c[4] and c[2] < a[4] and a[3] < c[5] and c[3] < a[5]:
        ov.append((a[0], c[0], 'F' if a[1] == pcbnew.F_Fab else 'B', a[6], c[6]))
print('overlapping pairs', len(ov))
for o in ov: print(o)
