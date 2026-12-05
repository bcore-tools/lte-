import json, sys, os
sys.argv = ["x", "board.json", "/dev/null"]
import router3 as R
board = json.load(open("board.json"))
r = R.Router(board)
jobs = r.make_jobs()
out = []
for job in jobs:
    bad = r.route_job(job, 10**6, hard=False)
    for p in bad:
        n = job["net"]
        out.append((r.nname[n], f'{p["ref"]}.{p["num"]}', p["c"], p["layers"]))
for o in out: print(o)
