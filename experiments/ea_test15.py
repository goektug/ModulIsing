"""
Test 15: open axes at fixed volume in 4D.
DRAFT for checking before the freeze (protocol: ea_test15_protocol.md). Nothing has been drawn or run.

Built from the frozen Test 14 script (experiments/ea_test14.py, sha256
d4eb2befcca7068be3bdb5f7c5b4c314f6c9a95555f4f72bb96bd516e6473546). The rule, encoding, verification, solvers,
budget, random source and thresholding, CSV columns, row checks, STOP handling and crash recovery are Test 14's,
unchanged. What is new: the two comparisons, one solver set per stage, the check that every starting state is fresh,
the shape measurements, Stage 2's wait for Stage 1, and the registered decision rule in `report`.

With periodic boundaries and a neighbourhood that reaches one step each way, an axis of length 3 is closed (every cell
already sees the whole axis); an axis of length 4 or more is open. m = the number of open axes.
Hypothesis: at a fixed number of cells, the shape with more open axes costs more to run one step backwards.

Design (axis order frozen: closed axes first, then open axes in increasing length; drive planes (0, 1) and (2, 3)):
  Stage 1 (216 cells): 3x3x3x8 (m = 1) versus 3x3x4x6 (m = 2); 9 pairs; CaDiCaL 1.5.3 and Glucose 4.
      A two-solver replication of the Test 14 pilot on fresh instances.
  Stage 2 (288 cells): 3x3x4x8 (m = 2) versus 3x4x4x6 (m = 3); 9 pairs; CaDiCaL 1.5.3 only. The primary test.
In each pair the first shape has fewer open axes; the prediction is that the second costs more.
Each pair also changes the side lengths inside the drive planes; this is recorded, not separated, and a verdict is
limited to these exact geometries. No scaling law, exponential or polynomial fit, or complexity verdict is computed.

For each stage and replicate, one flat starting bitstring is drawn once from jitter.bits and reused for both shapes;
each shape's target is computed separately with drive_step. Every solver receives the same saved start/target pair.
Before anything is saved, every starting state is compared with every Test 14 starting state (the frozen
experiments/ea_test14/instances.json, checked by its sha256) and with the other Test 15 states; any repeat aborts the
draw and nothing is written.

Usage (two stages, one after the other, each with its own 120-hour start window and a fixed worker count):
    python3 experiments/ea_test15.py draw
    python3 experiments/ea_test15.py run 216     # Stage 1
    python3 experiments/ea_test15.py run 288     # Stage 2; refuses to start until every Stage 1 run is recorded
    python3 experiments/ea_test15.py report

The start window: a run may START only before its stage's deadline (120 hours after the stage's first `run`). A run
that started before the deadline is never cut off by it: it continues to its own end (solved, UNSAT or the conflict
budget) however long that takes, and there is no wall-clock limit on a single run. A run not started by the deadline
is recorded as not_started_deadline; its pair is unresolved.

Status values in results.csv (conflicts and seconds are left EMPTY where unknown, never written as 0):
    found                  solved and verified by drive_step (verified = 1); exact cost
    invalid                solved but the predecessor fails drive_step: a FAULT
    unsat                  solver or target contradiction says UNSAT: a FAULT (every target has a known predecessor)
    censored               budget reached; conflicts = the count reached (a lower bound)
    stopped                ended by the STOP file; conflicts = the count reached (a lower bound)
    interrupted            the program ended while the run was in progress (crash, power cut, kill); its count
                           is unknown (empty); found from its start marker on the next `run`; not rerun
    not_started_deadline   not started before the stage's start deadline; conflicts empty
    not_started_stop       not started because STOP existed; conflicts empty
A fault, or an untrusted row, makes `report` withhold that stage's verdict until it has been investigated
(protocol, "Faults"); it is never treated as censoring.

Optional:
    T15_WORKERS=8
    T15_OUT=/path/to/output
    T15_SMOKE=1   # the real shapes with a tiny budget and two replicates; NOT experimental data

Stopping runs early without losing their counts:
    touch <output folder>/STOP
As in Test 14: every running Glucose run is interrupted within about 10 s and recorded as "stopped" with the count
it reached; a running CaDiCaL run cannot be interrupted through python-sat and continues to its end; no new run starts
while STOP exists. Do not kill the processes instead: a killed solver never reports its conflict count.

Fixed setting inherited from Tests 13 and 14:
  4D, K4 = 4/27, dense root p = 0.8191423692521127 (16 jitter bits per cell, live iff the 16-bit value < p * 65536),
  x-y and z-w drive planes, one forward step, periodic boundaries, compact_step encoding, drive_step verification,
  zero field, CaDiCaL 1.5.3 and Glucose 4, 100,000,000 conflicts per solver run.
"""

import csv
import hashlib
import re
import json
import math
import multiprocessing as mp
import os
import statistics
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "escalation"))
sys.path.insert(0, os.path.join(HERE, ".."))
import ea_core as K

