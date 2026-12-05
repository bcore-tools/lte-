"""Footprint TI DRR0012G (WSON-12 3x3 mm, LMR51440/LMR51450).
Source: TI SLUSEP7 p.36 (package outline 4227052/A), p.37 (example board layout), p.38 (stencil)."""
import sys, uuid
out = sys.argv[1]
U = lambda: str(uuid.uuid4())
L = []
def line(x0, y0, x1, y1, layer, w):
    L.append(f'\t(fp_line (start {x0:g} {y0:g}) (end {x1:g} {y1:g}) (stroke (width {w:g}) (type solid)) (layer "{layer}") (uuid "{U()}"))')
def rect(x0, y0, x1, y1, layer, w):
    for a in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
        line(*a, layer, w)
pads = []
P, X = 0.5, 2.78 / 2
for i in range(6):                       # 1..6 left, top to bottom; 7..12 right, bottom to top (p.37)
    y = -1.25 + i * P
    pads.append((str(i + 1), -X, y))
    pads.append((str(12 - i), X, y))
txt = []
for n, x, y in sorted(pads, key=lambda p: int(p[0])):
    txt.append(f'\t(pad "{n}" smd roundrect (at {x:g} {y:g}) (size 0.62 0.25) (layers "F.Cu" "F.Mask" "F.Paste") (roundrect_rratio 0.2) (uuid "{U()}"))')
# exposed pad 13: copper 1.3 x 2.5, paste as 2 x (1.21 x 1.1) at y = +-0.65 (82 %), 3 vias on the centre line at y = 0, +-1.0
txt.append(f'\t(pad "13" smd rect (at 0 0) (size 1.3 2.5) (layers "F.Cu" "F.Mask") (zone_connect 2) (uuid "{U()}"))')
for y in (-0.65, 0.65):
    txt.append(f'\t(pad "" smd roundrect (at 0 {y:g}) (size 1.21 1.1) (layers "F.Paste") (roundrect_rratio 0.05) (uuid "{U()}"))')
for y in (-1.0, 0.0, 1.0):
    txt.append(f'\t(pad "13" thru_hole circle (at 0 {y:g}) (size 0.5 0.5) (drill 0.3) (layers "*.Cu") (zone_connect 2) (uuid "{U()}"))')
# fab: body 3 x 3 with pin-1 chamfer; silk: top and bottom edges clear of the pads, pin-1 mark; courtyard
B = 1.5
L.append(f'\t(fp_poly (pts (xy -0.75 -1.5) (xy 1.5 -1.5) (xy 1.5 1.5) (xy -1.5 1.5) (xy -1.5 -0.75)) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab") (uuid "{U()}"))')
line(-1.0, -1.61, 1.61, -1.61, "F.SilkS", 0.12)
line(-1.61, 1.61, 1.61, 1.61, "F.SilkS", 0.12)
L.append(f'\t(fp_poly (pts (xy -2.0 -1.6) (xy -2.3 -1.85) (xy -1.7 -1.85)) (stroke (width 0.12) (type solid)) (fill yes) (layer "F.SilkS") (uuid "{U()}"))')
rect(-1.95, -1.8, 1.95, 1.8, "F.CrtYd", 0.05)
name = "Texas_DRR0012G_WSON-12-1EP_3x3mm_P0.5mm_EP1.3x2.5mm"
prop = lambda k, v, y, layer, hide: (f'\t(property "{k}" "{v}" (at 0 {y:g} 0) (layer "{layer}")' + (' (hide yes)' if hide else '') +
                                     f' (uuid "{U()}") (effects (font (size 1 1) (thickness 0.15))))')
s = [f'(footprint "{name}"', '\t(version 20241229)', '\t(generator "pcbnew")', '\t(generator_version "9.0")', '\t(layer "F.Cu")',
     '\t(descr "TI DRR0012G WSON-12 3x3 mm, pitch 0.5, exposed pad 1.3x2.5 with 3 vias (LMR51440/LMR51450 data sheet SLUSEP7 p.36-38, drawing 4227052/A)")',
     '\t(tags "WSON DRR0012G LMR51450 LMR51440")',
     prop("Reference", "REF**", -2.6, "F.SilkS", False), prop("Value", name, 2.6, "F.Fab", False),
     prop("Datasheet", "TI SLUSEP7 p.36-38", 0, "F.Fab", True), prop("Description", "TI DRR0012G WSON-12 3x3 mm", 0, "F.Fab", True),
     '\t(attr smd)'] + L + txt + [')']
open(out, "w").write("\n".join(s) + "\n")
print("wrote", out, len(pads) + 1 + 3, "copper pads")
