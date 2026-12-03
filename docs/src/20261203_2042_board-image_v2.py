#!/usr/bin/env python3
"""Generate the board concept image (top view + stacked front view) as SVG.

All geometry is in millimetres; edit the tables below when a dimension changes.
Usage: python3 -I 20261203_2042_board-image_v2.py out.svg
"""
import sys

S = 11.0            # px per mm, top view
OX, OY = 72, 150    # top-view origin (board top-left corner) in px
BW, BH = 65.0, 56.5

INK = "#1f2933"; MUTED = "#52606d"
BLUE = "#1d4ed8"; BLUE_FILL = "#e6f0ff"
GRAY = "#6b7280"; GRAY_FILL = "#f3f4f6"
CARD_FILL = "#fff7e0"; CARD_STROKE = "#b45309"
BOT = "#7c3aed"     # bottom-side parts (dashed)
FONT = "'IPAPGothic','IPA Pゴシック','Noto Sans CJK JP','Yu Gothic','Meiryo',sans-serif"

# ---- geometry (mm, board coordinates: x right, y down, origin = top-left) ----
HOLES = [(3.5, 4.0), (61.5, 4.0), (3.5, 53.0), (61.5, 53.0)]   # HAT+ fig.2
HDR = dict(x=7.1, y=1.46, w=50.8, h=5.08)                       # 2x20, centre (32.5, 4.0)
CARD_X0, CARD_Y0 = 7.55, 8.5          # card far end (antenna end), top edge
CARD_L, CARD_W = 50.95, 30.0          # EC25 mini PCIe fig.20
SOCK = dict(x=55.0, y=7.7, w=7.4, h=31.6)     # socket body (approx., drawing not verified)
UC_W, UC_D = 8.94, 7.35                       # Neltron 5077CR-16-SMC2-BK-TR drawing
UC_H = 3.26                                   # 4.16 overall minus 0.90 peg (same drawing)
UC_Y = BH - UC_D + 0.9
J_PI_DEV_X = 11.2 - UC_W / 2                  # above the Pi's USB-C (Pi 5 drawing: 11.2)
J_USB_PC_X = 19.0
J_PI_HOST_X = 42.0
VH = dict(x=31.0, y=47.0, w=7.86, h=8.5)      # JST B2P-VH
GH = dict(x=20.0, y=40.0, w=13.25, h=4.95)    # JST BM08B-GHS-TBT
SH4 = dict(x=35.5, y=40.0, w=6.0, h=3.6)      # JST BM04B-SRSS-TB
SH3 = dict(x=43.5, y=40.0, w=5.0, h=3.6)      # JST BM03B-SRSS-TB
CAPS = [(50.5, 40.2, 7.3, 4.3), (50.5, 45.0, 7.3, 4.3)]   # Murata ECAS D case
PWR_ZONE = (3.6, 40.0, 14.9, 8.6)
SIMS = [(0.6, 9.5, 14.35, 11.2), (0.6, 24.5, 14.35, 11.2)]  # nanoSIM (approx.), bottom side
LEDS = [(53.2 + i * 2.0, 50.6) for i in range(3)]
BUTTON = (52.7, 52.3, 5.0, 3.2)


def mm(x, y):
    return OX + x * S, OY + y * S


