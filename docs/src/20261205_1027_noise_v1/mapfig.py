"""Figure: noise sources, antenna end of the card and GND vias on board v1 (drawn from the KiCad board).
usage: python3 mapfig.py board.kicad_pcb stitch.json out.svg"""
import sys, json, math
import pcbnew
B = pcbnew.LoadBoard(sys.argv[1]); ST = json.load(open(sys.argv[2]))
mm = pcbnew.ToMM
FONT = "'IPAPGothic','IPA Pゴシック','Noto Sans CJK JP',sans-serif"
INK, MUTED, EDGE = "#191919", "#666666", "#9aa0a6"
NOISE, NOISE_F = "#ec4647", "#fde3e3"     # noise sources
ANT, ANT_F = "#257de0", "#e3effc"         # antenna side
GOOD = "#008a17"
S = 7.0
W, H = 1250, 850
PX = [70, 680]; PY = 150
def X(i, x): return PX[i] + x * S
def Y(y): return PY + y * S
def P(p): return (mm(p.x) - 100.0, mm(p.y) - 60.0)
o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">',
     f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
     f'<text x="24" y="36" font-size="22" font-weight="bold" fill="{INK}">基板 v1：ノイズ源・アンテナ端子・GND ビアの位置（表から見た向き）</text>',
     f'<text x="24" y="62" font-size="14" fill="{MUTED}">左：ノイズを出す部品（赤）とカードのアンテナ端子（青）。右：カードの下の信号線（橙）、いまの GND ビア（黒）、足せる GND ビア 179 個（緑、DRC 0 を確認済み）。</text>',
     f'<text x="24" y="82" font-size="14" fill="{MUTED}">寸法は mm。アンテナ端子の位置は Quectel の図 20、名前（MAIN・GNSS・DIV）は同じ形のカードの写真による（推定）。Raspberry Pi 5 は基板の上半分（y 0〜56）の真下 16 mm にある。</text>']
def outline(i):
    r = 3.0
    o.append(f'<rect x="{X(i, 0)}" y="{Y(0)}" width="{65 * S}" height="{85.5 * S}" rx="{r * S}" fill="#fafafa" stroke="{EDGE}" stroke-width="1.5"/>')
CARD = (7.1, 13.25, 58.0, 43.25)
def card(i, label=True):
    o.append(f'<rect x="{X(i, CARD[0])}" y="{Y(CARD[1])}" width="{(CARD[2] - CARD[0]) * S}" height="{(CARD[3] - CARD[1]) * S}" fill="{ANT_F}" fill-opacity="0.55" stroke="{ANT}" stroke-dasharray="6 4"/>')
    if label:
        o.append(f'<text x="{X(i, 34)}" y="{Y(28.5)}" font-size="14" fill="{ANT}" text-anchor="middle">モデムカード（上に 30 × 51 mm）</text>')
fps = {f.GetReference(): f for f in B.GetFootprints()}
def box(i, ref, fill, stroke, dash=False, label=None, lx=0, ly=0, fs=12):
    f = fps[ref]; bb = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd).BBox()
    if bb.GetWidth() == 0: bb = f.GetBoundingBox(False)
    x0, y0 = mm(bb.GetLeft()) - 100, mm(bb.GetTop()) - 60; x1, y1 = mm(bb.GetRight()) - 100, mm(bb.GetBottom()) - 60
    o.append(f'<rect x="{X(i, x0):.1f}" y="{Y(y0):.1f}" width="{(x1 - x0) * S:.1f}" height="{(y1 - y0) * S:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="1.2" {"stroke-dasharray=\"4 3\"" if dash else ""}/>')
    if label:
        o.append(f'<text x="{X(i, (x0 + x1) / 2 + lx):.1f}" y="{Y((y0 + y1) / 2 + ly) + 4:.1f}" font-size="{fs}" fill="{INK}" text-anchor="middle">{label}</text>')
