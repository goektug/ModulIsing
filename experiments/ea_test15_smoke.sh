#!/bin/bash
# Test 15 smoke checks: NOT experimental data. Every check uses its own folder under the smoke folder, or a scratch
# git repository in a temporary folder; none touches experiments/ea_test15/. Each check prints PASS or FAIL; the
# script exits with the number of failures. The log begins with the commit, the file hashes and the versions tested.
#   0. modes and folders: bad T15_SMOKE values, a smoke test without its own folder or inside the formal folder,
#      a formal draw outside the formal folder, a formal run without 8 workers, a smoke budget in formal mode
#   1. resources: stages 216 and 288 at 8 workers with a tiny budget; peak memory and time; every slot once
#   2. instances: a changed target, then a changed target with every hash recomputed: run and report refuse
#   3. untrusted rows: one in Stage 2, one in Stage 1, one that belongs to no stage: the readings are withheld;
#      partial fault evidence next to a trusted row: that run is excluded and the stage withheld; identical
#      duplicate rows: two becoming three, and three going back to two, each invalidate the disposition written
#      before, withhold the reading and refuse Stage 2, with the slot excluded throughout; identical rows without a
#      readable run: one becoming two, and two going back to one, do the same
#   4. resume with another configuration (workers, budget), or without the stage's start record: refused
#   5. Stage 2 gate, fault row without evidence: refused until a complete disposition confines the fault; the
#      disposition records the missing evidence as null, and a change to the fault row invalidates it
#   6. STOP and the lock: a second run and a draw while a run is active are refused; STOP ends Glucose with its
#      count; nothing new starts
#   7. kill and resume, one budget throughout: the parent killed while workers solve; a new run refuses while
#      they live; after they are ended it records them as interrupted, keeps every earlier row, finishes every
#      slot once and leaves no marker; a marker for a recorded slot is removed, not recorded twice
#   8. a parent crash after a worker wrote fault evidence: the slot is recorded as the fault, not as interrupted;
#      the reading is withheld; Stage 2 is refused for no disposition, an empty one, a wrong evidence hash, an empty
#      write-up and a shared fault, and runs after a complete disposition confining the fault
#   9. the formal path, in a scratch git repository: each step refuses until the one before it is committed; an
#      official report needs the manifest, the pre-run record and the commits to match, else it is diagnostic (a
#      changed ea_core.py or securemem.py included); nine Stage 2 pairs, 7 for, 1 against and 1 with partial fault
#      evidence, give 7 of 8 decisive pairs, with the faulty run left out of every count and median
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
ok()      { local d=$1; shift; local out; out=$("$@" 2>&1); local rc=$?; echo "$out" >>"$LOG"
            if [ $rc -eq 0 ]; then pass "$d"; else fail "$d (exit $rc: $(echo "$out" | tail -1))"; fi; }
refused() { local d=$1 want=$2; shift 2; local out; out=$("$@" 2>&1); local rc=$?; echo "$out" >>"$LOG"
            if [ $rc -ne 0 ] && echo "$out" | grep -q -- "$want"; then pass "$d"; else fail "$d (exit $rc)"; fi; }
check()   { local d=$1; shift; local out; out=$(python3 -I "$S/check.py" "$@" 2>&1); local rc=$?
            echo "$out" >>"$LOG"; if [ $rc -eq 0 ]; then pass "$d${out:+: $out}"; else fail "$d: $out"; fi; }
# report_expect "description" DIR "regex that must not appear" "regex that must appear" ...
# The report must exit 0, be marked as a diagnostic report and show both stages.
report_expect() {
  local d=$1 dir=$2 exc=$3; shift 3; local out; out=$(T15_OUT="$dir" python3 $T report 2>&1); local rc=$?
  echo "$out" >>"$LOG"; local why=""
  [ $rc -eq 0 ] || why="exit $rc"
  echo "$out" | grep -q "UNVERIFIED DIAGNOSTIC REPORT" || why="$why; not marked diagnostic"
  echo "$out" | grep -q "^Stage 1 (216 cells)" && echo "$out" | grep -q "^Stage 2 (288 cells)" || why="$why; a stage missing"
  for inc in "$@"; do echo "$out" | grep -qE -- "$inc" || why="$why; no '$inc'"; done
  [ -n "$exc" ] && echo "$out" | grep -qE -- "$exc" && why="$why; shows '$exc'"
  if [ -z "$why" ]; then pass "$d"; else fail "$d ($why)"; fi
}

