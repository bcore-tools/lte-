"""Label-style KiCad 7 schematic generator.

A design is a set of sheets; a sheet holds blocks; a block holds parts.
Every pin gets a short wire stub and a net label, so connectivity is by name.
"""
import math, uuid, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import klib
from sexp import Q, dump, find, first

G = 1.27                     # half grid
NS = uuid.UUID("6f3c1b1e-7a55-4b0e-9d54-1f0a5b6c7d8e")

def uid(*key):
    return str(uuid.uuid5(NS, "/".join(str(k) for k in key)))

def snap(v, g=G):
    return round(round(v / g) * g, 4)

ROT = {0: (1, 0, 0, -1), 90: (0, -1, -1, 0), 180: (-1, 0, 0, 1), 270: (0, 1, 1, 0)}

def tf(rot, x, y):
    a, b, c, d = ROT[rot]
    return (a * x + b * y, c * x + d * y)

# ---------------------------------------------------------------- symbols
def _bbox(node, pins):
    xs, ys = [], []
    def walk(n):
        if not isinstance(n, list) or not n:
            return
        if n[0] in ("start", "end", "mid", "xy", "center") and len(n) >= 3:
            try:
                xs.append(float(n[1])); ys.append(float(n[2]))
            except ValueError:
                pass
        elif n[0] in ("property", "pin"):
            return
        for c in n[1:]:
            walk(c)
    walk(node)
    if not xs:
        xs = [p["x"] for p in pins] + [0]; ys = [p["y"] for p in pins] + [0]
    return min(xs), min(ys), max(xs), max(ys)

class Sym:
    def __init__(self, lib_id, node):
        self.lib_id = lib_id
        self.node = node
        self.pins = klib.pins(node)
        self.bbox = _bbox(node, self.pins)      # library coordinates (Y up)

_syms = {}

def libsym(lib_id):
    if lib_id not in _syms:
        lib, name = lib_id.split(":")
        _syms[lib_id] = Sym(lib_id, klib.load(lib, name))
    return _syms[lib_id]

def _prop(name, val, x, y, hide=False, size=1.27, just=None):
    eff = ["effects", ["font", ["size", size, size]]]
    if just:
        eff.append(["justify"] + just)
    if hide:
        eff.append("hide")
    return ["property", Q(name), Q(val), ["at", x, y, 0], eff]

def boxsym(name, left, right, top=(), bottom=(), width=None, ref="U", pitch=2.54):
    """Create a custom box symbol 'LTE:name'.

    left/right/top/bottom: lists of (numbers, pin_name[, etype]); numbers is a
    string or a list of strings (stacked pins).  None inserts a gap.
    """
    lib_id = "LTE:" + name
    if lib_id in _syms:
        return _syms[lib_id]
    def norm(lst):
        out = []
        for e in lst:
            if e is None:
                out.append(None); continue
            nums, pname = e[0], e[1]
            et = e[2] if len(e) > 2 else "passive"
            if isinstance(nums, str):
                nums = [nums]
            out.append((nums, pname, et))
        return out
    left, right, top, bottom = norm(left), norm(right), norm(top), norm(bottom)
    rows = max(len(left), len(right), 1)
    maxl = max([len(e[1]) for e in left if e] + [1])
    maxr = max([len(e[1]) for e in right if e] + [1])
    if width is None:
        width = max((maxl + maxr) * 1.1 + 5, len(name) * 1.1 + 4, (max(len(top), len(bottom)) + 1) * pitch)
    hw = snap(math.ceil(width / 2 / 2.54) * 2.54, 2.54)
    hh = snap(math.ceil(((rows - 1) * pitch / 2 + 2.54) / 2.54) * 2.54, 2.54)
    plen = 2.54
    body = ["symbol", Q(f"{name}_0_1"),
            ["rectangle", ["start", -hw, hh], ["end", hw, -hh],
             ["stroke", ["width", 0.254], ["type", "default"]], ["fill", ["type", "background"]]]]
    unit = ["symbol", Q(f"{name}_1_1")]
    def addpin(nums, pname, et, x, y, ang):
        for k, num in enumerate(nums):
            # stacked extra pins are hidden and passive: a hidden power input pin
            # would create a global net named after the pin
            p = ["pin", et if k == 0 else "passive", "line", ["at", x, y, ang], ["length", plen]]
            if k > 0:
                p.append("hide")
            p += [["name", Q(pname), ["effects", ["font", ["size", 1.27, 1.27]]]],
                  ["number", Q(num), ["effects", ["font", ["size", 1.27, 1.27]]]]]
            unit.append(p)
    y0 = (rows - 1) * pitch / 2
    for i, e in enumerate(left):
        if e: addpin(e[0], e[1], e[2], -hw - plen, snap(y0 - i * pitch), 0)
    for i, e in enumerate(right):
        if e: addpin(e[0], e[1], e[2], hw + plen, snap(y0 - i * pitch), 180)
    for lst, yy, ang in ((top, hh + plen, 270), (bottom, -hh - plen, 90)):
        x0 = -(len(lst) - 1) * pitch / 2
        for i, e in enumerate(lst):
            if e: addpin(e[0], e[1], e[2], snap(x0 + i * pitch), yy, ang)
    node = ["symbol", Q(lib_id), ["in_bom", "yes"], ["on_board", "yes"],
            _prop("Reference", ref, -hw, hh + 1.27, just=["left", "bottom"]),
            _prop("Value", name, -hw + 6.4, hh + 1.27, just=["left", "bottom"]),
            _prop("Footprint", "", 0, 0, hide=True),
            _prop("Datasheet", "", 0, 0, hide=True),
            body, unit]
    s = Sym(lib_id, node)
    _syms[lib_id] = s
    return s

