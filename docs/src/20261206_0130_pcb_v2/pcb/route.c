/* Grid maze router core (2 routing layers, 45-degree moves, vias).  Used from router.py through ctypes.
 *
 * Maps (one value per grid cell, row-major, W columns):
 *   ownership map (int16):  0 = free, n > 0 = only net n may put a track centre / via centre here, -1 = nobody may
 *   target map   (int16):  n = copper of net n that is already connected ("anchored") lies here
 */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

typedef int16_t cell_t;

static inline void own(cell_t *p, int net) {
    cell_t v = *p;
    if (v == 0) *p = (cell_t)net;
    else if (v != net) *p = -1;
}

static inline double seg_d2(double px, double py, double x0, double y0, double x1, double y1) {
    double dx = x1 - x0, dy = y1 - y0, l2 = dx * dx + dy * dy, t = 0.0;
    if (l2 > 0.0) { t = ((px - x0) * dx + (py - y0) * dy) / l2; if (t < 0) t = 0; else if (t > 1) t = 1; }
    double qx = x0 + t * dx - px, qy = y0 + t * dy - py;
    return qx * qx + qy * qy;
}

/* all cells whose centre is closer than r to the segment; clip = cell window [cx0, cx1] x [cy0, cy1] */
void stamp_seg(cell_t *m, int W, int H, double x0, double y0, double x1, double y1, double r, int net, int cx0, int cy0, int cx1, int cy1) {
    int ax = (int)floor(fmin(x0, x1) - r), bx = (int)ceil(fmax(x0, x1) + r), ay = (int)floor(fmin(y0, y1) - r), by = (int)ceil(fmax(y0, y1) + r);
    if (ax < cx0) ax = cx0; if (ay < cy0) ay = cy0; if (bx > cx1) bx = cx1; if (by > cy1) by = cy1;
    if (ax < 0) ax = 0; if (ay < 0) ay = 0; if (bx > W - 1) bx = W - 1; if (by > H - 1) by = H - 1;
    double r2 = (r - 0.002) * (r - 0.002);
    for (int y = ay; y <= by; y++)
        for (int x = ax; x <= bx; x++)
            if (seg_d2(x, y, x0, y0, x1, y1) < r2) own(&m[(long)y * W + x], net);
}

/* all cells whose centre is closer than r to the rectangle */
void stamp_rect(cell_t *m, int W, int H, double x0, double y0, double x1, double y1, double r, int net, int cx0, int cy0, int cx1, int cy1) {
    int ax = (int)floor(x0 - r), bx = (int)ceil(x1 + r), ay = (int)floor(y0 - r), by = (int)ceil(y1 + r);
    if (ax < cx0) ax = cx0; if (ay < cy0) ay = cy0; if (bx > cx1) bx = cx1; if (by > cy1) by = cy1;
    if (ax < 0) ax = 0; if (ay < 0) ay = 0; if (bx > W - 1) bx = W - 1; if (by > H - 1) by = H - 1;
    double r2 = (r - 0.002) * (r - 0.002);
    for (int y = ay; y <= by; y++) {
        double dy = y < y0 ? y0 - y : (y > y1 ? y - y1 : 0.0);
        for (int x = ax; x <= bx; x++) {
            double dx = x < x0 ? x0 - x : (x > x1 ? x - x1 : 0.0);
            if (dx * dx + dy * dy < r2) own(&m[(long)y * W + x], net);
        }
    }
}

/* same for a byte map: set to 1 */
void mark_disc(uint8_t *m, int W, int H, double x0, double y0, double r, int cx0, int cy0, int cx1, int cy1) {
    int ax = (int)floor(x0 - r), bx = (int)ceil(x0 + r), ay = (int)floor(y0 - r), by = (int)ceil(y0 + r);
    if (ax < cx0) ax = cx0; if (ay < cy0) ay = cy0; if (bx > cx1) bx = cx1; if (by > cy1) by = cy1;
    if (ax < 0) ax = 0; if (ay < 0) ay = 0; if (bx > W - 1) bx = W - 1; if (by > H - 1) by = H - 1;
    double r2 = (r - 0.002) * (r - 0.002);
    for (int y = ay; y <= by; y++)
        for (int x = ax; x <= bx; x++)
            if ((x - x0) * (x - x0) + (y - y0) * (y - y0) < r2) m[(long)y * W + x] = 1;
}

