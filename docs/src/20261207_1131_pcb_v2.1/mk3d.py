"""Simple STEP models (coloured prisms) for the parts that have no 3D model here, and for the modem card.

usage: python3 mk3d.py outdir

Every model is in the footprint's own frame, as KiCad expects: x right, y up (= minus KiCad y), z up from the board
surface, mm.  Sizes and their sources (see also the notes in each function):
  EC25-J Mini PCIe card  Quectel EC25 Series Mini PCIe Hardware Design V2.6, Figure 20 (p.87): card 30 x 50.95,
                         parts on top 2.5, on the bottom 1.45 (from the contact edge 7.425 to 17.475), holes 2.6 at
                         2.9 from the end and the sides, U.FL 2.055 from the end at 8.35 / 14.74 / 21.13 from the
                         pin-1 side edge.  Card 0.8 thick (PCI Express Mini Card standard value).
                         Card position: contact edge on the socket datum line, holes 48.05 from it and +-12.1 aside
                         (KiCad library footprint BUS_PCI_Express_Mini_Full, drawn from the PCIe Mini CEM 1.2 p.24).
                         Card underside at 4.0 = top of the H5/H6 spacers (Wurth 9774040243R, 4.0 mm).
                         Module 29 x 32 (EC25 LCC size), U.FL 3.0 x 2.6 x 1.25, mated plug 2.4 high, M2 pan-head
                         screws (head 4.0 x 1.6) and the cables: general values, drawn only to show the finished unit.
  Mini PCIe socket       outline 9.1 x 30.1 (footprint F.Fab), height 5.9 (JAE MM60 "Height 2", summary of the JAE
                         page, drawing not seen = estimate), slot at the card height.
  nano SIM NSIM-12-A     11.50 x 13.63 x 1.24 (Same Sky NSIM-12-A data sheet p.2).
  JST VH B2P-VH          outline from the KiCad footprint F.Fab; height 9.6 is an ESTIMATE (JST drawing not opened).
  NANO2 fuse             6.10 x 2.69 x 2.69 (KiCad footprint F.Fab of Fuse_Littelfuse-NANO2-451_453).
"""
import math, os, sys

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)


class Step:
    def __init__(self):
        self.ents = []

    def e(self, s):
        self.ents.append(s)
        return "#%d" % len(self.ents)


def f(x):
    s = "%.6f" % x
    return s if "." in s else s + "."


def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def norm(a):
    l = math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2)
    return (a[0] / l, a[1] / l, a[2] / l)


def prism(poly, z0, z1, frame=None):
    """a closed solid: polygon (CCW, in the u-v plane) extruded along w from z0 to z1.
    frame = (origin, u, v, w) maps (u, v, w) to the world; default is the plain x, y, z."""
    o, U, V, W = frame or ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    def P(u, v, w):
        return tuple(o[i] + u * U[i] + v * V[i] + w * W[i] for i in range(3))
    n = len(poly)
    pts = [P(u, v, z0) for u, v in poly] + [P(u, v, z1) for u, v in poly]
    faces = [list(range(n - 1, -1, -1)), list(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, j, n + j, n + i])
    return pts, faces


def box(x0, x1, y0, y1, z0, z1):
    return prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1)


def cyl(cx, cy, r, z0, z1, k=24):
    return prism([(cx + r * math.cos(2 * math.pi * i / k), cy + r * math.sin(2 * math.pi * i / k)) for i in range(k)], z0, z1)


def rod_x(x0, x1, cy, cz, r, k=16):
    """a round rod along x from x0 to x1"""
    poly = [(cy + r * math.cos(2 * math.pi * i / k), cz + r * math.sin(2 * math.pi * i / k)) for i in range(k)]
    # u = y, v = z, w = x  (y x z = x: right handed)
    return prism(poly, x0, x1, frame=((0, 0, 0), (0, 1, 0), (0, 0, 1), (1, 0, 0)))


def rod_y(y0, y1, cx, cz, r, k=16):
    """a round rod along y from y0 to y1 (u = z, v = x, w = y: right handed)"""
    poly = [(cz + r * math.cos(2 * math.pi * i / k), cx + r * math.sin(2 * math.pi * i / k)) for i in range(k)]
    return prism(poly, y0, y1, frame=((0, 0, 0), (0, 0, 1), (1, 0, 0), (0, 1, 0)))


