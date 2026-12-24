#!/bin/bash
# Test 15 smoke checks: NOT experimental data. Every check uses its own folder under the smoke folder, never
# experiments/ea_test15/. Each check prints PASS or FAIL; the script exits with the number of failures.
#   0. modes and folders: bad T15_SMOKE values, a smoke test without its own folder or inside the formal folder,
#      a formal draw outside the formal folder, a smoke budget in formal mode: all refused
#   1. resources: stages 216 and 288 at 8 workers with a tiny budget; peak memory and time; every slot once
#   2. instances: a changed target, then a changed target with every hash recomputed: run and report refuse
#   3. untrusted rows: one in Stage 2, one in Stage 1, one that belongs to no stage: the verdicts are withheld
#   4. resume with another configuration (workers, budget): refused
#   5. Stage 2 gate: a Stage 1 fault stops Stage 2 until investigation_216.md exists
#   6. STOP and the lock: a second run and a draw while a run is active are refused; STOP ends Glucose with its
#      count; nothing new starts
#   7. kill and resume, one budget throughout: the parent killed while workers solve; a new run refuses while
#      they live; after they are ended it records them as interrupted, keeps every earlier row, finishes every
#      slot once and leaves no marker; a marker for a recorded slot is removed, not recorded twice
# Usage, from the repository root:  bash experiments/ea_test15_smoke.sh   (about 6 minutes)
set -u
cd "$(dirname "$0")/.."
S=experiments/ea_test15_smoke_$(date +%Y%m%d_%H%M%S); mkdir -p "$S"; LOG="$S/smoke.log"
T=experiments/ea_test15.py
FAILS=0
say()  { echo "$@" | tee -a "$LOG"; }
pass() { say "PASS  $*"; }
fail() { say "FAIL  $*"; FAILS=$((FAILS + 1)); }
# ok "description" command...   /   refused "description" "expected text" command...
ok()      { local d=$1; shift; if "$@" >>"$LOG" 2>&1; then pass "$d"; else fail "$d (exit $?)"; fi; }
refused() { local d=$1 want=$2; shift 2; local out; out=$("$@" 2>&1); local rc=$?; echo "$out" >>"$LOG"
            if [ $rc -ne 0 ] && echo "$out" | grep -q -- "$want"; then pass "$d"; else fail "$d (exit $rc)"; fi; }
check()   { local d=$1; shift; local out; out=$(python3 -I "$S/check.py" "$@" 2>&1); local rc=$?
            echo "$out" >>"$LOG"; if [ $rc -eq 0 ]; then pass "$d${out:+: $out}"; else fail "$d: $out"; fi; }

cat >"$S/check.py" <<'PY'
import csv, glob, hashlib, json, os, sys
cmd, d = sys.argv[1], sys.argv[2]
def rows():
    p = os.path.join(d, "results.csv")
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []
def die(msg):
    print(msg); sys.exit(1)
if cmd == "final":                       # final DIR N: N rows, one per slot, no marker left
    n = int(sys.argv[3]); r = rows()
    slots = [(x["pair"], x["geometry"], x["solver"], x["run"]) for x in r]
    markers = glob.glob(os.path.join(d, "running", "*.start"))
    if len(r) != n or len(set(slots)) != len(slots) or markers:
        die(f"{len(r)} rows (expected {n}), {len(set(slots))} distinct slots, {len(markers)} markers left")
    print(f"{n} rows, one per slot, no marker left")
elif cmd == "count":                     # count DIR STATUS MIN MAX
    k = sum(x["status"] == sys.argv[3] for x in rows())
    if not int(sys.argv[4]) <= k <= int(sys.argv[5]):
        die(f"{k} rows with status {sys.argv[3]}")
    print(f"{k} {sys.argv[3]}")
elif cmd == "markers":                   # markers DIR: print the number of start markers
    print(len(glob.glob(os.path.join(d, "running", "*.start"))))
elif cmd == "snapshot":                  # snapshot DIR FILE: save the rows
    json.dump(rows(), open(sys.argv[3], "w"))
elif cmd == "kept":                      # kept DIR FILE: every saved row is still there, unchanged
    old = json.load(open(sys.argv[3])); now = rows()
    missing = [x for x in old if x not in now]
    if missing:
        die(f"{len(missing)} earlier rows changed or missing")
    print(f"{len(old)} earlier rows unchanged")
