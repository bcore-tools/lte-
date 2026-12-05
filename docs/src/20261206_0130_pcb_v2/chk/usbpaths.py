"""USB high-speed lines of a routed board: per pair the lengths of D+ and D-, the length difference, how much runs side by side
(centre to centre <= 0.6 mm on the same layer), the length on the back side, vias.  Then writes the path files for usbsi.py.

usage: python3 usbpaths.py board.kicad_pcb <out dir>
Values used in the path model (estimates are marked):
  Zodd 47.8 ohm (0.30 / 0.20 mm side by side) and Z0 57.8 ohm (one line alone), eff. er 3.1 / 3.29: own 2-D field solver
  (imp.py, prepreg 0.2104 mm er 4.4, mask 20 um er 3.5; stack-up estimate)
  ESD TPD4E05U06 line capacitance 0.5 pF typ (TI SLVSBO7O, electrical characteristics)
  switch TC7USB40MU: ON resistance 4.5 ohm typ (p.4), switch terminal ON capacitance 5 pF typ (p.5), split half / half
  via: 0.45 pF each (estimate, H. Johnson formula, pad 0.45 mm, clearance 0.2 mm, board 1.6 mm)
  common-mode choke DLW21SN670SQ2: passes the differential signal (Murata: high coupling, small differential impedance) -> 0 (estimate)
  receiver at the far end: 2 pF (estimate; modem and card traces not known)
"""
import sys, os, json, math, re, collections
import pcbnew
B = pcbnew.LoadBoard(sys.argv[1]); OUT = sys.argv[2]
os.makedirs(OUT, exist_ok=True)
mm = pcbnew.ToMM
def P(p): return (mm(p.x) - 100.0, mm(p.y) - 60.0)
segs = collections.defaultdict(list); vias = collections.Counter()
for t in B.GetTracks():
    if t.GetClass() == "PCB_VIA": vias[t.GetNetname()] += 1
    else: segs[t.GetNetname()].append((B.GetLayerName(t.GetLayer()), P(t.GetStart()), P(t.GetEnd())))

def dseg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; l2 = dx * dx + dy * dy
    s = 0 if l2 == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.hypot(a[0] + s * dx - p[0], a[1] + s * dy - p[1])

def side(n, m, step=0.05):
    """length of net n that lies within 0.6 mm of net m on the same layer"""
    tot = 0.0
    for L, a, b in segs[n]:
        l = math.dist(a, b); k = max(int(l / step), 1)
        other = [(c, d) for L2, c, d in segs[m] if L2 == L]
        for i in range(k):
            p = (a[0] + (b[0] - a[0]) * (i + 0.5) / k, a[1] + (b[1] - a[1]) * (i + 0.5) / k)
            if any(dseg(p, c, d) <= 0.6 for c, d in other):
                tot += l / k
    return tot

length = lambda n, lay=None: sum(math.dist(a, b) for L, a, b in segs[n] if lay is None or L == lay)
names = sorted({n for n in segs})
pairs = []
for n in names:
    m = re.match(r"^(.*_D)P(C?)(\)?)$", n)
    if m:
        q = m.group(1) + "M" + m.group(2) + m.group(3)
        if q in segs:
            pairs.append((n, q))
rows = {}
print(f"{'pair (D+ / D-)':40s} {'D+ mm':>6s} {'D- mm':>6s} {'diff':>5s} {'side by side':>12s} {'on B':>6s} {'vias +/-':>8s}")
for p, q in pairs:
    lp, lq = length(p), length(q)
    sp = side(p, q)
    rows[p] = dict(dm=q, lp=lp, lq=lq, side=sp, back=max(length(p, "B.Cu"), length(q, "B.Cu")), vp=vias[p], vq=vias[q])
    print(f"{p + ' / ' + q.split('/')[-1]:40s} {lp:6.1f} {lq:6.1f} {abs(lp - lq):5.1f} {sp:7.1f} mm {100 * sp / max(lp, 1e-9):3.0f}% {rows[p]['back']:5.1f} {vias[p]:3d}/{vias[q]:<3d}")
json.dump(rows, open(os.path.join(OUT, "usb_pairs.json"), "w"), indent=1)

ZODD, ZSE, ERO, ERS = 47.8, 57.8, 3.1, 3.29
CV, CESD, CREC = 0.45, 0.5, 2.0