D = 4
Q = 4 / 27
P = (1 + math.sqrt(1 - 4 * Q)) / 2
assert P == 0.8191423692521127, "starting density differs from Test 14's"
PLANES = ((0, 1), (2, 3))

# First shape: fewer open axes. Second: more open axes (predicted to cost more).
PAIRS = {
    "216": [(3, 3, 3, 8), (3, 3, 4, 6)],
    "288": [(3, 3, 4, 8), (3, 4, 4, 6)],
}
STAGE_NO = {"216": 1, "288": 2}
RUNS = {"216": 9, "288": 9}
SOLVERS = {"216": ["cadical153", "glucose4"], "288": ["cadical153"]}
BUDGET = 100_000_000
DEADLINE_H = 120
ALPHA = 0.05
WORKERS = int(os.environ.get("T15_WORKERS", 8))
OUT = os.environ.get("T15_OUT", os.path.join(HERE, "ea_test15"))
SMOKE = bool(os.environ.get("T15_SMOKE"))

# The frozen Test 14 instances, against which every Test 15 starting state is checked.
T14_INSTANCES = os.environ.get("T15_T14_INSTANCES", os.path.join(HERE, "ea_test14", "instances.json"))
T14_SHA256 = "4b2c957cfed628979cf73f542de9ad67521057ebde822f4735a8e2345b362269"

if SMOKE:
    # Smoke test only: the real shapes, a tiny budget and two replicates per stage.
    RUNS = {"216": 2, "288": 2}
    BUDGET = int(os.environ.get("T15_SMOKE_BUDGET", 20_000))
    DEADLINE_H = 1

FIELDS = [
    "pair", "geometry", "solver", "run", "status", "conflicts", "budget",
    "solve_seconds", "encode_seconds", "variables", "encoding_clauses",
    "target_clauses", "total_clauses", "verified", "workers", "started", "clock",
]
EMPTY = {"conflicts": "", "solve_seconds": "", "encode_seconds": "", "variables": "", "encoding_clauses": "",
         "target_clauses": "", "total_clauses": "", "verified": ""}


def cells(L):
    return int(np.prod(L))


def name(L):
    return "x".join(map(str, L))


def open_axes(L):
    return sum(1 for s in L if s >= 4)


def shape_info(L):
    return {
        "sides": list(L),
        "open_axes": open_axes(L),
        "aspect_ratio": max(L) / min(L),
        "drive_plane_sides": [[L[a] for a in plane] for plane in PLANES],
    }


# The design's own invariants, checked on every start.
for _pair, (_few, _more) in PAIRS.items():
    assert cells(_few) == cells(_more) == int(_pair)
    assert open_axes(_more) == open_axes(_few) + 1
    for _L in (_few, _more):
        _closed = [s for s in _L if s < 4]
        _open = [s for s in _L if s >= 4]
        assert list(_L) == _closed + sorted(_open), "axis order: closed axes first, then open in increasing length"


def draw_lattice(n):
    import jitter
    # Match Tests 11-14: 16 physical-jitter bits per cell, thresholded at p.
    u = (
        jitter.bits(16 * n)
        .reshape(-1, 16)
        .astype(np.uint32)
        @ (np.uint32(1) << np.arange(16, dtype=np.uint32))
    )
    return [bool(v) for v in (u < P * 65536)]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def test14_starts():
    """Every Test 14 starting state, from the frozen file only. In a smoke test a missing file is allowed."""
    if not os.path.exists(T14_INSTANCES):
        if SMOKE:
            print(f"smoke test: {T14_INSTANCES} not found; the Test 14 comparison is skipped", flush=True)
            return set()
        sys.exit(f"{T14_INSTANCES} not found; the draw needs the frozen Test 14 instances")
    digest = sha256_file(T14_INSTANCES)
    if digest != T14_SHA256 and not SMOKE:
        sys.exit(f"{T14_INSTANCES}: sha256 {digest}, expected {T14_SHA256}; nothing drawn")
    with open(T14_INSTANCES) as f:
        t14 = json.load(f)
    starts = {inst["start"] for runs in t14["pairs"].values() for inst in runs.values()}
    print(f"Test 14 instances: sha256 {digest}; {len(starts)} distinct starting states", flush=True)
    return starts


