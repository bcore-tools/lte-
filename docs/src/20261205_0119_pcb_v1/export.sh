#!/bin/sh
# usage: export.sh <project dir> <out dir> <file prefix>
#   Gerber + drill (zip), parts position (csv), copper layer pictures (svg), 3D views (png, board only: no part models installed)
D=$1; O=$2; P=$3
B=$D/lte-module.kicad_pcb
mkdir -p $O/gerber
kicad-cli pcb export gerbers --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts \
  --subtract-soldermask --use-drill-file-origin -o $O/gerber/ $B >/dev/null
kicad-cli pcb export drill --format excellon --excellon-separate-th --generate-map --map-format pdf -o $O/gerber/ $B >/dev/null
(cd $O && zip -qr ${P}_gerber.zip gerber && rm -r gerber)
kicad-cli pcb export pos --format csv --units mm --side both -o $O/${P}_position.csv $B >/dev/null
for L in F.Cu In1.Cu In2.Cu B.Cu; do
  kicad-cli pcb export svg --layers $L,Edge.Cuts --page-size-mode 2 --exclude-drawing-sheet -o $O/${P}_$L.svg $B >/dev/null 2>&1
done
kicad-cli pcb render --side top --width 1600 --height 2000 --quality high -o $O/${P}_3d_top.png $B >/dev/null 2>&1
kicad-cli pcb render --side bottom --width 1600 --height 2000 --quality high -o $O/${P}_3d_bottom.png $B >/dev/null 2>&1
ls -la $O
