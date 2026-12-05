"""why does the repair step fail?  load the router state saved after negotiation and look at each crossing job"""
import sys, pickle, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import router3 as router
import __main__; __main__.Router = router.Router
r, jobs = pickle.load(open(sys.argv[1], "rb"))
router.set_size(65.0, 85.5)
NX, G = router.NX, router.G
conf = r.in_conflict()
print("jobs in conflict", len(conf))
for job in conf[: int(sys.argv[2]) if len(sys.argv) > 2 else 8]:
    name = r.nname[job["net"]]
    cc = r.conflict_cells(job)
    pts = [(round(int(i) % NX * G, 1), round(int(i) // NX * G, 1)) for l in (0, 1) for i in cc[l][:1]]
    S = [job] + r.partners(job)
    ids = [i for j in S for i in r.job_conns(j)]
    more = r.rip(ids)
    old = list(r.last_gone)
    S = list({id(j): j for j in S + more}.values())
    alone = r.route_job(job, 0, hard=True)                  # can the job be laid with all its neighbours gone?
    res = "job alone: " + ("OK" if not alone else f"FAILS at {[p['ref'] + '.' + p['num'] for p in alone]}")
    if not alone:
        fails = []
        for j in S:
            if j is job:
                continue
            b = r.route_job(j, 0, hard=True)
            if b:
                fails.append(r.nname[j["net"]] + ":" + ",".join(p["ref"] + "." + p["num"] for p in b))
        res += f" | then the others: {len(S) - 1 - len(fails)} ok, failed {fails}"
    print(f"{name} {job['kind']} at {pts} | {len(S)} jobs taken out | {res}")
    ids2 = [i for j in S for i in r.job_conns(j)]
    if ids2:
        r.rip(ids2)
    r.restore(old)