def draw():
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "instances.json")
    if os.path.exists(path):
        sys.exit("instances.json already exists; instances are never redrawn")

    old = test14_starts()
    seen = set()
    saved = {}
    for pair, shapes in PAIRS.items():
        n = cells(shapes[0])
        pair_runs = {}
        for r in range(RUNS[pair]):
            # One common random starting state per replicate, shared by both shapes.
            start = draw_lattice(n)
            start_bits = "".join("1" if v else "0" for v in start)
            if start_bits in old or start_bits in seen:
                # Nothing has been written yet; the draw is aborted and reported.
                sys.exit(f"stage {STAGE_NO[pair]} replicate {r}: starting state repeats "
                         f"{'a Test 14 state' if start_bits in old else 'another Test 15 state'}; "
                         f"draw aborted, nothing saved")
            seen.add(start_bits)
            targets, density = {}, {}
            for L in shapes:
                target = K.drive_step(
                    K.CNF(), start, [False] * n, D, L, Q, PLANES
                )
                if len(target) != n:
                    raise RuntimeError(f"drive_step returned {len(target)} cells for {name(L)}")
                targets[name(L)] = "".join("1" if v else "0" for v in target)
                density[name(L)] = sum(target) / n
            pair_runs[str(r)] = {
                "start": start_bits,
                "start_density": sum(start) / n,
                "targets": targets,
                "target_density": density,
                "start_sha256": hashlib.sha256(start_bits.encode()).hexdigest(),
                "target_sha256": {g: hashlib.sha256(t.encode()).hexdigest() for g, t in targets.items()},
            }
        saved[pair] = pair_runs

    payload = {
        "protocol": "Test 15 open axes at fixed volume in 4D",
        "drawn": time.strftime("%Y-%m-%d %H:%M:%S"),
        "setting": {
            "dimension": D,
            "coupling": Q,
            "density": P,
            "thresholding": "16 jitter bits per cell as an unsigned 16-bit value u; live iff u < density * 65536",
            "drive_planes": PLANES,
            "boundary_conditions": "periodic",
            "steps": 1,
            "encoding": "compact_step",
            "verification": "drive_step",
            "solvers": SOLVERS,
            "conflict_budget": BUDGET,
            "pairs": {k: [list(L) for L in v] for k, v in PAIRS.items()},
            "shapes": {name(L): shape_info(L) for v in PAIRS.values() for L in v},
            "runs": RUNS,
            "paired_start_states": True,
            "random_source": "jitter.bits; 16 bits per cell; no deterministic PRNG seed",
            "fresh_check": {"test14_instances_sha256": T14_SHA256 if old else "skipped (smoke test)",
                            "test14_states": len(old), "repeats": 0},
            "smoke_test": SMOKE,
        },
        "pairs": saved,
    }
    with open(path, "w") as f:
        json.dump(payload, f, indent=2)
    digest = sha256_file(path)
    with open(os.path.join(OUT, "instances.sha256"), "w") as f:
        f.write(f"{digest}  instances.json\n")
    print(f"Saved {sum(RUNS.values())} paired starting states to {path}; none repeats a Test 14 or Test 15 state")
    print(f"instances.json sha256 {digest}")


class CountingSink:
    """Count clauses while forwarding them to the solver, as ea_core.Sink does (ea_core adds clauses with
    `cnf.clauses += [...]`, so the counter must implement +=). Same clauses in the same order as Test 13."""
    def __init__(self, solver):
        self.solver = solver
        self.count = 0

    def __iadd__(self, clauses):
        for c in clauses:
            self.solver.add_clause(c)
            self.count += 1
        return self


def build_formula(L, target_bits, solver):
    """
    Stream compact-encoding clauses directly into the SAT solver while counting
    them. This avoids retaining a potentially large CNF in RAM.
    """
    n = cells(L)
    t0 = time.perf_counter()

    cnf = K.CNF()
    sink = CountingSink(solver)
    cnf.clauses = sink

    v = [cnf.var() for _ in range(n)]
    out = K.compact_step(cnf, v, [False] * n, D, L, Q, PLANES)
    cnf.cache.clear()

    encoding_clauses = sink.count
    target = [ch == "1" for ch in target_bits]
    target_clauses = 0
    contradiction = False
    for lit, want in zip(out, target):
        if isinstance(lit, bool):
            if lit != want:
                contradiction = True          # as in Test 13: recorded as "unsat", never solved
        else:
            cnf.clauses += [[lit if want else -lit]]
            target_clauses += 1

    nv = cnf.n                                # ea_core.CNF counts every variable it allocates, auxiliaries included
    total_clauses = sink.count
    encode_seconds = time.perf_counter() - t0
    return int(nv), encoding_clauses, target_clauses, total_clauses, encode_seconds, v, contradiction


def _watch_stop(solver, done, stop_path):
    """Interrupt the running solver if the STOP file appears (pysat: solve_limited(expect_interrupt=True)
    stops at the solver's next check and leaves its statistics readable)."""
    while not done.wait(10):
        if os.path.exists(stop_path):
            try:
                solver.interrupt()
            except NotImplementedError:      # CaDiCaL 1.5.3 in python-sat: the run continues to its end
                pass
            return


