#!/usr/bin/env python3
"""Generate three KiCad 9 footprints from maker drawings (all dimensions in mm).

  Toshiba_TSON-Advance-WF            Q1 XPN9R614MC
  Texas_RPW0010A_VQFN-HR-10_2x2mm    U3 TPS259470ARPW
  L_Murata_DFEG7030D                 L2 DFEG7030D-4R7M=P3
  Toshiba_SOP-Advance-WF             Q1 replacement XPH4R714MC

usage: python3 make_fp.py <output .pretty folder>
Every number below carries its source as a comment; see report.md.
"""
import math
import os
import sys
import uuid

NS = uuid.UUID("6f1f6c0e-8d0b-4a57-9d1c-2b1f5d1c7a11")


def f(v):
    s = "%.6f" % v
    s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


class FP:
    def __init__(self, name, descr, tags):
        self.name, self.descr, self.tags = name, descr, tags
        self.items = []
        self.n = 0
        self.props = []

    def uid(self):
        self.n += 1
        return str(uuid.uuid5(NS, "%s/%d" % (self.name, self.n)))

    def prop(self, key, val, x, y, layer, size=1.0, hide=False):
        th = 0.15 * size
        self.props.append(
            '\t(property "%s" "%s"\n\t\t(at %s %s 0)\n\t\t(unlocked yes)\n\t\t(layer "%s")\n%s\t\t(uuid "%s")\n'
            '\t\t(effects\n\t\t\t(font\n\t\t\t\t(size %s %s)\n\t\t\t\t(thickness %s)\n\t\t\t)\n\t\t)\n\t)\n'
            % (key, val, f(x), f(y), layer, "\t\t(hide yes)\n" if hide else "", self.uid(), f(size), f(size), f(th)))

    def text(self, txt, x, y, layer, size=1.0):
        self.items.append(
            '\t(fp_text user "%s"\n\t\t(at %s %s 0)\n\t\t(unlocked yes)\n\t\t(layer "%s")\n\t\t(uuid "%s")\n'
            '\t\t(effects\n\t\t\t(font\n\t\t\t\t(size %s %s)\n\t\t\t\t(thickness %s)\n\t\t\t)\n\t\t)\n\t)\n'
            % (txt, f(x), f(y), layer, self.uid(), f(size), f(size), f(0.15 * size)))

    def line(self, x1, y1, x2, y2, layer, w):
        self.items.append(
            '\t(fp_line\n\t\t(start %s %s)\n\t\t(end %s %s)\n\t\t(stroke\n\t\t\t(width %s)\n\t\t\t(type solid)\n\t\t)\n'
            '\t\t(layer "%s")\n\t\t(uuid "%s")\n\t)\n' % (f(x1), f(y1), f(x2), f(y2), f(w), layer, self.uid()))

    def polyline(self, pts, layer, w, close=True):
        n = len(pts)
        for i in range(n if close else n - 1):
            a, b = pts[i], pts[(i + 1) % n]
            self.line(a[0], a[1], b[0], b[1], layer, w)

    def rect(self, x1, y1, x2, y2, layer, w):
        self.polyline([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], layer, w)

    def poly(self, pts, layer, w=0.0, fill=True):
        s = "".join("\t\t\t(xy %s %s)\n" % (f(x), f(y)) for x, y in pts)
        self.items.append(
            '\t(fp_poly\n\t\t(pts\n%s\t\t)\n\t\t(stroke\n\t\t\t(width %s)\n\t\t\t(type solid)\n\t\t)\n\t\t(fill %s)\n'
            '\t\t(layer "%s")\n\t\t(uuid "%s")\n\t)\n' % (s, f(w), "yes" if fill else "no", layer, self.uid()))

    def circle(self, x, y, r, layer, w, fill=False):
        self.items.append(
            '\t(fp_circle\n\t\t(center %s %s)\n\t\t(end %s %s)\n\t\t(stroke\n\t\t\t(width %s)\n\t\t\t(type solid)\n\t\t)\n'
            '\t\t(fill %s)\n\t\t(layer "%s")\n\t\t(uuid "%s")\n\t)\n'
            % (f(x), f(y), f(x + r), f(y), f(w), "yes" if fill else "no", layer, self.uid()))

    def pad(self, num, x, y, w, h, layers, shape="rect", rr=None, clearance=None, solid=False):
        s = '\t(pad "%s" smd %s\n\t\t(at %s %s)\n\t\t(size %s %s)\n\t\t(layers %s)\n' % (
            num, shape, f(x), f(y), f(w), f(h), " ".join('"%s"' % l for l in layers))
        if shape == "roundrect":
            s += "\t\t(roundrect_rratio %s)\n" % f(rr)
        if clearance is not None:
            s += "\t\t(clearance %s)\n" % f(clearance)
        if solid:
            s += "\t\t(zone_connect 2)\n"       # solid connection to copper zones (high current pads)
        s += '\t\t(uuid "%s")\n\t)\n' % self.uid()
        self.items.append(s)

    def custom(self, num, ax, ay, aw, ah, pts, layers):
        """custom pad: rectangular anchor (aw x ah at ax, ay) plus one filled polygon (absolute coordinates)."""
        s = '\t(pad "%s" smd custom\n\t\t(at %s %s)\n\t\t(size %s %s)\n\t\t(layers %s)\n' % (
            num, f(ax), f(ay), f(aw), f(ah), " ".join('"%s"' % l for l in layers))
        s += "\t\t(options\n\t\t\t(clearance outline)\n\t\t\t(anchor rect)\n\t\t)\n\t\t(primitives\n\t\t\t(gr_poly\n\t\t\t\t(pts\n"
        s += "".join("\t\t\t\t\t(xy %s %s)\n" % (f(x - ax), f(y - ay)) for x, y in pts)
        s += "\t\t\t\t)\n\t\t\t\t(width 0)\n\t\t\t\t(fill yes)\n\t\t\t)\n\t\t)\n"
        s += '\t\t(uuid "%s")\n\t)\n' % self.uid()
        self.items.append(s)

    def write(self, folder):
        out = '(footprint "%s"\n\t(version 20241229)\n\t(generator "lte_fp_gen")\n\t(generator_version "9.0")\n' % self.name
        out += '\t(layer "F.Cu")\n\t(descr "%s")\n\t(tags "%s")\n' % (self.descr, self.tags)
        out += "".join(self.props)
        out += "\t(attr smd)\n"
        out += "".join(self.items)
        out += "\t(embedded_fonts no)\n)\n"
        p = os.path.join(folder, self.name + ".kicad_mod")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(out)
        return p


