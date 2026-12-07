# 3D モデル（基板 v2.1 用）

基板のファイルからは `${KIPRJMOD}/3d/…` で読み込みます。このフォルダごとプロジェクトと一緒に置いてください。

## この作業で作った簡単なモデル（`src/20261207_1131_pcb_v2.1/mk3d.py`）

四角い形の組み合わせです。見た目と大きさの確認のためのもので、細かい形は省いています。

| ファイル | 部品 | 寸法の出どころ |
|---|---|---|
| `ec25j_minipcie_card.step` | モデムカード Quectel EC25-J（Mini PCIe）、M2 ねじ、U.FL のプラグとアンテナのケーブル | Quectel EC25 Series Mini PCIe Hardware Design V2.6、Figure 20（p.87）。カードの厚さ 0.8 mm は規格の値。ねじ・プラグ・ケーブルは一般的な形 |
| `minipcie_socket_h59.step` | J1 Mini PCIe ソケット | 外形はフットプリントの外形、高さ 5.9 mm は推定（JAE MM60 のページの要約から。図面は見ていない） |
| `nanosim_samesky_nsim12a.step` | J2・J3 nano SIM ソケット | Same Sky NSIM-12-A データシート p.2（11.50 × 13.63 × 1.24 mm） |
| `jst_vh_b2p_vh.step` | J7 12V 入力（JST B2P-VH） | 外形はフットプリントの外形、高さ 9.6 mm は推定（JST の図面は見ていない） |
| `fuse_nano2.step` | F1 ヒューズ（Littelfuse NANO2） | KiCad 標準のフットプリントの外形（6.10 × 2.69 mm）、高さ 2.69 mm |

## KiCad 標準ライブラリーのモデルのコピー（代用品を含む）

KiCad 9 の 3D モデル集（kicad-packages3D）からコピーしたものです。モデルのファイルのライセンスは CC-BY-SA 4.0 です。KiCad ライブラリーの例外により、これを使って作った設計データ（基板・製品）は CC-BY-SA の対象になりません。

| ファイル | 使っている部品 | 注意 |
|---|---|---|
| `HSOP-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.1mm.step` | U1 | 同じ外形の汎用品のモデル |
| `DFN-12-1EP_3x3mm_P0.45mm_EP1.65x2.38mm.step` | U2 | 近い大きさの別の品のモデル |
| `Texas_DSQ0010A_WSON-10-1EP_2x2mm_P0.4mm_EP0.9x1.5mm.step` | U3 | 近い大きさの別の品のモデル |
| `QFN-16-1EP_3x3mm_P0.5mm_EP1.8x1.8mm.step` | U5 | 同じ外形の汎用品のモデル |
| `TDSON-8-1.step` | Q1 | 近い大きさの別の品のモデル |
| `L_Coilcraft_XAL7030-472.step` | L2 | 指定品（村田 DFEG7030D）と大きさが近い別の品 |
| `L_CommonModeChoke_Coilank_ACM2012.step` | FL1〜FL3 | 指定品（村田 DLW21）と大きさが近い別の品 |
| `USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal.step` | J4〜J6 | 指定品（Neltron）の代わり。形は別物 |
