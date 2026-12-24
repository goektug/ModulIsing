#!/bin/bash
# Negative control for T15-R3-A. NOT experimental data.
# Runs the same duplicate-row steps with ea_test15.py at e3e8498c (before the fix) and at HEAD (after it), both
# taken from git, and records the disposition state after each change in the number of identical rows:
#   A. rows of one readable run: two copies, disposition written, a third copy added; disposition written for
#      three, one copy removed (back to two)
#   B. rows without a readable run: one copy, disposition written, a second copy added; disposition written for
#      two, one copy removed (back to one)
# Expected: e3e8498c keeps the earlier disposition ("confined") after every change; HEAD invalidates it every time.
# Usage, from the repository root, after a smoke run:  bash experiments/ea_test15_control.sh <smoke folder>
set -u
SM=${1:?usage: ea_test15_control.sh <smoke folder>}
LOG="$SM/control.log"; CHK="python3 -I $SM/check.py"
export T15_SMOKE=1 T15_SMOKE_BUDGET=20000 T15_WORKERS=8
say() { echo "$@" | tee -a "$LOG"; }
say "Test 15 negative control for T15-R3-A, $(date '+%Y-%m-%d %H:%M:%S'), $(uname -sm). Not experimental data."
say "repository HEAD: $(git rev-parse HEAD) | changed since the commit: $(git status --porcelain -- experiments/ea_test15.py | tr '\n' ' ')"
say "instances and Stage 1 rows from: $SM/resources"
BAD=0
state() { T15_OUT="$1" python3 "$2" report 2>&1 | grep -E "^  Disposition:" | head -1 | cut -c3-; }
for rev in e3e8498c HEAD; do
  SC="experiments/ea_test15_control_${rev}.py"
  git show "$rev:experiments/ea_test15.py" > "$SC"
  want=$([ $rev = HEAD ] && echo invalid || echo confined)
  say ""; say "== ea_test15.py at $rev ($(git rev-parse --short=12 $rev)), sha256 $(python3 -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" "$SC")"
  for case in A B; do
    X="$SM/control_${rev}_$case"; rm -rf "$X"; mkdir -p "$X"
    cp "$SM"/resources/instances.json "$SM"/resources/instances.sha256 "$SM"/resources/started_216.json "$SM"/resources/results.csv "$X"/
    $CHK stage "$X" 216
    if [ $case = A ]; then first=dup; grow=dup; shrink=undup; a="two rows of one run"; b="three"; c="back to two"
    else first=unreadable; grow=duplast; shrink=droplast; a="one row without a readable run"; b="two"; c="back to one"; fi
    $CHK $first "$X"; $CHK dispose "$X" 216 confined "$SC" >/dev/null
    say "$case. $a, disposition written: $(state "$X" "$SC")"
    $CHK $grow "$X"; s1=$(state "$X" "$SC"); say "$case. $b copies, that disposition kept: $s1"
    $CHK dispose "$X" 216 confined "$SC" >/dev/null; $CHK $shrink "$X"; s2=$(state "$X" "$SC")
    say "$case. disposition written for $b, then $c: $s2"
    for st in "$s1" "$s2"; do case "$st" in "Disposition: $want"*) ;; *) BAD=$((BAD + 1));; esac; done
  done
  rm -f "$SC"
done
say ""; say "expected: e3e8498c keeps the disposition (confined) after every change; HEAD invalidates it (invalid) every time"
say "$BAD unexpected state(s); log: $LOG"
exit $BAD
