"""Place the reference designators on the silkscreen so that they do not overlap each other, the silkscreen outlines,
the pads (solder mask openings), the holes or the board edge.  Copper is not touched.

usage (note: the docstring below the usage line still describes the older one-at-a-time placement; this version chooses all labels at once by integer programming, see the change note 2.2): KEEPOUT="F:x0,y0,x1,y1;..." python3 silkplace7.py in.kicad_pcb out.kicad_pcb [report.txt] [DNP refs, comma separated]

v3: other parts' bodies (F.Fab / B.Fab outline) are obstacles too, so that no label lies under a fitted part;
a label on its own part's body only as the last resort; areas given in KEEPOUT (board coordinates from the board's top-left corner, e.g. the modem card that
sits 4 mm above the board) are kept free of labels too; the labels are chosen all at once by integer programming (scipy milp / HiGHS):
as many labels as possible, then the nearest places; the footprints
listed as DNP get the DNP attribute (to match the schematic).

Every reference keeps its size (normally 1.0 mm high, 0.15 mm line).  Candidates are tried around each part (above,
below, left, right; reading direction 0 or 90 degrees; gaps 0.15-2.0 mm; shifts along the side up to 3 mm) and, for big
parts, on the body inside the outline.  The parts are placed one at a time, always the part with the fewest free
candidates left first, each at its best free candidate (closest to its own part).  A part with no free candidate keeps
its reference but at a smaller size (0.8 mm high, 0.15 mm line) if that fits; otherwise the reference is hidden on the
silkscreen (it stays on the assembly drawing, F.Fab / B.Fab) and is listed in the report."""
import sys, math, collections
import pcbnew

IN, OUT = sys.argv[1:3]
REP = sys.argv[3] if len(sys.argv) > 3 else None
b = pcbnew.LoadBoard(IN)
MM = pcbnew.FromMM
TOMM = pcbnew.ToMM
M_TXT, M_SILK, M_PAD, M_EDGE, M_HOLE = 0.1, 0.1, 0.1, 0.35, 0.2        # clearances, mm (pads are inflated by 0.05 more: 0.15 mm from a pad)
SIDES = {"F": (pcbnew.F_SilkS, pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_CrtYd), "B": (pcbnew.B_SilkS, pcbnew.B_Cu, pcbnew.B_Mask, pcbnew.B_CrtYd)}


def box_of(bb):
    return (TOMM(bb.GetLeft()), TOMM(bb.GetTop()), TOMM(bb.GetRight()), TOMM(bb.GetBottom()))


def inflate(r, m):
    return (r[0] - m, r[1] - m, r[2] + m, r[3] + m)


def rr_overlap(a, c):
    return a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]


def seg_rect_dist(p, q, r):
    """distance from segment pq to rectangle r (0 if they touch)"""
    x0, y0, x1, y1 = r
    def inside(pt):
        return x0 <= pt[0] <= x1 and y0 <= pt[1] <= y1
    if inside(p) or inside(q):
        return 0.0
    def dps(pt, a, c):
        dx, dy = c[0] - a[0], c[1] - a[1]; n = dx * dx + dy * dy
        t = 0 if n == 0 else max(0, min(1, ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / n))
        return math.hypot(pt[0] - a[0] - t * dx, pt[1] - a[1] - t * dy)
    def cross(a, c, e, f):
        o = lambda u, v, w: (v[0] - u[0]) * (w[1] - u[1]) - (v[1] - u[1]) * (w[0] - u[0])
        return o(a, c, e) * o(a, c, f) < 0 and o(e, f, a) * o(e, f, c) < 0
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    edges = list(zip(corners, corners[1:] + corners[:1]))
    if any(cross(p, q, e, f) for e, f in edges):
        return 0.0
    return min([dps(cn, p, q) for cn in corners] + [dps(p, e, f) for e, f in edges] + [dps(q, e, f) for e, f in edges])