def rounded(pts, r, n=5):
    """Round the convex corners of an orthogonal polygon with radius r (concave corners stay sharp)."""
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    sign = 1 if area > 0 else -1
    out = []
    m = len(pts)
    for i in range(m):
        p0, p, p1 = pts[i - 1], pts[i], pts[(i + 1) % m]
        l1 = math.hypot(p[0] - p0[0], p[1] - p0[1])
        l2 = math.hypot(p1[0] - p[0], p1[1] - p[1])
        d1 = ((p[0] - p0[0]) / l1, (p[1] - p0[1]) / l1)
        d2 = ((p1[0] - p[0]) / l2, (p1[1] - p[1]) / l2)
        cross = d1[0] * d2[1] - d1[1] * d2[0]
        if cross * sign <= 0:  # concave corner
            out.append(p)
            continue
        cx, cy = p[0] - d1[0] * r + d2[0] * r, p[1] - d1[1] * r + d2[1] * r
        for k in range(n + 1):
            t = math.pi / 2 * k / n
            out.append((cx + r * (-d2[0] * math.cos(t) + d1[0] * math.sin(t)),
                        cy + r * (-d2[1] * math.cos(t) + d1[1] * math.sin(t))))
    return out


CU = ["F.Cu", "F.Mask"]
CUP = ["F.Cu", "F.Mask", "F.Paste"]
PASTE = ["F.Paste"]


