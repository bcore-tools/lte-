#!/bin/sh
# usage: run.sh <output directory> [sheet[,sheet]]   - build, export the KiCad netlist, compare, ERC, PDF
# with a sheet list only those sheets are drawn from draw_<sheet>.py; the others stay in label style
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$1
rm -rf "$OUT"
python3 -B "$HERE/build.py" "$OUT" $2 || true
cp -r "$HERE/LTE.pretty" "$OUT/"          # project footprint library (referenced as ${KIPRJMOD}/LTE.pretty)
cd "$OUT"
kicad-cli sch export netlist --format kicadsexpr -o lte-module.net lte-module.kicad_sch >/dev/null 2>&1
python3 -B "$HERE/verify.py" "$OUT" || true
kicad-cli sch erc --severity-all --format json -o erc.json lte-module.kicad_sch 2>&1 | grep -i violation || true
python3 - <<'PY'
import json, collections
d = json.load(open('erc.json'))
c = collections.Counter()
for sh in d.get('sheets', []):
    for v in sh.get('violations', []):
        c[(v['severity'], v['type'])] += 1
        if v['type'] not in ('lib_symbol_mismatch', 'footprint_link_issues'):
            print(' ERC', sh.get('path'), v['type'], '|', v.get('description'), [i.get('description') for i in v.get('items', [])])
print(' ERC summary', dict(c))
PY
kicad-cli sch export pdf -o lte-module.pdf lte-module.kicad_sch >/dev/null 2>&1