def solve_one(solver_name, L, target_bits, stop_path):
    import threading
    from pysat.solvers import Solver

    solver = Solver(name=solver_name)
    nv, enc_count, target_count, total_count, enc_sec, input_vars, contradiction = build_formula(
        L, target_bits, solver
    )
    if contradiction:
        solver.delete()
        return {"status": "unsat", "conflicts": "", "solve_seconds": "", "encode_seconds": round(enc_sec, 3),
                "variables": nv, "encoding_clauses": enc_count, "target_clauses": target_count,
                "total_clauses": total_count, "verified": ""}

    t0 = time.perf_counter()
    solver.conf_budget(BUDGET)
    done = threading.Event()
    watcher = threading.Thread(target=_watch_stop, args=(solver, done, stop_path), daemon=True)
    watcher.start()
    # One continuous solve, as in Test 13; expect_interrupt only lets the STOP file end it cleanly.
    result = solver.solve_limited(expect_interrupt=True)
    done.set()
    solve_seconds = time.perf_counter() - t0
    conflicts = (solver.accum_stats() or {}).get("conflicts")      # None if the solver gives no count
    if conflicts is None:
        conflicts = ""                                              # unknown: left empty, never 0
    stopped = result is None and os.path.exists(stop_path) and (conflicts == "" or conflicts < BUDGET)

    verified = ""
    if result is True:
        positive = set(x for x in solver.get_model() if x > 0)
        predecessor = [x in positive for x in input_vars]
        target = [ch == "1" for ch in target_bits]
        forward = K.drive_step(
            K.CNF(), predecessor, [False] * len(predecessor), D, L, Q, PLANES
        )
        verified = int(forward == target)
        status = "found" if verified == 1 else "invalid"
    elif result is False:
        # Since target was generated from a known start state, UNSAT is a fault to investigate.
        status = "unsat"
    else:
        status = "stopped" if stopped else "censored"

    solver.delete()
    return {
        "status": status,
        "conflicts": conflicts,
        "solve_seconds": round(solve_seconds, 3),
        "encode_seconds": round(enc_sec, 3),
        "variables": nv,
        "encoding_clauses": enc_count,
        "target_clauses": target_count,
        "total_clauses": total_count,
        "verified": verified,
    }


STATUSES = {"found", "invalid", "unsat", "censored", "stopped", "interrupted", "not_started_deadline",
            "not_started_stop"}
WITH_COUNT = {"found", "censored", "stopped"}
FAULTS = {"invalid", "unsat"}
LOWER_BOUND = {"censored", "stopped"}


_WHOLE = re.compile(r"[0-9]{1,15}")                 # ASCII digits only, at most 15 (isdigit() also takes ², ३ ...)
_SECONDS = re.compile(r"[0-9]{1,12}(\.[0-9]{1,6})?")


def whole(v):
    """A plain whole number as the script writes it, or None. Never raises."""
    return int(v) if isinstance(v, str) and _WHOLE.fullmatch(v) else None


def slot(x):
    run = whole(x["run"])
    if run is None:
        raise ValueError("run is not a plain whole number")
    return (x["pair"], x["geometry"], x["solver"], run)


def row_problem(x):
    """Why a row cannot be trusted, or None. Checked on every read, so a bad row never enters a median."""
    if None in x or any(x.get(k) is None for k in FIELDS):
        return "wrong number of fields"
    if x["pair"] not in PAIRS or x["geometry"] not in [name(L) for L in PAIRS[x["pair"]]]:
        return "unknown pair or geometry"
    if (x["solver"] not in SOLVERS[x["pair"]] or whole(x["run"]) is None
            or whole(x["run"]) >= RUNS[x["pair"]]):
        return "unknown solver or run for this stage"
    if x["status"] not in STATUSES:
        return "unknown status"
    if x["budget"] != str(BUDGET):
        return "budget differs from the protocol's"
    c = x["conflicts"]
    if x["status"] in WITH_COUNT:
        if whole(c) is None:
            return "conflict count missing or not a whole number"
        if x["status"] == "censored" and int(c) < BUDGET:
            return "censored below the budget"
        if x["status"] == "stopped" and int(c) >= BUDGET:
            return "stopped at or above the budget"
        if x["status"] == "found" and x["verified"] != "1":
            return "found but not verified"
    elif c != "":
        return "a conflict count where none is known"
    cnf = ("variables", "encoding_clauses", "target_clauses", "total_clauses")
    for k in cnf:
        if x[k] != "" and whole(x[k]) is None:
            return f"{k} not a plain whole number of at most 15 digits"
    present = [x[k] != "" for k in cnf]
    if any(present) and not all(present):
        return "CNF counts only partly present"
    if x["status"] in WITH_COUNT and not all(present):
        return "CNF counts missing"
    for k in ("solve_seconds", "encode_seconds"):
        if x[k] != "" and not _SECONDS.fullmatch(x[k]):
            return f"{k} not a plain non-negative number"
    return None


def check_header(path):
    """The CSV must have exactly the protocol's columns, in order; otherwise nothing in it is trusted."""
    with open(path, newline="") as f:
        header = next(csv.reader(f), None)
    if header != FIELDS:
        sys.exit(f"{path}: header differs from the protocol's columns; nothing read. Expected {FIELDS}, "
                 f"found {header}")


