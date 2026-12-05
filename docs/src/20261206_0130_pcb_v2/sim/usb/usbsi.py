"""USB 2.0 high-speed (480 Mbit/s) signal on the board: differential half circuit (odd mode) in ngspice.

usage: python3 usbsi.py <path.json> <out prefix>
path.json: {"name": ..., "items": [ ["line", Z_ohm, length_mm, eff_er], ["c", pF], ["r", ohm], ... ]}  from driver to receiver
Model (one line of the pair, the other is its mirror image):
  driver   : 0 -> 0.8 V behind 45 ohm (USB 2.0 HS current driver 17.78 mA into 45 || 45 ohm = 400 mV), 10-90 % rise 500 ps
             (USB 2.0 spec 7.1.2.2: HS rise/fall time >= 500 ps), PRBS-7 at 480 Mbit/s
  receiver : 45 ohm to ground (HS termination) and a capacitance given in the path (estimate)
  lines    : lossless (tline), odd-mode impedance: side by side 0.30/0.20 mm -> Zodd; apart -> single-line Z0
Also runs the same path with every line replaced by a matched 45 ohm line of the same delay ("reference") so that the
eye opening lost on the board can be read directly.
With a second path file (the D- line with its own lengths): the D+ and D- half circuits are run separately and added
(v+ + v- = the differential signal, as 2 v for a symmetric pair), so the length difference inside the pair (skew) shows
in the eye.  Coupling between the two lines is still the odd-mode value where they run side by side (estimate).
Outputs <prefix>_eye.png, <prefix>.txt
"""
import sys, json, subprocess, os, math
import numpy as np

UI = 1 / 480e6
TR = 500e-12
N_BITS = 127


def prbs7(n):
    s, out = 0x7F, []
    for _ in range(n):
        b = ((s >> 6) ^ (s >> 5)) & 1
        s = ((s << 1) | b) & 0x7F
        out.append(b)
    return out


def netlist(items, matched=False):
    bits = prbs7(N_BITS)
    # piecewise-linear source: transitions with 10-90 % rise TR (linear ramp of TR/0.8)
    tr = TR / 0.8
    pts, t, lvl = [(0.0, 0.0)], 0.0, 0.0
    for b in bits:
        v = 0.8 if b else 0.0
        if v != lvl:
            pts.append((t, lvl)); pts.append((t + tr, v)); lvl = v
        t += UI
    pts.append((t, lvl))
    pwl = " ".join(f"{a:.4e} {b:.4f}" for a, b in pts)
    L = ["* usb hs half circuit", f"Vs src 0 PWL({pwl})", "Rs src n0 45"]
    node = 0
    for k, it in enumerate(items):
        a, b = f"n{node}", f"n{node + 1}"
        if it[0] == "line":
            z, lmm, er = it[1], it[2], it[3]
            td = lmm * 1e-3 * math.sqrt(er) / 2.998e8
            if matched:
                z = 45.0
            L.append(f"T{k} {a} 0 {b} 0 Z0={z} TD={td:.4e}")
            node += 1
        elif it[0] == "r":
            L.append(f"R{k} {a} {b} {0.001 if matched else it[1]}")
            node += 1
        elif it[0] == "c":
            if not matched:
                L.append(f"C{k} {a} 0 {it[1]}p")
    L.append(f"Rt n{node} 0 45")
    L.append(f".tran 5p {N_BITS * UI:.4e}")
    L.append(".control\nrun\nwrdata out.txt v(n%d)\n.endc\n.end" % node)
    return "\n".join(L), bits


def run(items, matched, wd):
    net, bits = netlist(items, matched)
    open(os.path.join(wd, "c.cir"), "w").write(net)
    subprocess.run(["ngspice", "-b", "c.cir"], cwd=wd, capture_output=True, check=True)
    d = np.loadtxt(os.path.join(wd, "out.txt"))
    return d[:, 0], d[:, 1], bits


def eye(t, v, delay):
    """fold into 2 UI windows after the start-up; return list of (tt, vv) and the vertical opening at the best phase"""
    t0 = delay + 8 * UI
    m = t > t0
    tt = ((t[m] - t0) % (2 * UI)); vv = v[m]
    # opening: at each phase bin, gap between the lowest 'high' and the highest 'low' sample around mid level
    bins = np.linspace(0, 2 * UI, 201)
    mid = 0.5 * (v.max() + v.min())
    best = (-1, 0)
    for i in range(len(bins) - 1):
        s = vv[(tt >= bins[i]) & (tt < bins[i + 1])]
        hi, lo = s[s > mid], s[s <= mid]
        if len(hi) and len(lo):
            op = hi.min() - lo.max()
            if op > best[0]:
                best = (op, 0.5 * (bins[i] + bins[i + 1]))
    # crossing-time spread at the mid level (jitter caused by the board: reflections, capacitance) and over/undershoot
    tc = []
    tm, vm = t[m], v[m]
    for i in range(1, len(vm)):
        if (vm[i - 1] - mid) * (vm[i] - mid) < 0:
            x = tm[i - 1] + (mid - vm[i - 1]) / (vm[i] - vm[i - 1]) * (tm[i] - tm[i - 1])
            tc.append(((x - t0) % UI))
    tc = np.array(tc)
    # unwrap around the mean crossing phase
    c0 = np.angle(np.mean(np.exp(2j * np.pi * tc / UI))) / (2 * np.pi) * UI
    dt = ((tc - c0 + UI / 2) % UI) - UI / 2
    jit = dt.max() - dt.min() if len(dt) else 0.0
    hi_lvl = np.median(vv[vv > mid]); lo_lvl = np.median(vv[vv <= mid])
    over = max(vv.max() - hi_lvl, lo_lvl - vv.min())
    return tt, vv, best + (jit, over)