def line_items(net, which="max"):
    """which: "max" = both lines as long as the longer one (the symmetric half circuit), "p" / "m" = that line's own length"""
    r = rows[net]
    L = {"max": max(r["lp"], r["lq"]), "p": r["lp"], "m": r["lq"]}[which]
    s = min(r["side"], L); v = {"max": max(r["vp"], r["vq"]), "p": r["vp"], "m": r["vq"]}[which]
    items = []
    if s > 0: items.append(["line", ZODD, round(s / 2, 2), ERO])
    if L - s > 0: items.append(["line", ZSE, round(L - s, 2), ERS])
    if s > 0: items.append(["line", ZODD, round(s / 2, 2), ERO])
    # vias spread: put them between the parts
    vi = [["c", CV]] * v
    out = [items[0]] if items else []
    for it in items[1:]:
        if vi: out.append(vi.pop())
        out.append(it)
    out += vi
    return out

def find(sub):
    for p in rows:
        if p.endswith(sub): return p
    raise KeyError(sub)

SW = [["c", 2.5], ["r", 4.5], ["c", 2.5]]
paths = {
    "pi_usba": ("J5（Raspberry Pi の USB-A 行き）→ FL2 → U6 → モデム（LTE のデータの道）",
                [["c", CESD]] + line_items(find("USBPIA_DPC")) + line_items(find("USBPIA_DP")) + SW + line_items(find("MDM_USB_DP")) + [["c", CREC]]),
    "pc": ("J4（PC 用）→ FL1 → U6 → モデム",
           [["c", CESD]] + line_items(find("USBPC_DPC")) + line_items(find("USBPC_DP")) + [["c", 2.0]] + SW + line_items(find("MDM_USB_DP")) + [["c", CREC]]),
    "pc_pic": ("J6（Pi の USB-C 行き）→ FL3 → U7 → J4（PC 用。LAN 併用のとき）",
               [["c", CESD]] + line_items(find("USBPIC_DPC")) + line_items(find("USBPIC_DP")) + SW + line_items(find("USBPC_DP")) + [["c", 2.0]]
               + line_items(find("USBPC_DPC")) + [["c", CESD], ["c", CREC]]),
}
# length difference D+ - D- summed along each path, and the skew it gives (eff. er about 3.2 -> 5.97 ps/mm)
SEG = {"pi_usba": ["USBPIA_DPC", "USBPIA_DP", "MDM_USB_DP"], "pc": ["USBPC_DPC", "USBPC_DP", "MDM_USB_DP"],
       "pc_pic": ["USBPIC_DPC", "USBPIC_DP", "USBPC_DP", "USBPC_DPC"]}
print("path: D+ total / D- total / difference / skew")
summ = {}
for k, subs in SEG.items():
    lp = sum(rows[find(x)]["lp"] for x in subs); lq = sum(rows[find(x)]["lq"] for x in subs)
    summ[k] = dict(lp=lp, lq=lq, skew_ps=abs(lp - lq) * 1e-3 * math.sqrt(3.2) / 2.998e8 * 1e12)
    print(f"  {k:8s} {lp:6.1f} / {lq:6.1f} mm / {abs(lp - lq):4.1f} mm / {summ[k]['skew_ps']:4.0f} ps")
json.dump(summ, open(os.path.join(OUT, "usb_paths_skew.json"), "w"), indent=1)
# 'pc': the 2.0 pF before U6 is U7's OFF capacitance at its 1D terminal (TC7USB40MU p.5), which hangs on the USBPC lines
# the same paths with each line's own lengths and vias (for the skew run of usbsi.py: path_<k>_fwd_p.json / _m.json)
SEGS = {"pi_usba": [("c", CESD), "USBPIA_DPC", "USBPIA_DP", "SW", "MDM_USB_DP", ("c", CREC)],
        "pc": [("c", CESD), "USBPC_DPC", "USBPC_DP", ("c", 2.0), "SW", "MDM_USB_DP", ("c", CREC)],
        "pc_pic": [("c", CESD), "USBPIC_DPC", "USBPIC_DP", "SW", "USBPC_DP", ("c", 2.0), "USBPC_DPC", ("c", CESD), ("c", CREC)]}
for k, seq in SEGS.items():
    for w in ("p", "m"):
        its = []
        for e in seq:
            its += [list(e)] if isinstance(e, tuple) else (SW if e == "SW" else line_items(find(e), w))
        json.dump(dict(name=paths[k][0] + ("（D+）" if w == "p" else "（D−）"), items=its), open(os.path.join(OUT, f"path_{k}_fwd_{w}.json"), "w"), ensure_ascii=False)
for k, (name, items) in paths.items():
    for d, its in (("fwd", items), ("rev", list(reversed(items)))):
        json.dump(dict(name=name + ("" if d == "fwd" else "（逆向き）"), items=its), open(os.path.join(OUT, f"path_{k}_{d}.json"), "w"), ensure_ascii=False)
print("paths written:", ", ".join(paths))
