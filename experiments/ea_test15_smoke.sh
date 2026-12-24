#!/bin/bash
# Test 15 smoke checks: NOT experimental data. Every check uses its own folder under smoke/, never ea_test15/.
#   1. resources: stage 216, then 288, at 8 workers with a tiny budget; peak memory and time
#   (in smoke mode only, a missing Test 14 instances file is allowed; the draw then says so)
#   2. STOP: a running Glucose run ends with its count recorded; nothing new starts
#   3. kill and resume: a hard kill mid-stage, then `run 216` again; leftover runs become `interrupted`;
#      a marker whose row was already written is removed, not recorded twice
# Usage, from the repository root:  bash experiments/ea_test15_smoke.sh   (about 5 minutes)
set -u
cd "$(dirname "$0")/.."
S=experiments/ea_test15_smoke_$(date +%Y%m%d_%H%M); mkdir -p "$S"; LOG="$S/smoke.log"
export T15_SMOKE=1
say() { echo "$@" | tee -a "$LOG"; }
say "Test 15 smoke checks, $(date '+%Y-%m-%d %H:%M:%S'), $(uname -sm), $(python3 --version 2>&1). Not experimental data."

say ""; say "== 1. resources: stage 216 then 288, 8 workers, budget 20,000 =="
export T15_OUT="$S/resources" T15_WORKERS=8
python3 experiments/ea_test15.py draw >>"$LOG" 2>&1
if [ "$(uname)" = Darwin ]; then TIMEV=(/usr/bin/time -l)
elif [ -x /usr/bin/time ]; then TIMEV=(/usr/bin/time -v); else TIMEV=(); fi
T0=$(date +%s)
"${TIMEV[@]}" python3 experiments/ea_test15.py run 216 >>"$LOG" 2>&1
"${TIMEV[@]}" python3 experiments/ea_test15.py run 288 >>"$LOG" 2>&1
say "stage took $(( $(date +%s) - T0 )) s (peak memory of the parent is below; each worker's is similar)"
grep -iE "maximum resident" "$LOG" | tail -1 | tee -a "$LOG" >/dev/null

say ""; say "== 2. STOP after 30 s (budget 50 M, 2 workers) =="
export T15_OUT="$S/stop" T15_WORKERS=2 T15_SMOKE_BUDGET=50000000
python3 experiments/ea_test15.py draw >>"$LOG" 2>&1
( sleep 30; touch "$T15_OUT/STOP"; echo "STOP created $(date '+%H:%M:%S')" >>"$LOG" ) &
python3 experiments/ea_test15.py run 216 >>"$LOG" 2>&1 &
RUN=$!; sleep 60; pkill -9 -P $RUN; kill -9 $RUN 2>/dev/null; wait $RUN 2>/dev/null
say "results.csv:"; cat "$T15_OUT/results.csv" | tee -a "$LOG" >/dev/null
say "markers left (a CaDiCaL run cannot be interrupted, so it is killed here and stays as a marker):"
ls "$T15_OUT/running" | tee -a "$LOG"

say ""; say "== 3. hard kill after 20 s, then resume (budget 20 M for the killed runs) =="
export T15_OUT="$S/kill" T15_WORKERS=2 T15_SMOKE_BUDGET=20000000
python3 experiments/ea_test15.py draw >>"$LOG" 2>&1
python3 experiments/ea_test15.py run 216 >>"$LOG" 2>&1 &
RUN=$!; sleep 20; pkill -9 -P $RUN; kill -9 $RUN; wait $RUN 2>/dev/null
say "killed at $(date '+%H:%M:%S'); markers left:"; ls "$T15_OUT/running" | tee -a "$LOG"
say "resume, budget 20,000:"
T15_SMOKE_BUDGET=20000 python3 experiments/ea_test15.py run 216 >>"$LOG" 2>&1
say "a marker for a slot that already has a row (as if stopped between writing the row and removing it):"
R=$(awk -F, 'NR==2{print $1"_"$2"_"$3"_"$4}' "$T15_OUT/results.csv"); touch "$T15_OUT/running/$R.start"
T15_SMOKE_BUDGET=20000 python3 experiments/ea_test15.py run 216 2>&1 | grep -E "marker|pending" | tee -a "$LOG"
say "results.csv:"; cat "$T15_OUT/results.csv" | tee -a "$LOG" >/dev/null
say ""; say "done; full log: $LOG"