def draw(res, name, out):
    """two eye diagrams side by side (PIL; no plotting library in this environment)"""
    from PIL import Image, ImageDraw, ImageFont
    F = "/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf"
    f1, f2 = ImageFont.truetype(F, 26), ImageFont.truetype(F, 22)
    W, H, M = 1800, 720, 110
    im = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(im)
    d.text((M, 18), name, font=f1, fill=(20, 20, 20))
    vmax = max(res[k][1].max() for k in res) * 2e3 * 1.1
    vmin = -0.1 * vmax
    pw = (W - 3 * M) // 2
    for i, (key, title) in enumerate((("reference", "整合した線（比較用）"), ("board", "この基板（推定モデル）"))):
        x0, y0, x1, y1 = M + i * (pw + M), 120, M + i * (pw + M) + pw, H - 90
        X = lambda t: x0 + (t / (2 * UI)) * (x1 - x0)
        Y = lambda v: y1 - (v - vmin) / (vmax - vmin) * (y1 - y0)
        for g in range(0, int(vmax) + 1, 100):
            d.line([(x0, Y(g)), (x1, Y(g))], fill=(225, 225, 225)); d.text((x0 - 70, Y(g) - 11), f"{g}", font=f2, fill=(90, 90, 90))
        for k in range(5):
            tx = x0 + k * (x1 - x0) / 4
            d.line([(tx, y0), (tx, y1)], fill=(225, 225, 225))
            d.text((tx - 20, y1 + 10), f"{k * 2 * UI / 4 * 1e9:.2f}", font=f2, fill=(90, 90, 90))
        d.rectangle([x0, y0, x1, y1], outline=(150, 150, 150))
        t, v, tt, vv, (op, ph, jit, over) = res[key]
        for a, b in zip(tt, vv * 2e3):
            d.point((X(a), Y(b)), fill=(42, 93, 176))
        d.text((x0, y0 - 40), f"{title}：開き {op * 2e3:.0f} mV、時間のずれ {jit * 1e12:.0f} ps", font=f1, fill=(20, 20, 20))
        d.text((x0 + pw // 2 - 60, y1 + 45), "時間 (ns)", font=f2, fill=(60, 60, 60))
    d.text((10, H - 40), "縦軸：差動電圧 (mV)", font=f2, fill=(60, 60, 60))
    im.save(out)


def merge_short(items, lmin=2.0):
    """lines shorter than lmin mm slow ngspice down (time step <= delay): add their length to the next line (or the previous one)"""
    out = [list(it) for it in items]
    i = 0
    while i < len(out):
        it = out[i]
        if it[0] == "line" and it[2] < lmin:
            j = next((k for k in range(i + 1, len(out)) if out[k][0] == "line"), None)
            if j is None:
                j = next((k for k in range(i - 1, -1, -1) if out[k][0] == "line"), None)
            if j is not None:
                out[j][2] = round(out[j][2] + it[2], 3)
                del out[i]
                continue
        i += 1
    return out


def main(pj, prefix, pjm=None):
    p = json.load(open(pj))
    p["items"] = merge_short(p["items"])
    wd = os.path.dirname(os.path.abspath(prefix)) or "."
    delay = sum(it[2] * 1e-3 * math.sqrt(it[3]) / 2.998e8 for it in p["items"] if it[0] == "line")
    res = {}
    for key, matched in (("board", False), ("reference", True)):
        t, v, bits = run(p["items"], matched, wd)
        if key == "board" and pjm:                         # D- with its own lengths: v = (v+ + v-) / 2 on a common time grid
            q = json.load(open(pjm)); q["items"] = merge_short(q["items"])
            tm, vm, _ = run(q["items"], False, wd)
            tg = np.arange(0, min(t[-1], tm[-1]), 2e-12)
            v = 0.5 * (np.interp(tg, t, v) + np.interp(tg, tm, vm)); t = tg
            dm = sum(it[2] * 1e-3 * math.sqrt(it[3]) / 2.998e8 for it in q["items"] if it[0] == "line")
            p["skew_ps"] = abs(dm - delay) * 1e12
        res[key] = (t, v) + eye(t, v, delay)
    draw(res, p["name"], prefix + "_eye.png")
    with open(prefix + ".txt", "w") as f:
        f.write(f"{p['name']}\n")
        for it in p["items"]:
            f.write(f"  {it}\n")
        if "skew_ps" in p:
            f.write(f"  D- path with its own lengths: {pjm}; skew in the model {p['skew_ps']:.0f} ps\n")
        for key in ("reference", "board"):
            op, ph, jit, over = res[key][4]
            f.write(f"{key:9s}: eye opening {op * 2e3:.0f} mV (differential, receiver terminated 45 ohm per line), "
                    f"crossing spread {jit * 1e12:.0f} ps p-p, over/undershoot {over * 2e3:.0f} mV\n")
        ratio = res["board"][4][0] / res["reference"][4][0]
        f.write(f"board / reference = {ratio * 100:.0f} %\n")
    print(open(prefix + ".txt").read())


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