elif cmd == "tamper":                    # tamper DIR MODE: change one target; MODE rehash also fixes every hash
    p = os.path.join(d, "instances.json"); inst = json.load(open(p))
    one = inst["pairs"]["216"]["0"]; g = sorted(one["targets"])[0]; t = one["targets"][g]
    t = ("0" if t[0] == "1" else "1") + t[1:]; one["targets"][g] = t
    if sys.argv[3] == "rehash":
        one["target_sha256"][g] = hashlib.sha256(t.encode()).hexdigest()
        one["target_density"][g] = t.count("1") / len(t)
    json.dump(inst, open(p, "w"), indent=2)
    if sys.argv[3] == "rehash":
        h = hashlib.sha256(open(p, "rb").read()).hexdigest()
        open(os.path.join(d, "instances.sha256"), "w").write(f"{h}  instances.json\n")
elif cmd == "addrow":                    # addrow DIR PAIR GEOMETRY SOLVER RUN: append a well-formed found row
    r = rows(); x = dict(r[0])
    x.update(pair=sys.argv[3], geometry=sys.argv[4], solver=sys.argv[5], run=sys.argv[6])
    with open(os.path.join(d, "results.csv"), "a", newline="") as f:
        csv.DictWriter(f, fieldnames=list(r[0])).writerow(x)