# ----------------------------------------------------------------------------------------------
# Q1  Toshiba TSON Advance(WF), package code 2-3X2A
#   package: XPN9R614MC datasheet Rev.8.0 (2026-09-08) p.8 "Package Dimensions"
#   land   : Toshiba web site, package page "TSON Advance(WF)", figure "reference pad dimensions (mm)"
#            (TSON Advance(WF)_paddim.png)
#   The footprint is the datasheet top view turned 90 degrees clockwise so that pin 1 is top left
#   (KiCad convention): (x, y)datasheet -> (-y, x)footprint, y axis pointing down in both.
# ----------------------------------------------------------------------------------------------
def tson_advance_wf():
    fp = FP("Toshiba_TSON-Advance-WF",
            "Toshiba TSON Advance(WF) 2-3X2A, 8 pin, 3.1x3.1x0.85mm body, 3.6mm over leads, pitch 0.65mm, "
            "wettable flank; pins 1-4 separate leads, pins 5-8 joined to the exposed pad "
            "(XPN9R614MC datasheet Rev.8.0 p.8; land pattern: Toshiba package page TSON Advance(WF), reference pad dimensions)",
            "Toshiba TSON Advance WF 2-3X2A MOSFET XPN")
    rot = lambda x, y: (-y, x)
    PITCH = 0.65        # p.8 top view, boxed 0.65 / land figure 0.65
    PW, PL = 0.5, 0.9   # land figure: source/gate pad 0.5 x 0.9
    FW, FL = 0.5, 0.4   # land figure: drain finger 0.5 x 0.4
    BW, BL = 2.65, 2.3  # land figure: drain pad 2.65 x 2.3
    GAP = 0.4           # land figure: drain pad to source pads
    PM = 0.05           # paste pull-back per side on the 0.5 wide pads (design choice, not from Toshiba)
    TOT = FL + BL + GAP + PL           # 4.0, centred on the package (estimate, see report)
    yd_top = -TOT / 2                  # datasheet frame, drain fingers at the top
    y_big0, y_big1 = yd_top + FL, yd_top + FL + BL       # -1.6 .. 0.7
    y_src0, y_src1 = y_big1 + GAP, TOT / 2               # 1.1 .. 2.0
    # pins 1-4 (S, S, S, G): datasheet bottom row, pin 1 left
    for n in range(1, 5):
        xd = -1.5 * PITCH + PITCH * (n - 1)
        x, y = rot(xd, (y_src0 + y_src1) / 2)
        # pads 3 (S) and 4 (G) are 0.15 mm apart in the maker's land pattern -> local clearance 0.15
        fp.pad(str(n), x, y, PL, PW, CU, clearance=0.15 if n in (3, 4) else None, solid=n < 4)
        fp.pad("", x, y, PL - 2 * PM, PW - 2 * PM, PASTE)   # paste 0.8 x 0.4 (design choice, 0.25 stencil web)
    # pins 5-8 (D): datasheet top row, pin 5 right, pin 8 left; fingers overlap the big pad by 0.2
    OV = 0.2
    for n in range(5, 9):
        xd = 1.5 * PITCH - PITCH * (n - 5)
        x, y = rot(xd, (yd_top + y_big0 + OV) / 2)
        fp.pad(str(n), x, y, FL + OV, FW, CU, solid=True)
        fp.pad("", x, y, FL + OV, FW - 2 * PM, PASTE)   # paste under the whole lead (0.6 x 0.4)
    x, y = rot(0, (y_big0 + y_big1) / 2)
    fp.pad("5", x, y, BL, BW, CU, solid=True)       # exposed drain pad (same copper as pins 5-8)
    # paste on the drain pad: 2 x 2 windows, 0.2 webs, 0.1 inset at the sides and at the source end,
    # starting 0.2 behind the lead apertures (design choice, not from Toshiba; about 69 % of the exposed pad)
    INS, WEB = 0.1, 0.2
    y_w0 = y_big0 + OV + WEB                       # -1.2
    ww, wl = (BW - 2 * INS - WEB) / 2, (y_big1 - INS - y_w0 - WEB) / 2
    for sx in (-1, 1):
        for k in (0, 1):
            xd = sx * (WEB / 2 + ww / 2)
            yd = y_w0 + wl / 2 + k * (wl + WEB)
            x, y = rot(xd, yd)
            fp.pad("", x, y, wl, ww, PASTE)
    # fabrication layer: body 3.1 x 3.1 (p.8), leads to +-1.8 (3.6 over leads), lead width 0.32
    B = 3.1 / 2
    ch = 0.75
    fp.polyline([(-B + ch, -B), (B, -B), (B, B), (-B, B), (-B, -B + ch)], "F.Fab", 0.1)
    for n in range(4):
        yc = -1.5 * PITCH + PITCH * n
        fp.rect(-1.8, yc - 0.16, -B, yc + 0.16, "F.Fab", 0.1)
        fp.rect(B, yc - 0.16, 1.8, yc + 0.16, "F.Fab", 0.1)
    # tie bar stubs (0.22 wide, 0.1 long, p.8) on the two leadless sides: drain potential
    fp.rect(-0.11, -B - 0.1, 0.11, -B, "F.Fab", 0.1)
    fp.rect(-0.11, B, 0.11, B + 0.1, "F.Fab", 0.1)
    # silkscreen: lines along the leadless sides, the pin 1 side line is longer; dot beside pin 1
    ys = B + 0.11
    fp.line(-2.0, -ys, B, -ys, "F.SilkS", 0.12)
    fp.line(-B, ys, B, ys, "F.SilkS", 0.12)
    fp.circle(-2.35, -1.5 * PITCH, 0.1, "F.SilkS", 0.12, fill=True)
    # courtyard: pads +-2.0 in x, body + tie bars +-1.65 in y, 0.25 margin
    fp.rect(-2.25, -1.9, 2.25, 1.9, "F.CrtYd", 0.05)
    fp.prop("Reference", "REF**", 0, -2.8, "F.SilkS")
    fp.prop("Value", fp.name, 0, 2.8, "F.Fab")
    fp.prop("Datasheet", "https://toshiba.semicon-storage.com/jp/semiconductor/product/mosfets/detail.XPN9R614MC.html", 0, 0, "F.Fab", hide=True)
    fp.prop("Description", "Toshiba TSON Advance(WF), 2-3X2A", 0, 0, "F.Fab", hide=True)
    fp.text("${REFERENCE}", 0.2, 0, "F.Fab", 0.7)
    return fp