def read_rows(path, bad=None):
    """Rows that pass row_problem and occupy their slot once. Rows that fail, and every copy of a slot that
    appears more than once, go to `bad` as (row, reason); none of them enters a median or a ratio."""
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return []
    check_header(path)
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    bad = [] if bad is None else bad
    # Duplicates first, over every row with a readable slot, valid or not: a slot with two rows is untrusted
    # whole, even if one of its rows would pass on its own.
    seen = {}
    for x in rows:
        try:
            k = slot(x)
        except (KeyError, TypeError, ValueError):
            bad.append((x, "run slot unreadable"))
            continue
        seen.setdefault(k, []).append(x)
    good = []
    for k, xs in seen.items():
        if len(xs) > 1:
            bad.extend((x, f"duplicate record ({len(xs)} rows for one run)") for x in xs)
            continue
        why = row_problem(xs[0])
        if why:
            bad.append((xs[0], why))
        else:
            good.append(xs[0])
    return good


def recorded_slots(path):
    """Every slot that has any row, valid or not: such a run is never started again."""
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return set()
    check_header(path)
    out = set()
    with open(path, newline="") as f:
        for x in csv.DictReader(f):
            try:
                out.add(slot(x))
            except (KeyError, TypeError, ValueError):
                pass
    return out


def repair_truncated(path):
    """A crash while writing can leave a last line without its newline. Move that fragment to
    results.truncated.txt (never deleted) and cut it from results.csv; the run's start marker is still there,
    so the run is then recorded as interrupted."""
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return
    with open(path, "rb") as f:
        data = f.read()
    if data.endswith(b"\n"):
        return
    cut = data.rfind(b"\n") + 1
    with open(os.path.join(os.path.dirname(path), "results.truncated.txt"), "ab") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S").encode() + b"  " + data[cut:] + b"\n")
    with open(path, "r+b") as f:
        f.truncate(cut)
    print(f"results.csv: truncated last line moved to results.truncated.txt", flush=True)


def append_row(path, row):
    needs_header = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if needs_header:
            writer.writeheader()
        writer.writerow(row)
        f.flush()
        os.fsync(f.fileno())


def marker_name(pair, geom, solver_name, run_id):
    return f"{pair}_{geom}_{solver_name}_{run_id}.start"


def work(job):
    """Runs in a worker process. It writes only a start marker; the parent writes every CSV row."""
    pair, L, run_id, start_bits, target_bits, solver_name, out, deadline, workers = job
    try:
        os.nice(19)
    except (AttributeError, OSError):
        pass
    L = tuple(L)
    base = {"pair": pair, "geometry": name(L), "solver": solver_name, "run": run_id, "budget": BUDGET,
            "workers": workers}
    stop_path = os.path.join(out, "STOP")
    # The deadline governs starts only: a run that passes this check runs to its own end.
    if time.time() > deadline or os.path.exists(stop_path):
        status = "not_started_deadline" if time.time() > deadline else "not_started_stop"
        return {**base, **EMPTY, "status": status, "started": "", "clock": time.strftime("%Y-%m-%d %H:%M:%S")}
    started = time.strftime("%Y-%m-%d %H:%M:%S")
    marker = os.path.join(out, "running", marker_name(pair, name(L), solver_name, run_id))
    with open(marker, "w") as f:
        f.write(f"{time.time()}\n{started}\n")
    result = solve_one(solver_name, L, target_bits, stop_path)
    return {**base, **result, "started": started, "clock": time.strftime("%Y-%m-%d %H:%M:%S"), "_marker": marker}


def record(path, row):
    """Parent only: append the row, then remove the run's start marker."""
    marker = row.pop("_marker", None)
    append_row(path, row)
    if marker and os.path.exists(marker):
        os.remove(marker)
    c = row["conflicts"]
    print(f"{row['clock']} {row['pair']} {row['geometry']} {row['solver']} run {row['run']}: {row['status']}"
          + (f" at {int(c):,} conflicts ({row['solve_seconds']} s)" if c != "" else ""), flush=True)


def stage_slots(stage):
    return {(stage, name(L), s, r) for L in PAIRS[stage] for s in SOLVERS[stage] for r in range(RUNS[stage])}


