# 基板 v2.1 を作るプログラム（2026-12-07 11:31）

基板 v2（`docs/kicad/20261206_0130_lte-module_pcb_v2/`）から、シルク印字と組立図の文字、3D モデルだけを変えて v2.1 を作ります。銅箔・穴・レジストは変えません。説明は `docs/20261207_1131_lte-module_pcb_v2.1.md` です。

必要なもの：KiCad 9.0.9（pcbnew の Python と kicad-cli）、Python 3 の SciPy・NumPy・Pillow。

| ファイル | 中身 |
|---|---|
| `silkplace7.py` | 部品番号のシルク印字を、重ならないように置き直す（整数計画法、SciPy の milp）。実装しない部品の印もここで付ける |
| `fabfix.py` | 組立図（F.Fab・B.Fab）の部品番号の重なりを、文字を小さくしてなくす |
| `fabcheck.py` | 組立図の部品番号の重なりを数える |
| `mk3d.py` | 3D モデルのない部品（モデムカード EC25-J、Mini PCIe ソケット、nano SIM、JST VH、NANO2 ヒューズ）の簡単な STEP を作る。寸法の出どころは頭の説明文 |
| `setmodels.py` | 部品に 3D モデルを割り当てる（渡した基板のファイルを書き換える。コピーに対して使う） |
| `mkview.py` | シルク印字の見え方の図を作る（`python3 mkview.py board.kicad_pcb outdir`） |
| `mkcompare.py` | v2 と v2.1 のシルクの比べ図を作る（mkview.py の出力の `chk_v2v/`、`chk_v21v/` を読む） |
| `results/silk_report7.txt` | シルクの置き直しの結果（置いた場所、シルクに出していない番号） |
| `results/drc_v2_rerun.json` | v2 の基板をもう一度 DRC にかけた結果（回路図との食い違い 11 件。説明書 0.2） |
| `results/drc_v2.1.json` | v2.1 の DRC の結果 |

## 手順

```
cp -r ../../kicad/20261206_0130_lte-module_pcb_v2 work && cd work
KEEPOUT="F:7.05,13.25,58.0,43.25" TLIM=900 python3 silkplace7.py lte-module.kicad_pcb v21.kicad_pcb silk_report7.txt C64,J12,R24,R51,R52,C48,R72,R74,R75,R76,U13
mv v21.kicad_pcb lte-module.kicad_pcb
python3 -I mk3d.py 3d/
python3 setmodels.py lte-module.kicad_pcb
python3 fabfix.py lte-module.kicad_pcb
kicad-cli pcb drc --format json --severity-all --schematic-parity -o drc.json lte-module.kicad_pcb
```

製造データ・部品の位置・組立図：

```
kicad-cli pcb export gerbers -l F.Cu,In1.Cu,In2.Cu,B.Cu,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,F.Paste,B.Paste,Edge.Cuts -o gerber/ lte-module.kicad_pcb
kicad-cli pcb export gerbers -l F.Silkscreen,B.Silkscreen --subtract-soldermask -o silk/ lte-module.kicad_pcb
cp silk/*.gto silk/*.gbo gerber/          # シルクの 2 枚だけ置き換える（ジョブファイルは 1 回目のもの）
kicad-cli pcb export drill --format excellon --excellon-separate-th --generate-map --map-format pdf -o gerber/ lte-module.kicad_pcb
kicad-cli pcb export pos --format csv --units mm --exclude-dnp -o position.csv lte-module.kicad_pcb
kicad-cli pcb export pdf --mode-single --black-and-white -l F.Fab,Edge.Cuts --sp --ev --cdnp -o asm_F.pdf lte-module.kicad_pcb
kicad-cli pcb export pdf --mode-single --black-and-white -m -l B.Fab,Edge.Cuts --sp --ev --cdnp -o asm_B.pdf lte-module.kicad_pcb
```

完成品の 3D 表示（KiCad 標準の 3D モデルが入っていること）：

```
R="kicad-cli pcb render --quality high --background opaque"
$R --side top --rotate "-50,0,-35" --perspective --floor -w 2400 -h 1800 --zoom 0.85 -o iso_front.png lte-module.kicad_pcb
$R --side top --rotate "-50,0,140" --perspective --floor -w 2400 -h 1800 --zoom 0.85 -o iso_antenna.png lte-module.kicad_pcb
$R --side top -w 1800 -h 2300 --zoom 0.95 -o top.png lte-module.kicad_pcb
$R --side bottom --rotate "50,0,35" --perspective --floor -w 2400 -h 1800 --zoom 0.85 -o iso_bottom.png lte-module.kicad_pcb
$R --side front -w 2400 -h 900 --zoom 2.3 -o side_usb.png lte-module.kicad_pcb
$R --side left -w 2400 -h 900 --zoom 2.3 -o side_antenna.png lte-module.kicad_pcb
kicad-cli pcb export step --no-dnp --subst-models --user-origin 100x60mm -o assembly.step lte-module.kicad_pcb
```