# ----------------------------------------------------------------------------------------------
# U3  TI RPW0010A (VQFN-HR, 10 pin, 2 x 2 x 1 mm max)
#   TPS25947xx datasheet SLVSFC9C, mechanical data 4225183/A 08/2019:
#   p.72 package outline, p.73 "LAND PATTERN EXAMPLE", p.74 "SOLDER PASTE EXAMPLE" (0.100 mm stencil)
#   Top view as drawn by TI: pin 1 top left, 1-4 down the left side, 5 and 6 long centre strips,
#   7-10 up the right side.
# ----------------------------------------------------------------------------------------------
def rpw0010a():
    fp = FP("Texas_RPW0010A_VQFN-HR-10_2x2mm",
            "Texas Instruments RPW0010A VQFN-HR, 10 pin, 2x2x1mm, L-shaped corner pads 1/4/7/10, "
            "long centre pads 5/6 (TPS25947xx datasheet SLVSFC9C p.72-74, drawing 4225183/A)",
            "Texas RPW0010A VQFN-HR TPS25947 TPS25948 eFuse")
    R = 0.05                      # (R0.05) TYP, p.73
    XS, LS, HS = 0.9, 0.6, 0.25   # side pads: (1.8) centre to centre, 8X (0.6), 4X (0.25)
    YS = 0.225                    # 4X (0.225)
    XC, WC, LC = 0.25, 0.3, 2.4   # centre pads: 2X (0.25), 2X (0.3), 2X (2.4)
    YH, HH = 0.7, 0.3             # corner pad horizontal part: 0.225 + 4X (0.475); 4X (0.3)
    XL, WL = 0.725, 0.25          # corner pad leg: (1.45)/2, 4X (0.25)
    LL = 0.65                     # 4X (0.65): leg length measured from the inner edge of the horizontal part
    x_in, x_out = XS - LS / 2, XS + LS / 2          # 0.6 .. 1.2
    y_in = YH - HH / 2                              # 0.55
    y_out = YH + HH / 2                             # 0.85
    y_end = y_in + LL                               # 1.2 = (2.4)/2
    assert abs(x_in - (XL - WL / 2)) < 1e-9 and abs(y_end - LC / 2) < 1e-9

    def ell(sx, sy, hh, wl):
        # L shape in the (+x, +y) quadrant, then mirrored; hh = height of horizontal part, wl = leg width
        pts = [(x_out, y_in), (x_out, y_in + hh), (x_in + wl, y_in + hh), (x_in + wl, y_end), (x_in, y_end), (x_in, y_in)]
        pts = [(sx * x, sy * y) for x, y in pts]
        return rounded(pts, R)

    corner = {"1": (-1, -1), "4": (-1, 1), "7": (1, 1), "10": (1, -1)}
    for num, (sx, sy) in corner.items():
        fp.custom(num, sx * XS, sy * YH, 0.2, 0.2, ell(sx, sy, HH, WL), CU)
        # stencil p.74: horizontal part 4X (0.275) high, leg 4X (0.225) wide, same inner edges (93 %)
        fp.custom("", sx * XS, sy * (y_in + 0.275 / 2), 0.2, 0.2, ell(sx, sy, 0.275, 0.225), PASTE)
    side = {"2": (-1, -1), "3": (-1, 1), "8": (1, 1), "9": (1, -1)}
    for num, (sx, sy) in side.items():
        fp.pad(num, sx * XS, sy * YS, LS, HS, CUP, "roundrect", R / HS)   # stencil = metal (p.74: 8X (0.6), 4X (0.25))
    for num, sx in (("5", -1), ("6", 1)):
        fp.pad(num, sx * XC, 0, WC, LC, CU, "roundrect", R / WC, solid=True)
        for sy in (-1, 1):
            # stencil p.74: 4X (0.28) wide, 4X (1.06) long, centre 4X (0.63) from the package centre line (82 %)
            fp.pad("", sx * XC, sy * 0.63, 0.28, 1.06, PASTE, "roundrect", R / 0.28)
    # fabrication layer: body 2.0 x 2.0 nominal (1.9 .. 2.1, p.72), pin 1 chamfer
    B, ch = 1.0, 0.5
    fp.polyline([(-B + ch, -B), (B, -B), (B, B), (-B, B), (-B, -B + ch)], "F.Fab", 0.1)
    # silkscreen: corner brackets outside the pads (pads reach +-1.2), none at pin 1; triangle beside pin 1
    S, L = 1.41, 0.4
    for sx, sy in ((1, -1), (1, 1), (-1, 1)):
        fp.line(sx * S, sy * S, sx * (S - L), sy * S, "F.SilkS", 0.12)
        fp.line(sx * S, sy * S, sx * S, sy * (S - L), "F.SilkS", 0.12)
    fp.poly([(-1.46, -YH), (-1.76, -YH - 0.17), (-1.76, -YH + 0.17)], "F.SilkS", 0.12)
    fp.rect(-1.45, -1.45, 1.45, 1.45, "F.CrtYd", 0.05)
    fp.prop("Reference", "REF**", 0, -2.4, "F.SilkS")
    fp.prop("Value", fp.name, 0, 2.4, "F.Fab")
    fp.prop("Datasheet", "TI TPS25947xx datasheet SLVSFC9C p.72-74 (4225183/A)", 0, 0, "F.Fab", hide=True)
    fp.prop("Description", "TI RPW0010A VQFN-HR 10 pin 2x2 mm", 0, 0, "F.Fab", hide=True)
    fp.text("${REFERENCE}", 0, 0, "F.Fab", 0.4)
    return fp


