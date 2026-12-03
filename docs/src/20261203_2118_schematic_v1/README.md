# 回路図 v1 の生成プログラム

回路の接続を Python で定義し、KiCad 7 の回路図ファイルを書き出す。

このフォルダーで、次の順に実行する。`<出力先>` は新しい空のフォルダーにする（保存済みの `docs/kicad/...` を上書きしない）。

```
python3 lte_design.py <出力先>
kicad-cli sch export netlist --format kicadsexpr -o <出力先>/lte-module.net <出力先>/lte-module.kicad_sch
kicad-cli sch export pdf -o <出力先>/lte-module.pdf <出力先>/lte-module.kicad_sch
python3 verify.py <出力先>
```

最後の行が照合の結果。保存時点の結果は次のとおり。

```
components 231  nets intended 148  nets extracted 148  mismatches 0  no-connect pins 62
```

`lte_design.py` は、回路図のほかに `intended_nets.txt`（定義した接続）と `bom.csv`（部品表）を出力先に書く。`verify.py` は `intended_nets.txt` と `lte-module.net` を比べる。

- `lte_design.py`：回路の定義（部品、値、接続、配置）
- `schgen.py`：回路図ファイルの書き出し
- `klib.py`、`sexp.py`：KiCad の部品ライブラリーの読み込み
- `verify.py`：KiCad が読み取った接続と、定義した接続の照合

KiCad 7.0.11 と、その標準ライブラリー（`/usr/share/kicad/symbols`）が必要。