def remapsym(name, lib_id, pinmap, ref=None):
    """Custom symbol 'LTE:name' with the graphics of a library symbol and new pin numbers.
    pinmap: old pin number -> list of new numbers (stacked; the extra ones are hidden)."""
    new_id = "LTE:" + name
    if new_id in _syms:
        return _syms[new_id]
    import copy
    base = libsym(lib_id)
    old = lib_id.split(":")[1]
    def walk(n):
        if not isinstance(n, list):
            return n
        if n and n[0] == "symbol" and isinstance(n[1], str) and str(n[1]).startswith(old + "_"):
            n = [n[0], Q(name + str(n[1])[len(old):])] + n[2:]
        res = []
        for c in n:
            if isinstance(c, list) and c and c[0] == "pin" and first(c, "number") is not None:
                num = str(first(c, "number")[1])
                for k, nn in enumerate(pinmap[num]):
                    q = copy.deepcopy(c)
                    for sub in q:
                        if isinstance(sub, list) and sub[0] == "number":
                            sub[1] = Q(nn)
                    if k > 0:
                        q[1] = "passive"
                        if "hide" not in q:
                            q.insert(5, "hide")
                    res.append(q)
            else:
                res.append(walk(c))
        return res
    node = walk(copy.deepcopy(base.node))
    node[1] = Q(new_id)
    for pr in find(node, "property"):
        if str(pr[1]) == "Value":
            pr[2] = Q(name)
        elif str(pr[1]) == "Reference" and ref:
            pr[2] = Q(ref)
        elif str(pr[1]) == "Footprint":
            pr[2] = Q("")
    s = Sym(new_id, node)
    _syms[new_id] = s
    return s

# ---------------------------------------------------------------- design
class Part:
    def __init__(self, ref, value, sym, nets, fp="", mpn="", note="", dnp=False, rot=0, x=0, y=0, nc=()):
        if fp is None:
            fp = ""
            for pr in find(sym.node, "property"):
                if str(pr[1]) == "Footprint":
                    fp = str(pr[2])
        self.ref, self.value, self.sym, self.fp = ref, value, sym, fp
        self.mpn, self.note, self.dnp, self.rot, self.x, self.y = mpn, note, dnp, rot, x, y
        self.pinnet = {}                      # pin number -> net
        self.nc = set()
        names = {}
        for p in sym.pins:
            names.setdefault(p["name"], []).append(p["num"])
        nums = {p["num"] for p in sym.pins}
        for k, net in nets.items():
            k = str(k)
            if k in nums:
                targets = [k]
            elif k in names:
                targets = names[k]
            else:
                raise KeyError(f"{ref}: no pin '{k}' in {sym.lib_id}")
            for t in targets:
                if net is None:
                    self.nc.add(t)
                else:
                    self.pinnet[t] = net
        # stacked pins share the visible pin's net
        pos = {}
        for p in sym.pins:
            pos.setdefault((p["x"], p["y"]), []).append(p["num"])
        for group in pos.values():
            nets_here = {self.pinnet[n] for n in group if n in self.pinnet}
            if len(nets_here) > 1:
                raise ValueError(f"{ref}: stacked pins {group} on different nets {nets_here}")
            if nets_here:
                net = nets_here.pop()
                for n in group:
                    self.pinnet[n] = net
            elif any(n in self.nc for n in group):
                self.nc.update(group)
        missing = [p["num"] for p in sym.pins if p["num"] not in self.pinnet and p["num"] not in self.nc]
        if missing:
            raise ValueError(f"{ref}: pins without net or NC: {missing}")