# ----------------------------------------------------------------------------------------------
# L2  Murata DFEG7030D
#   Murata reference specification, Spec No. J(E)TE243C-9124-01:
#   p.1 physical dimensions (L 7.0+-0.3, W 6.6+-0.3, T 3.0 max, E1 1.5+-0.3, E2 3.2+-0.3)
#   p.4 recommended PCB pattern (7.5 outer, 3.7 inner, 3.5 high)
# ----------------------------------------------------------------------------------------------
def dfeg7030d():
    fp = FP("L_Murata_DFEG7030D",
            "Murata DFEG7030D metal alloy power inductor, 7.0x6.6mm, height 3.0mm max "
            "(Murata reference specification J(E)TE243C-9124-01 p.1 dimensions, p.4 recommended PCB pattern); "
            "bottom side reflow is not guaranteed by Murata (p.9)",
            "inductor Murata DFEG7030D DFEG 7030")
    OUT, INN, H = 7.5, 3.7, 3.5
    pw = (OUT - INN) / 2          # 1.9
    xc = (OUT + INN) / 4          # 2.8
    fp.pad("1", -xc, 0, pw, H, CUP, solid=True)
    fp.pad("2", xc, 0, pw, H, CUP, solid=True)
    L, W = 7.0, 6.6
    fp.rect(-L / 2, -W / 2, L / 2, W / 2, "F.Fab", 0.1)
    fp.circle(-1.4, -0.4, 0.3, "F.Fab", 0.1)      # marking dot of the top view (p.1), on the pad 1 side
    ys, xs = W / 2 + 0.11, L / 2 + 0.11
    yp = H / 2 + 0.26                              # keep 0.2 between silkscreen and pad
    for sy in (-1, 1):
        fp.line(-xs, sy * ys, xs, sy * ys, "F.SilkS", 0.12)
        for sx in (-1, 1):
            fp.line(sx * xs, sy * ys, sx * xs, sy * yp, "F.SilkS", 0.12)
    fp.rect(-4.0, -3.55, 4.0, 3.55, "F.CrtYd", 0.05)
    fp.prop("Reference", "REF**", 0, -4.5, "F.SilkS")
    fp.prop("Value", fp.name, 0, 4.5, "F.Fab")
    fp.prop("Datasheet", "Murata reference specification J(E)TE243C-9124-01", 0, 0, "F.Fab", hide=True)
    fp.prop("Description", "Murata DFEG7030D power inductor", 0, 0, "F.Fab", hide=True)
    fp.text("${REFERENCE}", 0, 1.2, "F.Fab", 1.0)
    return fp