/* ------------------------------------------------------------------ search */
typedef struct { int32_t f, g, s; } HN;
static HN *heap; static long hn, hcap;
static int32_t *G; static uint8_t *PAR; static uint32_t *EP; static uint32_t epoch; static long nalloc;

static void hpush(int32_t f, int32_t g, int32_t s) {
    if (hn == hcap) { hcap = hcap ? hcap * 2 : (1 << 20); heap = (HN *)realloc(heap, hcap * sizeof(HN)); }
    long i = hn++;
    while (i > 0) { long p = (i - 1) >> 1; if (heap[p].f <= f) break; heap[i] = heap[p]; i = p; }
    heap[i].f = f; heap[i].g = g; heap[i].s = s;
}
static HN hpop(void) {
    HN top = heap[0], last = heap[--hn];
    long i = 0;
    for (;;) {
        long c = 2 * i + 1;
        if (c >= hn) break;
        if (c + 1 < hn && heap[c + 1].f < heap[c].f) c++;
        if (heap[c].f >= last.f) break;
        heap[i] = heap[c]; i = c;
    }
    heap[i] = last;
    return top;
}

static const int DX[8] = {1, 1, 0, -1, -1, -1, 0, 1}, DY[8] = {0, 1, 1, 1, 0, -1, -1, -1};
static const int TURN[5] = {0, 5, 16, 80, 100000};

/* maps: st/dy = track-centre legality (static / routed tracks), sv/dv = via-centre legality, vhs/vhd = byte maps "no via" (static / routed),
 * tg = anchored copper, vt = byte map "a via here reaches the plane of this net" (may be NULL).
 * src = nsrc triples (layer, x, y).  rects = nrect quadruples (x0, y0, x1, y1) around the targets for the heuristic (nrect = 0: none).
 * out = path from the end back to the source as triples (layer, x, y).  info: [0] cost, [1] 1 = ends with a via to the plane, [2] expansions.
 * returns the number of path points, 0 = no path. */
