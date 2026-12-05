# ノイズ・アンテナの検討 v1：測定と図のプログラム

検討書（`docs/20261205_1027_lte-module_noise-antenna_v1.md`）の 4章・6.5節の数値と図を作ったプログラムです。
対象は基板 v1（`docs/kicad/20261205_0119_lte-module_pcb_v1/lte-module.kicad_pcb`）。KiCad 9 の `pcbnew` の Python モジュール、numpy、Pillow が要ります。

| ファイル | するもの | 出力（このフォルダーに保存したもの） |
|---|---|---|
| `survey.py` | カードの下を通る線の長さ（層・ネットごと）、カードの下のビア、塗りつぶし後の銅箔の一覧 | `survey_v1.txt` |
| `gndcheck.py` | 表・裏の GND ベタの小島と、それをつなぐ GND ビア・ピンの数。ベタが一番近い GND ビアから何 mm 離れているか | `gndcheck_v1.txt`、`gndcheck_v1_plus179.txt`（ビアを足したあと） |
| `checks.py` | モデム電源のコンデンサとソケットの電源ピンの距離、水晶の線、USB の 2 本が並んでいる割合、降圧の入力コンデンサの輪、アンテナ端子とノイズ源の距離 | `checks_v1.txt` |
| `stitch.py` | GND ビアを足せる場所を探す（表・裏・内層 2 の GND ベタの中、穴の間隔、パッドを避ける、縁から 0.6 mm）。遠い所から順に置く | `st_045.json`（179 個） |
| `addvias.py` | `stitch.py` の結果を基板に足し、塗りつぶし直して保存する | （試しの基板。DRC の結果は `trial_stitch_drc.json`：エラー 0、未接続 0） |
| `harm.py` | クロックの倍数がどの受信帯に入るかの一覧 | `harm.txt` |
| `harm_op.py` | クロックの倍数が各社の下りの周波数（推定の値）に入るかの一覧と、全部を避けられるクロックの値（10〜134 MHz） | `harm_op.txt` |
| `harmfig.py`、`mapfig.py` | 検討書の 2 枚の図（SVG） | `docs/20261205_1027_lte-module_noise-antenna_v1_*.svg` |

```sh
B=docs/kicad/20261205_0119_lte-module_pcb_v1/lte-module.kicad_pcb
python3 checks.py $B
python3 stitch.py $B 0.45 0.25 2.0 2.5 st_045.json       # ビア径 0.45、穴 0.25、新しいビアどうし 2.0 mm 以上、目標 2.5 mm
cp -r docs/kicad/20261205_0119_lte-module_pcb_v1 /tmp/trial && python3 addvias.py /tmp/trial/lte-module.kicad_pcb st_045.json
kicad-cli pcb drc --severity-error --format json -o /tmp/trial/drc.json /tmp/trial/lte-module.kicad_pcb
```

- 座標は基板の左上の角が原点（KiCad の座標から x −100、y −60）。
- アンテナ端子の位置は、Quectel「EC25 Series Mini PCIe Hardware Design」V2.6 図 20 と、基板 v1 のカードの位置（固定穴 H5・H6）からの計算です。
- 元の基板 v1 のファイルは変更していません。ビアを足した試しは、コピーに対して行いました。
