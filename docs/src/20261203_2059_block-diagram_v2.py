#!/usr/bin/env python3
"""Generate the circuit block diagram (power tree + signal paths) as SVG.

Usage: python3 -I 20261203_2059_block-diagram_v2.py out.svg
"""
import sys

INK = "#1f2933"; MUTED = "#52606d"
BLUE = "#1d4ed8"; BLUE_FILL = "#e6f0ff"
CARD_FILL = "#fff7e0"; CARD_STROKE = "#b45309"
FRAME = "#9aa5b1"
FONT = "'IPAPGothic','IPA Pゴシック','Noto Sans CJK JP','Yu Gothic','Meiryo',sans-serif"
W, H = 1680, 1140
o = []


def text(x, y, s, size=17, fill=INK, anchor="middle", bold=False):
    b = ' font-weight="bold"' if bold else ""
    o.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}"{b}>{s}</text>')


def box(x, y, w, h, lines, kind="blk"):
    fill, stroke, sw = {"blk": (BLUE_FILL, BLUE, 2.5), "con": ("#ffffff", INK, 2),
                        "card": (CARD_FILL, CARD_STROKE, 2.5)}[kind]
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
    n = len(lines)
    y0 = y + h / 2 - (n - 1) * 11 + 6
    for i, s in enumerate(lines):
        text(x + w / 2, y0 + i * 22, s, 17 if i == 0 else 15, INK if i == 0 else MUTED, bold=(i == 0))


def line(pts, both=False, dash=None, start=False):
    d = " ".join(f"{x},{y}" for x, y in pts)
    a = f'<polyline points="{d}" fill="none" stroke="{INK}" stroke-width="2.5" marker-end="url(#arr)"'
    if both or start:
        a += ' marker-start="url(#arr)"'
    if dash:
        a += f' stroke-dasharray="{dash}"'
    o.append(a + "/>")


def dot(x, y):
    o.append(f'<circle cx="{x}" cy="{y}" r="5" fill="{INK}"/>')


def frame(x, y, w, h, label):
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="none" stroke="{FRAME}" stroke-width="2" stroke-dasharray="8 6"/>')
    text(x + 18, y + 28, label, 19, MUTED, "start")


o.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">')
o.append('<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
         f'<path d="M0,0 L10,5 L0,10 z" fill="{INK}"/></marker></defs>')
