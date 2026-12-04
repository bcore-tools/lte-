import sys, json
sys.path.insert(0, ".")
import fit
from padlib import PROJ
plan = fit.load_plan("planB.py")
f = fit.Fit(PROJ, plan["W"], plan["H"], gap=plan["GAP"])
missing, far = f.run(plan)
print("placed", len(f.place), "failed", f.failed, "missing", missing)
print("far:", " ".join(f"{r}:{c}" for r, c in far))
json.dump(dict(W=f.W, H=f.H, place=f.place, box=f.box, block=f.blockof, keepout=[k for k in f.keepouts if k[5]], failed=f.failed, missing=missing,
               value={r: c["value"] for r, c in f.comps.items()}), open("fitB.json", "w"))
