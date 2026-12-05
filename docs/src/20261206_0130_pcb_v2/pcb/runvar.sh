#!/bin/sh
# usage: runvar.sh <name> <board.json> [extra env assignments...]
N=$1; B=$2; shift 2
env IN2=1 L2COST=100 VIA_D=0.45 VIA_DRILL=0.25 CLR=0.127 ROUNDS=80 STALLEND=8 TMAX=3000 REPAIR=3 RTRIES=6 TIDY=2 "$@" \
  python3 -u router3.py $B route_$N.json > route_$N.log 2>&1
echo "exit $?" >> route_$N.log