def run(stage):
    if stage not in PAIRS:
        sys.exit(f"stage must be one of {sorted(PAIRS)}")
    instance_path = os.path.join(OUT, "instances.json")
    if not os.path.exists(instance_path):
        sys.exit("instances.json missing; run draw first")
    with open(instance_path) as f:
        payload = json.load(f)
    if os.path.exists(os.path.join(OUT, "STOP")):
        sys.exit("STOP exists; remove it to run")
    os.makedirs(os.path.join(OUT, "running"), exist_ok=True)
    result_path = os.path.join(OUT, "results.csv")
    repair_truncated(result_path)

    # Stage 2 starts only after Stage 1 has finished: every Stage 1 run recorded and none still running.
    if stage == "288":
        missing = stage_slots("216") - recorded_slots(result_path)
        left = [m for m in os.listdir(os.path.join(OUT, "running")) if m.startswith("216_")]
        if missing or left:
            sys.exit(f"Stage 1 not finished ({len(missing)} runs unrecorded, {len(left)} markers); "
                     f"run 216 first")

    # This stage's own start window and worker count, fixed at its first run.
    started_path = os.path.join(OUT, f"started_{stage}.json")
    if not os.path.exists(started_path):
        with open(started_path, "w") as f:
            json.dump({"start": time.time(), "workers": WORKERS}, f)
    stage_info = json.load(open(started_path))
    if stage_info["workers"] != WORKERS:
        sys.exit(f"stage {stage} started with {stage_info['workers']} workers; set T15_WORKERS to that")
    deadline = stage_info["start"] + DEADLINE_H * 3600

    # Runs left in progress by an earlier program (crash, power cut, kill): record them once, count unknown.
    # A marker whose row was already written (the program stopped between writing the row and removing the
    # marker) is only removed, never recorded a second time.
    recorded = recorded_slots(result_path)
    for m in sorted(os.listdir(os.path.join(OUT, "running"))):
        if not m.startswith(stage + "_"):
            continue
        p_, geom, solver_name, run_id = m[:-len(".start")].split("_")
        if (p_, geom, solver_name, int(run_id)) in recorded:
            os.remove(os.path.join(OUT, "running", m))
            print(f"marker {m}: row already recorded, marker removed", flush=True)
            continue
        t0, started = open(os.path.join(OUT, "running", m)).read().split("\n")[:2]
        record(result_path, {"pair": p_, "geometry": geom, "solver": solver_name, "run": int(run_id),
                             "budget": BUDGET, "workers": WORKERS, **EMPTY, "status": "interrupted",
                             "started": started, "clock": time.strftime("%Y-%m-%d %H:%M:%S"),
                             "_marker": os.path.join(OUT, "running", m)})

    done = recorded_slots(result_path)
    jobs = []
    shapes = PAIRS[stage]
    for run_id, instance in payload["pairs"][stage].items():
        for L in shapes:
            geom = name(L)
            for solver_name in SOLVERS[stage]:
                if (stage, geom, solver_name, int(run_id)) not in done:
                    jobs.append((stage, list(L), int(run_id), instance["start"], instance["targets"][geom],
                                 solver_name, OUT, deadline, WORKERS))

    print(f"Stage {STAGE_NO[stage]} ({stage} cells): {len(jobs)} solver runs pending; {len(done)} recorded; "
          f"{WORKERS} workers; budget {BUDGET:,}; start deadline "
          f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(deadline))} (starts only; started runs finish)",
          flush=True)
    with mp.Pool(WORKERS) as pool:
        for row in pool.imap_unordered(work, jobs):
            record(result_path, row)
    report()


def summarize_geometry(data, pair, L, solver_name, planned, bad=()):
    geom = name(L)
    nbad = sum(1 for x, _ in bad if x.get("pair") == pair and x.get("geometry") == geom
               and x.get("solver") == solver_name)
    rows = [
        x for x in data
        if x["pair"] == pair and x["geometry"] == geom and x["solver"] == solver_name
    ]
    completed = [
        x for x in rows
        if x["status"] == "found" and x["verified"] == "1"
    ]
    # A median exists only when every planned run returned a known count: found (exact) or censored/stopped
    # (lower bounds). Interrupted, not-started and faulty runs leave it unavailable; they are never zeros.
    all_started = (
        nbad == 0
        and len(rows) == planned
        and all(x["status"] in ("found", "censored", "stopped") and x["conflicts"] != "" for x in rows)
    )
    counts = [int(x["conflicts"]) for x in rows if x["conflicts"] != ""]
    # The median is exact only if it is the same however far each lower bound (censored, stopped) really
    # lies: its least value puts every bound at its recorded count, its greatest value puts them at infinity.
    median = median_hi = None
    if all_started:
        exact = [int(x["conflicts"]) for x in rows if x["status"] == "found" and x["verified"] == "1"]
        median = statistics.median(counts)
        tail = exact + [math.inf] * (len(counts) - len(exact))
        median_hi = statistics.median(tail)
    median_censored = median is not None and median_hi != median
    faults = sum(x["status"] in FAULTS for x in rows)
    unknown = sum(x["status"] in ("interrupted", "not_started_deadline", "not_started_stop") for x in rows)
    formula_rows = [
        x for x in rows if x["variables"] not in ("", None)
    ]
    formula_summary = ""
    if formula_rows:
        var_counts = sorted({int(x["variables"]) for x in formula_rows})
        clause_counts = sorted({int(x["total_clauses"]) for x in formula_rows})
        formula_summary = f"vars={var_counts}; total clauses={clause_counts}"
    return {
        "rows": rows,
        "completed": len(completed),
        "planned": planned,
        "median": median,
        "median_censored": median_censored,
        "median_hi": median_hi,
        "formula": formula_summary,
        "faults": faults,
        "unknown": unknown,
        "bad": nbad,
    }