def shape_segments(sh):
    """a silkscreen graphic as a list of (p, q, half width) segments"""
    w = TOMM(sh.GetWidth()) / 2
    t = sh.GetShape()
    P = lambda v: (TOMM(v.x), TOMM(v.y))
    if t == pcbnew.SHAPE_T_SEGMENT:
        return [(P(sh.GetStart()), P(sh.GetEnd()), w)]
    if t == pcbnew.SHAPE_T_RECTANGLE:
        a, c = P(sh.GetStart()), P(sh.GetEnd())
        pts = [(a[0], a[1]), (c[0], a[1]), (c[0], c[1]), (a[0], c[1])]
        return [(p, q, w) for p, q in zip(pts, pts[1:] + pts[:1])]
    if t in (pcbnew.SHAPE_T_CIRCLE, pcbnew.SHAPE_T_ARC):
        c = P(sh.GetCenter()); rad = TOMM(sh.GetRadius())
        if t == pcbnew.SHAPE_T_CIRCLE:
            a0, a1 = 0.0, 2 * math.pi
        else:
            s, e = P(sh.GetStart()), P(sh.GetEnd())
            a0 = math.atan2(s[1] - c[1], s[0] - c[0]); a1 = a0 + math.radians(sh.GetArcAngle().AsDegrees())
        n = max(8, int(abs(a1 - a0) * rad / 0.3))
        pts = [(c[0] + rad * math.cos(a0 + (a1 - a0) * i / n), c[1] + rad * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
        return [(p, q, w) for p, q in zip(pts, pts[1:])]
    if t == pcbnew.SHAPE_T_POLY:
        out = []
        ps = sh.GetPolyShape()
        for i in range(ps.OutlineCount()):
            o = ps.Outline(i)
            pts = [(TOMM(o.CPoint(k).x), TOMM(o.CPoint(k).y)) for k in range(o.PointCount())]
            out += [(p, q, w) for p, q in zip(pts, pts[1:] + pts[:1])]
        return out
    bb = box_of(sh.GetBoundingBox())
    pts = [(bb[0], bb[1]), (bb[2], bb[1]), (bb[2], bb[3]), (bb[0], bb[3])]
    return [(p, q, w) for p, q in zip(pts, pts[1:] + pts[:1])]


class Grid:
    """obstacles by 1 mm cell: rectangles and segments"""
    def __init__(self):
        self.c = collections.defaultdict(list)
    def cells(self, r):
        for i in range(int(math.floor(r[0])), int(math.floor(r[2])) + 1):
            for j in range(int(math.floor(r[1])), int(math.floor(r[3])) + 1):
                yield (i, j)
    def add_rect(self, r, tag):
        for k in self.cells(r):
            self.c[k].append(("r", r, tag))
    def add_seg(self, p, q, hw, tag):
        r = (min(p[0], q[0]) - hw, min(p[1], q[1]) - hw, max(p[0], q[0]) + hw, max(p[1], q[1]) + hw)
        for k in self.cells(r):
            self.c[k].append(("s", (p, q, hw), tag))
    def hit(self, r, own, m_rect, m_seg, ignore_own_tags=()):
        seen = set()
        for k in self.cells(inflate(r, max(m_rect, m_seg) + 0.5)):
            for it in self.c.get(k, ()):
                if id(it) in seen:
                    continue
                seen.add(id(it))
                kind, g, tag = it
                if tag[0] == own and tag[1] in ignore_own_tags:
                    continue
                if kind == "r":
                    if rr_overlap(inflate(r, m_rect), g):
                        return tag
                else:
                    p, q, hw = g
                    if seg_rect_dist(p, q, r) < hw + m_seg:
                        return tag
        return None


# ---- board outline (rectangle with round corners, from Edge.Cuts)
eb = None
for d in b.GetDrawings():
    if d.GetLayer() == pcbnew.Edge_Cuts:
        bb = box_of(d.GetBoundingBox())
        eb = bb if eb is None else (min(eb[0], bb[0]), min(eb[1], bb[1]), max(eb[2], bb[2]), max(eb[3], bb[3]))
RC = 3.0


def in_board(r):
    x0, y0, x1, y1 = eb[0] + M_EDGE, eb[1] + M_EDGE, eb[2] - M_EDGE, eb[3] - M_EDGE
    if not (r[0] >= x0 and r[1] >= y0 and r[2] <= x1 and r[3] <= y1):
        return False
    for cx, cy, px, py in ((eb[0] + RC, eb[1] + RC, r[0], r[1]), (eb[2] - RC, eb[1] + RC, r[2], r[1]),
                           (eb[2] - RC, eb[3] - RC, r[2], r[3]), (eb[0] + RC, eb[3] - RC, r[0], r[3])):
        if ((px < cx) == (cx == eb[0] + RC)) and ((py < cy) == (cy == eb[1] + RC)) and math.hypot(px - cx, py - cy) > RC - M_EDGE:
            return False
    return True


# ---- obstacles per side
grids = {"F": Grid(), "B": Grid()}
fps = list(b.GetFootprints())
for fp in fps:
    ref = fp.GetReference()
    for pad in fp.Pads():
        r = box_of(pad.GetBoundingBox())
        for s, (silk, cu, mask, crt) in SIDES.items():
            if pad.IsOnLayer(cu) or pad.IsOnLayer(mask) or pad.GetDrillSizeX() > 0:
                grids[s].add_rect(inflate(r, 0.05), (ref, "pad"))
    for g in fp.GraphicalItems():
        if not isinstance(g, pcbnew.PCB_SHAPE):
            continue
        for s, (silk, cu, mask, crt) in SIDES.items():
            if g.GetLayer() == silk:
                for p, q, hw in shape_segments(g):
                    grids[s].add_seg(p, q, hw, (ref, "silk"))
FAB = {"F": pcbnew.F_Fab, "B": pcbnew.B_Fab}
FABBOX = {}
for fp in fps:
    s = "B" if fp.IsFlipped() else "F"
    rs = [box_of(g.GetBoundingBox()) for g in fp.GraphicalItems() if isinstance(g, pcbnew.PCB_SHAPE) and g.GetLayer() == FAB[s]]
    if rs:
        f = (min(r[0] for r in rs), min(r[1] for r in rs), max(r[2] for r in rs), max(r[3] for r in rs))
        FABBOX[fp.GetReference()] = f
        grids[s].add_rect(inflate(f, -M_PAD), (fp.GetReference(), "body"))     # touching the body outline is allowed
for d in b.GetDrawings():
    for s, (silk, cu, mask, crt) in SIDES.items():
        if d.GetLayer() == silk and isinstance(d, pcbnew.PCB_SHAPE):
            for p, q, hw in shape_segments(d):
                grids[s].add_seg(p, q, hw, ("", "silk"))


import os as _os
for _spec in [x for x in _os.environ.get("KEEPOUT", "").split(";") if x.strip()]:
    _side, _r = _spec.split(":")
    _x0, _y0, _x1, _y1 = [float(v) for v in _r.split(",")]
    grids[_side].add_rect((eb[0] + _x0, eb[1] + _y0, eb[0] + _x1, eb[1] + _y1), ("", "keepout"))
    print("keep-out", _side, (_x0, _y0, _x1, _y1))


def body_box(fp, s):
    """courtyard box, else pads+silk box"""
    crt = SIDES[s][3]
    try:
        cy = fp.GetCourtyard(crt)
        if cy.OutlineCount():
            return box_of(cy.BBox())
    except Exception:
        pass
    rs = [box_of(p.GetBoundingBox()) for p in fp.Pads()]
    for g in fp.GraphicalItems():
        if isinstance(g, pcbnew.PCB_SHAPE) and g.GetLayer() == SIDES[s][0]:
            rs.append(box_of(g.GetBoundingBox()))
    if not rs:
        p = fp.GetPosition(); return (TOMM(p.x) - 0.5, TOMM(p.y) - 0.5, TOMM(p.x) + 0.5, TOMM(p.y) + 0.5)
    return (min(r[0] for r in rs), min(r[1] for r in rs), max(r[2] for r in rs), max(r[3] for r in rs))


def text_box(t, x, y, ang):
    t.SetTextAngleDegrees(ang)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    return box_of(t.GetBoundingBox())


def box_dist(p, r):
    dx = max(r[0] - p[0], 0, p[0] - r[2]); dy = max(r[1] - p[1], 0, p[1] - r[3])
    return math.hypot(dx, dy)


def candidates(fp, t, s):
    out = []
    boxes = [(body_box(fp, s), (0.12, 0.3, 0.5, 0.75, 1.0, 1.4, 1.9, 2.4, 2.9, 3.4))]
    fb = FABBOX.get(fp.GetReference())
    if fb and any(abs(a - c) > 0.05 for a, c in zip(fb, boxes[0][0])):
        boxes.append((fb, (0.12, 0.3, 0.5, 0.75)))
    for B, gaps in boxes:
        out += candidates_box(fp, t, s, B, gaps, with_body=(len(out) == 0))
    out.sort()
    return out


def candidates_box(fp, t, s, B, gaps, with_body):
    cx, cy = (B[0] + B[2]) / 2, (B[1] + B[3]) / 2
    out = []
    for ang in (0, 90):
        r0 = text_box(t, 0, 0, ang)
        tw, th = r0[2] - r0[0], r0[3] - r0[1]
        for gap in gaps:
            for sh in (0, 0.3, -0.3, 0.6, -0.6, 0.9, -0.9, 1.3, -1.3, 1.8, -1.8, 2.4, -2.4, 3.0, -3.0, 3.8, -3.8):
                for side, (x, y) in (("top", (cx + sh, B[1] - gap - th / 2)), ("bottom", (cx + sh, B[3] + gap + th / 2)),
                                     ("left", (B[0] - gap - tw / 2, cy + sh)), ("right", (B[2] + gap + tw / 2, cy + sh))):
                    lim = max(1.8, ((B[2] - B[0]) / 2 + tw / 2) if side in ("top", "bottom") else ((B[3] - B[1]) / 2 + th / 2))
                    if abs(sh) > lim:
                        continue
                    score = gap + 0.35 * abs(sh) + (0.15 if ang == 90 else 0) + {"top": 0, "bottom": 0.05, "right": 0.1, "left": 0.15}[side]
                    # a label nearer to another part's body than to its own reads as that part's: penalise
                    dn = box_dist((x, y), B)
                    if any(box_dist((x, y), o) + 0.2 < dn for o in near_bodies(s, (x, y), fp.GetReference())):
                        if gap > 1.4 or abs(sh) > 2.4:
                            continue                      # far and nearer to another part: would be read as that part's
                        score += 1.5
                    out.append((score, x, y, ang, side))
        # on the body (inside the outline), for parts big enough: hidden once the part is fitted, so a lower preference
        if with_body and tw + 0.3 < B[2] - B[0] and th + 0.3 < B[3] - B[1]:
            out.append((9.0 + (0.15 if ang == 90 else 0), cx, cy, ang, "body"))
    return out


BODIES = {"F": [], "B": []}
for fp in fps:
    side = "B" if fp.IsFlipped() else "F"
    BODIES[side].append((fp.GetReference(), body_box(fp, side)))


def near_bodies(s, p, own):
    return [r for k, r in BODIES[s] if k != own and box_dist(p, r) < 3.0]


refs = {}
for fp in fps:
    t = fp.Reference()
    if not t.IsVisible():
        continue
    s = "F" if t.GetLayer() == pcbnew.F_SilkS else ("B" if t.GetLayer() == pcbnew.B_SilkS else None)
    if s is None:
        continue
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    t.SetKeepUpright(False)
    if TOMM(t.GetTextHeight()) < 0.9:            # the few 0.5 mm references: to the board's standard size
        t.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0))); t.SetTextThickness(MM(0.15))
    refs[fp.GetReference()] = (fp, t, s)


