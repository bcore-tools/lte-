"""Wired-style KiCad schematic writer.

Parts are placed on a 1.27 mm grid and joined by wires.  Power nets are drawn with
power symbols; other nets may be joined by wires or by net labels.  The drawing is
checked against the circuit definition (the netlist of the Design) before it is written.

All coordinates given to a Canvas are integers in grid units (1 unit = 1.27 mm).
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import Q, dump, find, first
import schgen
from schgen import uid, Sym

U = 1.27
CW = 1.17                       # estimated width of one character of 1.27 mm text (mm)

def mm(v):
    return round(v * U, 4)

def xf(rot, mirror, x, y):
    """Library coordinates (Y up) -> offset on the sheet (Y down)."""
    X, Y = schgen.tf(rot, x, y)
    if mirror == "y":
        X = -X
    elif mirror == "x":
        Y = -Y
    return X, Y

def textw(s, size=1.27):
    return sum(1.75 if ord(ch) > 0x2E7F else 1.0 for ch in s) * CW * size / 1.27

# ---------------------------------------------------------------- power symbols
_pw = {}

def pwrsym(net):
    if net in _pw:
        return _pw[net]
    name = net
    if net == "GND":
        gfx = ["polyline", ["pts", ["xy", 0, 0], ["xy", 0, -1.27], ["xy", 1.27, -1.27], ["xy", 0, -2.54],
                            ["xy", -1.27, -1.27], ["xy", 0, -1.27]],
               ["stroke", ["width", 0], ["type", "default"]], ["fill", ["type", "none"]]]
        gfx = [gfx]
        vy, ang, hide = -3.81, 270, True
    else:
        st = ["stroke", ["width", 0], ["type", "default"]]
        gfx = [["polyline", ["pts", ["xy", -0.762, 1.27], ["xy", 0, 2.54]], st, ["fill", ["type", "none"]]],
               ["polyline", ["pts", ["xy", 0, 0], ["xy", 0, 2.54]], st, ["fill", ["type", "none"]]],
               ["polyline", ["pts", ["xy", 0, 2.54], ["xy", 0.762, 1.27]], st, ["fill", ["type", "none"]]]]
        vy, ang, hide = 3.556, 90, False
    def prop(n, v, x, y, hid):
        e = ["effects", ["font", ["size", 1.27, 1.27]]]
        if hid:
            e.append("hide")
        return ["property", Q(n), Q(v), ["at", x, y, 0], e]
    node = ["symbol", Q("LTE:" + name), ["power"], ["pin_names", ["offset", 0]], ["in_bom", "yes"], ["on_board", "yes"],
            prop("Reference", "#PWR", 0, -6.35 if net == "GND" else -3.81, True),
            prop("Value", net, 0, vy, hide),
            prop("Footprint", "", 0, 0, True), prop("Datasheet", "", 0, 0, True),
            ["symbol", Q(name + "_0_1")] + gfx,
            ["symbol", Q(name + "_1_1"),
             ["pin", "power_in", "line", ["at", 0, 0, ang], ["length", 0], "hide",
              ["name", Q(net), ["effects", ["font", ["size", 1.27, 1.27]]]],
              ["number", Q("1"), ["effects", ["font", ["size", 1.27, 1.27]]]]]]]
    _pw[net] = (Sym("LTE:" + name, node), vy, hide)
    return _pw[net]

# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, design, sheet, power_nets):
        self.d, self.sh = design, sheet
        self.parts = {p.ref: p for p in sheet.parts}
        self.power_nets = set(power_nets)
        ns = design.net_sheets()
        self.global_nets = {n for n, s in ns.items() if len(s) > 1}
        self.pos = {}            # ref -> (x, y, rot, mirror)
        self.segs = []           # [((x, y), (x, y))]
        self.labels = []         # (x, y, net, (vx, vy))
        self.pw = []             # (x, y, net, 'u' | 'd')
        self.txt = []            # (text, x, y, size, bold)   grid units
        self.rects = []          # (x0, y0, x1, y1)
        self.fofs = {}           # ref -> {'ref': (dx, dy), 'val': (dx, dy)}  mm, text centre relative to the part
        self.hide_val = set()
        self.auto = []           # pins that got an automatic stub
        self.parked = []
        self._done = False

    # ---- lookups
    def _pinpt(self, ref, pin):
        x, y, rot, mir = self.pos[ref]
        ox, oy = xf(rot, mir, pin["x"], pin["y"])
        gx, gy = x + ox / U, y + oy / U
        rx, ry = round(gx), round(gy)
        if abs(gx - rx) > 1e-6 or abs(gy - ry) > 1e-6:
            raise ValueError(f"{ref}.{pin['num']} is off the grid")
        return rx, ry

    def _pin(self, ref, key):
        p = self.parts[ref]
        key = str(key)
        c = [q for q in p.sym.pins if q["num"] == key] or [q for q in p.sym.pins if q["name"] == key]
        if not c:
            raise KeyError(f"{ref}: no pin {key}")
        if len({self._pinpt(ref, q) for q in c}) > 1:
            raise ValueError(f"{ref}.{key}: several pins have this name; use the pin number")
        return c[0]

    def P(self, ref, key):
        """Connection point of a pin."""
        return self._pinpt(ref, self._pin(ref, key))

    def out(self, ref, key):
        """Unit vector pointing away from the symbol body at a pin."""
        q = self._pin(ref, key)
        x, y, rot, mir = self.pos[ref]
        a = math.radians(q["ang"])
        vx, vy = xf(rot, mir, -round(math.cos(a)), -round(math.sin(a)))
        return int(round(vx)), int(round(vy))

    def net(self, ref, key):
        return self.parts[ref].pinnet.get(self._pin(ref, key)["num"])

    # ---- drawing
    def place(self, ref, x, y, rot=0, mirror=None):
        if ref not in self.parts:
            raise KeyError(f"{ref} is not on sheet {self.sh.name}")
        if ref in self.pos:
            raise ValueError(f"{ref} placed twice")
        self.pos[ref] = (x, y, rot, mirror)
        for pin in self.parts[ref].sym.pins:
            self._pinpt(ref, pin)
        return (x, y)

    def wire(self, *pts, first="h"):
        """Wire through the points; a bend is inserted between points that are not aligned
        (horizontal run first, or vertical first with first='v')."""
        pts = [tuple(p) for p in pts]
        cur = pts[0]
        for nxt in pts[1:]:
            if cur[0] != nxt[0] and cur[1] != nxt[1]:
                mid = (nxt[0], cur[1]) if first == "h" else (cur[0], nxt[1])
                self._seg(cur, mid)
                cur = mid
            self._seg(cur, nxt)
            cur = nxt
        return cur

    def go(self, pt, spec):
        """Wire from pt along relative moves, e.g. 'r10 d4 l2'.  Returns the end point."""
        cur = tuple(pt)
        for tok in spec.split():
            n = int(tok[1:])
            dx, dy = {"r": (1, 0), "l": (-1, 0), "u": (0, -1), "d": (0, 1)}[tok[0]]
            nxt = (cur[0] + dx * n, cur[1] + dy * n)
            self._seg(cur, nxt)
            cur = nxt
        return cur

    def _seg(self, a, b):
        if a != b:
            if a[0] != b[0] and a[1] != b[1]:
                raise ValueError(f"diagonal wire {a} {b}")
            self.segs.append((a, b))

    def label(self, pt, net, d="r"):
        """Net label at pt; the text extends towards d ('r', 'l', 'u', 'd')."""
        v = {"r": (1, 0), "l": (-1, 0), "u": (0, -1), "d": (0, 1)}[d] if isinstance(d, str) else d
        if net not in self._nets():
            raise KeyError(f"label {net}: no such net")
        self.labels.append((pt[0], pt[1], net, v))
        return pt

    def power(self, pt, net, d=None):
        """Power symbol at pt ('u' = drawn above the point, 'd' = below)."""
        if d is None:
            d = "d" if net == "GND" else "u"
        if net not in self._nets():
            raise KeyError(f"power {net}: no such net")
        self.pw.append((pt[0], pt[1], net, d))
        return pt

    def name(self, pt, net, v=(1, 0)):
        """Name the net at pt: power symbol for a power net, otherwise a label along v."""
        if net in self.power_nets:
            self.power(pt, net)
        else:
            self.label(pt, net, v)
        return pt

    def stub(self, ref, key, n=2, label=True):
        """Short wire from a pin, away from the body, ending in the net name."""
        a = self.P(ref, key)
        v = self.out(ref, key)
        b = (a[0] + v[0] * n, a[1] + v[1] * n)
        self._seg(a, b)
        if label:
            self.name(b, self.net(ref, key), v)
        return b

    def stubs(self, ref, keys, n=2):
        for k in keys:
            self.stub(ref, k, n)

    def _two(self, ref, x, y, vertical, first):
        p = self.parts[ref]
        pins = sorted({(q["x"], q["y"]): q for q in p.sym.pins}.values(), key=lambda q: q["num"])
        if len(pins) != 2:
            raise ValueError(f"{ref} is not a two-pin part")
        na, nb = p.pinnet.get(pins[0]["num"]), p.pinnet.get(pins[1]["num"])
        if first is None:
            if not vertical:
                sel = 0
            elif nb == "GND":
                sel = 0
            elif na == "GND":
                sel = 1
            elif nb in self.power_nets and na not in self.power_nets:
                sel = 1
            else:
                sel = 0
        elif str(first) in (pins[0]["num"], pins[1]["num"]):
            sel = 0 if str(first) == pins[0]["num"] else 1
        elif first in (na, nb) and na != nb:
            sel = 0 if first == na else 1
        else:
            raise ValueError(f"{ref}: cannot choose the pin for '{first}' (nets {na}, {nb})")
        s = pins[sel]
        for rot in (0, 90, 180, 270):
            ox, oy = xf(rot, None, s["x"], s["y"])
            if (vertical and abs(ox) < 1e-6 and oy < 0) or (not vertical and abs(oy) < 1e-6 and ox < 0):
                break
        else:
            raise ValueError(f"{ref}: no rotation fits")
        self.place(ref, x, y, rot)
        return self._pinpt(ref, s), self._pinpt(ref, pins[1 - sel]), p.pinnet.get(s["num"]), p.pinnet.get(pins[1 - sel]["num"])

    def V(self, ref, x, y, top=None, pwr=True):
        """Two-pin part drawn vertically, centre at (x, y).  top = pin number or net that goes up
        (default: ground at the bottom, a supply rail at the top).  Ends on power nets get a
        power symbol (pwr = True, False, 't' or 'b').  Returns (top point, bottom point)."""
        a, b, na, nb = self._two(ref, x, y, True, top)
        if pwr in (True, "t") and na in self.power_nets:
            self.power(a, na, "u")
        if pwr in (True, "b") and nb in self.power_nets:
            self.power(b, nb, "d")
        return a, b

    def H(self, ref, x, y, left=None):
        """Two-pin part drawn horizontally.  Returns (left point, right point)."""
        a, b, na, nb = self._two(ref, x, y, False, left)
        return a, b

    def hang(self, ref, x, y, top=None):
        """Two-pin part hanging down from a wire at (x, y); a power net at the lower end gets its symbol."""
        return self.V(ref, x, y + 3, top, pwr="b")

    def rise(self, ref, x, y, top=None):
        """Two-pin part standing on the point (x, y); a power net at the upper end gets its symbol."""
        return self.V(ref, x, y - 3, top, pwr="t")

    def tp(self, ref, pt, d="u"):
        """Test point (or any one-pin symbol drawn above its pin) with its pin at pt."""
        self.place(ref, pt[0], pt[1], {"u": 0, "l": 90, "d": 180, "r": 270}[d])
        if self.parts[ref].pinnet.get("1") in self.power_nets:
            self.hide_val.add(ref)
        return pt

    def flag(self, net, pt, d="u"):
        """Place the PWR_FLAG of a net (tells the ERC the net is powered)."""
        for r, p in self.parts.items():
            if r.startswith("#FLG") and r not in self.pos and p.pinnet.get("1") == net:
                self.place(r, pt[0], pt[1], 0 if d == "u" else 180)
                self.hide_val.add(r)
                return pt
        raise KeyError(f"no free PWR_FLAG for {net} on this sheet")

    def flagblock(self, x, y, nets, dx=12):
        """Row of PWR_FLAG symbols, each tied to the power symbol of its net (ERC only)."""
        for i, net in enumerate(nets):
            px = x + i * dx
            if net == "GND":
                self.power((px, y), net)
                self.flag(net, (px, y))
            else:
                self.power((px, y), net)
                self.wire((px, y), (px + 4, y))
                self.flag(net, (px + 4, y))

    def text(self, s, x, y, size=1.5, bold=False):
        self.txt.append((s, x, y, size, bold))

    def title(self, s, x, y, size=2.2):
        self.txt.append((s, x, y, size, True))

    def rect(self, x0, y0, x1, y1):
        self.rects.append((x0, y0, x1, y1))

    def fields(self, ref, ref_at=None, val_at=None, hide_val=False):
        """Override the position of the reference / value text (mm, centre of the text,
        relative to the part position)."""
        o = self.fofs.setdefault(ref, {})
        if ref_at is not None:
            o["ref"] = ref_at
        if val_at is not None:
            o["val"] = val_at
        if hide_val:
            self.hide_val.add(ref)

    # ---- completion
    def _nets(self):
        if not hasattr(self.d, "_netcache"):
            self.d._netcache = self.d.netlist()
        return self.d._netcache

    def _on_wire(self, pt):
        for a, b in self.segs:
            if a[0] == b[0] == pt[0] and min(a[1], b[1]) <= pt[1] <= max(a[1], b[1]):
                return True
            if a[1] == b[1] == pt[1] and min(a[0], b[0]) <= pt[0] <= max(a[0], b[0]):
                return True
        return False

    def finish(self, park=(16, 200), cols=10, dx=30, dy=12):
        """Park parts that were not placed, mark unconnected pins, add stubs with net names to
        pins that are not wired.  Returns the list of pins that were completed automatically."""
        if self._done:
            return self.auto
        self._done = True
        todo = [r for r in self.parts if r not in self.pos]
        for i, r in enumerate(todo):
            self.place(r, park[0] + (i % cols) * dx, park[1] + (i // cols) * dy)
            self.parked.append(r)
        pinpts = {}
        for ref, p in self.parts.items():
            for pin in p.sym.pins:
                pinpts.setdefault(self._pinpt(ref, pin), set()).add(ref)
        marks = {(x, y) for x, y, _, _ in self.labels} | {(x, y) for x, y, _, _ in self.pw}
        self.nc = []
        for ref, p in self.parts.items():
            seen = set()
            for pin in p.sym.pins:
                pt = self._pinpt(ref, pin)
                if pt in seen:
                    continue
                seen.add(pt)
                if pin["num"] in p.nc and pin["num"] not in p.pinnet:
                    self.nc.append(pt)
                    continue
                if pt in marks or len(pinpts[pt]) > 1 or self._on_wire(pt):
                    continue
                self.stub(ref, pin["num"], 2)
                self.auto.append(f"{ref}.{pin['num']}")
        return self.auto

    def resolve(self):
        """Split the wires at every connection point and find the junctions."""
        pts = set()
        for a, b in self.segs:
            pts.add(a); pts.add(b)
        pins = {}
        for ref, p in self.parts.items():
            for pin in p.sym.pins:
                pins.setdefault(self._pinpt(ref, pin), set()).add(ref)
        for x, y, _, _ in self.labels:
            pts.add((x, y))
        for x, y, _, _ in self.pw:
            pts.add((x, y))
        pts |= set(pins)
        out = set()
        for a, b in self.segs:
            if a[0] == b[0]:
                cut = sorted({p for p in pts if p[0] == a[0] and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])})
            else:
                cut = sorted({p for p in pts if p[1] == a[1] and min(a[0], b[0]) <= p[0] <= max(a[0], b[0])})
            for p, q in zip(cut, cut[1:]):
                out.add((p, q))
        ends = {}
        for p, q in out:
            ends[p] = ends.get(p, 0) + 1
            ends[q] = ends.get(q, 0) + 1
        npw = {}
        for x, y, _, _ in self.pw:
            npw[(x, y)] = npw.get((x, y), 0) + 1
        junc = set()
        for p, n in ends.items():
            others = len(pins.get(p, ())) + npw.get(p, 0)
            if n >= 3 or (n >= 2 and others >= 1):
                junc.add(p)
        return sorted(out), sorted(junc)


# ---------------------------------------------------------------- check
def netcheck(design, canvases):
    """Compare the drawn connectivity with the circuit definition.  Returns a list of problems."""
    par = {}
    def fnd(a):
        par.setdefault(a, a)
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    def uni(a, b):
        a, b = fnd(a), fnd(b)
        if a != b:
            par[a] = b
    want = design.netlist()
    node = {}
    nc = []
    probs = []
    for c in canvases:
        s = c.sh.name
        segs, _ = c.resolve()
        for a, b in segs:
            uni((s, a), (s, b))
        for x, y, net, _ in c.labels:
            uni((s, (x, y)), ("G", net) if net in c.global_nets or net in c.power_nets else ("L", s, net))
        for x, y, net, _ in c.pw:
            uni((s, (x, y)), ("G", net))
        for ref, p in c.parts.items():
            for pin in p.sym.pins:
                pt = (s, c._pinpt(ref, pin))
                fnd(pt)
                if ref.startswith("#"):
                    if pin["num"] in p.pinnet:
                        node[("flag", ref, p.pinnet[pin["num"]])] = pt
                elif pin["num"] in p.pinnet:
                    node[(ref, pin["num"])] = pt
                else:
                    nc.append((ref, pin["num"], pt))
    groups = {}
    for k, pt in node.items():
        if k[0] != "flag":
            groups.setdefault(fnd(pt), set()).add(k)
    for ref, num, pt in nc:
        g = groups.get(fnd(pt))
        if g:
            probs.append(f"no-connect pin {ref}.{num} touches {sorted(g)[:4]}")
    for net, pinset in sorted(want.items()):
        missing = [p for p in pinset if p not in node]
        if missing:
            probs.append(f"{net}: pins not drawn {sorted(missing)}")
            continue
        roots = {}
        for p in pinset:
            roots.setdefault(fnd(node[p]), set()).add(p)
        if len(roots) > 1:
            parts = sorted((sorted(f"{r}.{n}" for r, n in g) for g in roots.values()), key=len)
            probs.append(f"{net}: OPEN - drawn as {len(roots)} separate pieces: " + " | ".join(" ".join(g) for g in parts))
        for r in roots:
            extra = groups[r] - pinset
            if extra:
                probs.append(f"{net}: SHORT to " + " ".join(sorted(f"{a}.{b}" for a, b in extra)[:8]))
        gk = ("G", net)
        if gk in par and fnd(gk) not in roots:
            probs.append(f"{net}: a label or power symbol with this name is not on the net")
    for k, pt in node.items():
        if k[0] == "flag":
            net = k[2]
            if fnd(pt) != fnd(node[next(iter(want[net]))]):
                probs.append(f"PWR_FLAG {k[1]} is not on {net}")
    for c in canvases:
        s = c.sh.name
        for x, y, net, _ in c.labels:
            if net not in c.global_nets and net not in c.power_nets:
                if fnd(("L", s, net)) != fnd(node[next(iter(want[net]))]):
                    probs.append(f"{net}: label on sheet {s} is not on the net")
    return probs


# ---------------------------------------------------------------- output
def _lid(lib_id):
    return "LTE:" + lib_id.split(":", 1)[1]

def _libnode(sym):
    node = list(sym.node)
    node[1] = Q(_lid(sym.lib_id))
    return node

def _fieldpos(c, p):
    """((x, y, justify), (x, y, justify), angle) of the reference and value texts (mm)."""
    x, y, rot, mir = c.pos[p.ref]
    px, py = mm(x), mm(y)
    val, rating = splitval(p)
    val += " (DNP)" if p.dnp else ""
    x0, y0, x1, y1 = p.sym.bbox
    cs = [xf(rot, mir, x0, y0), xf(rot, mir, x1, y1)]
    bx0, bx1 = min(q[0] for q in cs), max(q[0] for q in cs)
    by0, by1 = min(q[1] for q in cs), max(q[1] for q in cs)
    npos = len({(q["x"], q["y"]) for q in p.sym.pins})
    fa = 90 if rot in (90, 270) else 0
    wr, wv = textw(p.ref), textw(val)
    k = None
    if npos == 2 and len(p.sym.pins) == 2:
        offs = [xf(rot, mir, q["x"], q["y"]) for q in p.sym.pins]
        if abs(offs[0][0]) < 1e-6:                         # vertical
            ex = max(bx1, 1.0) + 0.9
            if rating:
                r = (px + ex + wr / 2, py - 2.0, None)
                v = (px + ex + wv / 2, py, None)
                k = (px + ex + textw(rating) / 2, py + 2.0, None)
            else:
                r = (px + ex + wr / 2, py - 1.2, None)
                v = (px + ex + wv / 2, py + 1.3, None)
        else:
            r = (px, py + min(by0, -1.0) - 1.4, None)
            v = (px, py + max(by1, 1.0) + 1.5, None)
            if rating:
                k = (px, v[1] + 2.0, None)
    elif npos == 1:
        off = xf(rot, mir, 0, 3.0)                          # body direction of TestPoint / flag / hole
        if p.ref.startswith("#"):
            r = (px, py, None)
            v = (px + off[0] * 1.3, py + off[1] * 1.3 + (0 if off[1] else 0), None)
        elif abs(off[0]) < 1e-6:
            sgn = -1 if off[1] < 0 else 1
            r = (px + 1.6 + wr / 2, py + sgn * 3.6, None)
            v = (px + 1.6 + wv / 2, py + sgn * 1.7, None)
        else:
            sgn = 1 if off[0] > 0 else -1
            r = (px + sgn * 3.3, py - 2.6, None)
            v = (px + sgn * 3.3, py + 2.4, None)
    elif rot == 0 and mir == "y" and npos <= 4:
        ex = -bx0 + 0.6 if False else bx0 - 0.6
        r = (px + ex - wr / 2, py - 1.2, None)
        v = (px + ex - wv / 2, py + 1.3, None)
    elif rot == 0 and mir is None:
        def lp(name, dflt):
            for pr in find(p.sym.node, "property"):
                if str(pr[1]) == name:
                    at = first(pr, "at")
                    eff = first(pr, "effects")
                    j = first(eff, "justify") if eff else None
                    return float(at[1]), float(at[2]), ([str(t) for t in j[1:]] if j else [])
            return dflt
        rx, ry, rj = lp("Reference", (bx0, -by0 + 1.27, ["left", "bottom"]))
        vx, vy, vj = lp("Value", (bx0, -by1 - 1.27, ["left", "top"]))
        r = (px + rx, py - ry, rj)
        v = (px + vx, py - vy, vj)
    else:
        r = (px + bx0 + wr / 2, py + by0 - 3.2, None)
        v = (px + bx0 + wv / 2, py + by0 - 1.3, None)
    o = c.fofs.get(p.ref, {})
    if "ref" in o:
        r = (px + o["ref"][0], py + o["ref"][1], None)
    if "val" in o:
        v = (px + o["val"][0], py + o["val"][1], None)
    return r, v, fa, val, k, rating

def splitval(p):
    """'22u 16V' -> ('22u', '16V') for two-pin parts: the rating is drawn on its own line."""
    t = p.value.split(" ")
    if len(p.sym.pins) == 2 and len(t) == 2 and t[1][-1:] == "V" and t[1][:1].isdigit():
        return t[0], t[1]
    return p.value, ""

def sheet_sexp(design, c, root_uuid, sheet_uuid):
    sh = c.sh
    out = ["kicad_sch", ["version", "20230121"], ["generator", "eeschema"],
           ["uuid", sheet_uuid], ["paper", Q(sh.paper)],
           ["title_block", ["title", Q(f"{design.title} - {sh.title}")], ["date", Q(design.date)],
            ["rev", Q(design.rev)]]]
    libs = ["lib_symbols"]
    seen = []
    for p in sh.parts:
        if p.sym.lib_id not in seen:
            seen.append(p.sym.lib_id)
            libs.append(_libnode(p.sym))
    for net in sorted({n for _, _, n, _ in c.pw}):
        libs.append(pwrsym(net)[0].node)
    out.append(libs)
    body = []
    segs, junc = c.resolve()
    for a, b in segs:
        body.append(["wire", ["pts", ["xy", mm(a[0]), mm(a[1])], ["xy", mm(b[0]), mm(b[1])]],
                     ["stroke", ["width", 0], ["type", "default"]], ["uuid", uid("w", sh.name, a, b)]])
    for p in junc:
        body.append(["junction", ["at", mm(p[0]), mm(p[1])], ["diameter", 0], ["color", 0, 0, 0, 0],
                     ["uuid", uid("j", sh.name, p)]])
    for p in sorted(set(c.nc)):
        body.append(["no_connect", ["at", mm(p[0]), mm(p[1])], ["uuid", uid("nc", sh.name, p)]])
    for i, (x, y, net, v) in enumerate(c.labels):
        kind = "global" if net in c.global_nets else "local"
        body.append(schgen._label(kind, net, mm(x), mm(y), v, (sh.name, "wl", i)))
    for x0, y0, x1, y1 in c.rects:
        body.append(["rectangle", ["start", mm(x0), mm(y0)], ["end", mm(x1), mm(y1)],
                     ["stroke", ["width", 0.15], ["type", "dash"]], ["fill", ["type", "none"]],
                     ["uuid", uid("rect", sh.name, x0, y0, x1, y1)]])
    for txt, x, y, size, bold in c.txt:
        font = ["font", ["size", size, size]]
        if bold:
            font.append("bold")
        body.append(["text", Q(txt), ["at", mm(x), mm(y), 0], ["effects", font, ["justify", "left", "bottom"]],
                     ["uuid", uid("t", sh.name, txt, x, y)]])
    def inst(ref):
        return ["instances", ["project", Q(design.project),
                              ["path", Q(f"/{root_uuid}/{sheet_uuid}"), ["reference", Q(ref)], ["unit", 1]]]]
    def fprop(name, val, pos, fa, hide=False):
        eff = ["effects", ["font", ["size", 1.27, 1.27]]]
        if pos[2]:
            eff.append(["justify"] + pos[2])
        if hide:
            eff.append("hide")
        return ["property", Q(name), Q(val), ["at", round(pos[0], 3), round(pos[1], 3), fa], eff]
    for p in sh.parts:
        x, y, rot, mir = c.pos[p.ref]
        px, py = mm(x), mm(y)
        r, v, fa, val, k, rating = _fieldpos(c, p)
        virtual = p.ref.startswith("#")
        nobom = virtual or p.fp.split(":")[0] in ("TestPoint", "MountingHole", "Jumper")
        s = ["symbol", ["lib_id", Q(_lid(p.sym.lib_id))], ["at", px, py, rot]]
        if mir:
            s.append(["mirror", mir])
        s += [["unit", 1], ["in_bom", "no" if nobom else "yes"], ["on_board", "no" if virtual else "yes"],
              ["dnp", "yes" if p.dnp else "no"], ["uuid", uid("sym", p.ref)],
              fprop("Reference", p.ref, r, fa, virtual),
              fprop("Value", val, v, fa, p.ref in c.hide_val),
              fprop("Footprint", p.fp, (px, py, None), 0, True),
              fprop("Datasheet", "", (px, py, None), 0, True),
              fprop("MPN", p.mpn, (px, py, None), 0, True),
              fprop("Note", p.note, (px, py, None), 0, True)]
        if rating:
            s.append(fprop("Rating", rating, k, fa))
        for pin in p.sym.pins:
            s.append(["pin", Q(pin["num"]), ["uuid", uid("pin", p.ref, pin["num"])]])
        s.append(inst(p.ref))
        body.append(s)
    for i, (x, y, net, dd) in enumerate(c.pw):
        sym, vy, hide = pwrsym(net)
        gnd = net == "GND"
        rot = 0 if (dd == "d") == gnd else 180
        px, py = mm(x), mm(y)
        ox, oy = xf(rot, None, 0, vy)
        ref = f"#PWR{sh.name[:2].upper()}{i + 1:03d}"
        s = ["symbol", ["lib_id", Q(sym.lib_id)], ["at", px, py, rot], ["unit", 1],
             ["in_bom", "no"], ["on_board", "no"], ["dnp", "no"], ["uuid", uid("pwr", sh.name, i)],
             fprop("Reference", ref, (px, py, None), 0, True),
             fprop("Value", net, (px + ox, py + oy, None), 0, hide),
             fprop("Footprint", "", (px, py, None), 0, True),
             fprop("Datasheet", "", (px, py, None), 0, True),
             ["pin", Q("1"), ["uuid", uid("pwrpin", sh.name, i)]], inst(ref)]
        body.append(s)
    out += body
    return out

def write(design, canvases, outdir):
    os.makedirs(outdir, exist_ok=True)
    root_uuid = uid("root", design.project)
    root = ["kicad_sch", ["version", "20230121"], ["generator", "eeschema"],
            ["uuid", root_uuid], ["paper", Q("A4")],
            ["title_block", ["title", Q(design.title)], ["date", Q(design.date)], ["rev", Q(design.rev)]],
            ["lib_symbols"]]
    for i, c in enumerate(canvases):
        sh = c.sh
        c.finish()
        su = uid("sheet", sh.name)
        fname = f"{sh.name}.kicad_sch"
        with open(os.path.join(outdir, fname), "w", encoding="utf-8") as f:
            f.write(dump(sheet_sexp(design, c, root_uuid, su)) + "\n")
        x, y = 30 + (i % 3) * 80, 40 + (i // 3) * 50
        root.append(["sheet", ["at", x, y], ["size", 60, 25], ["fields_autoplaced"],
                     ["stroke", ["width", 0.1524], ["type", "solid"]], ["fill", ["color", 0, 0, 0, "0.0000"]],
                     ["uuid", su],
                     ["property", Q("Sheetname"), Q(sh.title), ["at", x, y - 0.7, 0],
                      ["effects", ["font", ["size", 1.27, 1.27]], ["justify", "left", "bottom"]]],
                     ["property", Q("Sheetfile"), Q(fname), ["at", x, y + 25.6, 0],
                      ["effects", ["font", ["size", 1.27, 1.27]], ["justify", "left", "top"]]],
                     ["instances", ["project", Q(design.project),
                                    ["path", Q(f"/{root_uuid}"), ["page", Q(str(i + 2))]]]]])
    for txt, x, y, size, bold in getattr(design, "root_texts", []):
        font = ["font", ["size", size, size]]
        if bold:
            font.append("bold")
        root.append(["text", Q(txt), ["at", x, y, 0], ["effects", font, ["justify", "left", "bottom"]],
                     ["uuid", uid("rt", txt, x, y)]])
    root.append(["sheet_instances", ["path", Q("/"), ["page", Q("1")]]])
    with open(os.path.join(outdir, design.project + ".kicad_sch"), "w", encoding="utf-8") as f:
        f.write(dump(root) + "\n")
    lib = ["kicad_symbol_lib", ["version", "20220914"], ["generator", "kicad_symbol_editor"]]
    names = {}
    for c in canvases:
        for p in c.sh.parts:
            names[_lid(p.sym.lib_id)] = _libnode(p.sym)
        for net in {n for _, _, n, _ in c.pw}:
            names["LTE:" + net] = list(pwrsym(net)[0].node)
    for lib_id in sorted(names):
        node = list(names[lib_id])
        node[1] = Q(lib_id.split(":", 1)[1])
        lib.append(node)
    with open(os.path.join(outdir, "LTE.kicad_sym"), "w", encoding="utf-8") as f:
        f.write(dump(lib) + "\n")
    with open(os.path.join(outdir, "sym-lib-table"), "w", encoding="utf-8") as f:
        f.write('(sym_lib_table\n  (version 7)\n  (lib (name "LTE")(type "KiCad")(uri "${KIPRJMOD}/LTE.kicad_sym")(options "")(descr "symbols of this project"))\n)\n')
    with open(os.path.join(outdir, "fp-lib-table"), "w", encoding="utf-8") as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "LTE")(type "KiCad")(uri "${KIPRJMOD}/LTE.pretty")(options "")(descr "custom footprints of this project"))\n)\n')
    with open(os.path.join(outdir, design.project + ".kicad_pro"), "w", encoding="utf-8") as f:
        f.write('{\n  "meta": {"filename": "%s.kicad_pro", "version": 1},\n  "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},\n  "sheets": [],\n  "text_variables": {}\n}\n' % design.project)