def write(name, solids, descr):
    """solids: list of ((pts, faces), (r, g, b))"""
    S = Step()
    E = S.e
    appctx = E("APPLICATION_CONTEXT('core data for automotive mechanical design processes')")
    E("APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,%s)" % appctx)
    pctx = E("PRODUCT_CONTEXT('',%s,'mechanical')" % appctx)
    prod = E("PRODUCT('%s','%s','',(%s))" % (name, name, pctx))
    E("PRODUCT_RELATED_PRODUCT_CATEGORY('part',$,(%s))" % prod)
    pdf = E("PRODUCT_DEFINITION_FORMATION('','',%s)" % prod)
    pdctx = E("PRODUCT_DEFINITION_CONTEXT('part definition',%s,'design')" % appctx)
    pd = E("PRODUCT_DEFINITION('design','',%s,%s)" % (pdf, pdctx))
    pds = E("PRODUCT_DEFINITION_SHAPE('','',%s)" % pd)
    mm = E("( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) )")
    rad = E("( NAMED_UNIT(*) PLANE_ANGLE_UNIT() SI_UNIT($,.RADIAN.) )")
    sr = E("( NAMED_UNIT(*) SI_UNIT($,.STERADIAN.) SOLID_ANGLE_UNIT() )")
    unc = E("UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-07),%s,'distance_accuracy_value','confusion accuracy')" % mm)
    ctx = E("( GEOMETRIC_REPRESENTATION_CONTEXT(3) GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT((%s)) "
            "GLOBAL_UNIT_ASSIGNED_CONTEXT((%s,%s,%s)) REPRESENTATION_CONTEXT('Context #1','3D Context with UNIT and UNCERTAINTY') )" % (unc, mm, rad, sr))
    def cp(p): return E("CARTESIAN_POINT('',(%s,%s,%s))" % (f(p[0]), f(p[1]), f(p[2])))
    def dr(d): return E("DIRECTION('',(%s,%s,%s))" % (f(d[0]), f(d[1]), f(d[2])))
    origin = E("AXIS2_PLACEMENT_3D('',%s,%s,%s)" % (cp((0, 0, 0)), dr((0, 0, 1)), dr((1, 0, 0))))
    breps, styled = [], []
    for k, ((pts, faces), col) in enumerate(solids):
        vps = [E("VERTEX_POINT('',%s)" % cp(p)) for p in pts]
        edges = {}
        def edge(a, b):
            key = (min(a, b), max(a, b))
            if key not in edges:
                p, q = pts[key[0]], pts[key[1]]
                d = sub(q, p); L = math.sqrt(sum(c * c for c in d))
                line = E("LINE('',%s,%s)" % (cp(p), E("VECTOR('',%s,%s)" % (dr(norm(d)), f(L)))))
                edges[key] = E("EDGE_CURVE('',%s,%s,%s,.T.)" % (vps[key[0]], vps[key[1]], line))
            return edges[key], (a < b)
        afs = []
        for fc in faces:
            oes = []
            for i in range(len(fc)):
                ec, same = edge(fc[i], fc[(i + 1) % len(fc)])
                oes.append(E("ORIENTED_EDGE('',*,*,%s,%s)" % (ec, ".T." if same else ".F.")))
            loop = E("EDGE_LOOP('',(%s))" % ",".join(oes))
            bound = E("FACE_OUTER_BOUND('',%s,.T.)" % loop)
            # Newell normal (outward for a CCW loop seen from outside)
            nx = ny = nz = 0.0
            for i in range(len(fc)):
                p, q = pts[fc[i]], pts[fc[(i + 1) % len(fc)]]
                nx += (p[1] - q[1]) * (p[2] + q[2]); ny += (p[2] - q[2]) * (p[0] + q[0]); nz += (p[0] - q[0]) * (p[1] + q[1])
            nrm = norm((nx, ny, nz))
            ref = norm(sub(pts[fc[1]], pts[fc[0]]))
            pl = E("PLANE('',%s)" % E("AXIS2_PLACEMENT_3D('',%s,%s,%s)" % (cp(pts[fc[0]]), dr(nrm), dr(ref))))
            afs.append(E("ADVANCED_FACE('',(%s),%s,.T.)" % (bound, pl)))
        shell = E("CLOSED_SHELL('',(%s))" % ",".join(afs))
        brep = E("MANIFOLD_SOLID_BREP('%s_%d',%s)" % (name, k, shell))
        breps.append(brep)
        rgb = E("COLOUR_RGB('',%s,%s,%s)" % tuple(f(c) for c in col))
        fill = E("FILL_AREA_STYLE('',(%s))" % E("FILL_AREA_STYLE_COLOUR('',%s)" % rgb))
        side = E("SURFACE_SIDE_STYLE('',(%s))" % E("SURFACE_STYLE_FILL_AREA(%s)" % fill))
        psa = E("PRESENTATION_STYLE_ASSIGNMENT((%s))" % E("SURFACE_STYLE_USAGE(.BOTH.,%s)" % side))
        styled.append(E("STYLED_ITEM('color',(%s),%s)" % (psa, brep)))
    rep = E("ADVANCED_BREP_SHAPE_REPRESENTATION('%s',(%s),%s)" % (name, ",".join([origin] + breps), ctx))
    E("SHAPE_DEFINITION_REPRESENTATION(%s,%s)" % (pds, rep))
    E("MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',(%s),%s)" % (",".join(styled), ctx))
    with open(os.path.join(OUT, name + ".step"), "w") as fh:
        fh.write("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('%s'),'2;1');\n" % descr)
        fh.write("FILE_NAME('%s.step','2026-12-07T00:00:00',(''),(''),'','','');\n" % name)
        fh.write("FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));\nENDSEC;\nDATA;\n")
        for i, s in enumerate(S.ents):
            fh.write("#%d=%s;\n" % (i + 1, s))
        fh.write("ENDSEC;\nEND-ISO-10303-21;\n")
    print(name, len(solids), "solids", len(S.ents), "entities")


