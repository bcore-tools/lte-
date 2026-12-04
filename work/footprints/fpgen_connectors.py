#!/usr/bin/env python3
"""Generate two KiCad 9 footprints from maker drawings.

  USB_C_Receptacle_Neltron_5077CR-16-SMC2   Neltron drawing 5077CR-16-SMC2-BK-TR (rev B, 21-Jun-2019), "PCB Layout"
  nanoSIM_SameSky_NSIM-12-A                 Same Sky NSIM-12-A datasheet (02/26/2025), p.2 and p.3

usage: python3 fpgen.py <output .pretty dir>
All coordinates below are written as the drawing gives them; see report.md for the source of every number.
"""
import sys, os, uuid

NS = uuid.UUID("6f1d2a52-7c1e-4f52-9d0b-2f2a8a3d5b11")


class FP:
    def __init__(self, name, descr, tags, attr="smd"):
        self.name, self.descr, self.tags, self.attr = name, descr, tags, attr
        self.items = []
        self.n = 0

    def uid(self):
        self.n += 1
        return str(uuid.uuid5(NS, "%s/%d" % (self.name, self.n)))

    @staticmethod
    def f(v):
        s = ("%.4f" % v).rstrip("0").rstrip(".")
        return "0" if s in ("-0", "") else s

    def prop(self, key, val, x, y, layer, hide=False, size=1.0, th=0.15):
        f = self.f
        h = "\n\t\t(unlocked yes)" if hide else ""
        hh = "\n\t\t(hide yes)" if hide else ""
        self.items.append(
            '\t(property "%s" "%s"\n\t\t(at %s %s 0)%s\n\t\t(layer "%s")%s\n\t\t(uuid "%s")\n'
            "\t\t(effects\n\t\t\t(font\n\t\t\t\t(size %s %s)\n\t\t\t\t(thickness %s)\n\t\t\t)\n\t\t)\n\t)"
            % (key, val, f(x), f(y), h, layer, hh, self.uid(), f(size), f(size), f(th)))

    def line(self, x0, y0, x1, y1, layer, w, typ="solid"):
        f = self.f
        self.items.append(
            "\t(fp_line\n\t\t(start %s %s)\n\t\t(end %s %s)\n\t\t(stroke\n\t\t\t(width %s)\n\t\t\t(type %s)\n\t\t)\n"
            '\t\t(layer "%s")\n\t\t(uuid "%s")\n\t)' % (f(x0), f(y0), f(x1), f(y1), f(w), typ, layer, self.uid()))

    def rect(self, x0, y0, x1, y1, layer, w, typ="solid"):
        f = self.f
        self.items.append(
            "\t(fp_rect\n\t\t(start %s %s)\n\t\t(end %s %s)\n\t\t(stroke\n\t\t\t(width %s)\n\t\t\t(type %s)\n\t\t)\n"
            '\t\t(fill no)\n\t\t(layer "%s")\n\t\t(uuid "%s")\n\t)' % (f(x0), f(y0), f(x1), f(y1), f(w), typ, layer, self.uid()))

    def poly(self, pts, layer, w, typ="solid"):
        f = self.f
        p = " ".join("(xy %s %s)" % (f(x), f(y)) for x, y in pts)
        self.items.append(
            "\t(fp_poly\n\t\t(pts\n\t\t\t%s\n\t\t)\n\t\t(stroke\n\t\t\t(width %s)\n\t\t\t(type %s)\n\t\t)\n"
            '\t\t(fill no)\n\t\t(layer "%s")\n\t\t(uuid "%s")\n\t)' % (p, f(w), typ, layer, self.uid()))

    def text(self, s, x, y, layer, size=0.5, th=None, rot=0):
        f = self.f
        th = th if th is not None else size * 0.15
        self.items.append(
            '\t(fp_text user "%s"\n\t\t(at %s %s %s)\n\t\t(layer "%s")\n\t\t(uuid "%s")\n'
            "\t\t(effects\n\t\t\t(font\n\t\t\t\t(size %s %s)\n\t\t\t\t(thickness %s)\n\t\t\t)\n\t\t)\n\t)"
            % (s, f(x), f(y), f(rot), layer, self.uid(), f(size), f(size), f(th)))

    def smd(self, name, x, y, w, h):
        f = self.f
        self.items.append(
            '\t(pad "%s" smd rect\n\t\t(at %s %s)\n\t\t(size %s %s)\n\t\t(layers "F.Cu" "F.Mask" "F.Paste")\n\t\t(uuid "%s")\n\t)'
            % (name, f(x), f(y), f(w), f(h), self.uid()))

    def slot(self, name, x, y, w, h, dw, dh):
        f = self.f
        self.items.append(
            '\t(pad "%s" thru_hole oval\n\t\t(at %s %s)\n\t\t(size %s %s)\n\t\t(drill oval %s %s)\n'
            '\t\t(layers "*.Cu" "*.Mask")\n\t\t(remove_unused_layers no)\n\t\t(uuid "%s")\n\t)'
            % (name, f(x), f(y), f(w), f(h), f(dw), f(dh), self.uid()))

    def npth(self, x, y, d):
        f = self.f
        self.items.append(
            '\t(pad "" np_thru_hole circle\n\t\t(at %s %s)\n\t\t(size %s %s)\n\t\t(drill %s)\n'
            '\t\t(layers "*.Cu" "*.Mask")\n\t\t(uuid "%s")\n\t)' % (f(x), f(y), f(d), f(d), f(d), self.uid()))

    def keepout(self, x0, y0, x1, y1, layer="F.Cu"):
        """rule area: no tracks, vias, pads or copper pour on the given copper layer"""
        f = self.f
        pts = "(xy %s %s) (xy %s %s) (xy %s %s) (xy %s %s)" % (f(x0), f(y0), f(x1), f(y0), f(x1), f(y1), f(x0), f(y1))
        self.items.append(
            '\t(zone\n\t\t(net 0)\n\t\t(net_name "")\n\t\t(layer "%s")\n\t\t(uuid "%s")\n\t\t(name "contact-tip area: no copper")\n'
            "\t\t(hatch full 0.3)\n\t\t(connect_pads\n\t\t\t(clearance 0)\n\t\t)\n\t\t(min_thickness 0.25)\n"
            "\t\t(filled_areas_thickness no)\n\t\t(keepout\n\t\t\t(tracks not_allowed)\n\t\t\t(vias not_allowed)\n"
            "\t\t\t(pads not_allowed)\n\t\t\t(copperpour not_allowed)\n\t\t\t(footprints allowed)\n\t\t)\n"
            '\t\t(placement\n\t\t\t(enabled no)\n\t\t\t(sheetname "")\n\t\t)\n'
            "\t\t(fill\n\t\t\t(thermal_gap 0.5)\n\t\t\t(thermal_bridge_width 0.5)\n\t\t)\n"
            "\t\t(polygon\n\t\t\t(pts\n\t\t\t\t%s\n\t\t\t)\n\t\t)\n\t)" % (layer, self.uid(), pts))

    def dump(self, outdir):
        head = ('(footprint "%s"\n\t(version 20241229)\n\t(generator "lte_fpgen")\n\t(generator_version "9.0")\n'
                '\t(layer "F.Cu")\n\t(descr "%s")\n\t(tags "%s")' % (self.name, self.descr, self.tags))
        # properties first, then attr, graphics, pads, zones (same order KiCad writes)
        props = [i for i in self.items if i.startswith("\t(property")]
        gfx = [i for i in self.items if i.startswith(("\t(fp_line", "\t(fp_rect", "\t(fp_poly"))]
        txt = [i for i in self.items if i.startswith("\t(fp_text")]
        pads = [i for i in self.items if i.startswith("\t(pad")]
        zones = [i for i in self.items if i.startswith("\t(zone")]
        body = "\n".join(props + ["\t(attr %s)" % self.attr] + gfx + txt + pads + zones + ["\t(embedded_fonts no)"])
        path = os.path.join(outdir, self.name + ".kicad_mod")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(head + "\n" + body + "\n)\n")
        return path