int route_search(int W, int H, const cell_t *st0, const cell_t *st1, const cell_t *dy0, const cell_t *dy1,
                 const cell_t *sv0, const cell_t *sv1, const cell_t *dv0, const cell_t *dv1, const uint8_t *vhs, const uint8_t *vhd,
                 const cell_t *tg0, const cell_t *tg1, const uint8_t *vt, int net, int nsrc, const int *src,
                 int soft, int softcost, int viacost, int planevia, int nrect, const int *rects, int layermask, int maxexp,
                 const uint16_t *hs0, const uint16_t *hs1, int *out, int maxout, int *info) {
    long N = (long)W * H;
    const cell_t *st[2] = {st0, st1}, *dy[2] = {dy0, dy1}, *sv[2] = {sv0, sv1}, *dv[2] = {dv0, dv1}, *tg[2] = {tg0, tg1};
    const uint16_t *hs[2] = {hs0, hs1};          /* extra cost per cell: places where connections fought before */
    if (nalloc != 3 * N) {
        free(G); free(PAR); free(EP);
        G = (int32_t *)malloc(3 * N * sizeof(int32_t)); PAR = (uint8_t *)malloc(3 * N); EP = (uint32_t *)calloc(3 * N, sizeof(uint32_t));
        nalloc = 3 * N; epoch = 0;
    }
    epoch++; hn = 0;
    for (int k = 0; k < nsrc; k++) {
        int l = src[3 * k], x = src[3 * k + 1], y = src[3 * k + 2];
        long i = (long)y * W + x, s = l * N + i;
        cell_t v = st[l][i];
        if (v != 0 && v != net) continue;
        EP[s] = epoch; G[s] = 0; PAR[s] = 9;
        hpush(0, 0, (int32_t)s);
    }
    long nexp = 0; long fin = -1;
    while (hn > 0) {
        HN t = hpop();
        long s = t.s;
        if (t.g != G[s]) continue;
        if (s >= 2 * N) { fin = s; break; }
        int l = (int)(s / N); long i = s - l * N;
        int x = (int)(i % W), y = (int)(i / W);
        int p = PAR[s];
        if (tg[l][i] == net && p != 9) { fin = s; break; }
        if (++nexp > maxexp) break;
        /* via legality at this cell */
        int vok = 0, vextra = 0;
        if (!vhs[i]) {
            cell_t a = sv[0][i], b = sv[1][i];
            if ((a == 0 || a == net) && (b == 0 || b == net)) {
                cell_t c = dv[0][i], d = dv[1][i];
                if ((c == 0 || c == net) && (d == 0 || d == net)) vok = !vhd[i];      /* only own vias near: hole spacing is a hard rule */
                else if (soft) { vok = 1; vextra = 4 * softcost; }
            }
        }
        if (vt && vt[i] && vok) {
            long s2 = 2 * N + i; int32_t g2 = t.g + planevia + vextra;
            if (EP[s2] != epoch || g2 < G[s2]) { EP[s2] = epoch; G[s2] = g2; PAR[s2] = (uint8_t)(10 + l); hpush(g2, g2, (int32_t)s2); }
        }
        for (int d = 0; d < 8; d++) {
            int nx = x + DX[d], ny = y + DY[d];
            if (nx < 0 || ny < 0 || nx >= W || ny >= H) continue;
            long j = (long)ny * W + nx;
            cell_t v = st[l][j];
            if (v != 0 && v != net) continue;
            int32_t c = ((d & 1) ? 14 : 10) + hs[l][j];
            cell_t w = dy[l][j];
            if (w != 0 && w != net) { if (!soft) continue; c += softcost; }
            if (p < 8) { int df = d > p ? d - p : p - d; if (df > 4) df = 8 - df; if (df == 4) continue; c += TURN[df]; }
            long s2 = l * N + j; int32_t g2 = t.g + c;
            if (EP[s2] == epoch && g2 >= G[s2]) continue;
            EP[s2] = epoch; G[s2] = g2; PAR[s2] = (uint8_t)d;
            int32_t h = 0;
            if (nrect > 0) {
                int32_t best = 0x7fffffff;
                for (int k = 0; k < nrect; k++) {
                    int ddx = nx < rects[4 * k] ? rects[4 * k] - nx : (nx > rects[4 * k + 2] ? nx - rects[4 * k + 2] : 0);
                    int ddy = ny < rects[4 * k + 1] ? rects[4 * k + 1] - ny : (ny > rects[4 * k + 3] ? ny - rects[4 * k + 3] : 0);
                    int32_t hh = ddx > ddy ? 10 * ddx + 4 * ddy : 10 * ddy + 4 * ddx;
                    if (hh < best) best = hh;
                }
                h = best;
            }
            hpush(g2 + h, g2, (int32_t)s2);
        }
        if (vok && (layermask & 4)) {
            int o = 1 - l;
            cell_t v = st[o][i];
            if (v == 0 || v == net) {
                int32_t c = viacost + vextra + hs[o][i];
                cell_t w = dy[o][i];
                int okk = 1;
                if (w != 0 && w != net) { if (!soft) okk = 0; else c += softcost; }
                if (okk) {
                    long s2 = o * N + i; int32_t g2 = t.g + c;
                    if (EP[s2] != epoch || g2 < G[s2]) {
                        EP[s2] = epoch; G[s2] = g2; PAR[s2] = 8;
                        int32_t h = 0;
                        if (nrect > 0) {
                            int32_t best = 0x7fffffff;
                            for (int k = 0; k < nrect; k++) {
                                int ddx = x < rects[4 * k] ? rects[4 * k] - x : (x > rects[4 * k + 2] ? x - rects[4 * k + 2] : 0);
                                int ddy = y < rects[4 * k + 1] ? rects[4 * k + 1] - y : (y > rects[4 * k + 3] ? y - rects[4 * k + 3] : 0);
                                int32_t hh = ddx > ddy ? 10 * ddx + 4 * ddy : 10 * ddy + 4 * ddx;
                                if (hh < best) best = hh;
                            }
                            h = best;
                        }
                        hpush(g2 + h, g2, (int32_t)s2);
                    }
                }
            }
        }
    }
    info[2] = (int)nexp;
    if (fin < 0) return 0;
    info[0] = G[fin]; info[1] = 0;
    long s = fin; int n = 0;
    if (s >= 2 * N) { info[1] = 1; int l = PAR[s] - 10; s = l * N + (s - 2 * N); }
    for (;;) {
        int l = (int)(s / N); long i = s - l * N;
        if (n >= maxout) return 0;
        out[3 * n] = l; out[3 * n + 1] = (int)(i % W); out[3 * n + 2] = (int)(i / W); n++;
        int p = PAR[s];
        if (p == 9) break;
        if (p < 8) s = l * N + (i - DX[p] - (long)DY[p] * W);
        else s = (1 - l) * N + i;
    }
    return n;
}