# ----------------------------------------------------------------------------------------------
# Q1 (replacement)  Toshiba SOP Advance(WF), package code 2-5Q4A
#   package: XPH4R714MC datasheet Rev.7.0 (2026-09-08) p.8 "Package Dimensions"
#   land   : Toshiba web site, package page "SOP Advance(WF)", figure "reference pad dimensions (mm)"
#            (SOP_Advance(WF)_paddim.gif)
#   Same conventions as Toshiba_TSON-Advance-WF: datasheet top view turned 90 degrees clockwise,
#   (x, y)datasheet -> (-y, x)footprint, pin 1 top left.
# ----------------------------------------------------------------------------------------------
def sop_advance_wf():
    fp = FP("Toshiba_SOP-Advance-WF",
            "Toshiba SOP Advance(WF) 2-5Q4A, 8 pin, 5.0x5.0x0.95mm body, 6.0mm over leads, pitch 1.27mm, "
            "wettable flank; pins 1-4 separate leads, pins 5-8 joined to the exposed pad "
            "(XPH4R714MC datasheet Rev.7.0 p.8; land pattern: Toshiba package page SOP Advance(WF), reference pad dimensions)",
            "Toshiba SOP Advance WF 2-5Q4A MOSFET XPH")
    rot = lambda x, y: (-y, x)
    PITCH = 1.27         # p.8 top view, boxed 1.27 / land figure 1.27
    PW, PL = 0.85, 1.45  # land figure: source/gate pad 0.85 x 1.45
    FW, FL = 0.85, 1.05  # land figure: drain finger 0.85 wide, notch depth 1.05
    BW, DL = 4.7, 4.8    # land figure: drain land 4.7 wide, 4.8 long including the fingers
    BL = DL - FL         # 3.75 solid part
    GAP = 0.7            # land figure: drain land to source pads
    TOT = DL + GAP + PL              # 6.95, centred on the package (estimate, see report)
    yd_top = -TOT / 2                # datasheet frame, drain fingers at the top
    y_big0, y_big1 = yd_top + FL, yd_top + DL            # -2.425 .. 1.325
    y_src0, y_src1 = y_big1 + GAP, TOT / 2               # 2.025 .. 3.475
    for n in range(1, 5):            # pins 1-4 (S, S, S, G): datasheet bottom row, pin 1 left
        xd = -1.5 * PITCH + PITCH * (n - 1)
        x, y = rot(xd, (y_src0 + y_src1) / 2)
        fp.pad(str(n), x, y, PL, PW, CUP, solid=n < 4)      # paste = pad (0.42 between apertures)
    OV = 0.2
    for n in range(5, 9):            # pins 5-8 (D): datasheet top row, pin 5 right, pin 8 left
        xd = 1.5 * PITCH - PITCH * (n - 5)
        x, y = rot(xd, (yd_top + y_big0 + OV) / 2)
        fp.pad(str(n), x, y, FL + OV, FW, CU, solid=True)   # finger, overlaps the solid part by 0.2
        x, y = rot(xd, (yd_top + y_big0) / 2)
        fp.pad("", x, y, FL, FW, PASTE)                     # paste on the finger (1.05 x 0.85)
    x, y = rot(0, (y_big0 + y_big1) / 2)
    fp.pad("5", x, y, BL, BW, CU, solid=True)               # solid part of the drain land
    # paste on the drain land: 3 x 2 windows 1.15 x 1.5 with 0.3 webs, 0.3 behind the finger apertures
    # (design choice, not from Toshiba; 10.35 mm2 = about 70 % of the 4.25 x 3.5 exposed pad)
    WW, WL, WEB = 1.15, 1.5, 0.3
    y_w0 = y_big0 + WEB                                     # -2.125
    for i in (-1, 0, 1):
        for k in (0, 1):
            x, y = rot(i * (WW + WEB), y_w0 + WL / 2 + k * (WL + WEB))
            fp.pad("", x, y, WL, WW, PASTE)
    # fabrication layer: body 5.0 x 5.0 (p.8), leads to +-3.0 (6.0 over leads), lead width 0.4
    B, ch = 2.5, 1.0
    fp.polyline([(-B + ch, -B), (B, -B), (B, B), (-B, B), (-B, -B + ch)], "F.Fab", 0.1)
    for n in range(4):
        yc = -1.5 * PITCH + PITCH * n
        fp.rect(-3.0, yc - 0.2, -B, yc + 0.2, "F.Fab", 0.1)
        fp.rect(B, yc - 0.2, 3.0, yc + 0.2, "F.Fab", 0.1)
    # tie bar stubs on the two leadless sides, 0.15 long (p.8); width is not dimensioned (drawn 0.3): drain potential
    fp.rect(-0.15, -B - 0.15, 0.15, -B, "F.Fab", 0.1)
    fp.rect(-0.15, B, 0.15, B + 0.15, "F.Fab", 0.1)
    ys = B + 0.15 + 0.11
    fp.line(-TOT / 2, -ys, B, -ys, "F.SilkS", 0.12)
    fp.line(-B, ys, B, ys, "F.SilkS", 0.12)
    fp.circle(-TOT / 2 - 0.35, -1.5 * PITCH, 0.1, "F.SilkS", 0.12, fill=True)
    fp.rect(-3.73, -2.9, 3.73, 2.9, "F.CrtYd", 0.05)
    fp.prop("Reference", "REF**", 0, -3.8, "F.SilkS")
    fp.prop("Value", fp.name, 0, 3.8, "F.Fab")
    fp.prop("Datasheet", "https://toshiba.semicon-storage.com/jp/semiconductor/product/mosfets/detail.XPH4R714MC.html", 0, 0, "F.Fab", hide=True)
    fp.prop("Description", "Toshiba SOP Advance(WF), 2-5Q4A", 0, 0, "F.Fab", hide=True)
    fp.text("${REFERENCE}", 0.55, 0, "F.Fab", 1.0)
    return fp


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for g in (tson_advance_wf, sop_advance_wf, rpw0010a, dfeg7030d):
        print(g().write(out))
