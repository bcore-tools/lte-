"""Load symbols from the KiCad symbol libraries (flattening 'extends')."""
import copy, os
from sexp import parse, find, first, Q, dump
# Symbols are read from symcache/ (copies taken from the KiCad 7.0.11 library),
# so the result does not depend on the KiCad version installed.
LIBDIR = os.environ.get("KICAD_SYMBOL_DIR", "/usr/share/kicad/symbols")
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "symcache")
_cache = {}

def _lib(lib):
    if lib not in _cache:
        with open(os.path.join(LIBDIR, lib + ".kicad_sym"), encoding="utf-8") as f:
            _cache[lib] = parse(f.read())
    return _cache[lib]

def load(lib, name):
    """Return a flattened symbol node named 'lib:name'."""
    cf = os.path.join(CACHE, f"{lib}__{name}.sexp")
    if os.path.exists(cf):
        with open(cf, encoding="utf-8") as f:
            return parse(f.read())
    s = _load(lib, name)
    os.makedirs(CACHE, exist_ok=True)
    with open(cf, "w", encoding="utf-8") as f:
        f.write(dump(s) + "\n")
    return s

def _load(lib, name):
    tree = _lib(lib)
    syms = {str(s[1]): s for s in find(tree, "symbol")}
    s = copy.deepcopy(syms[name])
    ext = first(s, "extends")
    if ext is not None:
        parent = copy.deepcopy(syms[str(ext[1])])
        pname = str(parent[1])
        props = {str(p[1]): p for p in find(s, "property")}
        out = []
        for x in parent:
            if isinstance(x, list) and x[0] == "property" and str(x[1]) in props:
                out.append(props[str(x[1])])
            elif isinstance(x, list) and x[0] == "symbol":
                x[1] = Q(str(x[1]).replace(pname, name, 1))
                out.append(x)
            else:
                out.append(x)
        s = out
    s[1] = Q(f"{lib}:{name}")
    return s

def pins(sym):
    """List of dict(num, name, x, y, ang, length, etype) for unit 1 / common."""
    res = []
    for sub in find(sym, "symbol"):
        for p in find(sub, "pin"):
            at = first(p, "at")
            res.append(dict(num=str(first(p, "number")[1]), name=str(first(p, "name")[1]),
                            x=float(at[1]), y=float(at[2]), ang=int(float(at[3])) if len(at) > 3 else 0,
                            length=float(first(p, "length")[1]), etype=str(p[1]),
                            hide=("hide" in p)))
    return res
