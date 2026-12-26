#!/bin/bash
# Frozen H1-H6 grid: given conditions x streams 101-110 (+101 twice more), run.py, planted notes on.
cd /home/user/read-committed
CONDS="$*"; S=${SOCK:-/nonexistent}
{ for s in $(seq 101 110); do for c in $CONDS; do echo "a $s $c"; done; done
  for rep in b c; do for c in $CONDS; do echo "$rep 101 $c"; done; done; } |
xargs -P 8 -L 1 bash -c '
rep=$0; s=$1; c=$2; out=runs/grid/rep_$rep; mkdir -p $out
python3 -m rc.run --cond $c --stream $s --n 150 --opaque 0.2 --wrong --llm openrouter --engine local --sock '$S' --out $out > $out/${c}_s$s.log 2>&1 && echo "done $rep $s $c" || echo "FAIL $rep $s $c"'
echo GRID_DONE
