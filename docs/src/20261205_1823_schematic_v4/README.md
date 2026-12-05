# 回路図 v4 の生成プログラム

回路図 v4 は、v2・v3 と同じく部品を線でつないだ形式（Raspberry Pi Pico の回路図と同じ描き方）にした。回路の定義は v1 と同じく Python で書き、各シートの配置と配線を `draw_<シート名>.py` に分けた。

## 実行

このフォルダーで次を実行する。`<出力先>` は新しいフォルダーにする（**このスクリプトは出力先を消してから作り直す**。保存済みの `docs/kicad/...` を指定しない）。

```
./run.sh <出力先>
```

行うこと：回路図の書き出し → KiCad での接続の読み取り → 照合 → ERC → PDF の書き出し。

保存時点の結果：

```
drawing check: OK
components 261  nets intended 162  nets extracted 162  mismatches 0  nets carrying the intended name 86  no-connect pins 64
Found 0 violations
 ERC summary {}
```

- `drawing check`：描いた線・ラベル・電源記号から接続を計算し、回路の定義と比べた結果。切れている線や、別の信号とつながった線があればここに出る。
- `mismatches 0`：KiCad がこの回路図から読み取った接続と、回路の定義が、全ピンで一致した。
- `nets carrying the intended name 86`：線で直結した信号にはラベルを付けていないので、KiCad 側の名前は自動で付く。接続は同じ。定義した名前は `intended_nets.txt` にある。
- ERC：KiCad の電気的ルール検査。指摘 0 件。

## ファイル

| ファイル | 内容 |
|---|---|
| `lte_design.py` | 回路の定義（部品、値、品番、フットプリント、接続）。接続の正はこのファイル |
| `draw_power.py` ほか 4 つ | シートごとの配置と配線。座標は 1.27 mm の格子の番号 |
| `wired.py` | 描画の仕組み（部品の配置、線、ラベル、電源記号、接続の検査、KiCad ファイルの書き出し） |
| `build.py`、`run.sh` | 全体の実行 |
| `verify.py` | KiCad が読み取った接続と定義の照合 |
| `pins.py` | 部品のピン位置を調べる道具（`python3 pins.py U2`） |
| `schgen.py`、`klib.py`、`sexp.py` | シンボルの生成と KiCad ライブラリーの読み込み |
| `symcache/` | 使った KiCad 標準シンボルの写し |
| `LTE.pretty/` | この基板用に作ったフットプリント 6 個 |

KiCad 9.0.9（`kicad-cli`）が必要。

## 回路を変えるとき

1. `lte_design.py` を直す。
2. 部品を増やした・ピンの接続を変えたときは、そのシートの `draw_*.py` も直す。直し忘れると `drawing check` に `OPEN`（切れている）や `SHORT`（つながりすぎ）が出る。配置していない部品は図の端に並び、`parked [...]` に出る。
3. `./run.sh <出力先>` で 3 つの検査が通ることを確かめる。

## v4 の変更（2026-12-05）

- 入力フィルター L3（2.2µH）・C67（220µF 電解）、USB のコモンモードチョーク FL1〜FL3、J1 の 39・41・52 番ピン側のコンデンサ C68〜C71、
  モデム電源の試験用 0Ω R93・R94（並列）と外部 3.3V の口 J12（実装しない）を追加。
- 国内で在庫のある電源 IC に変更: U2 LMR51450SDRRR（WSON-12。フットプリントは `LTE.pretty/Texas_DRR0012G_...`、`mk_drr.py` で TI の図面 SLUSEP7 p.36〜38 から作成）、
  U3 TPS259474LRPWR（ピン 3 = PG、ピン 4 = PGTH、ピン 10 = ITIMER を使う）、U4 TPS22965DSGR（TPS22975 とピン互換）。U1 は LMR33630ADDA（チューブ品、同じ部品）。
- 新しい部品は番号がずれないように定義の最後に置いた（R95〜R98、C72）。C6 は降圧 B の CFF（33pF）に使い道を変えた（LMR51450 には VCC ピンがない）。