class Sheet:
    def __init__(self, name, title, paper="A3"):
        self.name, self.title, self.paper = name, title, paper
        self.parts, self.texts = [], []

class Design:
    def __init__(self, project, title, rev, date):
        self.project, self.title, self.rev, self.date = project, title, rev, date
        self.sheets = []
        self.refs = {}
    def sheet(self, name, title, paper="A3"):
        s = Sheet(name, title, paper)
        self.sheets.append(s)
        return s
    def add(self, sheet, part):
        if part.ref in self.refs:
            raise ValueError("duplicate reference " + part.ref)
        self.refs[part.ref] = part
        sheet.parts.append(part)
        return part
    def flag(self, sheet, net, x, y):
        """Place a PWR_FLAG on a net (tells the ERC that the net is powered)."""
        self._nflag = getattr(self, "_nflag", 0) + 1
        return self.add(sheet, Part(f"#FLG{self._nflag:02d}", "PWR_FLAG", libsym("power:PWR_FLAG"), {"1": net}, x=x, y=y))
    def netlist(self):
        nets = {}
        for p in self.refs.values():
            if p.ref.startswith("#"):
                continue
            for num, net in p.pinnet.items():
                nets.setdefault(net, set()).add((p.ref, num))
        return nets
    def net_sheets(self):
        ns = {}
        for sh in self.sheets:
            for p in sh.parts:
                for net in p.pinnet.values():
                    ns.setdefault(net, set()).add(sh.name)
        return ns

# ---------------------------------------------------------------- output
STUB = 2.54

def _label(kind, net, x, y, vec, key):
    dx, dy = vec
    if dx < 0:   ang, just = 180, ["right", "bottom"]
    elif dx > 0: ang, just = 0, ["left", "bottom"]
    elif dy < 0: ang, just = 90, ["left", "bottom"]
    else:        ang, just = 270, ["right", "bottom"]
    if kind == "global":
        gj = {180: ["right"], 0: ["left"], 90: ["left"], 270: ["right"]}[ang]
        return ["global_label", Q(net), ["shape", "passive"], ["at", x, y, ang],
                ["fields_autoplaced"],
                ["effects", ["font", ["size", 1.27, 1.27]], ["justify"] + gj],
                ["uuid", uid("gl", key)],
                ["property", Q("Intersheetrefs"), Q("${INTERSHEET_REFS}"), ["at", x, y, 0],
                 ["effects", ["font", ["size", 1.27, 1.27]], "hide"]]]
    return ["label", Q(net), ["at", x, y, ang], ["fields_autoplaced"],
            ["effects", ["font", ["size", 1.27, 1.27]], ["justify"] + just],
            ["uuid", uid("ll", key)]]