def static_cands(k):
    """candidates (score, rect, x, y, ang, side) free of pads, outlines, holes and the board edge"""
    fp, t, s = refs[k]
    rel = {}
    out = []
    for c in candidates(fp, t, s):
        score, x, y, ang, side = c
        if ang not in rel:
            rel[ang] = text_box(t, 0, 0, ang)
        r0 = rel[ang]
        r = (r0[0] + x, r0[1] + y, r0[2] + x, r0[3] + y)
        if in_board(r) and not grids[s].hit(r, k, M_PAD, M_SILK, ignore_own_tags=(("body",) if side == "body" else ())):
            out.append((score, r, x, y, ang, side))
    return out


ST = {k: static_cands(k) for k in refs}
import os, random


def conflicts(s, r, skip=()):
    ri = inflate(r, M_TXT)
    return [q for q, c in asg.items() if q not in skip and refs[q][2] == s and rr_overlap(ri, c[1])]


def run(SEED):
    global asg
    RNG = random.Random(SEED)
    asg = {}
    alive = {k: list(ST[k]) for k in refs}
    todo = set(refs)
    while todo:
        k = min(todo, key=lambda q: (len(alive[q]) + (RNG.random() * 3 if SEED else 0), alive[q][0][0] if alive[q] else 0, q))
        todo.discard(k)
        if not alive[k]:
            continue
        c = alive[k][1] if SEED and len(alive[k]) > 1 and RNG.random() < 0.25 else alive[k][0]
        asg[k] = c; s = refs[k][2]
        ri = inflate(c[1], M_TXT)
        for q in todo:
            if refs[q][2] == s and alive[q]:
                alive[q] = [d for d in alive[q] if not rr_overlap(d[1], ri)]
    # 2. repair: for a part without a place, move up to 2 neighbouring labels to other free places of theirs
    for rnd in range(6):
        moved_any = False
        for k in sorted(set(refs) - set(asg)):
            s = refs[k][2]
            for c in ST[k]:
                qs = conflicts(s, c[1])
                if not qs:
                    asg[k] = c; moved_any = True; break
                if len(qs) > 2:
                    continue
                moves = {}
                for q in qs:
                    found = None
                    for d in ST[q]:
                        di = inflate(d[1], M_TXT)
                        if rr_overlap(di, c[1]) or any(rr_overlap(di, m[1]) for m in moves.values()):
                            continue
                        if not conflicts(s, d[1], skip=set(qs)):
                            found = d; break
                    if not found:
                        break
                    moves[q] = found
                if len(moves) == len(qs):
                    asg.update(moves); asg[k] = c; moved_any = True
                    break
        if not moved_any:
            break

    return asg


