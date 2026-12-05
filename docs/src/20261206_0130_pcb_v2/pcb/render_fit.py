"""Draw the result of fit.py (top side and back side, both seen from the top) as SVG."""
import os, sys, json, html

COL = {"power in": "#e11d48", "buck 5.2 V": "#f97316", "eFuse": "#d97706", "buck 3.3 V": "#ca8a04", "modem supply": "#65a30d",
       "modem signals": "#16a34a", "SIM": "#0d9488", "USB": "#0284c7", "MCU": "#4f46e5", "host": "#9333ea", "fixed": "#6b7280"}
JP = {"power in": "12 V 入力", "buck 5.2 V": "降圧 5.2 V", "eFuse": "eFuse（5 V 出力）", "buck 3.3 V": "降圧 3.3 V", "modem supply": "モデム電源",
      "modem signals": "モデム信号", "SIM": "SIM", "USB": "USB", "MCU": "マイコン", "host": "ホスト接続", "fixed": "穴・ソケットなど"}
FONT = "'IPAPGothic','IPA Pゴシック','Noto Sans CJK JP',sans-serif"

def draw(d, sc, ox, oy, side, title, extra):
    W, H = d["W"], d["H"]
    o = [f'<text x="{ox}" y="{oy - 12}" font-size="17" font-weight="bold" fill="#111827">{html.escape(title)}</text>']
    o.append(f'<rect x="{ox}" y="{oy}" width="{W * sc}" height="{H * sc}" rx="{3 * sc}" fill="#f8fafc" stroke="#111827" stroke-width="1.6"/>')
    for (s, x0, y0, x1, y1, label) in d["keepout"] + extra:
        if s != side:
            continue
        fill = {"card": "url(#hc)", "cooler": "url(#hk)"}.get(label, "url(#hk)")
        o.append(f'<rect x="{ox + x0 * sc}" y="{oy + y0 * sc}" width="{(x1 - x0) * sc}" height="{(y1 - y0) * sc}" fill="{fill}" stroke="#9ca3af" stroke-dasharray="5 3"/>')
        t = {"card": "mini PCIe カードの下（部品を置かない）", "cooler": "Active Cooler の上（部品を置かない）", "pi": ""}.get(label, label)
        if t:
            o.append(f'<text x="{ox + (x0 + x1) / 2 * sc}" y="{oy + (y0 + y1) / 2 * sc}" font-size="13" text-anchor="middle" fill="#4b5563">{t}</text>')
    for ref, b in sorted(d["box"].items()):
        if b[4] != side:
            continue
        c = COL.get(d["block"].get(ref, "fixed"), "#6b7280")
        w, h = (b[2] - b[0]) * sc, (b[3] - b[1]) * sc
        o.append(f'<rect x="{ox + b[0] * sc:.1f}" y="{oy + b[1] * sc:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{c}" fill-opacity="0.55" stroke="{c}" stroke-width="0.8"/>')
        if min(w, h) >= 2.6 * sc and max(w, h) >= 3.3 * sc:
            fs = 10 if max(w, h) < 6 * sc else 12
            rot = f' transform="rotate(-90 {ox + (b[0] + b[2]) / 2 * sc:.1f} {oy + (b[1] + b[3]) / 2 * sc:.1f})"' if h > w * 1.3 else ""
            o.append(f'<text x="{ox + (b[0] + b[2]) / 2 * sc:.1f}" y="{oy + (b[1] + b[3]) / 2 * sc + fs * 0.35:.1f}" font-size="{fs}" text-anchor="middle" fill="#111827"{rot}>{ref}</text>')
    return o

CONN = [("J1", "mini PCIe ソケット"), ("J2 / J3", "nano SIM（2 枚）"), ("J4", "USB-C（PC へ）"), ("J5", "USB-C（Pi の USB-A へ）"),
        ("J6", "USB-C（Pi の USB-C へ）"), ("J7", "12 V 入力（JST VH）"), ("J8", "UART（JST GH 8 ピン）"), ("J9", "I2C（JST SH 4 ピン）"),
        ("J10", "デバッグ（JST SH 3 ピン）"), ("J11", "40 ピン（裏面）"), ("H1〜H4", "取付穴 M2.5"), ("H5 / H6", "カード固定スペーサ M2"),
        ("L1 / L2", "降圧コイル"), ("U9", "マイコン RP2040")]