cat >"$S/check.py" <<'PY'
import csv, glob, hashlib, json, os, re, subprocess, sys
cmd, d = sys.argv[1], sys.argv[2]
def rows():
    p = os.path.join(d, "results.csv")
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []
def die(msg):
    print(msg); sys.exit(1)
def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()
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
        open(os.path.join(d, "instances.sha256"), "w").write(f"{sha(p)}  instances.json\n")
elif cmd == "addrow":                    # addrow DIR PAIR GEOMETRY SOLVER RUN: append a well-formed found row
    r = rows(); x = dict(r[0])
    x.update(pair=sys.argv[3], geometry=sys.argv[4], solver=sys.argv[5], run=sys.argv[6])
    with open(os.path.join(d, "results.csv"), "a", newline="") as f:
        csv.DictWriter(f, fieldnames=list(r[0])).writerow(x)
elif cmd == "fault":                     # fault DIR: turn the first Stage 1 row into an UNSAT fault (no evidence)
    r = rows(); i = next(i for i, x in enumerate(r) if x["pair"] == "216")
    r[i].update(status="unsat", solve_seconds="", verified="")
    with open(os.path.join(d, "results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(r[0])); w.writeheader(); w.writerows(r)
elif cmd == "stage":                     # stage DIR PAIR: keep only that stage's rows
    r = [x for x in rows() if x["pair"] == sys.argv[3]]
    with open(os.path.join(d, "results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(r[0])); w.writeheader(); w.writerows(r)
elif cmd == "evidence":                  # evidence DIR: plant fault evidence for the first left-over marker, as a
    m = sorted(glob.glob(os.path.join(d, "running", "*.start")))[0]   # worker does before its parent records the row
    sid = os.path.basename(m)[:-len(".start")]; pair, geom, solver, run = sid.split("_")
    inst = json.load(open(os.path.join(d, "instances.json")))["pairs"][pair][run]
    tgt = inst["targets"][geom]
    ev = {"slot": {"pair": pair, "geometry": geom, "solver": solver, "run": int(run)}, "status": "invalid",
          "unsat_by": None, "predecessor": inst["start"],
          "forward_image": ("0" if tgt[0] == "1" else "1") + tgt[1:], "conflicts": 1234, "budget": 0,
          "solver": solver, "start": inst["start"], "target": tgt,
          "cnf": {"variables": 1, "encoding_clauses": 1, "target_clauses": 1, "total_clauses": 2},
          "provenance": {"note": "planted by the smoke script"}, "started": "", "clock": ""}
    os.makedirs(os.path.join(d, "faults"), exist_ok=True)
    json.dump(ev, open(os.path.join(d, "faults", sid + ".json"), "w"), indent=2)
    print(sid)
elif cmd == "dispose":                   # dispose DIR STAGE MODE SCRIPT: write investigation_<STAGE>.json from the
    stage, mode, script = sys.argv[3:6]   # ids and hashes that the report prints
    out = subprocess.run([sys.executable, script, "report"], capture_output=True, text=True,
                         env={**os.environ, "T15_OUT": d}).stdout
    items, cur = [], None
    for line in out.splitlines():
        h = re.match(r"^Stage \d \((\d+) cells\)", line)
        if h:
            cur = h.group(1)
        f = re.match(r"^    ((?:fault|file|rows?):\S+)  row (\S+)  evidence (\S+)  ", line)
        if f and cur == stage:
            items.append({"id": f.group(1), "row_sha256": None if f.group(2) == "none" else f.group(2),
                          "evidence_sha256": None if f.group(3) == "none" else f.group(3),
                          "conclusion": "shared_fault" if mode == "shared" else "confined_to_run",
                          "finding": "smoke test: fault planted by the smoke script"})
    if mode == "wronghash":
        for it in items:
            it["evidence_sha256"] = "0" * 64
    w = os.path.join(d, f"investigation_{stage}.md")
    open(w, "w").write("" if mode == "emptywriteup" else "Smoke test: the fault was planted by the smoke script.\n")
    json.dump({"stage": stage, "writeup": os.path.basename(w), "writeup_sha256": sha(w), "items": items},
              open(os.path.join(d, f"investigation_{stage}.json"), "w"), indent=2)
    print(f"{len(items)} item(s), {mode}")
elif cmd == "touchrow":                  # touchrow DIR: change the clock of the first fault row (same slot)
    r = rows(); i = next(i for i, x in enumerate(r) if x["status"] in ("unsat", "invalid"))
    r[i]["clock"] = "2000-01-01 00:00:00"
    with open(os.path.join(d, "results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(r[0])); w.writeheader(); w.writerows(r)
elif cmd == "dup":                       # dup DIR: append an exact copy of the first row
    r = rows()
    with open(os.path.join(d, "results.csv"), "a", newline="") as f:
        csv.DictWriter(f, fieldnames=list(r[0])).writerow(r[0])
elif cmd == "undup":                     # undup DIR: remove the last row, an exact copy of the first
    r = rows()
    if r[-1] != r[0]:
        die("the last row is not a copy of the first")
    with open(os.path.join(d, "results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(r[0])); w.writeheader(); w.writerows(r[:-1])
elif cmd == "unreadable":                # unreadable DIR: append a copy of the first row whose run is not a number
    r = rows(); x = dict(r[0]); x["run"] = "x"
    with open(os.path.join(d, "results.csv"), "a", newline="") as f:
        csv.DictWriter(f, fieldnames=list(r[0])).writerow(x)
elif cmd == "duplast":                   # duplast DIR: append an exact copy of the last row
    r = rows()
    with open(os.path.join(d, "results.csv"), "a", newline="") as f:
        csv.DictWriter(f, fieldnames=list(r[0])).writerow(r[-1])
elif cmd == "droplast":                  # droplast DIR: remove the last row, an exact copy of the row before it
    r = rows()
    if r[-1] != r[-2]:
        die("the last row is not a copy of the row before it")
    with open(os.path.join(d, "results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(r[0])); w.writeheader(); w.writerows(r[:-1])
elif cmd == "partial":                   # partial DIR: leave partial evidence for the first row's slot
    x = rows()[0]; sid = "_".join((x["pair"], x["geometry"], x["solver"], x["run"]))
    os.makedirs(os.path.join(d, "faults"), exist_ok=True)
    open(os.path.join(d, "faults", sid + ".json.tmp"), "w").write('{"slot": {"pair"')
    print(sid)
elif cmd == "example":                   # example DIR: Raymond Chang's case for Stage 2 (CaDiCaL, nine pairs):
    inst = json.load(open(os.path.join(d, "instances.json")))     # 7 as predicted, 1 against, and 1 as predicted
    F = ["pair", "geometry", "solver", "run", "status", "conflicts", "budget", "solve_seconds", "encode_seconds",
         "variables", "encoding_clauses", "target_clauses", "total_clauses", "verified", "workers", "started", "clock"]
    out = []
    for r in range(9):                   # whose run has partial fault evidence; correct: 7 of 8, p = 0.0703125
        few, more = (300, 100) if r == 7 else (100, 200)
        for g, c in (("3x3x4x8", few), ("3x4x4x6", more)):
            out.append(dict(zip(F, ["288", g, "cadical153", r, "found", c, 100000000, "1.0", "0.5", 10, 20, 5, 25, 1,
                                    8, "x", "y"])))
    with open(os.path.join(d, "results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=F); w.writeheader(); w.writerows(out)
    os.makedirs(os.path.join(d, "faults"), exist_ok=True)
    open(os.path.join(d, "faults", "288_3x4x4x6_cadical153_8.json.tmp"), "w").write('{"slot"')
elif cmd == "skew":                      # skew MANIFEST: change a recorded version in the manifest
    m = json.load(open(d)); m["versions"]["numpy"] = "0.0.0"; json.dump(m, open(d, "w"), indent=2)
PY

say "Test 15 smoke checks, $(date '+%Y-%m-%d %H:%M:%S'), $(uname -sm). Not experimental data."
python3 - "$T" >>"$LOG" 2>&1 <<'PY'
import hashlib, platform, subprocess, sys
import numpy, pysat
files = ["experiments/ea_test15.py", "experiments/ea_test15_protocol.md", "experiments/ea_test15_smoke.sh",
         "experiments/escalation/ea_core.py", "jitter.py", "securemem.py"]
g = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True).stdout.strip()
print("commit:", g("rev-parse", "HEAD") or "unknown",
      "| changed since the commit:", g("status", "--porcelain", "--", *files) or "none")
for f in files:
    print(f"sha256 {hashlib.sha256(open(f, 'rb').read()).hexdigest()}  {f}")
print(f"python {platform.python_version()} | numpy {numpy.__version__} | python-sat {pysat.__version__}")
PY
tail -8 "$LOG"
export T15_WORKERS=8

say ""; say "== 0. modes and folders =="
refused "T15_SMOKE=yes refused" "must be unset, 0 or 1" env T15_SMOKE=yes python3 $T report
refused "T15_SMOKE=0x refused" "must be unset, 0 or 1" env T15_SMOKE=0x python3 $T report
refused "smoke test without its own T15_OUT refused" "needs its own T15_OUT" env -u T15_OUT T15_SMOKE=1 python3 $T draw
refused "smoke test in the formal folder refused" "overlaps the formal folder" env T15_SMOKE=1 T15_OUT=experiments/ea_test15 python3 $T draw
refused "smoke test in a folder holding the formal one refused" "overlaps the formal folder" env T15_SMOKE=1 T15_OUT=experiments python3 $T draw
refused "formal draw outside the formal folder refused" "uses only" env -u T15_SMOKE T15_OUT="$S/formal" python3 $T draw
refused "formal run with 2 workers refused" "exactly 8 workers" env -u T15_SMOKE -u T15_OUT T15_WORKERS=2 python3 $T run 216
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
say "both stages took $(( $(date +%s) - T0 )) s; maximum resident set size reported by time (the run, not the sum over workers):"
grep -iE "maximum resident" "$LOG" | tail -2 | tee -a "$LOG" >/dev/null
check "every slot once" final "$R" 12
report_expect "report: both stages read, every row trusted" "$R" "UNTRUSTED|WITHHELD" \
  "STAGE 1 READING, NOT A VERDICT" "STAGE 2 READING, NOT A VERDICT"

say ""; say "== 2. instances =="
for mode in plain rehash; do
  X="$S/tamper_$mode"; cp -R "$R" "$X"; rm -f "$X/run.lock" "$X/workers.lock"
  python3 -I "$S/check.py" tamper "$X" $mode
  want=$([ $mode = plain ] && echo "differs from instances.sha256" || echo "not drive_step of its start")
  refused "changed target ($mode): run refused" "$want" env T15_OUT="$X" python3 $T run 216
  refused "changed target ($mode): report refused" "$want" env T15_OUT="$X" python3 $T report
done

say ""; say "== 3. untrusted rows and partial evidence =="
for c in "288 3x3x4x8 glucose4 0|STAGE 2 WITHHELD" "216 3x3x3x9 cadical153 0|STAGE 1 WITHHELD" \
         "999 3x3x3x8 cadical153 0|REPORT WITHHELD"; do
  X="$S/untrusted_$(echo "$c" | cut -d' ' -f1-3 | tr ' ' _)"; cp -R "$R" "$X"; rm -f "$X/run.lock" "$X/workers.lock"
  python3 -I "$S/check.py" addrow "$X" ${c%%|*}
  report_expect "row '${c%%|*}': ${c##*|}" "$X" "" "${c##*|}" "UNTRUSTED ROW"
done

X="$S/partial"; cp -R "$R" "$X"; rm -f "$X/run.lock" "$X/workers.lock"
check "partial fault evidence left for a run with a trusted row" partial "$X"
report_expect "partial evidence: that run excluded and the stage withheld" "$X" "" "STAGE 1 WITHHELD" \
  "1 excluded as fault\(s\)" "FAULT \(fault evidence or untrusted row\)" "file:216_.*json.tmp  row [0-9a-f]{64}  evidence [0-9a-f]{64}"

X="$S/duplicates"; mkdir -p "$X"; cp "$R"/instances.json "$R"/instances.sha256 "$R"/started_216.json "$R"/results.csv "$X"/
python3 -I "$S/check.py" stage "$X" 216; python3 -I "$S/check.py" dup "$X"
report_expect "two identical rows: the slot excluded and the stage withheld" "$X" "" "STAGE 1 WITHHELD" \
  "rows:216_.*  row [0-9a-f]{64}  evidence none  2 untrusted row" "1 excluded as fault\(s\)"
check "disposition written for two identical rows" dispose "$X" 216 confined "$T"
report_expect "two identical rows: disposition accepted" "$X" "WITHHELD" "Disposition: confined" "STAGE 1 READING.*confined"
python3 -I "$S/check.py" dup "$X"
report_expect "two rows become three: the disposition no longer holds" "$X" "" "Disposition: invalid.*row_sha256 differs" \
  "STAGE 1 WITHHELD" "3 untrusted row" "1 excluded as fault\(s\)"
refused "two rows become three: Stage 2 refused" "row_sha256 differs" env T15_OUT="$X" python3 $T run 288
python3 -I "$S/check.py" dispose "$X" 216 confined "$T" >>"$LOG"
report_expect "three identical rows: disposition accepted" "$X" "WITHHELD" "Disposition: confined"
python3 -I "$S/check.py" undup "$X"
report_expect "three rows back to two: the disposition no longer holds" "$X" "" "Disposition: invalid.*row_sha256 differs" \
  "STAGE 1 WITHHELD" "2 untrusted row" "1 excluded as fault\(s\)"
refused "three rows back to two: Stage 2 refused" "row_sha256 differs" env T15_OUT="$X" python3 $T run 288
[ ! -e "$X/started_288.json" ] && pass "Stage 2 never started" || fail "Stage 2 started"
X="$S/unreadable"; mkdir -p "$X"; cp "$R"/instances.json "$R"/instances.sha256 "$R"/started_216.json "$R"/results.csv "$X"/
python3 -I "$S/check.py" stage "$X" 216; python3 -I "$S/check.py" unreadable "$X"
report_expect "one row without a readable run: the stage withheld" "$X" "" "STAGE 1 WITHHELD" \
  "row:[0-9a-f]{16}  row [0-9a-f]{64}  evidence none  1 untrusted row\(s\) \(run slot unreadable\)"
check "disposition written for one row without a readable run" dispose "$X" 216 confined "$T"
report_expect "one row without a readable run: disposition accepted" "$X" "WITHHELD" "Disposition: confined"
python3 -I "$S/check.py" duplast "$X"
report_expect "one such row becomes two: the disposition no longer holds" "$X" "" \
  "Disposition: invalid.*row_sha256 differs" "STAGE 1 WITHHELD" "2 untrusted row\(s\) \(run slot unreadable\)"
refused "one such row becomes two: Stage 2 refused" "row_sha256 differs" env T15_OUT="$X" python3 $T run 288
python3 -I "$S/check.py" dispose "$X" 216 confined "$T" >>"$LOG"
report_expect "two such rows: disposition accepted" "$X" "WITHHELD" "Disposition: confined"
python3 -I "$S/check.py" droplast "$X"
report_expect "two such rows back to one: the disposition no longer holds" "$X" "" \
  "Disposition: invalid.*row_sha256 differs" "STAGE 1 WITHHELD" "1 untrusted row\(s\) \(run slot unreadable\)"
refused "two such rows back to one: Stage 2 refused" "row_sha256 differs" env T15_OUT="$X" python3 $T run 288
[ ! -e "$X/started_288.json" ] && pass "Stage 2 never started" || fail "Stage 2 started"

say ""; say "== 4. resume with another configuration, or without its start record =="
refused "other worker count refused" "workers" env T15_WORKERS=2 python3 $T run 216
refused "other budget refused" "conflict_budget" env T15_SMOKE_BUDGET=30000 python3 $T run 216
X="$S/nostart"; cp -R "$R" "$X"; rm -f "$X/run.lock" "$X/workers.lock" "$X/started_216.json"
refused "resume without the stage's start record refused" "no start record" env T15_OUT="$X" python3 $T run 216
[ ! -e "$X/started_216.json" ] && pass "no new start record made" || fail "a new start record was made"

say ""; say "== 5. Stage 2 gate, a fault row without evidence =="
X="$S/gate"; mkdir -p "$X"; cp "$R"/instances.json "$R"/instances.sha256 "$R"/started_216.json "$R"/results.csv "$X"/
python3 -I "$S/check.py" stage "$X" 216; python3 -I "$S/check.py" fault "$X"
refused "Stage 2 refused after a Stage 1 fault" "not disposed of" env T15_OUT="$X" python3 $T run 288
check "disposition written from the report, evidence recorded as none" dispose "$X" 216 confined "$T"
grep -q '"evidence_sha256": null' "$X/investigation_216.json" && pass "missing evidence recorded explicitly" || fail "missing evidence not recorded"
python3 -I "$S/check.py" touchrow "$X"
refused "a changed fault row invalidates the disposition" "row_sha256 differs" env T15_OUT="$X" python3 $T run 288
python3 -I "$S/check.py" dispose "$X" 216 confined "$T" >>"$LOG"
ok "Stage 2 runs once a complete disposition confines the fault" env T15_OUT="$X" python3 $T run 288
report_expect "Stage 1 read with the fault's pair unresolved" "$X" "WITHHELD" "STAGE 1 READING.*confined to their runs" \
  "FAULT \(fault evidence or untrusted row\)"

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
report_expect "report: Stage 1 read, every row trusted" "$X" "UNTRUSTED|WITHHELD" "STAGE 1 READING, NOT A VERDICT"
R1=$(awk -F, 'NR==2{print $1"_"$2"_"$3"_"$4}' "$X/results.csv"); touch "$X/running/$R1.start"
out=$(python3 $T run 216 2>&1); rc=$?; echo "$out" >>"$LOG"
[ $rc -eq 0 ] && echo "$out" | grep -q "row already recorded, marker removed" && pass "marker for a recorded slot removed" || fail "marker not handled (exit $rc)"
check "still every slot once" final "$X" 8

say ""; say "== 8. parent crash after a worker wrote fault evidence (budget 150,000, 2 workers) =="
X="$S/crash"; export T15_OUT="$X"
ok "draw" python3 $T draw
python3 $T run 216 >>"$LOG" 2>&1 &
RUN=$!; sleep 12
KIDS=$(pgrep -P $RUN | tr '\n' ' '); kill -9 $RUN; wait $RUN 2>/dev/null; kill -9 $KIDS 2>/dev/null; sleep 2
M=$(python3 -I "$S/check.py" markers "$X")
check "fault evidence planted for a run in progress" evidence "$X"
ok "resume" python3 $T run 216
check "that slot recorded as the fault" count "$X" invalid 1 1
check "the other killed runs recorded as interrupted" count "$X" interrupted $((M - 1)) $((M - 1))
check "every slot once" final "$X" 8
report_expect "Stage 1 withheld, the fault listed by its evidence" "$X" "" "STAGE 1 WITHHELD" "fault:216_.*  row [0-9a-f]{64}  evidence [0-9a-f]{64}  "
refused "Stage 2 refused: no disposition" "not disposed of" python3 $T run 288
: >"$X/investigation_216.json"
refused "Stage 2 refused: empty disposition file" "not a JSON object" python3 $T run 288
python3 -I "$S/check.py" dispose "$X" 216 wronghash "$T" >>"$LOG"
refused "Stage 2 refused: wrong evidence hash" "evidence_sha256 differs from the current evidence" python3 $T run 288
python3 -I "$S/check.py" dispose "$X" 216 emptywriteup "$T" >>"$LOG"
refused "Stage 2 refused: empty write-up" "is empty" python3 $T run 288
python3 -I "$S/check.py" dispose "$X" 216 shared "$T" >>"$LOG"
refused "Stage 2 refused: shared fault" "found a shared fault" python3 $T run 288
report_expect "Stage 1 gives no verdict after a shared fault" "$X" "" "STAGE 1: NO VERDICT"
python3 -I "$S/check.py" dispose "$X" 216 confined "$T" >>"$LOG"
ok "Stage 2 runs once a complete disposition confines the fault" python3 $T run 288
report_expect "Stage 1 read with the fault's pair unresolved" "$X" "WITHHELD" "STAGE 1 READING.*confined to their runs"

say ""; say "== 9. the formal path, in a scratch git repository =="
G=$(mktemp -d "${TMPDIR:-/tmp}/ea_test15_formal.XXXXXX") || G=""
if [ -z "$G" ] || [ ! -d "$G" ]; then fail "could not make a scratch folder; section 9 skipped"; else
mkdir -p "$G/experiments/escalation" "$G/experiments/ea_test14"
cp jitter.py securemem.py "$G/"; cp experiments/escalation/ea_core.py "$G/experiments/escalation/"
cp experiments/ea_test14/instances.json "$G/experiments/ea_test14/"
cp experiments/ea_test15.py experiments/ea_test15_protocol.md experiments/ea_test15_smoke.sh "$G/experiments/"
GIT=(git -C "$G" -c user.name=smoke -c user.email=smoke@localhost)
"${GIT[@]}" init -q && "${GIT[@]}" add -A && "${GIT[@]}" commit -qm "freeze (scratch)"
F=(env -u T15_SMOKE -u T15_OUT -u T15_SMOKE_BUDGET T15_WORKERS=8 python3 "$G/experiments/ea_test15.py")
say "scratch repository: $G"
refused "formal draw refused before the freeze" "manifest does not exist" "${F[@]}" draw
ok "freeze" "${F[@]}" freeze
refused "formal draw refused before the manifest is committed" "not committed" "${F[@]}" draw
"${GIT[@]}" add experiments/ea_test15_manifest.json && "${GIT[@]}" commit -qm "manifest (scratch)"
ok "formal draw" "${F[@]}" draw
refused "formal run refused before the instances and pre-run record are committed" "not committed" "${F[@]}" run 216
"${GIT[@]}" add experiments/ea_test15 experiments/ea_test15_prerun.json && "${GIT[@]}" commit -qm "instances (scratch)"
touch "$G/experiments/ea_test15/STOP"
refused "formal run passes every check and stops only at STOP" "STOP exists" "${F[@]}" run 216
rm -f "$G/experiments/ea_test15/STOP"
out=$("${F[@]}" report 2>&1); rc=$?; echo "$out" >>"$LOG"
[ $rc -eq 0 ] && echo "$out" | grep -q "OFFICIAL REPORT" && echo "$out" | grep -q "STAGE 1: not yet run" && pass "official report when everything matches" || fail "official report (exit $rc)"
cp "$G/experiments/ea_test15_manifest.json" "$S/manifest.json"; python3 -I "$S/check.py" skew "$G/experiments/ea_test15_manifest.json"
out=$("${F[@]}" report 2>&1); rc=$?; echo "$out" >>"$LOG"
[ $rc -eq 0 ] && echo "$out" | grep -q "UNVERIFIED DIAGNOSTIC REPORT" && echo "$out" | grep -q "differs from the manifest" && ! echo "$out" | grep -q "STAGE . VERDICT" && pass "mismatched manifest: diagnostic report, no verdict" || fail "mismatched manifest (exit $rc)"
refused "mismatched manifest: formal run refused" "differs" "${F[@]}" run 216
cp "$S/manifest.json" "$G/experiments/ea_test15_manifest.json"
echo "# changed" >>"$G/experiments/escalation/ea_core.py"
out=$("${F[@]}" report 2>&1); echo "$out" >>"$LOG"
echo "$out" | grep -q "UNVERIFIED DIAGNOSTIC REPORT" && pass "changed ea_core.py: diagnostic report" || fail "changed ea_core.py: report still official"
refused "changed ea_core.py: formal run refused" "differs from the manifest" "${F[@]}" run 216
"${GIT[@]}" checkout -q experiments/escalation/ea_core.py
echo "# changed" >>"$G/securemem.py"
out=$("${F[@]}" report 2>&1); echo "$out" >>"$LOG"
echo "$out" | grep -q "UNVERIFIED DIAGNOSTIC REPORT" && echo "$out" | grep -q "securemem.py: sha256" && pass "changed securemem.py: diagnostic report" || fail "changed securemem.py: report still official"
refused "changed securemem.py: formal run refused" "securemem.py: sha256" "${F[@]}" run 216
"${GIT[@]}" checkout -q securemem.py
python3 -I "$S/check.py" example "$G/experiments/ea_test15"
out=$("${F[@]}" report 2>&1); rc=$?; echo "$out" >>"$LOG"; why=""
[ $rc -eq 0 ] || why="exit $rc"
for want in "OFFICIAL REPORT" "decisive pairs 8 \(7 as predicted, 1 against\)" "p = 0.0703125 -> UNDECIDED" \
            "3x4x4x6: 8/9 verified; median conflicts not yet available.*1 excluded as fault" \
            "STAGE 2 VERDICT WITHHELD.*would read UNDECIDED"; do
  echo "$out" | grep -qE -- "$want" || why="$why; no '$want'"
done
echo "$out" | grep -qE "p = 0.0390625" && why="$why; the faulty pair was counted"
[ -z "$why" ] && pass "7 for, 1 against, 1 faulty: 7 of 8, p = 0.0703125, the faulty pair excluded everywhere" || fail "the faulty pair ($why)"
rm -rf "$G"
fi

say ""; say "$FAILS failure(s); full log: $LOG"
exit $FAILS
