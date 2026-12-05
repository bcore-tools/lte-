"""more repair on a finished negotiation: python3 repair2.py route_X.json.pkl out.json board.json
(run with the same environment as the router run; RSEED / RTRIES / PRAD / REPAIR change the repair)"""
import sys, os, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import router3
import __main__
for _k in dir(router3):                     # the router pickled its objects from __main__
    if not hasattr(__main__, _k):
        setattr(__main__, _k, getattr(router3, _k))
r, jobs = pickle.load(open(sys.argv[1], "rb"))
import json
router3.set_size(*json.load(open(sys.argv[3]))["size"])      # grid size (module globals) from the board file
print("start: jobs in conflict", len(r.in_conflict()), flush=True)
r.repair(rounds=int(os.environ.get("REPAIR", "6")))
conf = r.in_conflict()
router3.write_out(r, sys.argv[2] + ".repaired", conf, quiet=True)
pickle.dump((r, jobs), open(sys.argv[2] + ".pkl", "wb"))         # so that another repair can go on from here
if not conf:
    r.refine(jobs, passes=int(os.environ.get("TIDY", "2")))
    conf = r.in_conflict()
    print("after tidy passes: jobs in conflict", len(conf))
router3.write_out(r, sys.argv[2], conf)