# ----------------------------------------------------------------------------------------------------------
# 1. Neltron 5077CR-16-SMC2 (USB Type-C receptacle, 16 contacts, top mount, 4 shell pegs + 2 plastic posts)
#    origin : centre line  x  line through the centres of the two FRONT (mouth side) shell slots
#             (this is the datum of the vertical dimensions 3.68 / 4.17 / 4.18 / 5.32 in "PCB Layout")
#    +y     : toward the mouth (the plug comes from +y), contacts at -y
# ----------------------------------------------------------------------------------------------------------
def usbc():
    name = "USB_C_Receptacle_Neltron_5077CR-16-SMC2"
    fp = FP(name,
            "USB Type-C receptacle, USB 2.0, 16 contacts, top mount with pegs, Neltron 5077CR-16-SMC2-BK-TR "
            "(drawing rev B 21-Jun-2019, PCB Layout); origin = centre of the line through the front shell slots, "
            "connector front face (PRODUCT EDGE) at y=+2.60",
            "usb usb-c type-c receptacle neltron 5077CR-16-SMC2")
    fp.prop("Reference", "REF**", 0, -6.6, "F.SilkS")
    fp.prop("Value", name, 0, 7.6, "F.Fab")
    fp.prop("Datasheet", "", 0, 0, "F.Fab", hide=True, size=1.27)
    fp.prop("Description", "", 0, 0, "F.Fab", hide=True, size=1.27)

    Y_PAD_IN, Y_PAD_OUT = 4.17, 5.32          # pad ends, measured from the front slot centre line
    yc = -(Y_PAD_IN + Y_PAD_OUT) / 2          # -4.745
    hl = Y_PAD_OUT - Y_PAD_IN                 # 1.15
    Y_REAR, Y_NPTH, Y_FACE = -4.18, -3.68, 2.60
    BODY_W, BODY_L = 8.94, 7.35

    # body (F.Fab): 8.94 wide, 7.35 long from the front face
    fp.rect(-BODY_W / 2, Y_FACE - BODY_L, BODY_W / 2, Y_FACE, "F.Fab", 0.1)
    fp.text("${REFERENCE}", 0, -1.6, "F.Fab", 1.0, 0.15)
    # silkscreen: the two side lines between the shell pads (nothing toward the board edge)
    for sx in (-1, 1):
        fp.line(sx * 4.58, -2.85, sx * 4.58, -1.18, "F.SilkS", 0.12)
    # courtyard: pads / shell pads / body + 0.25
    fp.rect(-5.07, -(Y_PAD_OUT + 0.25), 5.07, Y_FACE + 0.25, "F.CrtYd", 0.05)
    # connector front face (the drawing calls it PRODUCT EDGE) and plug direction
    fp.line(-6.0, Y_FACE, 6.0, Y_FACE, "Dwgs.User", 0.1, "dash")
    fp.text("PRODUCT EDGE = connector front face", 0, 3.25, "Dwgs.User", 0.5)
    fp.line(0, 6.6, 0, 4.9, "Dwgs.User", 0.1)
    fp.line(0, 4.9, -0.4, 5.5, "Dwgs.User", 0.1)
    fp.line(0, 4.9, 0.4, 5.5, "Dwgs.User", 0.1)
    fp.text("PLUG", 1.3, 5.8, "Dwgs.User", 0.5)

    # plastic positioning posts: 2 x dia 0.65 NPTH, 5.78 apart
    for sx in (-1, 1):
        fp.npth(sx * 2.89, Y_NPTH, 0.65)
    # contacts, left to right in the top view of "PCB Layout"
    row = [(("A1", "B12"), -3.20, 0.60), (("A4", "B9"), -2.40, 0.60), (("B8",), -1.75, 0.30),
           (("A5",), -1.25, 0.30), (("B7",), -0.75, 0.30), (("A6",), -0.25, 0.30), (("A7",), 0.25, 0.30),
           (("B6",), 0.75, 0.30), (("A8",), 1.25, 0.30), (("B5",), 1.75, 0.30),
           (("B4", "A9"), 2.40, 0.60), (("B1", "A12"), 3.20, 0.60)]
    for names, x, w in row:
        for nme in names:
            fp.smd(nme, x, yc, w, hl)
    # shell pegs: rear pair (near the contacts) 2.10 x 1.00 with slot 1.70 x 0.60, front pair 1.80 x 1.00 with slot 1.40 x 0.60
    for sx in (-1, 1):
        fp.slot("S1", sx * 4.32, Y_REAR, 1.0, 2.10, 0.60, 1.70)
        fp.slot("S1", sx * 4.32, 0, 1.0, 1.80, 0.60, 1.40)
    return fp