def sheet_sexp(design, sh, root_uuid, sheet_uuid, page, global_nets):
    out = ["kicad_sch", ["version", "20230121"], ["generator", "eeschema"],
           ["uuid", sheet_uuid], ["paper", Q(sh.paper)],
           ["title_block", ["title", Q(f"{design.title} - {sh.title}")], ["date", Q(design.date)],
            ["rev", Q(design.rev)]]]
    libs = ["lib_symbols"]
    seen = []
    for p in sh.parts:
        if p.sym.lib_id not in seen:
            seen.append(p.sym.lib_id)
            libs.append(p.sym.node)
    out.append(libs)
    body = []
    for p in sh.parts:
        px, py = snap(p.x), snap(p.y)
        done = set()
        for pin in p.sym.pins:
            key = (pin["x"], pin["y"])
            if key in done:
                continue
            done.add(key)
            ox, oy = tf(p.rot, pin["x"], pin["y"])
            ax, ay = snap(px + ox), snap(py + oy)
            a = math.radians(pin["ang"])
            vx, vy = tf(p.rot, -round(math.cos(a)), -round(math.sin(a)))
            if pin["num"] in p.nc and pin["num"] not in p.pinnet:
                body.append(["no_connect", ["at", ax, ay], ["uuid", uid("nc", sh.name, p.ref, pin["num"])]])
                continue
            net = p.pinnet[pin["num"]]
            bx, by = snap(ax + vx * STUB), snap(ay + vy * STUB)
            body.append(["wire", ["pts", ["xy", ax, ay], ["xy", bx, by]],
                         ["stroke", ["width", 0], ["type", "default"]],
                         ["uuid", uid("w", sh.name, p.ref, pin["num"])]])
            kind = "global"
            body.append(_label(kind, net, bx, by, (vx, vy), (sh.name, p.ref, pin["num"])))
    for t in sh.texts:
        txt, x, y, size, bold = t
        font = ["font", ["size", size, size]]
        if bold:
            font.append("bold")
        body.append(["text", Q(txt), ["at", x, y, 0], ["effects", font, ["justify", "left", "bottom"]],
                     ["uuid", uid("t", sh.name, txt, x, y)]])
    for p in sh.parts:
        px, py = snap(p.x), snap(p.y)
        x0, y0, x1, y1 = p.sym.bbox
        cs = [tf(p.rot, x0, y0), tf(p.rot, x1, y1)]
        bx0, bx1 = min(c[0] for c in cs), max(c[0] for c in cs)
        by0, by1 = min(c[1] for c in cs), max(c[1] for c in cs)
        npos = len({(q["x"], q["y"]) for q in p.sym.pins})
        angs = {(q["ang"] + p.rot) % 360 for q in p.sym.pins}
        fa = 90 if p.rot in (90, 270) else 0          # keep field text horizontal
        if npos == 1:
            rpos = (snap(px + 2.54), snap(py - 3.81), ["left", "bottom"])
            vpos = (snap(px + 2.54), snap(py - 1.27), ["left", "bottom"])
        elif npos == 2 and angs <= {0, 180}:
            rpos = (px, snap(py + by0 - 1.5, 0.01), [])
            vpos = (px, snap(py + by1 + 1.5, 0.01), [])
        elif (bx1 - bx0) < 6:                      # narrow connector body: text above, centred
            rpos = (px, snap(py + by0 - 3.6, 0.01), [])
            vpos = (px, snap(py + by0 - 1.6, 0.01), [])
        elif npos <= 4 and (90 in angs or 270 in angs):
            rpos = (snap(px + bx0 - 0.6, 0.01), snap(py - 3.4, 0.01), ["right", "bottom"])
            vpos = (snap(px + bx0 - 0.6, 0.01), snap(py + 1.6, 0.01), ["right", "top"])
        elif 270 in {q["ang"] for q in p.sym.pins}:
            rpos = (snap(px + bx0 - 0.6, 0.01), snap(py + by0 - 2.3, 0.01), ["right", "bottom"])
            vpos = (snap(px + bx0 - 0.6, 0.01), snap(py + by0 - 0.3, 0.01), ["right", "bottom"])
        else:
            rpos = (snap(px + bx0, 0.01), snap(py + by0 - 3.0, 0.01), ["left", "bottom"])
            vpos = (snap(px + bx0, 0.01), snap(py + by0 - 1.0, 0.01), ["left", "bottom"])
        val = p.value + (" (DNP)" if p.dnp else "")
        virtual = p.ref.startswith("#")
        s = ["symbol", ["lib_id", Q(p.sym.lib_id)], ["at", px, py, p.rot], ["unit", 1],
             ["in_bom", "no" if virtual else "yes"], ["on_board", "no" if virtual else "yes"],
             ["dnp", "yes" if p.dnp else "no"],
             ["uuid", uid("sym", p.ref)],
             ["property", Q("Reference"), Q(p.ref), ["at", rpos[0], rpos[1], fa],
              ["effects", ["font", ["size", 1.27, 1.27]]] + ([["justify"] + rpos[2]] if rpos[2] else [])
              + (["hide"] if virtual else [])],
             ["property", Q("Value"), Q(val), ["at", vpos[0], vpos[1], fa],
              ["effects", ["font", ["size", 1.27, 1.27]]] + ([["justify"] + vpos[2]] if vpos[2] else [])],
             ["property", Q("Footprint"), Q(p.fp), ["at", px, py, 0],
              ["effects", ["font", ["size", 1.27, 1.27]], "hide"]],
             ["property", Q("Datasheet"), Q(""), ["at", px, py, 0],
              ["effects", ["font", ["size", 1.27, 1.27]], "hide"]],
             ["property", Q("MPN"), Q(p.mpn), ["at", px, py, 0],
              ["effects", ["font", ["size", 1.27, 1.27]], "hide"]],
             ["property", Q("Note"), Q(p.note), ["at", px, py, 0],
              ["effects", ["font", ["size", 1.27, 1.27]], "hide"]]]
        for pin in p.sym.pins:
            s.append(["pin", Q(pin["num"]), ["uuid", uid("pin", p.ref, pin["num"])]])
        s.append(["instances", ["project", Q(design.project),
                                ["path", Q(f"/{root_uuid}/{sheet_uuid}"),
                                 ["reference", Q(p.ref)], ["unit", 1]]]])
        body.append(s)
    out += body
    return out