def quality(a):
    nb = sum(1 for c in a.values() if c[5] == "body")
    return (len(refs) - len(a), nb, round(sum(c[0] for c in a.values()), 3))


import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import coo_matrix
V = [(k, c) for k in sorted(refs) for c in ST[k]]
print("candidates", len(V))
# conflicting pairs (same side, rectangles closer than M_TXT), by a 2 mm grid
cell = collections.defaultdict(list)
for i, (k, c) in enumerate(V):
    r = inflate(c[1], M_TXT / 2)
    for gx in range(int(math.floor(r[0] / 2)), int(math.floor(r[2] / 2)) + 1):
        for gy in range(int(math.floor(r[1] / 2)), int(math.floor(r[3] / 2)) + 1):
            cell[(refs[k][2], gx, gy)].append(i)
pairs = set()
for lst in cell.values():
    for a in range(len(lst)):
        i = lst[a]; ki = V[i][0]; ri = inflate(V[i][1][1], M_TXT)
        for j in lst[a + 1:]:
            if V[j][0] != ki and rr_overlap(ri, V[j][1][1]):
                pairs.add((min(i, j), max(i, j)))
print("conflicting pairs", len(pairs))
rows, cols = [], []
n = 0
idx = collections.defaultdict(list)
for i, (k, c) in enumerate(V):
    idx[k].append(i)