o.append(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
text(40, 50, "LTEモジュール基板 回路ブロック図（案）v2 ― 電源と信号の流れ", 30, INK, "start", True)
text(W - 40, 50, "2026-12-03 作成", 18, MUTED, "end")

# ---------------- power ----------------
frame(40, 80, 1600, 320, "電源")
box(70, 135, 180, 70, ["DC 入力（J7）", "12V（9〜18V）"], "con")
box(320, 125, 250, 90, ["入力の保護", "ヒューズ・逆接続防止", "サージ吸収（約 22V から働く）"])
box(660, 135, 180, 70, ["降圧B", "5.2V・4A"])
box(910, 135, 160, 70, ["逆流防止"])
box(1140, 135, 240, 70, ["40ピンの 5V（J11）", "Raspberry Pi へ給電"], "con")
line([(250, 170), (318, 170)])
line([(570, 170), (658, 170)])
line([(840, 170), (908, 170)])
line([(1070, 170), (1138, 170)])

box(70, 295, 220, 70, ["PC 用 USB の 5V", "補助（ジャンパーで有効）"], "con")
box(380, 295, 200, 70, ["入力の足し合わせ", "ダイオード3本"])
box(660, 295, 180, 70, ["降圧A", "3.3V・3A"])
box(1140, 295, 170, 70, ["電源スイッチ", "モデムの入れ直し用"])
box(1380, 295, 230, 70, ["モデムの 3.3V", "コンデンサ 660µF"])
line([(290, 330), (378, 330)])
line([(440, 215), (440, 293)])                      # protection -> OR
line([(1260, 205), (1260, 250), (540, 250), (540, 293)])   # 40-pin 5V -> OR
text(900, 243, "DC 入力がないときは、ここから受電", 15, MUTED)
line([(580, 330), (658, 330)])
line([(840, 330), (1138, 330)])
line([(1310, 330), (1378, 330)])
text(990, 320, "3.3V（常時オン）", 15, MUTED)
text(990, 352, "監視マイコン・切替 IC にも供給", 15, MUTED)

# ---------------- signals ----------------
frame(40, 425, 1600, 595, "信号")
# connectors
box(70, 468, 240, 64, ["PC 用 USB（J4）"], "con")
box(70, 568, 240, 64, ["ラズパイの USB-C へ", "J6、ケーブルA"], "con")
box(70, 668, 240, 64, ["ラズパイの USB-A へ", "J5、ケーブルB"], "con")
box(70, 778, 240, 64, ["相手マイコン用 UART", "J8"], "con")
box(70, 906, 240, 64, ["I2C（J9）", "40ピンヘッダー（J11）"], "con")
# switches and MCU
box(370, 568, 170, 64, ["USB 切替 2", "LAN 併用時だけ通す"])
box(620, 458, 200, 120, ["USB 切替 1", "モデムの行き先を選ぶ", "ケーブルB の 5V で自動"])
box(620, 778, 200, 64, ["UART 切替", "受信側の相手を選ぶ"])
box(560, 896, 400, 84, ["監視マイコン（RP2040）", "モデムの監視・リセット・電源の入れ直し", "SIM・UART の選択、電圧の監視"])
# modem card
box(1150, 455, 250, 535, [], "card")
text(1275, 690, "モデムカード", 20, "#7c2d12", bold=True)
text(1275, 716, "EC25-J など", 16, "#7c2d12")
text(1275, 740, "mini PCIe ソケット（J1）", 15, MUTED)
for y, s in ((500, "USB"), (810, "UART"), (938, "制御・状態")):
    text(1162, y + 5, s, 15, "#7c2d12", "start")
text(1388, 610, "SIM", 15, "#7c2d12", "end")
text(1388, 505, "アンテナ", 15, "#7c2d12", "end")
# right side
box(1460, 468, 160, 64, ["アンテナ ×3", "LTE 2本、GNSS 1本"], "con")
box(1460, 573, 160, 64, ["SIM 切替"])
box(1460, 700, 72, 60, ["SIM1"], "con")
box(1548, 700, 72, 60, ["SIM2"], "con")
text(1540, 785, "nanoSIM（J2、J3）", 15, MUTED)

# USB paths
line([(310, 500), (618, 500)], both=True)
dot(455, 500)
line([(455, 500), (455, 566)], start=False)
line([(310, 600), (368, 600)], both=True)
line([(310, 700), (580, 700), (580, 545), (618, 545)], both=True)
line([(820, 500), (1148, 500)], both=True)
text(985, 490, "USB", 15, MUTED)
# UART paths
line([(310, 810), (618, 810)], both=True)
line([(820, 810), (1148, 810)], both=True)
text(985, 800, "UART（AT コマンド）", 15, MUTED)
line([(720, 842), (720, 894)], both=True)
# MCU links
line([(310, 938), (558, 938)], both=True)
text(435, 928, "I2C・割り込み", 15, MUTED)
line([(960, 938), (1148, 938)], both=True)
text(1055, 928, "リセット・状態", 15, MUTED)
# SIM and antenna
line([(1400, 605), (1458, 605)], both=True)
line([(1496, 637), (1496, 698)], both=True)
line([(1584, 637), (1584, 698)], both=True)
line([(1400, 500), (1458, 500)], both=True)
# modem power
line([(1500, 365), (1500, 440), (1340, 440), (1340, 453)])

# legend
lx, ly = 40, 1036
o.append(f'<rect x="{lx}" y="{ly}" width="36" height="24" rx="4" fill="{BLUE_FILL}" stroke="{BLUE}" stroke-width="2.5"/>')
text(lx + 48, ly + 18, "基板上の回路", 16, INK, "start")
o.append(f'<rect x="{lx+170}" y="{ly}" width="36" height="24" rx="4" fill="#ffffff" stroke="{INK}" stroke-width="2"/>')
text(lx + 218, ly + 18, "コネクタ", 16, INK, "start")
o.append(f'<rect x="{lx+310}" y="{ly}" width="36" height="24" rx="4" fill="{CARD_FILL}" stroke="{CARD_STROKE}" stroke-width="2.5"/>')
text(lx + 358, ly + 18, "差し替えるカード", 16, INK, "start")

notes = [
    "※ USB 直結のとき：PC 用 USB → USB 切替 1 → モデム。",
    "※ LAN 併用のとき：モデム → USB 切替 1 → ラズパイの USB-A。PC 用 USB → USB 切替 2 → ラズパイの USB-C。",
    "※ 監視マイコンから各切替 IC・電源スイッチ・降圧B への制御線は、図では省略した。",
]
for i, s in enumerate(notes):
    text(600, 1048 + i * 26, s, 16, MUTED, "start")
o.append("</svg>")
# keep notes clear of the legend: legend sits on the first note line's right end only if short
with open(sys.argv[1], "w", encoding="utf-8") as f:
    f.write("\n".join(o))