# colours
PCB_TEAL = (0.07, 0.40, 0.34)
GOLD = (0.83, 0.66, 0.24)
SILVER = (0.56, 0.57, 0.60)
STEEL = (0.62, 0.63, 0.66)
BLACK = (0.08, 0.08, 0.09)
DARK = (0.22, 0.22, 0.24)
CABLE = (0.10, 0.10, 0.11)
IVORY = (0.90, 0.88, 0.80)
NYLON = (0.93, 0.92, 0.86)

# ---- the modem card, in the J1 footprint frame.  J1 sits at rotation 90; a point of the board, given as its offset
# (bx, by) from the J1 origin in KiCad board axes, is at model (x, y) = (-by, -bx).
def card_pt_box(bx0, bx1, by0, by1, z0, z1):
    xs = sorted((-by0, -by1)); ys = sorted((-bx0, -bx1))
    return box(xs[0], xs[1], ys[0], ys[1], z0, z1)


def card_cyl(bx, by, r, z0, z1, k=24):
    return cyl(-by, -bx, r, z0, z1, k)


Z0, T = 4.0, 0.8                    # card underside, card thickness
ZT = Z0 + T
FAR = -50.95                        # far end of the card (contact edge at bx = 0)
card = []
card.append((card_pt_box(FAR, 0.0, -15.0, 15.0, Z0, ZT), PCB_TEAL))
for s in (-1, 1):                   # gold pads around the holes (as the KiCad standoff areas: 5.8 x 5.8 at the corners)
    card.append((card_pt_box(FAR, FAR + 5.8, s * 9.2, s * 15.0, ZT, ZT + 0.03), GOLD))
    card.append((card_pt_box(FAR, FAR + 5.8, s * 9.2, s * 15.0, Z0 - 0.03, Z0), GOLD))
    card.append((card_cyl(FAR + 2.9, s * 12.1, 2.0, ZT + 0.03, ZT + 1.6), STEEL))           # M2 pan-head screw
    card.append((card_cyl(FAR + 2.9, s * 12.1, 0.55, ZT + 1.6, ZT + 1.62, 12), DARK))       # (cross slot, as a dark dot)
