# 基板 v2：配置・配線・検査・シミュレーションのプログラム

基板 v2（`docs/kicad/20261206_0130_lte-module_pcb_v2/`）を作ったプログラムと、その入力・出力・検査の結果です。
説明は `docs/20261206_0130_lte-module_pcb_v2.md` にあります。v1 のプログラム（`docs/src/20261205_0119_pcb_v1/`）はそのまま残してあります。

## フォルダ

| フォルダ | 中身 |
|---|---|
| `pcb/` | 配置（`cells.py` → `fitB3.json` → 部品の手直し `moveparts.py` で `moves_b10.json`・`moves_b12.json`・`moves_b13_caps.json` を順に当てる → `fitB5.json`・`fitB6.json`・`fitB7.json`。最後の `fitB7.json` を使う）、基板ファイル作り（`mkpcb.py` ほか）、配線（`router3.py`＋`route.c`）、後始末（`fixup.py`）、取り込み（`apply.py`）、DRC・書き出し・導通・電圧降下（`drc.sh`、`export.sh`、`gcheck.py`、`irdrop.py`、`neck.py`）、全部を順に流す `final.sh`。配置の手直し用の道具（`freemap.py`：空き場所の図、`findspot.py`：置ける場所の候補、`viewpads.py`：パッドの拡大図）、交差が残った所だけを引き直す `localfix.py`、配線の結果の線の切れを確かめる `conncheck.py`、記録した通りに線を数本置き換える `handfix.py`（`edits_K15f.json`）、手で直した線の間隔を計算する `clrcheck.py`、ビアを置ける場所を探す `findvia.py`、行き止まりの線のかけらを消す `prune.py`、USB の長さ合わせの蛇行を足す `meander.py`、仕上げの `repair2.py`。配線の入力 `board15.json` と結果 `route_K15.json`（配線プログラムの結果）→ `route_K15f.json`（交差の残った所だけ引き直したもの）→ `route_K15fh.json`（手直し）→ `route_K15fhp.json`（行き止まりのかけらを消したもの）→ `route_K15fhpm.json`（USB の蛇行を足したもの。これを基板にした）。手直しの記録は `edits_K15f.json`、記録 `route_K15.log`、`lff_K15.log`（引き直しの記録）、`meander_K15.log`（蛇行の記録）` |
| `chk/` | 検査：ノイズの項目（`checks.py`）、保護部品とコネクタの距離（`esddist.py`）、GND ベタ（`gndcheck.py`）、つなぎビア（`stitch.py`、`addvias.py`）、USB の組（`usbpaths.py`）、部品の高さ（`heights.py`）、内層の面の図（`zoneview.py`） |
| `sim/` | シミュレーション：入力フィルター（`filt.py`、`final/`）、リップル電流（`rip/`）、発熱（`thermal.py`）、線路のインピーダンス（`imp.py`）、USB の波形（`usb/usbsi.py`） |
| `results/` | 検査とシミュレーションの結果（テキスト・図）。説明書の数字はここから |

## 動かし方

KiCad 9（`kicad-cli` と `pcbnew` の Python モジュール）、numpy、scipy、Pillow、gcc、ngspice が要ります。

```sh
cd docs/src/20261206_0130_pcb_v2/pcb
export LTE_PROJ=$PWD/../../../kicad/20261206_0130_lte-module_schematic_v5     # 回路図 v5（部品とネット）
export NETS=$PWD/../../20261206_0130_schematic_v5/intended_nets.txt          # 回路の定義（導通の検査に使う）
gcc -O2 -shared -fPIC -o libroute_n.so route.c -lm
V3PLANE=0 python3 mkpcb.py fitB7.json $PWD/proj                 # 配線前の基板
V3PLANE=0 python3 dump.py proj/lte-module.kicad_pcb board.json
sh runvar.sh X board.json IN2NEG=1 PMUL=1.2 L2COST=30   # 配線（約 21 分、1 コア）-> route_X.json
env IN2=1 VIA_D=0.45 VIA_DRILL=0.25 CLR=0.127 ROUNDS=80 STALLEND=8 TMAX=3000 REPAIR=3 RTRIES=6 TIDY=2 IN2NEG=1 PMUL=1.2 L2COST=30 \
    LF_RADII=1.5,2.5,3.5,5.0,6.5 python3 localfix.py board.json route_X.json route_Xf.json   # 交差の残った所だけ引き直す