def rect(x, y, w, h, fill, stroke, sw=2, rx=0, dash=None, opacity=None):
    px, py = mm(x, y)
    a = (f'<rect x="{px:.1f}" y="{py:.1f}" width="{w*S:.1f}" height="{h*S:.1f}" rx="{rx*S:.1f}" '
         f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"')
    if dash:
        a += f' stroke-dasharray="{dash}"'
    if opacity is not None:
        a += f' fill-opacity="{opacity}"'
    return a + "/>"


def circle(x, y, r, fill, stroke, sw=2):
    px, py = mm(x, y)
    return f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r*S:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'


def text(px, py, s, size=17, fill=INK, anchor="start", bold=False):
    w = ' font-weight="bold"' if bold else ""
    return f'<text x="{px:.1f}" y="{py:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}"{w}>{s}</text>'


def badge_px(px, py, n, color=INK):
    return (f'<circle cx="{px:.1f}" cy="{py:.1f}" r="13" fill="#ffffff" stroke="{color}" stroke-width="2"/>'
            f'<text x="{px:.1f}" y="{py+6:.1f}" font-size="17" font-weight="bold" fill="{color}" text-anchor="middle">{n}</text>')


def badge(x, y, n, color=INK):
    px, py = mm(x, y)
    return badge_px(px, py, n, color)


def dim_h(x0, x1, y, label):
    p0, py = mm(x0, y); p1, _ = mm(x1, y)
    return (f'<line x1="{p0:.1f}" y1="{py:.1f}" x2="{p1:.1f}" y2="{py:.1f}" stroke="{MUTED}" stroke-width="1.5" '
            f'marker-start="url(#dm)" marker-end="url(#dm)"/>' + text((p0 + p1) / 2, py - 7, label, 16, MUTED, "middle"))


def dim_v(y0, y1, x, label):
    px, p0 = mm(x, y0); _, p1 = mm(x, y1)
    cx, cy = px - 9, (p0 + p1) / 2
    return (f'<line x1="{px:.1f}" y1="{p0:.1f}" x2="{px:.1f}" y2="{p1:.1f}" stroke="{MUTED}" stroke-width="1.5" '
            f'marker-start="url(#dm)" marker-end="url(#dm)"/>'
            f'<text x="{cx:.1f}" y="{cy:.1f}" font-size="16" fill="{MUTED}" text-anchor="middle" '
            f'transform="rotate(-90 {cx:.1f} {cy:.1f})">{label}</text>')


def box(d, fill="#ffffff", stroke=INK, sw=2, rx=0.4):
    return rect(d["x"], d["y"], d["w"], d["h"], fill, stroke, sw, rx)


def centre(d):
    return d["x"] + d["w"] / 2, d["y"] + d["h"] / 2


def top_view():
    o = [text(OX, OY - 62, "上から見た図（実寸比）", 22, INK, bold=True)]
    o.append(rect(0, 0, BW, BH, BLUE_FILL, BLUE, 3, rx=3))
    for hx, hy in HOLES:
        o.append(circle(hx, hy, 3.1, "#ffffff", "#9aa5b1", 1.5))
        o.append(circle(hx, hy, 1.35, "#ffffff", INK, 2))
    o.append(box(HDR))
    for i in range(20):
        for j in range(2):
            o.append(circle(8.37 + i * 2.54, 2.73 + j * 2.54, 0.45, INK, INK, 0))
    for x, y, w, h in SIMS:                                  # bottom side
        o.append(rect(x, y, w, h, "#f5f0ff", BOT, 2, rx=0.5, dash="7 4"))
    x, y, w, h = PWR_ZONE
    o.append(rect(x, y, w, h, "#ffffff", GRAY, 1.5, rx=0.6, dash="4 3"))
    px, py = mm(x + w / 2, y + h / 2)
    o.append(text(px, py - 3, "電源回路", 16, MUTED, "middle"))
    o.append(text(px, py + 17, "（表と裏）", 14, MUTED, "middle"))
    o.append(box(SOCK, "#d9dee4", INK, 2, 0.5))
    o.append(rect(CARD_X0, CARD_Y0, CARD_L, CARD_W, CARD_FILL, CARD_STROKE, 2.5, rx=0.6, opacity=0.9))
    o.append(rect(CARD_X0 + 7.45, CARD_Y0 + 0.5, 32.0, 29.0, "#f1e4b8", CARD_STROKE, 1.2, rx=0.5))
    for sy in (CARD_Y0 + 2.9, CARD_Y0 + CARD_W - 2.9):       # hold-down screws
        o.append(circle(CARD_X0 + 2.9, sy, 1.9, "#ffffff", INK, 2))
        o.append(circle(CARD_X0 + 2.9, sy, 0.6, INK, INK, 0))
    for ay in (8.35, 14.74, 21.13):                          # antenna connectors
        o.append(circle(CARD_X0 + 2.065, CARD_Y0 + ay, 1.0, "#ffffff", CARD_STROKE, 2))
    px, py = mm(CARD_X0 + 7.45 + 16.0, CARD_Y0 + 11.0)
    o.append(text(px, py, "モデムカード", 20, "#7c2d12", "middle", True))
    o.append(text(px, py + 26, "EC25-J（mini PCIe）", 17, "#7c2d12", "middle"))
    o.append(text(px, py + 56, "カードの下に置く部品：", 15, MUTED, "middle"))
    o.append(text(px, py + 76, "監視マイコン、切替 IC", 15, MUTED, "middle"))
    for jx in (J_PI_DEV_X, J_USB_PC_X, J_PI_HOST_X):
        o.append(rect(jx, UC_Y, UC_W, UC_D, "#ffffff", INK, 2, rx=0.4))
    for d in (VH, GH, SH4, SH3):
        o.append(box(d))
    for x, y, w, h in CAPS:
        o.append(rect(x, y, w, h, "#ffffff", INK, 1.5, rx=0.3))
    for lx, ly in LEDS:
        o.append(circle(lx, ly, 0.7, "#fde68a", INK, 1.5))
    bx, by, bw, bh = BUTTON
    o.append(rect(bx, by, bw, bh, "#ffffff", INK, 1.5, rx=0.4))
    # badges
    o.append(badge(32.5, 4.0, 1))
    o.append(badge(*centre(SOCK), 2))
    o.append(badge(J_PI_DEV_X + UC_W / 2, UC_Y + UC_D / 2 - 0.4, 3))
    o.append(badge(J_USB_PC_X + UC_W / 2, UC_Y + UC_D / 2 - 0.4, 4))
    o.append(badge(*centre(VH), 5))
    o.append(badge(J_PI_HOST_X + UC_W / 2, UC_Y + UC_D / 2 - 0.4, 6))
    o.append(badge(*centre(GH), 7))
    o.append(badge(*centre(SH4), 8))
    o.append(badge(*centre(SH3), 9))
    for n, (x, y, w, h) in zip((10, 11), SIMS):
        o.append(badge(x + 3.2, y + h / 2, n, BOT))
    o.append(badge(CARD_X0 + 2.065 + 3.6, CARD_Y0 + 14.74, 12, CARD_STROKE))
    o.append(badge(CAPS[0][0] + 9.4, 44.7, 13))
    o.append(badge(BUTTON[0] + BUTTON[2] / 2, BUTTON[1] + BUTTON[3] / 2, 14))
    # dimensions
    o.append(dim_h(0, BW, -2.6, "65"))
    o.append(dim_v(0, BH, -2.4, "56.5"))
    o.append(dim_h(3.5, 61.5, BH + 2.9, "取付穴の間隔 58"))
    o.append(dim_v(4.0, 53.0, BW + 2.8, "49"))
    return "\n".join(o)


# ---- front view (seen from the USB edge of the board) ----
SS = 6.5                 # px per mm
SX, SY = 1010, 500       # origin: Pi board left end, Pi board underside (z up)
GAP = 16.0               # spacer height (HAT+ spec ch.7)
ZP = 1.4                 # Pi board thickness (approx.)
TB = 1.6                 # LTE board thickness


def sv(x, z):
    return SX + x * SS, SY - z * SS


def srect(x, z, w, h, fill, stroke, sw=2, rx=0, dash=None):
    px, py = sv(x, z + h)
    a = (f'<rect x="{px:.1f}" y="{py:.1f}" width="{w*SS:.1f}" height="{h*SS:.1f}" rx="{rx}" '
         f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"')
    if dash:
        a += f' stroke-dasharray="{dash}"'
    return a + "/>"


def front_view():
    o = [text(900, OY - 62, "横から見た図（Raspberry Pi に重ねたとき。USB の口がある側から）", 22, INK, bold=True)]
    zb = ZP + GAP            # underside of the LTE board
    zt = zb + TB             # top surface of the LTE board
    # Raspberry Pi 5 (85 mm long, connectors overhang 3 mm on the right)
    o.append(srect(0, 0, 85, ZP, GRAY_FILL, GRAY, 2))
    o.append(srect(66.5, ZP, 21.5, 14.5, GRAY_FILL, GRAY, 2, rx=3))
    o.append(srect(11.2 - 4.5, ZP, 9.0, 3.2, GRAY_FILL, GRAY, 2, rx=2))
    for cx in (25.8, 39.2):
        o.append(srect(cx - 3.3, ZP, 6.6, 3.4, GRAY_FILL, GRAY, 1.5, rx=2))
    o.append(srect(21.0, ZP + 4.2, 30.0, 6.3, "#ffffff", GRAY, 1.5, rx=3, dash="5 4"))
    px, py = sv(36.0, ZP + 6.3)
    o.append(text(px, py, "冷却ファン", 14, MUTED, "middle"))
    px, py = sv(77.2, ZP + 6.4)
    o.append(text(px, py, "USB-A・LAN", 14, MUTED, "middle"))
    px, py = sv(42.5, -4.4)
    o.append(text(px, py, "Raspberry Pi（LAN を使うときだけ下に重ねる）", 17, INK, "middle"))
    # spacers and header
    for x in (2.2, 60.2):
        o.append(srect(x, ZP, 2.6, GAP, "#ffffff", INK, 1.5))
    o.append(srect(7.1, ZP, 50.8, GAP, "none", "#9aa5b1", 1.2, dash="3 3"))
    px, py = sv(36.0, ZP + 12.6)
    o.append(text(px, py, "40ピンヘッダー（奥側）", 14, MUTED, "middle"))
    # LTE board
    o.append(srect(0, zb, 65, TB, BLUE_FILL, BLUE, 2.5))
    o.append(srect(0.6, zb - 1.3, 14.35, 1.3, "#f5f0ff", BOT, 1.5, dash="5 3"))      # SIM (bottom side)
    for jx in (J_PI_DEV_X, J_USB_PC_X, J_PI_HOST_X):
        o.append(srect(jx, zt, UC_W, UC_H, "#ffffff", INK, 1.8, rx=2))
    o.append(srect(VH["x"], zt, VH["w"], 3.2, "#ffffff", INK, 1.8))
    o.append(srect(VH["x"] + 1.4, zt + 3.2, 1.14, 7.7, "#ffffff", INK, 1.2))
    o.append(srect(VH["x"] + 5.36, zt + 3.2, 1.14, 7.7, "#ffffff", INK, 1.2))
    o.append(srect(SOCK["x"], zt, SOCK["w"], 5.2, "#d9dee4", INK, 1.8, rx=1))
    o.append(srect(CARD_X0, zt + 3.6, CARD_L, 1.0, CARD_FILL, CARD_STROKE, 2))
    o.append(srect(CARD_X0 + 7.45, zt + 4.6, 32.0, 2.4, "#f1e4b8", CARD_STROKE, 1.2, rx=1))
    # antenna cables
    ax, az = sv(CARD_X0 + 2.0, zt + 5.0)
    o.append(f'<path d="M{ax:.1f},{az:.1f} C{ax-35:.1f},{az-50:.1f} {ax-70:.1f},{az-10:.1f} {ax-92:.1f},{az-52:.1f}" '
             f'fill="none" stroke="{CARD_STROKE}" stroke-width="3"/>')
    o.append(text(ax - 92, az - 62, "アンテナ線（3本）", 15, "#7c2d12", "middle"))
    # cable A: J_PI_DEV -> Pi USB-C (same x, loops in front; drawn as a loop to the left)
    cx, cz = sv(J_PI_DEV_X + 0.4, zt + 1.6)
    dx, dz = sv(11.2 - 4.4, ZP + 1.6)
    o.append(f'<path d="M{cx:.1f},{cz:.1f} C{cx-105:.1f},{cz-6:.1f} {dx-105:.1f},{dz+6:.1f} {dx:.1f},{dz:.1f}" '
             f'fill="none" stroke="{BLUE}" stroke-width="4"/>')
    o.append(text(cx - 86, (cz + dz) / 2 - 4, "ケーブルA", 15, BLUE, "end", True))
    o.append(text(cx - 86, (cz + dz) / 2 + 16, "PC 用の信号", 14, BLUE, "end"))
    # cable B: J_PI_HOST -> Pi USB-A (right end)
    cx, cz = sv(J_PI_HOST_X + UC_W / 2, zt + 3.2)
    dx, dz = sv(88.0, ZP + 9.0)
    o.append(f'<path d="M{cx:.1f},{cz:.1f} C{cx:.1f},{cz-100:.1f} {dx+48:.1f},{cz-130:.1f} {dx+48:.1f},{cz-10:.1f} '
             f'S{dx+48:.1f},{dz:.1f} {dx:.1f},{dz:.1f}" fill="none" stroke="{BLUE}" stroke-width="4"/>')
    px, py = sv(76.5, zt + 8.0)
    o.append(text(px, py, "ケーブルB", 15, BLUE, "middle", True))
    o.append(text(px, py + 20, "モデムの信号", 14, BLUE, "middle"))
    px, py = sv(30.0, zt + 15.5)
    o.append(text(px, py, "LTEモジュール基板 ＋ モデムカード", 17, "#1e3a8a", "middle", True))
    # spacer dimension
    px0, py0 = sv(59.0, ZP); _, py1 = sv(59.0, zb)
    o.append(f'<line x1="{px0:.1f}" y1="{py0:.1f}" x2="{px0:.1f}" y2="{py1:.1f}" stroke="{MUTED}" stroke-width="1.5" '
             f'marker-start="url(#dm)" marker-end="url(#dm)"/>')
    o.append(text(px0 - 8, (py0 + py1) / 2 + 30, "16", 16, MUTED, "end"))
    return "\n".join(o)


LEGEND = [
    (1, INK, "40ピンヘッダー（ソケットは裏面）"),
    (2, INK, "mini PCIe ソケット"),
    (3, INK, "USB：ラズパイの USB-C へ（ケーブルA）"),
    (4, INK, "USB：PC 用（外に出す口）"),
    (5, INK, "DC 入力 9〜28V（VH 2ピン）"),
    (6, INK, "USB：ラズパイの USB-A へ（ケーブルB）"),
    (7, INK, "相手マイコン用 UART（GH 8ピン）"),
    (8, INK, "I2C（SH 4ピン）"),
    (9, INK, "マイコン書き込み用（SH 3ピン）"),
    (10, BOT, "nanoSIM 1（裏面。左端から抜き差し）"),
    (11, BOT, "nanoSIM 2（裏面）"),
    (12, CARD_STROKE, "アンテナ端子（カード上、3個）"),
    (13, INK, "モデム電源のコンデンサ（2個）"),
    (14, INK, "LED 3個と押しボタン"),
]


def legend():
    x0, y0 = 900, 640
    o = [text(x0, y0 - 20, "番号の説明", 20, INK, bold=True)]
    for i, (n, col, s) in enumerate(LEGEND):
        cx = x0 + 14 + (i // 7) * 372
        cy = y0 + 16 + (i % 7) * 33
        o.append(badge_px(cx, cy, n, col))
        o.append(text(cx + 22, cy + 6, s, 15.5, INK))
    return "\n".join(o)


def main(out):
    W, H = 1680, 1010
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">',
         '<defs><marker id="dm" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
         f'<path d="M0,0 L10,5 L0,10 z" fill="{MUTED}"/></marker></defs>',
         f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
         text(40, 50, "LTEモジュール基板 イメージ図（案）v2 ― 部品の配置と重ね方", 30, INK, bold=True),
         text(W - 40, 50, "2026-12-03 作成", 18, MUTED, "end"),
         top_view(), front_view(), legend()]
    notes = [
        "※ 単位は mm。基板外形と取付穴は Raspberry Pi HAT+ 仕様の図2、モデムカードは Quectel の図20、USB の口は Neltron の図面、DC 入力・UART・I2C は JST カタログの寸法で描いた。",
        "※ mini PCIe ソケットと SIM ソケットは図面を確認できておらず、大きさは概略。部品の位置は構想段階で、基板設計（配線）で変わる。紫の破線は裏面の部品。",
        "※ Raspberry Pi なしで使うとき（USB 直結・マイコン接続・電池機器）は、この基板1枚だけで使う。ケーブルA・B は不要。横から見た図の Raspberry Pi 側の高さは概略。",
    ]
    for i, s in enumerate(notes):
        o.append(text(40, H - 80 + i * 27, s, 16, MUTED))
    o.append("</svg>")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(o))


if __name__ == "__main__":
    main(sys.argv[1])
