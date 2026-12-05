"""2-D field solver (finite differences, Laplace) for surface microstrip lines over a ground plane.
Gives the single-ended impedance of one line and the odd/even/differential impedance of a pair, with solder mask.
usage: python3 imp.py h er t w s [mask_t mask_er]   (mm; h = dielectric between the line and the plane)
Method: capacitance per length with the dielectrics (C) and in air (C0); Z = 1 / (c * sqrt(C * C0))."""
import sys, numpy as np, scipy.sparse as sp, scipy.sparse.linalg as spl

E0, CL = 8.854e-12, 2.998e8

def solve(h, er, t, w, s, mt, mer, pair, G=0.01):
    W = (2 * w + s if pair else w) + 24 * h + 5.0      # domain width (mm)
    Ht = h + t + 16 * h + 3.0                           # domain height above the plane
    nx, ny = int(W / G) + 1, int(Ht / G) + 1
    x = np.arange(nx) * G - W / 2
    y = np.arange(ny) * G                               # y = 0 is the plane
    X, Y = np.meshgrid(x, y, indexing="xy")             # shape (ny, nx)
    # conductors
    def strip(xc):
        return (np.abs(X - xc) <= w / 2 + 1e-9) & (Y >= h - 1e-9) & (Y <= h + t + 1e-9)
    if pair:
        c1, c2 = strip(-(s + w) / 2), strip((s + w) / 2)
    else:
        c1, c2 = strip(0.0), np.zeros_like(X, bool)
    res = {}
    for diel in (True, False):
        eps = np.ones((ny, nx))
        if diel:
            eps[Y < h] = er
            if mt > 0:                                   # mask: conformal layer of thickness mt over substrate and lines
                cond = c1 | c2
                near = np.zeros_like(cond)
                # cells within mt of a conductor or of the substrate top
                from scipy.ndimage import distance_transform_edt
                dist = distance_transform_edt(~cond) * G
                m = ((Y >= h) & (Y < h + mt)) | ((dist <= mt) & ~cond & (Y >= h))
                eps[m] = mer
        caps = {}
        for mode, (v1, v2) in {"odd": (1.0, -1.0), "even": (1.0, 1.0), "single": (1.0, 0.0)}.items():
            if not pair and mode != "single":
                continue
            if pair and mode == "single":
                continue
            fixed = np.zeros((ny, nx), bool); val = np.zeros((ny, nx))
            fixed[0, :] = True                                   # ground plane
            fixed[-1, :] = True; fixed[:, 0] = True; fixed[:, -1] = True   # far boundary at 0 V
            fixed |= c1 | c2
            val[c1] = v1; val[c2] = v2
            idx = -np.ones((ny, nx), int)
            free = ~fixed
            idx[free] = np.arange(free.sum())
            n = free.sum()
            # eps at cell faces (average)
            ex = 0.5 * (eps[:, 1:] + eps[:, :-1])        # between (j, i) and (j, i+1)
            ey = 0.5 * (eps[1:, :] + eps[:-1, :])        # between (j, i) and (j+1, i)
            rows, cols, data = [], [], []
            b = np.zeros(n)
            J, I = np.nonzero(free)
            k = idx[J, I]
            diag = np.zeros(n)
            for dj, di, e in ((0, 1, ex[J, I]), (0, -1, ex[J, I - 1]), (1, 0, ey[J, I]), (-1, 0, ey[J - 1, I])):
                jj, ii = J + dj, I + di
                diag += e
                f = free[jj, ii]
                rows.append(k[f]); cols.append(idx[jj[f], ii[f]]); data.append(-e[f])
                b[~f] += e[~f] * val[jj[~f], ii[~f]]
            rows.append(k); cols.append(k); data.append(diag)
            A = sp.csr_matrix((np.concatenate(data), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n))
            phi = val.copy()
            phi[free] = spl.spsolve(A, b)
            # charge on conductor 1 from the field on a box around it (Gauss), via energy instead: Q = sum over faces
            # energy method: W = 0.5 * sum eps |grad|^2 ; for odd/even each line carries Q, C_line = 2W / (V^2 * nlines)
            gx = np.diff(phi, axis=1) / (G * 1e-3); gy = np.diff(phi, axis=0) / (G * 1e-3)
            Wn = 0.5 * E0 * (np.sum(ex * gx ** 2) + np.sum(ey * gy ** 2)) * (G * 1e-3) ** 2
            nl = 2 if pair else 1
            caps[mode] = 2 * Wn / nl                     # per line, per metre (V = 1)
        res[diel] = caps
    out = {}
    for mode in res[True]:
        C, C0 = res[True][mode], res[False][mode]
        out[mode] = (1 / (CL * np.sqrt(C * C0)), C / C0)
    return out

if __name__ == "__main__":
    a = [float(v) for v in sys.argv[1:]]
    h, er, t, w, s = a[:5]
    mt, mer = (a[5], a[6]) if len(a) > 6 else (0.0, 1.0)
    r = solve(h, er, t, w, s, mt, mer, pair=False)
    print(f"single line w={w}: Z0 = {r['single'][0]:.1f} ohm (eff. er {r['single'][1]:.2f})")
    r = solve(h, er, t, w, s, mt, mer, pair=True)
    zo, ze = r["odd"][0], r["even"][0]
    print(f"pair w={w} s={s}: Zodd {zo:.1f}, Zeven {ze:.1f}, Zdiff = {2*zo:.1f} ohm, Zcommon = {ze/2:.1f} ohm")