def sign_p(k, n):
    """Exact two-sided sign test: k of n decisive pairs in one direction, chance 1/2 each."""
    if n == 0:
        return 1.0
    t = max(k, n - k)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(t, n + 1)) / 2 ** n)


def classify(few, more, untrusted):
    """One pair, one solver. Returns (class, detail); class is 'more' (the more-open shape cost more: the
    prediction), 'fewer' (the opposite), 'fault' or 'unresolved'. `few` and `more` are rows or None."""
    if untrusted:
        return "fault", "untrusted row"
    if few is None or more is None:
        return "unresolved", "run missing"
    sf, sm = few["status"], more["status"]
    if sf in FAULTS or sm in FAULTS:
        return "fault", f"{sf}/{sm}"
    if sf not in WITH_COUNT or sm not in WITH_COUNT:
        return "unresolved", f"{sf}/{sm}"
    cf, cm = int(few["conflicts"]), int(more["conflicts"])
    if sf == "found" and sm == "found":
        if cf == cm:
            return "unresolved", "tie"
        return ("more" if cm > cf else "fewer"), "both exact"
    if sf in LOWER_BOUND and sm in LOWER_BOUND:
        return "unresolved", "both lower bounds"
    # One exact count x, one lower bound b: decisive only if x < b (the bounded run is then dearer).
    if sf == "found":
        return ("more", "fewer exact below more's bound") if cf < cm else ("unresolved", "bound not exceeded")
    return ("fewer", "more exact below fewer's bound") if cm < cf else ("unresolved", "bound not exceeded")


def direction_verdict(k_more, k_fewer):
    n = k_more + k_fewer
    p = sign_p(k_more, n)
    if p < ALPHA and k_more > k_fewer:
        return "CONFIRMED", p
    if p < ALPHA and k_fewer > k_more:
        return "REVERSED", p
    return "UNDECIDED", p


def fmt_count(x):
    if x is None:
        return "missing"
    c = x["conflicts"]
    if x["status"] == "found":
        return f"{int(c):,}"
    if x["status"] in LOWER_BOUND:
        return f">= {int(c):,} ({x['status']})"
    return x["status"]


