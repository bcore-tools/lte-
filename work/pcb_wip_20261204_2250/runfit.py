"""usage: python3 runfit.py <KiCad project folder with lte-module.net> B:22 A   (writes fit_<option>.json next to this file)"""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fit
def run(proj, opt, tag=None, **kw):
    plan = fit.load_plan(os.path.join(HERE, "plan.py"), OPT=opt, **kw)
    f = fit.Fit(proj, plan["W"], plan["H"], gap=plan["GAP"])
    missing, far = f.run(plan)
    st = f.stats()
    print("==", tag or opt, plan["W"], "x", plan["H"], "placed", len(f.place), "failed", f.failed, "not in a block", missing)
    print("   courtyard area used top/back:", float(st["F"]), float(st["B"]), "| far:", " ".join(f"{r}:{c}" for r, c in far))
    STRUCT = ("H1", "H2", "H3", "H4", "H5", "H6", "J1", "J11")
    g = fit.Fit(proj, plan["W"], plan["H"], gap=plan["GAP"])
    for r in STRUCT:
        g.put(r, *plan["FIXED"][r], quiet=True)
    for k in plan["KEEPOUT"]:
        g.block(*k)
    area = {}
    for s_ in "FB":
        free = float((g.occ[s_] == 0).sum()) * fit.RES * fit.RES
        used = sum((b[2] - b[0]) * (b[3] - b[1]) for r, b in f.box.items() if b[4] == s_ and r not in STRUCT)
        area[s_] = (float(round(free, 0)), float(round(used, 0)), float(round(100 * used / free, 0)))
    print("   placeable / used / percent:", area)
    json.dump(dict(area=area, W=f.W, H=f.H, place=f.place, box=f.box, block=f.blockof, keepout=f.keepouts, failed=f.failed, missing=missing,
                   value={r: c["value"] for r, c in f.comps.items()}), open(os.path.join(HERE, f"fit_{tag or opt}.json"), "w"))
    return f
if __name__ == "__main__":
    for a in sys.argv[2:]:
        opt, _, e = a.partition(":")
        run(sys.argv[1], opt, a.replace(":", ""), **({"E": float(e)} if e else {}))