for k, lst in idx.items():                               # one place per label
    for i in lst:
        rows.append(n); cols.append(i)
    n += 1
for i, j in pairs:
    rows += [n, n]; cols += [i, j]; n += 1
A = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, len(V))).tocsr()
cost = np.array([-(100.0 - c[0]) for k, c in V])          # every label counts 100, minus its distance score
res = milp(cost, constraints=LinearConstraint(A, -np.inf, np.ones(n)), integrality=np.ones(len(V)), bounds=Bounds(0, 1),
           options={"time_limit": float(os.environ.get("TLIM", "600")), "disp": False})
print("milp:", res.status, res.message, "objective", res.fun, "mip gap", getattr(res, "mip_gap", None))
x = res.x
asg = {}
for i, (k, c) in enumerate(V):
    if x[i] > 0.5:
        asg[k] = c
hidden = sorted(set(refs) - set(asg))
for k, c in asg.items():
    fp, t, s = refs[k]
    text_box(t, c[2], c[3], c[4])
for k in hidden:
    refs[k][1].SetVisible(False)
DNP = [x for x in (sys.argv[4].split(",") if len(sys.argv) > 4 else []) if x]
for fp in fps:
    if fp.GetReference() in DNP:
        fp.SetDNP(True)
b.Save(OUT)
# self check: no two labels closer than M_TXT
bad = [(a, q) for a in asg for q in conflicts(refs[a][2], asg[a][1], skip={a})]
sides = collections.Counter(c[5] for c in asg.values())
onbody = sorted(k for k, c in asg.items() if c[5] == "body")
lines = [f"references placed: {len(asg)} of {len(refs)} at 1.0 mm  (by position: {dict(sides)}); label pairs too close: {len(bad)}",
         f"hidden on the silkscreen (no room; still on the assembly drawing): {len(hidden)} {hidden}",
         f"on its own part's body (seen before the part is fitted): {onbody}", f"DNP set: {DNP}"]
print("\n".join(lines))
if REP:
    open(REP, "w").write("\n".join(lines) + "\n" + "\n".join(f"{k}: {c[5]} {c[4]} deg at ({c[2] - eb[0]:.2f}, {c[3] - eb[1]:.2f})"
                                                                for k, c in sorted(asg.items())) + "\n")