def report():
    path = os.path.join(OUT, "results.csv")
    bad = []
    data = read_rows(path, bad)
    inst_path = os.path.join(OUT, "instances.json")
    instances = json.load(open(inst_path))["pairs"] if os.path.exists(inst_path) else {}
    print("\nTEST 15 - OPEN AXES AT FIXED VOLUME, REPORT" + (" (SMOKE TEST, NOT DATA)" if SMOKE else ""))
    print("No scaling-law fit, exponential/polynomial verdict or complexity verdict is calculated.")
    for x, why in bad:
        print(f"  UNTRUSTED ROW ({why}): " + ",".join(str(x.get(k, "")) for k in FIELDS[:6]))
    bad_slots = set()
    for x, _ in bad:
        try:
            bad_slots.add(slot(x))
        except (KeyError, TypeError, ValueError):
            bad_slots.add(None)              # an unreadable slot is untrusted everywhere

    for pair, shapes in PAIRS.items():
        planned = RUNS[pair]
        few_L, more_L = shapes
        left, right = name(few_L), name(more_L)
        print(f"\nStage {STAGE_NO[pair]} ({pair} cells): {left} (m = {open_axes(few_L)}) versus {right} "
              f"(m = {open_axes(more_L)}); {planned} paired starting configurations")
        for L in shapes:
            i = shape_info(L)
            print(f"  {name(L)}: aspect ratio {i['aspect_ratio']:.3f}; drive-plane sides "
                  f"{'x'.join(map(str, i['drive_plane_sides'][0]))} and {'x'.join(map(str, i['drive_plane_sides'][1]))}")
        results = {}
        for solver_name in SOLVERS[pair]:
            print(f"  Solver: {solver_name}")
            for L in shapes:
                s = summarize_geometry(data, pair, L, solver_name, planned, bad)
                lo, hi = s["median"], s["median_hi"]
                med_text = (
                    "not yet available" if lo is None
                    else f"{lo:,.0f} (exact)" if not s["median_censored"]
                    else f">= {lo:,.0f} (lower bound)" if hi == math.inf
                    else f"between {lo:,.0f} and {hi:,.0f}"
                )
                print(
                    f"    {name(L)}: {s['completed']}/{planned} verified; "
                    f"median conflicts {med_text}; {s['formula']}"
                    + (f"; {s['unknown']} unknown (interrupted or not started)" if s["unknown"] else "")
                    + (f"; {s['faults']} FAULT(S)" if s["faults"] else "")
                    + (f"; {s['bad']} untrusted row(s), median withheld" if s["bad"] else "")
                )

            # Per pair: class, counts, ratio (exact counts only), target densities.
            get = lambda geom, r: next((x for x in data if x["pair"] == pair and x["geometry"] == geom
                                        and x["solver"] == solver_name and int(x["run"]) == r), None)
            tally = {"more": 0, "fewer": 0, "fault": 0, "unresolved": 0}
            ratios = []
            print(f"    pair  {left:>24}  {right:>24}  ratio {left}/{right}  target density  class")
            for r in range(planned):
                f_, m_ = get(left, r), get(right, r)
                untrusted = (None in bad_slots or (pair, left, solver_name, r) in bad_slots
                             or (pair, right, solver_name, r) in bad_slots)
                cls, detail = classify(f_, m_, untrusted)
                tally[cls] += 1
                ratio = ""
                if (f_ and m_ and f_["status"] == "found" and m_["status"] == "found"
                        and int(m_["conflicts"]) > 0):
                    ratio_v = int(f_["conflicts"]) / int(m_["conflicts"])
                    ratios.append(ratio_v)
                    ratio = f"{ratio_v:.3f}"
                dens = instances.get(pair, {}).get(str(r), {}).get("target_density", {})
                dens_text = (f"{dens[left]:.3f} / {dens[right]:.3f}" if left in dens and right in dens else "")
                label = {"more": "decisive, more-open dearer (as predicted)",
                         "fewer": "decisive, fewer-open dearer (against)",
                         "fault": "FAULT", "unresolved": "unresolved"}[cls]
                print(f"    {r:>4}  {fmt_count(f_):>24}  {fmt_count(m_):>24}  {ratio:>13}  {dens_text:>15}  "
                      f"{label} ({detail})")
            n_dec = tally["more"] + tally["fewer"]
            verdict, p = direction_verdict(tally["more"], tally["fewer"])
            # Conservative sensitivity: every pair that is not decisive counted against the direction the decisive
            # pairs favour, over all planned pairs. Reported alongside; never changes the verdict.
            others = planned - n_dec
            if tally["more"] >= tally["fewer"]:
                sens_p = sign_p(tally["more"], planned)
                sens_ok = sens_p < ALPHA and tally["more"] > planned - tally["more"]
                sens_text = f"{tally['more']} of {planned}, the remaining {others} counted against the prediction"
            else:
                sens_p = sign_p(tally["fewer"], planned)
                sens_ok = sens_p < ALPHA and tally["fewer"] > planned - tally["fewer"]
                sens_text = f"{tally['fewer']} of {planned} against the prediction, the remaining {others} counted for it"
            print(f"    decisive pairs {n_dec} ({tally['more']} as predicted, {tally['fewer']} against); "
                  f"unresolved {tally['unresolved']}; faults {tally['fault']}")
            print(f"    two-sided sign test on decisive pairs: p = {p:.7g} -> {verdict}")
            print(f"    sensitivity ({sens_text}): p = {sens_p:.7g}; "
                  + ("the result survives it" if sens_ok else "the result does not survive it"))
            if ratios:
                print(f"    median paired {left}/{right} ratio, exact pairs only: {statistics.median(ratios):.3f} "
                      f"({len(ratios)} pairs; below 1 means the more-open shape cost more)")
            results[solver_name] = (verdict, tally)

        faults = sum(t["fault"] for _, t in results.values())
        verdicts = [v for v, _ in results.values()]
        recorded = {(x["pair"], x["geometry"], x["solver"], int(x["run"])) for x in data} | (bad_slots - {None})
        unrecorded = len(stage_slots(pair) - recorded)
        if all(v == "CONFIRMED" for v in verdicts):
            stage_v = "CONFIRMED"
        elif all(v == "REVERSED" for v in verdicts):
            stage_v = "REVERSED"
        else:
            stage_v = "UNDECIDED"
        if unrecorded == len(stage_slots(pair)):
            print(f"  STAGE {STAGE_NO[pair]}: not yet run")
        elif unrecorded:
            print(f"  STAGE {STAGE_NO[pair]}: {unrecorded} run(s) not yet recorded; no verdict until every planned "
                  f"run has a row (so far, under the registered rule, it would read {stage_v})")
        elif faults:
            print(f"  STAGE {STAGE_NO[pair]} VERDICT WITHHELD: {faults} fault(s) (UNSAT, failed verification or "
                  f"untrusted row). Investigate before any verdict is issued (protocol, \"Faults\"). Under the "
                  f"registered rule, with faulty pairs unresolved, it would read {stage_v}; not to be issued "
                  f"until the investigation is written up.")
        else:
            rule = "both solvers" if len(SOLVERS[pair]) > 1 else "CaDiCaL"
            print(f"  STAGE {STAGE_NO[pair]} VERDICT ({rule}, p < {ALPHA}): {stage_v}")
        print("  CONFIRMED means the more-open shape cost more for these solvers, sizes and instances only.")
        print("  UNDECIDED does not rule out an open-axis effect: with nine pairs the power is limited.")


if __name__ == "__main__":
    if sys.argv[1:2] == ["run"] and len(sys.argv) == 3:
        run(sys.argv[2])
    elif sys.argv[1:] == ["draw"]:
        draw()
    elif sys.argv[1:] == ["report"]:
        report()
    else:
        raise SystemExit("usage: ea_test15.py draw | run 216 | run 288 | report")
