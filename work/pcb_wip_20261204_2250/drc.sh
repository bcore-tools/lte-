#!/bin/sh
# usage: drc.sh <project dir> [extra kicad-cli options]   -> drc.json + summary by type
D=$1; shift
kicad-cli pcb drc --format json --severity-all --units mm "$@" -o $D/drc.json $D/lte-module.kicad_pcb 2>&1 | tail -2
python3 - $D/drc.json <<'PY'
import json, sys, collections
d = json.load(open(sys.argv[1]))
for key in ("violations", "unconnected_items", "schematic_parity"):
    c = collections.Counter((v["type"], v["severity"]) for v in d.get(key, []))
    print(key, len(d.get(key, [])), dict(c))
PY