# ----------------------------------------------------------------------------------------------------------
# 2. Same Sky NSIM-12-A (nano SIM, push-push, card detect)
#    origin : body centre line (the vertical datum of "Recommended PCB Layout")  x  front edge of the connector
#             (the horizontal datum; the card is pushed in over this edge)
#    -y     : into the connector (signal pads at y=-13.36), +y : where the card comes from
#    The drawing gives y upward from the front edge; here Y(up) -> y = -Y.
# ----------------------------------------------------------------------------------------------------------
def nsim():
    name = "nanoSIM_SameSky_NSIM-12-A"
    fp = FP(name,
            "nano SIM card connector, push-push, card detect, 7 contacts, 1.24 mm profile, Same Sky (CUI Devices) "
            "NSIM-12-A, datasheet 02/26/2025 p.2-3; origin = body centre line x connector front edge, "
            "card enters from +y; F.Cu rule areas = copper restricted areas of the datasheet",
            "nano sim card socket push-push same sky cui nsim-12-a")
    fp.prop("Reference", "REF**", 0, -14.9, "F.SilkS")
    fp.prop("Value", name, 0, 7.0, "F.Fab")
    fp.prop("Datasheet", "", 0, 0, "F.Fab", hide=True, size=1.27)
    fp.prop("Description", "", 0, 0, "F.Fab", hide=True, size=1.27)

    U = lambda pts: [(x, -y) for x, y in pts]          # drawing (y up) -> KiCad (y down)

    # body outline (F.Fab), taken from the connector outline drawn in "Recommended PCB Layout"
    body = [(-5.75, 13.33), (3.80, 13.33), (3.80, 13.63), (5.45, 13.63), (5.75, 13.33), (5.75, 0.15),
            (3.34, 0.15), (3.19, 0.0), (-4.65, 0.0), (-4.78, 0.13), (-5.50, 0.13), (-5.50, 2.37), (-5.75, 2.37)]
    fp.poly(U(body), "F.Fab", 0.1)
    fp.text("${REFERENCE}", -0.92, -5.4, "F.Fab", 1.0, 0.15)
    for lbl, x in (("C3", -4.20), ("C7", -3.10), ("C2", -2.00), ("C6", -0.90), ("CD", 0.20), ("C5", 1.30), ("C1", 2.40)):
        fp.text(lbl, x, -12.45, "F.Fab", 0.4, 0.06)

    # silkscreen: body sides between the shell pads, rear right corner (no line on the card entry side)
    s = 0.11
    for y0, y1 in ((2.60, 5.18), (7.68, 11.31)):
        fp.line(-5.75 - s, -y0, -5.75 - s, -y1, "F.SilkS", 0.12)
    for y0, y1 in ((2.58, 5.58), (7.68, 9.78), (11.88, 13.38)):
        fp.line(5.75 + s, -y0, 5.75 + s, -y1, "F.SilkS", 0.12)
    fp.line(3.69, -(13.63 + s), 5.50, -(13.63 + s), "F.SilkS", 0.12)
    fp.line(5.50, -(13.63 + s), 5.75 + s, -13.38, "F.SilkS", 0.12)

    # courtyard: body and pads + 0.25 (the card itself is NOT included, see Dwgs.User)
    fp.rect(-6.57, -13.99, 6.57, 0.25, "F.CrtYd", 0.05)

    # card outlines (Dwgs.User): 8.80 x 12.30, centre line 0.92 left of the datum, cut corner 1.65 at the leading left corner
    cx, cw, cl, ch = -0.92, 8.80, 12.30, 1.65
    xl, xr = cx - cw / 2, cx + cw / 2

    def card(protrude, typ):
        yt = protrude                 # trailing edge, mm outside the front edge (KiCad +y)
        yl = protrude - cl            # leading edge
        fp.poly([(xl + ch, yl), (xr, yl), (xr, yt), (xl, yt), (xl, yl + ch)], "Dwgs.User", 0.1, typ)

    card(1.00, "solid")               # card lock position: 1.00 +/-0.30 outside
    card(4.10, "dash")                # card eject position: 4.10 +/-0.30 outside
    fp.text("card locked: 1.00 out", cx, 0.55, "Dwgs.User", 0.4, 0.06)
    fp.text("card ejected: 4.10 out", cx, 3.6, "Dwgs.User", 0.4, 0.06)
    fp.line(4.4, 4.6, 4.4, 2.2, "Dwgs.User", 0.1)
    fp.line(4.4, 2.2, 4.0, 2.9, "Dwgs.User", 0.1)
    fp.line(4.4, 2.2, 4.8, 2.9, "Dwgs.User", 0.1)
    fp.text("CARD IN", 4.4, 5.1, "Dwgs.User", 0.4, 0.06)
    # copper restricted areas, also drawn on Cmts.User so that they are visible in plots
    ko = [(-0.92, 9.18, 6.20, 1.50), (-0.92, 1.68, 6.20, 1.50), (4.36, 6.88, 2.00, 13.70)]
    for x, y, w, h in ko:
        fp.rect(x - w / 2, -(y + h / 2), x + w / 2, -(y - h / 2), "Cmts.User", 0.08)
    fp.text("NO COPPER (F.Cu)", -0.92, -9.18, "Cmts.User", 0.35, 0.05)
    fp.text("NO COPPER (F.Cu)", -0.92, -1.68, "Cmts.User", 0.35, 0.05)
    fp.text("NO COPPER (F.Cu)", 4.36, -6.88, "Cmts.User", 0.35, 0.05, rot=90)

    # positioning posts dia 0.60 -> 2 x dia 0.75 NPTH
    fp.npth(-4.66, -3.10, 0.75)
    fp.npth(2.64, -2.20, 0.75)
    # 7 signal pads 0.60 x 0.75, pitch 1.10, C3 is 4.20 left of the datum, row centre 13.36 from the front edge
    for i, nme in enumerate(("C3", "C7", "C2", "C6", "CD", "C5", "C1")):
        fp.smd(nme, -4.20 + 1.10 * i, -13.36, 0.60, 0.75)
    # shell (GND) pads
    for x, y, w, h in ((-5.87, 12.56, 0.85, 2.00), (-5.87, 6.43, 0.85, 2.00), (-5.35, 1.08, 0.70, 1.50),
                       (5.89, 10.83, 0.85, 1.60), (5.89, 6.63, 0.85, 1.60), (5.89, 1.33, 0.85, 2.00)):
        fp.smd("SH", x, -y, w, h)
    for x, y, w, h in ko:
        fp.keepout(x - w / 2, -(y + h / 2), x + w / 2, -(y - h / 2))
    return fp


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for fn in (usbc, nsim):
        print(fn().dump(out))
