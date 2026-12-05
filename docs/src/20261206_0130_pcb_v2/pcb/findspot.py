"""where does a box of w x h fit on a side: python3 findspot.py fit.json SIDE w h [exclude refs] [near x y]"""
import sys, json, os, math
os.environ.setdefault("V3PLANE", "0")
sys.path.insert(0, ".")
import planB, numpy as np
f = json.load(open(sys.argv[1])); side = sys.argv[2]; w, h = float(sys.argv[3]), float(sys.argv[4])
ex = set(sys.argv[5].split(",")) if len(sys.argv) > 5 and sys.argv[5] else set()
near = tuple(map(float, sys.argv[6:8])) if len(sys.argv) > 7 else None
G = 0.05; W, H = f["W"], f["H"]
nx, ny = int(W / G) + 1, int(H / G) + 1
occ = np.zeros((ny, nx), bool)
def mark(x0, y0, x1, y1):
    occ[max(int(y0 / G), 0):max(int(math.ceil(y1 / G)), 0), max(int(x0 / G), 0):max(int(math.ceil(x1 / G)), 0)] = True
for r, b in f["box"].items():
    if r in ex: continue
    if b[4] == side: mark(*b[:4])
for k in planB.KEEPOUT:
    if k[0] == side: mark(*k[1:5])
# board outline with corner radius 3 and 0.4 margin
yy, xx = np.mgrid[0:ny, 0:nx] * G
m = 0.4
occ |= (xx < m) | (yy < m) | (xx > W - m) | (yy > H - m)
for cx, cy in ((3, 3), (W - 3, 3), (3, H - 3), (W - 3, H - 3)):
    inq = ((xx < 3) if cx == 3 else (xx > W - 3)) & ((yy < 3) if cy == 3 else (yy > H - 3))
    occ |= inq & (np.hypot(xx - cx, yy - cy) > 3 - m)
# summed-area table for fast box test
S = np.zeros((ny + 1, nx + 1), np.int32); S[1:, 1:] = occ.cumsum(0).cumsum(1)
res = []
for (bw, bh) in ((w, h), (h, w)):
    kw, kh = int(math.ceil(bw / G)), int(math.ceil(bh / G))
    tot = S[kh:, kw:] - S[:-kh, kw:] - S[kh:, :-kw] + S[:-kh, :-kw]
    ys, xs = np.nonzero(tot == 0)
    for y, x in zip(ys[::7], xs[::7]):
        cx, cy = x * G + bw / 2, y * G + bh / 2
        d = math.hypot(cx - near[0], cy - near[1]) if near else 0
        res.append((round(d, 1), round(cx, 2), round(cy, 2), bw, bh))
res.sort()
seen = []
for r in res:
    if all(math.hypot(r[1] - s[1], r[2] - s[2]) > 3 for s in seen):
        seen.append(r)
    if len(seen) >= 15: break
for s in seen: print(s)
