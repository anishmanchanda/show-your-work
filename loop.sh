#!/bin/sh
# One run at a time, so timings are clean. Usage: ./loop.sh prefix v3 v1 v2 ...
# Failed runs are kept: run.py saves whatever happened.
prefix=$1; shift; n=0
for v in "$@"; do
  n=$((n + 1)); label="$prefix-$n-$v"
  .venv/bin/python run.py "$v" "$label" | tee "results/$label.log"
done