card.append((card_pt_box(FAR + 7.45, FAR + 39.45, -14.5, 14.5, ZT, ZT + 2.5), SILVER))     # EC25 LCC module, shielded
card.append((card_pt_box(-17.475, -7.425, -14.35, 14.35, Z0 - 1.45, Z0), DARK))            # parts on the underside
card.append((card_pt_box(-4.6, -0.3, -14.0, 14.0, ZT, ZT + 0.03), GOLD))                  # contact fingers (top)
UFL_BX = FAR + 2.055
UFL = {"MAIN": 15.0 - 8.35, "GNSS": 15.0 - 14.74, "DIV": 15.0 - 21.13}   # pin-1 side is by = +15
for nm, by in UFL.items():
    card.append((card_pt_box(UFL_BX - 1.5, UFL_BX + 1.5, by - 1.3, by + 1.3, ZT, ZT + 0.25), SILVER))
    card.append((card_cyl(UFL_BX, by, 1.0, ZT + 0.25, ZT + 1.25), GOLD))
    if nm in ("MAIN", "DIV"):        # mated plug and a short piece of the antenna cable (towards the board edge)
        card.append((card_cyl(UFL_BX, by, 1.3, ZT + 0.4, ZT + 2.4), SILVER))
        # cable: along board -x (model +y), from the plug to 12 mm past the board edge (board x = 0 is bx = -58)
        card.append((rod_y(-UFL_BX, 70.0, -by, ZT + 1.7, 0.6), CABLE))
write("ec25j_minipcie_card", card, "Quectel EC25-J Mini PCIe card, simplified (see mk3d.py)")

# ---- Mini PCIe socket J1 (body 9.1 x 30.1, slot for the card at Z0..ZT on the card side)
con = []
H = 5.9
con.append((card_pt_box(0.0, 4.55, -15.05, 15.05, 0.0, H), BLACK))                 # rear half, full height
con.append((card_pt_box(-4.55, 0.0, -15.05, 15.05, 0.0, Z0 - 0.05), BLACK))         # front, under the slot
con.append((card_pt_box(-4.55, 0.0, -15.05, 15.05, ZT + 0.05, H), BLACK))           # front, over the slot
for s in (-1, 1):
    con.append((card_pt_box(-0.6, 0.6, s * 15.05, s * 15.35, 0.0, 3.0), STEEL))   # end clips (shown simply)
write("minipcie_socket_h59", con, "Mini PCIe socket 52P, simplified (see mk3d.py)")

# ---- nano SIM socket NSIM-12-A: footprint origin = centre line x front edge, body towards footprint -y (model +y)
sim = [(box(-5.75, 5.75, 0.0, 13.63, 0.0, 1.14), BLACK), (box(-5.6, 5.6, 0.1, 13.5, 1.14, 1.24), SILVER)]
write("nanosim_samesky_nsim12a", sim, "Same Sky NSIM-12-A nano SIM socket, simplified (see mk3d.py)")

# ---- JST VH B2P-VH (pin 1 at the origin, pin 2 at x = 3.96; F.Fab body -2.06..6.02 x -2.11..4.91, KiCad y down)
vh = [(box(-2.06, 6.02, -4.91, 2.11, 0.0, 9.6), NYLON), (box(-0.86, 4.82, 2.11, 3.81, 0.0, 9.6), NYLON)]
for px in (0.0, 3.96):
    vh.append((box(px - 0.57, px + 0.57, -0.57, 0.57, 1.0, 9.0), (0.85, 0.85, 0.86)))   # the pins, seen inside
write("jst_vh_b2p_vh", vh, "JST VH B2P-VH header, simplified, height estimated (see mk3d.py)")

# ---- NANO2 fuse 6.10 x 2.69 x 2.69 (caps 1.835 long each)
fu = [(box(-1.215, 1.215, -1.345, 1.345, 0.0, 2.69), IVORY),
      (box(-3.05, -1.215, -1.345, 1.345, 0.0, 2.69), SILVER), (box(1.215, 3.05, -1.345, 1.345, 0.0, 2.69), SILVER)]
write("fuse_nano2", fu, "Littelfuse NANO2 style fuse, simplified (see mk3d.py)")
