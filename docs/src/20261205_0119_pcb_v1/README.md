# 基板 v1：配置と配線のプログラム

基板 v1（`docs/kicad/20261205_0119_lte-module_pcb_v1/`）を作ったプログラムと、その入力・出力です。
説明は `docs/20261205_0119_lte-module_pcb_v1.md` にあります。

## 流れ

| 順 | するもの | プログラム | 出力 |
|---|---|---|---|
| 1 | 電源部を手で置き、手描きの銅箔・ビア・置いてはいけない範囲を決める | `cells.py` | （`planB.py` が読む） |
| 2 | 残りの部品を自動で置く（つながる相手の近くの空き） | `planB.py`、`fit.py`、`runB.py` | `fitB.json` |
| 3 | KiCad の基板ファイルを作る（層の設定、ルール、手描き銅箔、内層の電源面） | `mkpcb.py`（`mkboard.py` を使う） | 配線前の基板 |
| 4 | 配線の計算に使う形のデータを取り出す | `dump.py` | `board.json` |
| 5 | 配線（自作）。表・裏の 2 層で全部をつなぎ、ぶつかりを回ごとに減らす | `router3.py`＋`route.c` | `route13b.json`、記録 `route13b.log` |
| 6 | 後始末：近すぎる同じネットのビアを 1 つにまとめる、T 字の接続点で線を分ける | `fixup.py` | `route13b_fix.json` |
| 7 | KiCad に取り込む（線・ビア、表裏の GND ベタ、塗りつぶし、ルールの書き込み） | `apply.py` | 配線済みの基板 |
| 8 | DRC、製造データ・図の書き出し | `drc.sh`、`export.sh` | `docs/` の各ファイル |

## 動かし方

KiCad 9（`kicad-cli` と `pcbnew` の Python モジュール）、numpy、Pillow、gcc が要ります。

```sh
cd docs/src/20261205_0119_pcb_v1
gcc -O2 -shared -fPIC -o libroute_n.so route.c -lm
python3 runB.py                                   # 部品配置 -> fitB.json
python3 mkpcb.py fitB.json $PWD/proj              # 配線前の基板 -> proj/
python3 dump.py proj/lte-module.kicad_pcb board.json
IN2=1 L2COST=100 VIA_D=0.45 VIA_DRILL=0.25 CLR=0.127 PMUL=1.25 ROUNDS=80 STALLEND=8 TMAX=3600 REPAIR=6 TIDY=2 \
  python3 -u router3.py board.json route.json > route.log      # 約 25 分（1 コア）
python3 fixup.py route.json route_fix.json
python3 apply.py proj route_fix.json $PWD/routed
sh drc.sh routed
sh export.sh routed out 20261205_0119_lte-module_pcb_v1
```

- `padlib.py` は回路図 v3 の KiCad プロジェクト（`docs/kicad/20261204_1327_lte-module_schematic_v3`）を読みます。場所が違うときは環境変数 `LTE_PROJ` で指定します。
- `drc.sh`・`plot.sh` の中の SVG→PNG 変換（`render_any.js`）は作業環境のもので、ここには入れていません。PNG にしないなら不要です。
- 配線の結果は計算の順番で少し変わります。同じ条件で動かすと同じ結果になります（乱数は固定）。

## 配線プログラム（`router3.py`＋`route.c`）の考え方

- 0.05 mm の方眼で、表（F）と裏（B）に線を引く。曲がりは 45°・90° だけ。
- ほかのネットの銅箔からの距離（間隔 0.127 mm ＋線幅の半分）で、方眼ごとに「通ってよいネット」を記録して、はみ出さない道だけを探す（A* 探索）。
- GND と電源（+3V3、+5V、+3V3_MDM、VIN_P）は、内層の面までビアで落とす。それ以外のネットは、つながった部分から木のように伸ばす。
- 全部の接続を一度引いてから、ほかの線とぶつかっている接続だけを、ぶつかる場所の「値段」を回ごとに上げながら引き直す（PCB の自動配線で一般的な、混雑の交渉という方法）。
- それでも残った交差（今回 36 件）は、その周りの線をまとめて外し、順番を変えて引き直す。このときだけ、信号線に内層 2 の短い区間を使ってよいことにする（USB の差動線・水晶・電源は使わない。VIN_P と +5V の面の上は通さない）。
- 最後に、全部の接続を 1 本ずつ外して引き直し、回り道を減らす（2 回）。各区間は「できるだけ少ない直線（1 か所の 45° 曲がりまで）」に置き換える。

## そのほかのファイル

- `finish.py`：配線の途中状態（`*.pkl`、大きいのでここには入れていない）から、交差の解消と整形だけをやり直す。環境変数 `BLOCK2="x0,y0,x1,y1;…"`（mm）で、内層 2 に信号線を通さない長方形を指定できる。
- `unrouted_for_autorouter.dsn`：配線前の基板（Specctra DSN 形式）。手元の自動配線ソフトで引く場合に使う。結果（.ses）は KiCad の「Specctra セッションをインポート」で取り込める。
- `router.py` は入れていない（2 層だけの前の版。`router3.py` の `IN2=0` と同じ）。
- `diag.py`：途中状態から、交差が残る理由を調べる。
- `neck.py`：塗りつぶし後の電源面で、2 点の間の一番細い所の幅を測る。
- `viewroute.py`：配線結果の図（赤＝表、青＝裏、橙＝内層 2、緑＝ビア）。
- `placement_work.png`：配置の作業図。
- `trial_78p5mm/`：外形 78.5 mm（案 B のまま）で試したときの配置図と配線の記録。マイコンの周りでつながらないパッドが多数残った（記録の最後の一覧で 119 個。この版の一覧は、あとでつながったものを含むことがあり、多めに出ている）。
