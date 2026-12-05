"""Figure: harmonics of the board's clocks against the EC25-J receive bands (static SVG for a document).
usage: python3 -I harmfig.py out.svg"""
import sys
FONT = "'IPAPGothic','IPA Pゴシック','Noto Sans CJK JP',sans-serif"
INK, MUTED, GRID, BAND, BANDL = "#191919", "#666666", "#e6e6e6", "#eef0f3", "#c9ced6"
HIT, MISS = "#257de0", "#b8b8b8"
BANDS = [("B18・B19・B26", 859, 894, 0), ("B8", 925, 960, 1),
         ("", 1559.05, 1563.15, 0), ("GNSS", 1573.37, 1577.47, 0), ("", 1597.55, 1605.89, 0),
         ("B3", 1805, 1880, 0), ("B1", 2110, 2170, 0), ("B41", 2555, 2655, 0)]
ROWS = [("RP2040 125 MHz（いまの標準）", 125.0), ("RP2040 48 MHz", 48.0), ("QSPI 62.5 MHz（125 MHz の半分）", 62.5),
        ("USB HS 240 / 480 MHz", 240.0), ("水晶 12 MHz", 12.0)]
F0, F1 = 800, 2750
X0, X1 = 250, 1180
def X(f): return X0 + (f - F0) / (F1 - F0) * (X1 - X0)
W, RH, TOP = 1220, 46, 180
H = TOP + RH * len(ROWS) + 120
o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">',
     f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
     f'<text x="24" y="38" font-size="22" fill="{INK}" font-weight="bold">クロックの倍数（高調波）と、モデムの受信帯</text>',
     f'<text x="24" y="64" font-size="14" fill="{MUTED}">灰色の帯＝EC25-J が受信に使う周波数（下り。Quectel の表 20、B41 は 2555〜2655 MHz）と GNSS（北斗 B1I・GPS/みちびき/Galileo・GLONASS の 3 本）。</text>',
     f'<text x="24" y="84" font-size="14" fill="{MUTED}">青の線＝その帯に入る倍数（数字は何倍か）。灰色の短い線＝帯の外。</text>',
     f'<text x="24" y="104" font-size="14" fill="{MUTED}">倍数が帯に入っても、強さが小さければ問題にならない。どれが効くかは試作で測る（7章）。12 MHz は間隔が狭く、どの帯にも必ず入る。</text>']
yb0, yb1 = TOP - 30, TOP + RH * len(ROWS)
for name, lo, hi, lane in BANDS:
    o.append(f'<rect x="{X(lo):.1f}" y="{yb0}" width="{X(hi) - X(lo):.1f}" height="{yb1 - yb0}" fill="{BAND}" stroke="{BANDL}" stroke-width="1"/>')
    if name:
        o.append(f'<text x="{(X(lo) + X(hi)) / 2:.1f}" y="{yb0 - 8 - lane * 15}" font-size="13" fill="{INK}" text-anchor="middle">{name}</text>')
for f in range(1000, F1 + 1, 250):
    o.append(f'<line x1="{X(f):.1f}" y1="{yb1}" x2="{X(f):.1f}" y2="{yb1 + 6}" stroke="{MUTED}"/>')
    o.append(f'<text x="{X(f):.1f}" y="{yb1 + 24}" font-size="13" fill="{MUTED}" text-anchor="middle">{f}</text>')
o.append(f'<text x="{(X0 + X1) / 2}" y="{yb1 + 50}" font-size="14" fill="{MUTED}" text-anchor="middle">周波数（MHz）</text>')
o.append(f'<line x1="{X0}" y1="{yb1}" x2="{X1}" y2="{yb1}" stroke="{MUTED}"/>')
for i, (label, f) in enumerate(ROWS):
    y = TOP + i * RH + RH / 2
    o.append(f'<line x1="{X0}" y1="{y + RH / 2:.1f}" x2="{X1}" y2="{y + RH / 2:.1f}" stroke="{GRID}"/>')
    o.append(f'<text x="{X0 - 12}" y="{y + 5:.1f}" font-size="14" fill="{INK}" text-anchor="end">{label}</text>')
    n = 1
    while n * f <= F1:
        h = n * f
        if h >= F0:
            inb = any(lo <= h <= hi for _, lo, hi, _l in BANDS)
            if inb:
                o.append(f'<line x1="{X(h):.1f}" y1="{y - 14:.1f}" x2="{X(h):.1f}" y2="{y + 14:.1f}" stroke="{HIT}" stroke-width="2"/>')
                if f >= 40:
                    o.append(f'<text x="{X(h) + 3:.1f}" y="{y - 16:.1f}" font-size="11" fill="{INK}">{n}</text>')
            else:
                o.append(f'<line x1="{X(h):.1f}" y1="{y - 6:.1f}" x2="{X(h):.1f}" y2="{y + 6:.1f}" stroke="{MISS}" stroke-width="{1 if f < 40 else 2}"/>')
        n += 1
o.append(f'<text x="24" y="{H - 22}" font-size="12" fill="{MUTED}">USB HS は 480 Mbit/s。0 と 1 が交互に並ぶ部分は 240 MHz の奇数倍、クロックの 480 MHz は 960 MHz（B8 の上端）に出る。降圧の 400 kHz は間隔が細かすぎて描いていない（どの帯にも入る）。</text>')
o.append('</svg>')
open(sys.argv[1], "w").write("\n".join(o))