# ---------------- left panel
i = 0
o.append(f'<text x="{X(i, 0)}" y="{PY - 18}" font-size="16" font-weight="bold" fill="{INK}">ノイズ源とアンテナ</text>')
outline(i)
for ref, f in fps.items():
    if ref in ("J1",): continue
    bb = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd).BBox()
    if bb.GetWidth() == 0: continue
    x0, y0 = mm(bb.GetLeft()) - 100, mm(bb.GetTop()) - 60
    o.append(f'<rect x="{X(i, x0):.1f}" y="{Y(y0):.1f}" width="{mm(bb.GetWidth()) * S:.1f}" height="{mm(bb.GetHeight()) * S:.1f}" fill="none" stroke="#d5d8dc" stroke-width="0.8" {"stroke-dasharray=\"3 2\"" if f.IsFlipped() else ""}/>')
card(i)
box(i, "J1", "#eef0f3", EDGE, label="J1", fs=12)
# antenna connectors (estimate): far end of the card, 6.39 mm apart, centred on the card
for k, (yy, nm) in enumerate(((43.25 - 21.13, "DIV"), (43.25 - 14.74, "GNSS"), (43.25 - 8.35, "MAIN"))):
    cx, cy = 7.1 + 2.055, yy                 # Quectel Mini PCIe HW Design V2.6 fig.20; names from a card photo (EC25-EUX)
    o.append(f'<circle cx="{X(i, cx)}" cy="{Y(cy)}" r="{1.3 * S}" fill="#ffffff" stroke="{ANT}" stroke-width="2"/>')
    o.append(f'<line x1="{X(i, cx - 1.3)}" y1="{Y(cy)}" x2="{X(i, -6)}" y2="{Y(cy + (k - 1) * 3)}" stroke="{ANT}" stroke-width="2.5"/>')
    o.append(f'<text x="{X(i, cx + 2.0)}" y="{Y(cy) + 5}" font-size="13" font-weight="bold" fill="{ANT}">{nm}</text>')
o.append(f'<text x="{X(i, 1)}" y="{Y(9.6)}" font-size="13" fill="{ANT}">アンテナ線は左へ</text>')
o.append(f'<text x="{X(i, 1)}" y="{Y(9.6) + 16}" font-size="13" fill="{ANT}">まっすぐ出す</text>')
for ref, lab, lx, ly in (("U2", "降圧B", 0, 0), ("L1", "L1", 0, 0), ("U1", "降圧A（裏）", 0, -3.1), ("L2", "L2（裏）", 0, 0),
                         ("U9", "RP2040", 0, 0), ("Y1", "水晶", 0, 3.3), ("U14", "Flash（裏）", 0, 2.9), ("J7", "12V", 0, 0)):
    f = fps[ref]
    box(i, ref, NOISE_F, NOISE, dash=f.IsFlipped(), label=lab, lx=lx, ly=ly)
for ref in ("J4", "J5", "J6"):
    box(i, ref, "#fff3e6", "#f47230", label="USB")
for ref, lab in (("C31", "33p"), ("C32", "10p"), ("C30", "100n")):
    f = fps[ref]; p = P(f.GetPosition())
    o.append(f'<circle cx="{X(i, p[0])}" cy="{Y(p[1])}" r="5" fill="#f2a600"/>')
j1 = fps["J1"]
pin2 = [P(p.GetPosition()) for p in j1.Pads() if p.GetNumber() == "2"][0]
o.append(f'<circle cx="{X(i, pin2[0])}" cy="{Y(pin2[1])}" r="5" fill="none" stroke="#f2a600" stroke-width="2.5"/>')
o.append(f'<text x="{X(i, 44)}" y="{Y(46.4)}" font-size="12" fill="{INK}">黄：モデム電源の 10p・33p・100n</text>')
o.append(f'<text x="{X(i, 44)}" y="{Y(46.4) + 15}" font-size="12" fill="{INK}">（J1 の電源ピン◯から 13〜18 mm）</text>')
# distances
def dim(x0, y0, x1, y1, t, dx=0, dy=0):
    o.append(f'<line x1="{X(i, x0)}" y1="{Y(y0)}" x2="{X(i, x1)}" y2="{Y(y1)}" stroke="{MUTED}" stroke-dasharray="3 3"/>')
    o.append(f'<text x="{X(i, (x0 + x1) / 2 + dx)}" y="{Y((y0 + y1) / 2 + dy)}" font-size="12" fill="{MUTED}">{t}</text>')