def main(jsonfile, out, title, note, pi_edge=None):
    d = json.load(open(jsonfile))
    notes = note.split("|")
    sc = 9.0
    W, H = d["W"], d["H"]
    gap = 60
    width = int(2 * W * sc + gap + 80 + 270)
    height = int(max(H * sc, 640) + 230)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="{FONT}">',
         '<defs><pattern id="hc" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="#fff7e0"/><line x1="0" y1="0" x2="0" y2="8" stroke="#f1d9a0" stroke-width="3"/></pattern>'
         '<pattern id="hk" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)"><rect width="8" height="8" fill="#eef2f7"/><line x1="0" y1="0" x2="0" y2="8" stroke="#cbd5e1" stroke-width="3"/></pattern></defs>',
         f'<rect width="{width}" height="{height}" fill="white"/>',
         f'<text x="40" y="34" font-size="22" font-weight="bold" fill="#111827">{html.escape(title)}</text>',
         ]
    for i, t in enumerate(notes):
        o.append(f'<text x="40" y="{60 + i * 21}" font-size="14.5" fill="#374151">{html.escape(t)}</text>')
    ox1, oy = 40, 82 + len(notes) * 21 + 34
    ox2 = ox1 + W * sc + gap
    o += draw(d, sc, ox1, oy, "F", "表面（部品面）", [])
    o += draw(d, sc, ox2, oy, "B", "裏面（Raspberry Pi 側）— 表から透かして見た向き", [])
    if pi_edge and pi_edge < 0:                       # vertical line: left edge of the HAT+ outline
        for ox in (ox1, ox2):
            x = ox - pi_edge * sc
            o.append(f'<line x1="{x}" y1="{oy - 12}" x2="{x}" y2="{oy + H * sc + 12}" stroke="#dc2626" stroke-width="1.4" stroke-dasharray="8 4"/>')
    elif pi_edge:
        for ox in (ox1, ox2):
            y = oy + pi_edge * sc
            o.append(f'<line x1="{ox - 12}" y1="{y}" x2="{ox + W * sc + 12}" y2="{y}" stroke="#dc2626" stroke-width="1.4" stroke-dasharray="8 4"/>')
        pass
    lx, ly = ox2 + W * sc + 30, oy + 10
    o.append(f'<text x="{lx}" y="{ly}" font-size="14" font-weight="bold" fill="#111827">色分け（機能ごと）</text>')
    for i, (k, c) in enumerate(COL.items()):
        o.append(f'<rect x="{lx}" y="{ly + 14 + i * 24}" width="18" height="14" fill="{c}" fill-opacity="0.55" stroke="{c}"/>')
        o.append(f'<text x="{lx + 26}" y="{ly + 26 + i * 24}" font-size="13" fill="#111827">{JP[k]}</text>')
    yy = ly + 14 + len(COL) * 24 + 20
    for i, t in enumerate(["四角は部品のコートヤード", "（部品＋はんだ付けの余白）の実寸。", "部品どうしの隙間は 0.15 mm 以上。", os.environ.get("LEGEND_LAST", "配線はまだ引いていない。")]):
        o.append(f'<text x="{lx}" y="{yy + i * 18}" font-size="12" fill="#374151">{t}</text>')
    yy += 4 * 18 + 16
    o.append(f'<text x="{lx}" y="{yy}" font-size="14" font-weight="bold" fill="#111827">主な部品</text>')
    for i, (k, t) in enumerate(CONN):
        o.append(f'<text x="{lx}" y="{yy + 20 + i * 18}" font-size="12" fill="#111827">{k}</text>')
        o.append(f'<text x="{lx + 56}" y="{yy + 20 + i * 18}" font-size="12" fill="#374151">{t}</text>')
    a = d.get("area")
    yb = oy + max(H * sc, 640) + 28
    if a:
        o.append(f'<text x="40" y="{yb}" font-size="13.5" fill="#111827">部品を置ける面積に対する部品（コートヤード）の割合： 表面 {a["F"][1]:.0f} / {a["F"][0]:.0f} mm² ＝ {a["F"][2]:.0f} %、裏面 {a["B"][1]:.0f} / {a["B"][0]:.0f} mm² ＝ {a["B"][2]:.0f} %</text>')
    o.append(f'<text x="40" y="{yb + 22}" font-size="13" fill="#374151">外形 {W:g} × {H:g} mm。上辺に 40 ピンヘッダ、ソケット J1 は右、カードは左へ伸びる。{os.environ.get("FOOT", "計算で並べた下絵で、最終の配置ではない（配線は未実施）。")}</text>')
    o.append("</svg>")
    open(out, "w", encoding="utf-8").write("\n".join(o))

if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], a[3], a[4], float(a[5]) if len(a) > 5 else None)
