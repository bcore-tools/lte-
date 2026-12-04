"""continue from the router state saved after negotiation: repair the last crossings, tidy all tracks, write the result
usage: (same environment variables as the run) python3 finish.py state.pkl out.json"""
import sys, os, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import router3 as R
import __main__
__main__.Router = R.Router
r, jobs = pickle.load(open(sys.argv[1], "rb"))
R.set_size(*r.b["size"])
# no In2 tracks in these rectangles (mm): the main 3.3 V path from buck A to the modem supply switch U4
for rect in [q for q in os.environ.get("BLOCK2", "").split(";") if q]:
    x0, y0, x1, y1 = [float(v) for v in rect.split(",")]
    for k in range(len(R.WIDTHS)):
        r.ST[k][2][int(y0 / R.G):int(y1 / R.G) + 1, int(x0 / R.G):int(x1 / R.G) + 1] = -1
conf = r.in_conflict()
print("jobs in conflict at start:", len(conf), flush=True)
if conf:
    r.repair(rounds=int(os.environ.get("REPAIR", "6")))
    conf = r.in_conflict()
    R.write_out(r, sys.argv[2] + ".repaired", conf, quiet=True)
if not conf:
    pickle.dump((r, jobs), open(sys.argv[2] + ".clean.pkl", "wb"))
    r.refine(jobs, passes=int(os.environ.get("TIDY", "2")))
    conf = r.in_conflict()
    print("after tidy passes: jobs in conflict", len(conf), flush=True)
R.write_out(r, sys.argv[2], conf)
