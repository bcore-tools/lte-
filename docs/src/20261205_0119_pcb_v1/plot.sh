#!/bin/sh
# usage: plot.sh <project dir> <out prefix>   -> PNG per copper layer (seen from the top) for checking
D=$1; O=$2; S=/tmp/claude-0/-home-user-lte-/32e327ce-b3d5-5cb6-ad94-f191a88b44b4/scratchpad
for L in F.Cu In1.Cu In2.Cu B.Cu; do
  kicad-cli pcb export svg --layers $L,Edge.Cuts --page-size-mode 2 --exclude-drawing-sheet --black-and-white -o ${O}_$L.svg $D/lte-module.kicad_pcb >/dev/null 2>&1
  node $S/render_any.js ${O}_$L.svg ${O}_$L.png 252 302 6 >/dev/null 2>&1
done
ls ${O}_*.png