python3 conncheck.py board.json route_Xf.json                      # 線の切れが 0 本であること
python3 handfix.py route_Xf.json route_Xfh.json edits_K15f.json    # X=K15 のときだけ：残った 1 か所と GND ビア 2 個の手直し（説明書 4.1）
python3 prune.py board.json route_Xfh.json route_Xfhp.json         # 行き止まりの線のかけらとビアを消す
python3 meander.py board.json route_Xfhp.json m1.json "/3 USB/USBPIA_DM" 4.2      # USB の長さ合わせ（説明書 4 章、7.4）
python3 meander.py board.json m1.json route_Xfhpm.json "/3 USB/USBPC_DM" 3.0
KICAD9_3DMODEL_DIR=<KiCad の 3D モデルのフォルダ> sh final.sh route_Xfhpm.json proj v2    # 後始末から検査まで -> res_v2/
```

- 配線の計算は、同じ条件なら同じ結果になります（乱数は固定）。ただし値段の上げ方などの条件で結果が変わり、交差が 0 にならないこともあります。そのときは条件を変えて何通りか走らせます（説明書 4 章）。
- `final.sh` の中の 3D モデルの場所は作業環境のものです。手元で使うときは書き換えてください。`LTE_PROJ` と `NETS` を設定しないと、回路図 v4 の場所を見に行きます（v4 用の既定値）。
- 内層 2 に +3V3 の面を作らない設定（`V3PLANE=0`）が v2 の前提です。`final.sh` は既定で 0、`cells.py`・`mkpcb.py`・`dump.py` は環境変数で 0 にしてください（上の手順の通り）。
- SVG→PNG の変換（`render_any.js` など）は作業環境のもので、ここには入れていません。

## v1 からの主な変更

- `cells.py`：電源部・モデム電源のコンデンサ・水晶の手配置を v2 用に描き直した。内層 2 の面、配線プログラム用の禁止範囲（カードの下、J12 への帯）。
- `router3.py`：USB の組、カードの下の禁止、内層 2 を最初から使う（`IN2NEG=1`）、電源の面の上は内層 2 を使わない。
- `apply.py`：形の変わったパッドへの短い線、J7・J12 の GND ピンをベタに直結。U1・U2 の放熱ビアを GND の面へ全面でつなぐ（サーマルの足なし。内層 2 の線が足を切って、つながりが細くなっていたため）。
- 検査とシミュレーションのプログラムを追加（`chk/`、`sim/`）。
- 配置の手直し：USB・J8・SIM の保護部品をコネクタのそばへ（`moves_b12.json`、`moves_b13_caps.json`）。回路図 v5（U11 の 1 番と 4 番の入れ替え）に合わせた。
- `localfix.py`（新規）：交差の残った所の周りだけを切り出し、外の線を残したまま引き直す。切り出した範囲の中に残したビアは「つながっている銅」として扱わない（`router3.py` の環境変数 `FIXVIA_TARGET=0`。範囲の中では同じネットのビアでも別の片のことがあり、扱うと線が切れたまま「完了」になっていた）。
- `handfix.py`（新規）：配線の結果の線を、記録した通りに数本だけ置き換え、ビアを足す（`edits_K15f.json`。v2 では交差の残った 1 か所と、GND につながっていなかった 2 か所の GND ビア）。
- `prune.py`（新規）：線の分かれ目で線を分けてから、どこにもつながらない端を持つ線のかけらと、1 か所にしかつながらないビアを消す（`localfix.py` のつなぎ目の残り）。GND は除く。
- `findvia.py`（新規）：あるネットのビアを置ける場所（3 つの層でほかの銅から 0.157 mm 以上、禁止範囲の外）と、パッドからの直線の線の間隔を探す。
- `conncheck.py`（新規）：配線の結果（KiCad に入れる前）で、ネットごとにパッドが全部つながっているかを確かめる（面のあるネットと GND は除く。最後は KiCad の DRC と製造データからの導通で確かめる）。
- `meander.py`（新規）：USB の組の短い方の線の直線部分に、角を 45° に落とした蛇行を足して長さをそろえる。ほかの銅から 0.157 mm 以上、基板の端から 0.3 mm 以上、配線プログラムの禁止範囲の外。
- `clrcheck.py`（新規）：手で直した線と、同じ層のほかのネットの銅（線・ビア・パッド・手で描いた銅）との間隔を計算する（KiCad の DRC の前の確認）。
- `chk/stitch.py`：部品の中の「ビア禁止」の範囲（J3 の接点の先など）にもつなぎビアを置かないようにした。線に囲まれてつながらない GND ベタの島も候補にした（KiCad は島を消すが、ビアが入れば残る）。ベタの端からの余裕を 0.06 mm にした（場所探しの格子 0.05 mm の誤差の分）。
- `irdrop.py`：内層の銅の厚さを環境変数 `CU_INNER_UM` で変えられるようにした（`final.sh` は 35 µm と 17.5 µm の両方を計算）。
- `chk/gndcheck.py`：GND ベタの片ごとのつながりの数え方を直した（穴のあるパッドやビアは、ベタに「すき間＋細い足」でつながるため、中心の点だけでは数えもれていた）。
- `irdrop.py`：環境変数 `MAP` で、層ごとの電流の図を出せるようにした。`chk/jmapfig.py` が内層 2 の図にまとめる。
- `router3.py`：水晶の 3 本（XIN、XOUT、R81〜Y1）は表の層だけ。`cells.py`：内層 2 の電源の面の中に、ほかのネットのビアを置かない帯（`ROUTE_KEEP`）。
- `neck.py`：面の銅を正確な距離（ユークリッド距離）で細らせるようにし、一番細い所の場所も出すようにした（前は斜めのすき間を 0.1 mm ほど細く見ていて、場所も出さなかった）。
- `sim/usb/usbsi.py`：D+ と D− をそれぞれの長さ・ビアで計算する使い方（長さの差による時間差の影響を見る）を足した。入力は `chk/usbpaths.py` が書く（`path_<道>_fwd_p.json`・`_m.json`）。
