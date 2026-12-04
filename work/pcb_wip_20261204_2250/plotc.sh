#!/bin/sh
# usage: plotc.sh <project dir> <out png> <x0 y0 x1 y1 in board mm> [scale px/mm]   colour plot of F.Cu (red) and B.Cu (blue), seen from the top
D=$1; O=$2; S=/tmp/claude-0/-home-user-lte-/32e327ce-b3d5-5cb6-ad94-f191a88b44b4/scratchpad
kicad-cli pcb export svg --layers B.Cu,F.Cu,Edge.Cuts --page-size-mode 2 --exclude-drawing-sheet -o ${O%.png}.svg $D/lte-module.kicad_pcb >/dev/null 2>&1
python3 - "$@" <<'PY'
import sys, re
o = sys.argv[2]; x0, y0, x1, y1 = map(float, sys.argv[3:7]); sc = float(sys.argv[7]) if len(sys.argv) > 7 else 30
svg = open(o[:-4] + ".svg").read()
m = re.search(r'viewBox="([\d.\- ]+)"', svg)
vb = list(map(float, m.group(1).split()))
# page-size-mode 2 = board area only: the view box starts at the board's top-left corner (minus the line width)
nx0, ny0 = vb[0] + x0 + 0.05, vb[1] + y0 + 0.05
svg = re.sub(r'viewBox="[\d.\- ]+"', f'viewBox="{nx0} {ny0} {x1 - x0} {y1 - y0}"', svg, 1)
svg = re.sub(r'width="[\d.]+mm"', f'width="{(x1 - x0) * sc}px"', svg, 1)
svg = re.sub(r'height="[\d.]+mm"', f'height="{(y1 - y0) * sc}px"', svg, 1)
open(o[:-4] + "_c.svg", "w").write(svg)
print(int((x1 - x0) * sc), int((y1 - y0) * sc))
PY