/* ------------------------------------------------------------------ tidy up a path
 * A path on one layer (n grid points, consecutive points are neighbours) is replaced by as few straight pieces as possible:
 * from the current point the farthest later point is looked for that can be reached with one straight piece or with one
 * 45-degree bend (straight + diagonal), all on legal cells.  The result is never longer than the path.
 * xy = n pairs (x, y); out = corner points (pairs), returns their number.
 * lead: 1 = leave the first point straight (not diagonally) if possible, e.g. out of a pad. */
static int line_ok(const cell_t *st, const cell_t *dy, int W, int x0, int y0, int x1, int y1, int net) {
    int sx = (x1 > x0) - (x1 < x0), sy = (y1 > y0) - (y1 < y0);
    int x = x0, y = y0;
    for (;;) {
        long i = (long)y * W + x;
        cell_t v = st[i], w = dy[i];
        if ((v != 0 && v != net) || (w != 0 && w != net)) return 0;
        if (x == x1 && y == y1) return 1;
        x += sx; y += sy;
    }
}

int smooth_path(const cell_t *st, const cell_t *dy, int W, int net, int n, const int *xy, int *out, int lead) {
    int m = 0, i = 0;
    int pdx = 0, pdy = 0;                         /* direction of the last piece */
    out[0] = xy[0]; out[1] = xy[1]; m = 1;
    while (i < n - 1) {
        int x0 = xy[2 * i], y0 = xy[2 * i + 1];
        int step = n - 1 - i, found = 0;
        if (step > 600) step = 600;
        while (step >= 2) {
            int j = i + step, x1 = xy[2 * j], y1 = xy[2 * j + 1];
            int dx = x1 - x0, dy_ = y1 - y0;
            int sx = (dx > 0) - (dx < 0), sy = (dy_ > 0) - (dy_ < 0);
            int ax = dx < 0 ? -dx : dx, ay = dy_ < 0 ? -dy_ : dy_;
            int d = ax < ay ? ax : ay;
            if (d == 0 || ax == ay) {                 /* one straight piece */
                if (line_ok(st, dy, W, x0, y0, x1, y1, net)) {
                    out[2 * m] = x1; out[2 * m + 1] = y1; m++;
                    pdx = sx; pdy = sy; i = j; found = 1; break;
                }
            } else {
                /* corner A: diagonal first; corner B: straight first */
                int cax = x0 + d * sx, cay = y0 + d * sy, cbx = x1 - d * sx, cby = y1 - d * sy;
                int stx = ax > ay ? sx : 0, sty = ax > ay ? 0 : sy;           /* direction of the straight piece */
                int okA = line_ok(st, dy, W, x0, y0, cax, cay, net) && line_ok(st, dy, W, cax, cay, x1, y1, net);
                int okB = line_ok(st, dy, W, x0, y0, cbx, cby, net) && line_ok(st, dy, W, cbx, cby, x1, y1, net);
                int useA = -1;
                if (okA && okB) {
                    if (pdx == sx && pdy == sy) useA = 1;                 /* goes on diagonally */
                    else if (pdx == stx && pdy == sty) useA = 0;          /* goes on straight */
                    else useA = (i == 0 && lead) ? 0 : (j == n - 1 ? 1 : 0);
                } else if (okA) useA = 1;
                else if (okB) useA = 0;
                if (useA >= 0) {
                    if (useA) { out[2 * m] = cax; out[2 * m + 1] = cay; m++; pdx = stx; pdy = sty; }
                    else { out[2 * m] = cbx; out[2 * m + 1] = cby; m++; pdx = sx; pdy = sy; }
                    out[2 * m] = x1; out[2 * m + 1] = y1; m++;
                    i = j; found = 1; break;
                }
            }
            step -= (step > 16) ? step / 8 : 1;
        }
        if (!found) {
            int x1 = xy[2 * (i + 1)], y1 = xy[2 * (i + 1) + 1];
            out[2 * m] = x1; out[2 * m + 1] = y1; m++;
            pdx = x1 - x0; pdy = y1 - y0; i++;
        }
    }
    /* drop points inside straight runs */
    int k = 1;
    for (int a = 1; a < m - 1; a++) {
        int ux = out[2 * a] - out[2 * (k - 1)], uy = out[2 * a + 1] - out[2 * (k - 1) + 1];
        int vx = out[2 * (a + 1)] - out[2 * a], vy = out[2 * (a + 1) + 1] - out[2 * a + 1];
        if ((long)ux * vy - (long)uy * vx == 0 && (long)ux * vx + (long)uy * vy > 0) continue;
        out[2 * k] = out[2 * a]; out[2 * k + 1] = out[2 * a + 1]; k++;
    }
    if (m > 1) { out[2 * k] = out[2 * (m - 1)]; out[2 * k + 1] = out[2 * (m - 1) + 1]; k++; }
    return k;
}