dim(9.155, 34.9, 21.3, 44.8, "約 16 mm", -15, 6.2)
o.append(f'<text x="{X(i, 0)}" y="{Y(85.5) + 26}" font-size="12" fill="{MUTED}">実線＝表の部品、破線＝裏の部品。赤＝ノイズ源（降圧のスイッチング、</text>')
o.append(f'<text x="{X(i, 0)}" y="{Y(85.5) + 42}" font-size="12" fill="{MUTED}">マイコンのクロック）、橙＝USB の口、灰の枠＝その他の部品。</text>')
# ---------------- right panel
i = 1
o.append(f'<text x="{X(i, 0)}" y="{PY - 18}" font-size="16" font-weight="bold" fill="{INK}">カードの下の配線と GND ビア</text>')
outline(i)
card(i, label=False)
for t in B.GetTracks():
    if t.GetClass() == "PCB_VIA": continue
    a, b = P(t.GetStart()), P(t.GetEnd())
    lay = t.GetLayer()
    if t.GetNetname() == "GND": continue
    col = "#f47230" if lay == pcbnew.F_Cu else ("#c9a0ff" if lay == pcbnew.B_Cu else "#cccccc")
    wdt = 1.6 if lay == pcbnew.F_Cu else 1.0
    o.append(f'<line x1="{X(i, a[0]):.1f}" y1="{Y(a[1]):.1f}" x2="{X(i, b[0]):.1f}" y2="{Y(b[1]):.1f}" stroke="{col}" stroke-width="{wdt}" stroke-linecap="round" opacity="0.9"/>')
for v in B.GetTracks():
    if v.GetClass() == "PCB_VIA" and v.GetNetname() == "GND":
        p = P(v.GetPosition())
        o.append(f'<circle cx="{X(i, p[0]):.1f}" cy="{Y(p[1]):.1f}" r="2.6" fill="{INK}"/>')
for x, y in ST["vias"]:
    o.append(f'<circle cx="{X(i, x):.1f}" cy="{Y(y):.1f}" r="2.6" fill="{GOOD}"/>')
lx, ly = X(i, 0), Y(85.5) + 26
o.append(f'<line x1="{lx}" y1="{ly - 4}" x2="{lx + 22}" y2="{ly - 4}" stroke="#f47230" stroke-width="2"/><text x="{lx + 28}" y="{ly}" font-size="12" fill="{INK}">表の信号線</text>')
o.append(f'<line x1="{lx + 110}" y1="{ly - 4}" x2="{lx + 132}" y2="{ly - 4}" stroke="#c9a0ff" stroke-width="2"/><text x="{lx + 138}" y="{ly}" font-size="12" fill="{INK}">裏の信号線</text>')
o.append(f'<circle cx="{lx + 228}" cy="{ly - 4}" r="3" fill="{INK}"/><text x="{lx + 236}" y="{ly}" font-size="12" fill="{INK}">いまの GND ビア 163</text>')
o.append(f'<circle cx="{lx + 372}" cy="{ly - 4}" r="3" fill="{GOOD}"/><text x="{lx + 380}" y="{ly}" font-size="12" fill="{INK}">足せる GND ビア 179</text>')
o.append(f'<text x="{X(i, 0)}" y="{PY - 2}" font-size="12" fill="{ANT}">青の破線＝カードの範囲。ここを信号線 計 555 mm（表 328・裏 227）が通っている</text>')
o.append('</svg>')
open(sys.argv[3], "w").write("\n".join(o))