elif cmd == "fault":                     # fault DIR: turn the first Stage 1 row into an UNSAT fault
    r = rows(); i = next(i for i, x in enumerate(r) if x["pair"] == "216")
    r[i].update(status="unsat", conflicts="", solve_seconds="", verified="")
    with open(os.path.join(d, "results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(r[0])); w.writeheader(); w.writerows(r)
elif cmd == "stage":                     # stage DIR PAIR: keep only that stage's rows
    r = [x for x in rows() if x["pair"] == sys.argv[3]]
    with open(os.path.join(d, "results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(r[0])); w.writeheader(); w.writerows(r)
PY

say "Test 15 smoke checks, $(date '+%Y-%m-%d %H:%M:%S'), $(uname -sm), $(python3 --version 2>&1). Not experimental data."
export T15_WORKERS=8

say ""; say "== 0. modes and folders =="
refused "T15_SMOKE=yes refused" "must be unset, 0 or 1" env T15_SMOKE=yes python3 $T report
refused "T15_SMOKE=0x refused" "must be unset, 0 or 1" env T15_SMOKE=0x python3 $T report
refused "smoke test without its own T15_OUT refused" "needs its own T15_OUT" env -u T15_OUT T15_SMOKE=1 python3 $T draw
refused "smoke test in the formal folder refused" "overlaps the formal folder" env T15_SMOKE=1 T15_OUT=experiments/ea_test15 python3 $T draw
refused "smoke test in a folder holding the formal one refused" "overlaps the formal folder" env T15_SMOKE=1 T15_OUT=experiments python3 $T draw
refused "formal draw outside the formal folder refused" "uses only" env -u T15_SMOKE T15_OUT="$S/formal" python3 $T draw
refused "smoke budget in formal mode refused" "smoke tests only" env -u T15_SMOKE T15_SMOKE_BUDGET=5 python3 $T report
[ ! -e experiments/ea_test15 ] && pass "formal folder untouched" || say "note: experiments/ea_test15 exists (from a formal draw)"

export T15_SMOKE=1
say ""; say "== 1. resources: stages 216 and 288, 8 workers, budget 20,000 =="
R="$S/resources"; export T15_OUT="$R" T15_SMOKE_BUDGET=20000
ok "draw" python3 $T draw
if [ "$(uname)" = Darwin ]; then TIMEV=(/usr/bin/time -l)
elif [ -x /usr/bin/time ]; then TIMEV=(/usr/bin/time -v); else TIMEV=(); fi
T0=$(date +%s)
ok "run 216" "${TIMEV[@]}" python3 $T run 216
ok "run 288" "${TIMEV[@]}" python3 $T run 288
say "both stages took $(( $(date +%s) - T0 )) s; peak memory of the parent (each worker's is similar):"
grep -iE "maximum resident" "$LOG" | tail -2 | tee -a "$LOG" >/dev/null
check "every slot once" final "$R" 12
python3 $T report >"$S/report_resources.txt" 2>&1
grep -q "UNTRUSTED\|WITHHELD" "$S/report_resources.txt" && fail "report has untrusted rows" || pass "report: every row trusted"

say ""; say "== 2. instances =="
for mode in plain rehash; do
  X="$S/tamper_$mode"; cp -R "$R" "$X"; rm -f "$X/run.lock" "$X/workers.lock"
  python3 -I "$S/check.py" tamper "$X" $mode
  want=$([ $mode = plain ] && echo "differs from instances.sha256" || echo "not drive_step of its start")
  refused "changed target ($mode): run refused" "$want" env T15_OUT="$X" python3 $T run 216
  refused "changed target ($mode): report refused" "$want" env T15_OUT="$X" python3 $T report
done

say ""; say "== 3. untrusted rows =="
for c in "288 3x3x4x8 glucose4 0|STAGE 2 VERDICT WITHHELD" "216 3x3x3x9 cadical153 0|STAGE 1 VERDICT WITHHELD" \
         "999 3x3x3x8 cadical153 0|REPORT WITHHELD"; do
  X="$S/untrusted_$(echo "$c" | cut -d' ' -f1-3 | tr ' ' _)"; cp -R "$R" "$X"; rm -f "$X/run.lock" "$X/workers.lock"
  python3 -I "$S/check.py" addrow "$X" ${c%%|*}
  out=$(T15_OUT="$X" python3 $T report 2>&1); echo "$out" >>"$LOG"
  echo "$out" | grep -q "${c##*|}" && pass "row '${c%%|*}': ${c##*|}" || fail "row '${c%%|*}': not withheld"
done

say ""; say "== 4. resume with another configuration =="
refused "other worker count refused" "workers" env T15_WORKERS=2 python3 $T run 216
refused "other budget refused" "conflict_budget" env T15_SMOKE_BUDGET=30000 python3 $T run 216

say ""; say "== 5. Stage 2 gate =="
X="$S/gate"; mkdir -p "$X"; cp "$R"/instances.json "$R"/instances.sha256 "$R"/started_216.json "$R"/results.csv "$X"/
python3 -I "$S/check.py" stage "$X" 216; python3 -I "$S/check.py" fault "$X"
refused "Stage 2 refused after a Stage 1 fault" "investigation_216.md" env T15_OUT="$X" python3 $T run 288
echo "smoke test: fault planted by the smoke script" >"$X/investigation_216.md"
ok "Stage 2 runs once investigation_216.md exists" env T15_OUT="$X" python3 $T run 288
out=$(T15_OUT="$X" python3 $T report 2>&1); echo "$out" >>"$LOG"
echo "$out" | grep -q "STAGE 1 VERDICT WITHHELD" && pass "Stage 1 verdict still withheld" || fail "Stage 1 verdict not withheld"

say ""; say "== 6. STOP and the lock (budget 50 M, 2 workers) =="
X="$S/stop"; export T15_OUT="$X" T15_WORKERS=2 T15_SMOKE_BUDGET=50000000
ok "draw" python3 $T draw
python3 $T run 216 >>"$LOG" 2>&1 &
RUN=$!; sleep 10
refused "second run while one is active refused" "holds" python3 $T run 216
refused "draw while a run is active refused" "holds" python3 $T draw
sleep 20; touch "$X/STOP"; say "STOP created $(date '+%H:%M:%S')"; sleep 30
pkill -9 -P $RUN; kill -9 $RUN 2>/dev/null; wait $RUN 2>/dev/null
check "a Glucose run stopped with its count" count "$X" stopped 1 2
check "nothing new started after STOP" count "$X" not_started_stop 4 7
say "markers left (a CaDiCaL run cannot be interrupted, so it was killed here): $(ls "$X/running" | tr '\n' ' ')"

say ""; say "== 7. kill and resume, budget 150,000 throughout (2 workers) =="
X="$S/kill"; export T15_OUT="$X" T15_WORKERS=2 T15_SMOKE_BUDGET=150000
ok "draw" python3 $T draw
python3 $T run 216 >>"$LOG" 2>&1 &
RUN=$!; sleep 25
KIDS=$(pgrep -P $RUN | tr '\n' ' ')
python3 -I "$S/check.py" snapshot "$X" "$S/kill_rows.json"
kill -9 $RUN; wait $RUN 2>/dev/null
M=$(python3 -I "$S/check.py" markers "$X")
say "parent killed at $(date '+%H:%M:%S'); workers $KIDS still alive; $M runs in progress"
[ "$M" -ge 1 ] && pass "runs were in progress at the kill ($M)" || fail "no run in progress at the kill"
refused "run refused while the orphaned workers live" "still hold" python3 $T run 216
kill -9 $KIDS 2>/dev/null; sleep 2
ok "resume with the same budget" python3 $T run 216
check "the killed runs recorded as interrupted" count "$X" interrupted "$M" "$M"
check "earlier rows kept" kept "$X" "$S/kill_rows.json"
check "every slot once" final "$X" 8
python3 $T report >"$S/report_kill.txt" 2>&1
grep -q "UNTRUSTED" "$S/report_kill.txt" && fail "report has untrusted rows" || pass "report: every row trusted"
R1=$(awk -F, 'NR==2{print $1"_"$2"_"$3"_"$4}' "$X/results.csv"); touch "$X/running/$R1.start"
out=$(python3 $T run 216 2>&1); echo "$out" >>"$LOG"
echo "$out" | grep -q "row already recorded, marker removed" && pass "marker for a recorded slot removed" || fail "marker not handled"
check "still every slot once" final "$X" 8

say ""; say "$FAILS failure(s); full log: $LOG"
exit $FAILS