/* ------------------------------------------------------------------ search on nl layers (2 or 3: F, B, In2)
 * Same as route_search, but the maps are arrays of nl pointers; lcost[l] = step cost factor of layer l (10 = normal).
 * A via goes from any layer to any other one (through via): it must be legal on all nl layers. */
int route_search_n(int W, int H, int nl, const cell_t **st, const cell_t **dy, const cell_t **sv, const cell_t **dv,
                   const uint8_t *vhs, const uint8_t *vhd, const cell_t **tg, const uint8_t *vt, int net, int nsrc, const int *src,
                   int soft, int softcost, int viacost, int planevia, int nrect, const int *rects, int maxexp,
                   const uint16_t **hs, const int *lcost, int *out, int maxout, int *info) {
    long N = (long)W * H;
    if (nalloc != 4 * N) {
        free(G); free(PAR); free(EP);
        G = (int32_t *)malloc(4 * N * sizeof(int32_t)); PAR = (uint8_t *)malloc(4 * N); EP = (uint32_t *)calloc(4 * N, sizeof(uint32_t));
        nalloc = 4 * N; epoch = 0;
    }
    epoch++; hn = 0;
    long PL = (long)nl * N;                        /* first index of the "reached the plane" states */
    for (int k = 0; k < nsrc; k++) {
        int l = src[3 * k], x = src[3 * k + 1], y = src[3 * k + 2];
        if (l >= nl || lcost[l] < 0) continue;      /* lcost < 0: this net may not run on that layer */
        long i = (long)y * W + x, s = l * N + i;
        cell_t v = st[l][i];
        if (v != 0 && v != net) continue;
        EP[s] = epoch; G[s] = 0; PAR[s] = 9;
        hpush(0, 0, (int32_t)s);
    }
    long nexp = 0; long fin = -1;
    while (hn > 0) {
        HN t = hpop();
        long s = t.s;
        if (t.g != G[s]) continue;
        if (s >= PL) { fin = s; break; }
        int l = (int)(s / N); long i = s - l * N;
        int x = (int)(i % W), y = (int)(i / W);
        int p = PAR[s];
        if (tg[l][i] == net && p != 9) { fin = s; break; }
        if (++nexp > maxexp) break;
        int vok = 0, vextra = 0;
        if (!vhs[i]) {
            int sok = 1, dok = 1;
            for (int q = 0; q < nl; q++) {
                cell_t a = sv[q][i]; if (a != 0 && a != net) sok = 0;
                cell_t c = dv[q][i]; if (c != 0 && c != net) dok = 0;
            }
            if (sok) {
                if (dok) vok = !vhd[i];
                else if (soft) { vok = 1; vextra = 4 * softcost; }
            }
        }
        if (vt && vt[i] && vok) {
            long s2 = PL + i; int32_t g2 = t.g + planevia + vextra;
            if (EP[s2] != epoch || g2 < G[s2]) { EP[s2] = epoch; G[s2] = g2; PAR[s2] = (uint8_t)(10 + l); hpush(g2, g2, (int32_t)s2); }
        }
        for (int d = 0; d < 8; d++) {
            int nx = x + DX[d], ny = y + DY[d];
            if (nx < 0 || ny < 0 || nx >= W || ny >= H) continue;
            long j = (long)ny * W + nx;
            cell_t v = st[l][j];
            if (v != 0 && v != net) continue;
            int32_t c = ((d & 1) ? 14 : 10) * lcost[l] / 10 + hs[l][j];
            cell_t w = dy[l][j];
            if (w != 0 && w != net) { if (!soft) continue; c += softcost; }
            if (p < 8) { int df = d > p ? d - p : p - d; if (df > 4) df = 8 - df; if (df == 4) continue; c += TURN[df]; }
            long s2 = l * N + j; int32_t g2 = t.g + c;
            if (EP[s2] == epoch && g2 >= G[s2]) continue;
            EP[s2] = epoch; G[s2] = g2; PAR[s2] = (uint8_t)d;
            int32_t h = 0;
            if (nrect > 0) {
                int32_t best = 0x7fffffff;
                for (int k = 0; k < nrect; k++) {
                    int ddx = nx < rects[4 * k] ? rects[4 * k] - nx : (nx > rects[4 * k + 2] ? nx - rects[4 * k + 2] : 0);
                    int ddy = ny < rects[4 * k + 1] ? rects[4 * k + 1] - ny : (ny > rects[4 * k + 3] ? ny - rects[4 * k + 3] : 0);
                    int32_t hh = ddx > ddy ? 10 * ddx + 4 * ddy : 10 * ddy + 4 * ddx;
                    if (hh < best) best = hh;
                }
                h = best;
            }
            hpush(g2 + h, g2, (int32_t)s2);
        }
        if (vok) {
            for (int o = 0; o < nl; o++) {
                if (o == l || lcost[o] < 0) continue;
                cell_t v = st[o][i];
                if (v != 0 && v != net) continue;
                int32_t c = viacost + vextra + hs[o][i];
                cell_t w = dy[o][i];
                if (w != 0 && w != net) { if (!soft) continue; c += softcost; }
                long s2 = o * N + i; int32_t g2 = t.g + c;
                if (EP[s2] == epoch && g2 >= G[s2]) continue;
                EP[s2] = epoch; G[s2] = g2; PAR[s2] = (uint8_t)(20 + l);
                int32_t h = 0;
                if (nrect > 0) {
                    int32_t best = 0x7fffffff;
                    for (int k = 0; k < nrect; k++) {
                        int ddx = x < rects[4 * k] ? rects[4 * k] - x : (x > rects[4 * k + 2] ? x - rects[4 * k + 2] : 0);
                        int ddy = y < rects[4 * k + 1] ? rects[4 * k + 1] - y : (y > rects[4 * k + 3] ? y - rects[4 * k + 3] : 0);
                        int32_t hh = ddx > ddy ? 10 * ddx + 4 * ddy : 10 * ddy + 4 * ddx;
                        if (hh < best) best = hh;
                    }
                    h = best;
                }
                hpush(g2 + h, g2, (int32_t)s2);
            }
        }
    }
    info[2] = (int)nexp;
    if (fin < 0) return 0;
    info[0] = G[fin]; info[1] = 0;
    long s = fin; int n = 0;
    if (s >= PL) { info[1] = 1; int l = PAR[s] - 10; s = l * N + (s - PL); }
    for (;;) {
        int l = (int)(s / N); long i = s - l * N;
        if (n >= maxout) return 0;
        out[3 * n] = l; out[3 * n + 1] = (int)(i % W); out[3 * n + 2] = (int)(i / W); n++;
        int p = PAR[s];
        if (p == 9) break;
        if (p < 8) s = l * N + (i - DX[p] - (long)DY[p] * W);
        else s = (long)(p - 20) * N + i;
    }
    return n;
}
