#!/bin/bash
# Rung 6 scoring: count once, both columns, ledger rows, McNemar (drawn and full) vs sm and rung 5/4.
REPO=${REPO:-$(git rev-parse --show-toplevel)}
set -x
W=$REPO
PY=$W/.venv/Scripts/python.exe
E=$HOME/bt-eval-runs; R=$E/rung6; G=$HOME/bt-ideal/hg-golden-v3; WT=$HOME/bt-ideal/mr-weights
cd $W
# baseline "rung 5": v13f for F-007 and F-011, v13e (rung 4) for the other 4, already scored count once (E81)
for n in 1 2; do
  B=$R/base/r5-d$n; mkdir -p $B
  for j in F-007 F-011; do cp -r $E/dr/v13f-d$n/$j $B/; done
  for j in F-002 F-008 F-009 F-012; do cp -r $E/dr/v13e-d$n/$j $B/; done
done
$PY -m evals.qty_compare rescore --golden $G --runs $R/runs/rung6-d1 $R/runs/rung6-d2 --once
PYTHONPATH=$W $PY $E/dr-report.py $E/dr/sm-r1-g3 $E/dr/sm-r2-g3 $R/base/r5-d1 $R/base/r5-d2 $R/runs/rung6-d1 $R/runs/rung6-d2 > $R/report.md
for side in "sm $E/dr/sm-r1-g3 $E/dr/sm-r2-g3" "r5 $R/base/r5-d1 $R/base/r5-d2"; do
  set -- $side; n=$1; shift
  $PY -m evals.qty_compare compare --golden $G --a "$@" --b $R/runs/rung6-d1 $R/runs/rung6-d2 --by line --mode-a once --mode-b once --weights $WT --drawn > $R/cmp-$n-drawn.txt 2>&1
  $PY -m evals.qty_compare compare --golden $G --a "$@" --b $R/runs/rung6-d1 $R/runs/rung6-d2 --by line --mode-a once --mode-b once --weights $WT > $R/cmp-$n-full.txt 2>&1
done
$PY -m evals.ledger add-qty --golden $G --weights $WT --runs $R/runs/rung6-d1 $R/runs/rung6-d2 --label rung6 --once --drawn > $R/ledger-drawn.txt 2>&1
$PY -m evals.ledger add-qty --golden $G --weights $WT --runs $R/runs/rung6-d1 $R/runs/rung6-d2 --label rung6 --once > $R/ledger-full.txt 2>&1
echo done