def write(design, outdir):
    os.makedirs(outdir, exist_ok=True)
    root_uuid = uid("root", design.project)
    ns = design.net_sheets()
    global_nets = {n for n, s in ns.items() if len(s) > 1}
    root = ["kicad_sch", ["version", "20230121"], ["generator", "eeschema"],
            ["uuid", root_uuid], ["paper", Q("A4")],
            ["title_block", ["title", Q(design.title)], ["date", Q(design.date)], ["rev", Q(design.rev)]],
            ["lib_symbols"]]
    for i, sh in enumerate(design.sheets):
        su = uid("sheet", sh.name)
        fname = f"{sh.name}.kicad_sch"
        with open(os.path.join(outdir, fname), "w", encoding="utf-8") as f:
            f.write(dump(sheet_sexp(design, sh, root_uuid, su, i + 2, global_nets)) + "\n")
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
    for t in getattr(design, "root_texts", []):
        txt, x, y, size, bold = t
        font = ["font", ["size", size, size]]
        if bold: font.append("bold")
        root.append(["text", Q(txt), ["at", x, y, 0], ["effects", font, ["justify", "left", "bottom"]],
                     ["uuid", uid("rt", txt, x, y)]])
    root.append(["sheet_instances", ["path", Q("/"), ["page", Q("1")]]])
    with open(os.path.join(outdir, design.project + ".kicad_sch"), "w", encoding="utf-8") as f:
        f.write(dump(root) + "\n")
    # project symbol library with the custom symbols, and the library tables
    lib = ["kicad_symbol_lib", ["version", "20220914"], ["generator", "kicad_symbol_editor"]]
    for lib_id, sym in sorted(_syms.items()):
        if lib_id.startswith("LTE:"):
            node = list(sym.node)
            node[1] = Q(lib_id.split(":", 1)[1])
            lib.append(node)
    with open(os.path.join(outdir, "LTE.kicad_sym"), "w", encoding="utf-8") as f:
        f.write(dump(lib) + "\n")
    with open(os.path.join(outdir, "sym-lib-table"), "w", encoding="utf-8") as f:
        f.write('(sym_lib_table\n  (version 7)\n  (lib (name "LTE")(type "KiCad")(uri "${KIPRJMOD}/LTE.kicad_sym")(options "")(descr "custom symbols of this project"))\n)\n')
    with open(os.path.join(outdir, "fp-lib-table"), "w", encoding="utf-8") as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "LTE")(type "KiCad")(uri "${KIPRJMOD}/LTE.pretty")(options "")(descr "custom footprints of this project"))\n)\n')
    with open(os.path.join(outdir, design.project + ".kicad_pro"), "w", encoding="utf-8") as f:
        f.write('{\n  "meta": {"filename": "%s.kicad_pro", "version": 1},\n  "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},\n  "sheets": [],\n  "text_variables": {}\n}\n' % design.project)
    return global_nets
