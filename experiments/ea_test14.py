"""
Draft protocol for Test 14: fixed-volume geometry effects on 4D SAT solver performance.

Design:
  Pair A (144 cells): 3x3x4x4 versus 3x4x3x4.
      Moves a length-4 axis across the x-y / z-w drive-plane partition.
  Pair B (216 cells): 3x3x3x8 versus 3x3x4x6.
      Changes the shape within the z-w drive-plane pair while holding volume fixed.

This is a combined geometry comparison: in pair A, moving the length-4 axis changes both its drive plane and
the raster write order, and Test 14 does not separate the two (a follow-up can). It is NOT a lattice-size
scaling test. No exponential /
polynomial fit or complexity verdict is calculated. Confirm the proposed sample sizes,
budget and deadline, then freeze this protocol before running `draw`.

The 144-cell comparison uses 9 paired starting configurations.
The 216-cell comparison is an explicitly exploratory pilot of 3 paired starting
configurations. Do not treat the 216-cell pilot as a confirmatory result. If it is
computationally feasible and merits a larger sample, preregister a separate
confirmatory extension before generating/running its additional instances.

For each volume and replicate, one flat starting-state bitstring is drawn once
from jitter.bits and reused for both shapes. The target is recomputed separately
for each geometry with drive_step. Both solvers receive the exact same saved
start/target pair for each geometry.

Usage (two stages, each with its own 120-hour start window and a fixed worker count):
    python3 experiments/ea_test14.py draw
    python3 experiments/ea_test14.py run 144     # stage 1: the 144-cell comparison
    python3 experiments/ea_test14.py run 216     # stage 2: the 216-cell pilot, after stage 1
    python3 experiments/ea_test14.py report

Status values in results.csv (conflicts and seconds are left EMPTY where unknown, never written as 0):
    found                  solved and verified by drive_step (verified = 1); exact cost
    invalid                solved but the predecessor fails drive_step; anomaly, kept out of medians
    unsat                  solver or target contradiction says UNSAT; anomaly (the target has a known predecessor)
    censored               budget reached; conflicts = the count reached (a lower bound)
    stopped                ended by the STOP file; conflicts = the count reached (a lower bound)
    interrupted            the program ended while the run was in progress (crash, power cut, kill); its count
                           is unknown (empty); found from its start marker on the next `run`; not rerun
    not_started_deadline   not started before the stage's start deadline; conflicts empty
    not_started_stop       not started because STOP existed; conflicts empty

Optional:
    T14_WORKERS=4
    T14_OUT=/path/to/output
    T14_SMOKE=1   # tiny two-geometry smoke test; NOT experimental data

Stopping runs early without losing their counts:
    touch <output folder>/STOP
Every running Glucose run is interrupted within about 10 s and its row is written with status "stopped", the
conflicts it reached and its elapsed time: a censored observation, like a run that hit the budget. CaDiCaL 1.5.3
cannot be interrupted through python-sat, so a running CaDiCaL run continues to its end (solved or budget). No new
run starts while STOP exists. Do not kill the processes instead: a killed solver never reports its conflict count.

Fixed setting inherited from Test 13:
  4D, K4=4/27, dense root p, x-y and z-w drive planes,
  one forward step, periodic boundaries, compact_step encoding,
  drive_step verification, CaDiCaL 1.5.3 and Glucose 4,
  100,000,000 conflicts per solver run.
"""

import csv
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
PLANES = ((0, 1), (2, 3))

# Keep the two matched-volume comparisons separate in all reports.
PAIRS = {
    "144": [(3, 3, 4, 4), (3, 4, 3, 4)],
    "216": [(3, 3, 3, 8), (3, 3, 4, 6)],
}
RUNS = {"144": 9, "216": 3}  # 216 is pilot-only at this stage.
BUDGET = 100_000_000
DEADLINE_H = 120
SOLVERS = ["cadical153", "glucose4"]
WORKERS = int(os.environ.get("T14_WORKERS", 8))
OUT = os.environ.get("T14_OUT", os.path.join(HERE, "ea_test14"))

if os.environ.get("T14_SMOKE"):
    # Smoke test only: tiny artificial budgets and two paired instances.
    PAIRS = {"144": [(3, 3, 4, 4), (3, 4, 3, 4)]}
    RUNS = {"144": 2}
    BUDGET = int(os.environ.get("T14_SMOKE_BUDGET", 20_000))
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


def draw_lattice(n):
    import jitter
    # Match Tests 11–13: 16 physical-jitter bits per cell, thresholded at p.
    u = (
        jitter.bits(16 * n)
        .reshape(-1, 16)
        .astype(np.uint32)
        @ (np.uint32(1) << np.arange(16, dtype=np.uint32))
    )
    return [bool(v) for v in (u < P * 65536)]


def draw():
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "instances.json")
    if os.path.exists(path):
        sys.exit("instances.json already exists; instances are never redrawn")

    saved = {}
    for pair, shapes in PAIRS.items():
        n = cells(shapes[0])
        assert all(cells(L) == n for L in shapes)
        pair_runs = {}
        for r in range(RUNS[pair]):
            # One common random starting state per replicate, shared by both shapes.
            start = draw_lattice(n)
            start_bits = "".join("1" if v else "0" for v in start)
            targets = {}
            for L in shapes:
                target = K.drive_step(
                    K.CNF(), start, [False] * n, D, L, Q, PLANES
                )
                if len(target) != n:
                    raise RuntimeError(f"drive_step returned {len(target)} cells for {name(L)}")
                targets[name(L)] = "".join("1" if v else "0" for v in target)
            pair_runs[str(r)] = {"start": start_bits, "targets": targets}
        saved[pair] = pair_runs

    payload = {
        "protocol": "Test 14 fixed-volume geometry comparison",
        "drawn": time.strftime("%Y-%m-%d %H:%M:%S"),
        "setting": {
            "dimension": D,
            "coupling": Q,
            "density": P,
            "drive_planes": PLANES,
            "boundary_conditions": "periodic",
            "steps": 1,
            "encoding": "compact_step",
            "verification": "drive_step",
            "solvers": SOLVERS,
            "conflict_budget": BUDGET,
            "pairs": {k: [list(L) for L in v] for k, v in PAIRS.items()},
            "runs": RUNS,
            "paired_start_states": True,
            "random_source": "jitter.bits; 16 bits per cell; no deterministic PRNG seed",
            "note": "216-cell comparison is a 3-pair exploratory pilot only",
        },
        "pairs": saved,
    }
    with open(path, "w") as f:
        json.dump(payload, f, indent=2)
    print(f"Saved {sum(RUNS.values())} paired starting states to {path}")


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
    them. This avoids retaining a potentially large 216-cell CNF in RAM.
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
        # Since target was generated from a known start state, UNSAT is a
        # protocol/encoding anomaly and must be treated as invalid evidence.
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


def read_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def append_row(path, row):
    needs_header = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if needs_header:
            writer.writeheader()
        writer.writerow(row)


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

    # This stage's own start window and worker count, fixed at its first run.
    started_path = os.path.join(OUT, f"started_{stage}.json")
    if not os.path.exists(started_path):
        with open(started_path, "w") as f:
            json.dump({"start": time.time(), "workers": WORKERS}, f)
    stage_info = json.load(open(started_path))
    if stage_info["workers"] != WORKERS:
        sys.exit(f"stage {stage} started with {stage_info['workers']} workers; set T14_WORKERS to that")
    deadline = stage_info["start"] + DEADLINE_H * 3600

    # Runs left in progress by an earlier program (crash, power cut, kill): record them once, count unknown.
    # A marker whose row was already written (the program stopped between writing the row and removing the
    # marker) is only removed, never recorded a second time.
    recorded = {(x["pair"], x["geometry"], x["solver"], int(x["run"])) for x in read_rows(result_path)}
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

    done = {(x["pair"], x["geometry"], x["solver"], int(x["run"])) for x in read_rows(result_path)}
    jobs = []
    shapes = PAIRS[stage]
    for run_id, instance in payload["pairs"][stage].items():
        for L in shapes:
            geom = name(L)
            for solver_name in SOLVERS:
                if (stage, geom, solver_name, int(run_id)) not in done:
                    jobs.append((stage, list(L), int(run_id), instance["start"], instance["targets"][geom],
                                 solver_name, OUT, deadline, WORKERS))

    print(f"stage {stage}: {len(jobs)} solver runs pending; {len(done)} recorded; {WORKERS} workers; "
          f"budget {BUDGET:,}; start deadline {time.strftime('%Y-%m-%d %H:%M', time.localtime(deadline))}",
          flush=True)
    with mp.Pool(WORKERS) as pool:
        for row in pool.imap_unordered(work, jobs):
            record(result_path, row)
    report()


def summarize_geometry(data, pair, L, solver_name, planned):
    geom = name(L)
    rows = [
        x for x in data
        if x["pair"] == pair and x["geometry"] == geom and x["solver"] == solver_name
    ]
    completed = [
        x for x in rows
        if x["status"] == "found" and x["verified"] == "1"
    ]
    # Do not compute a median if any planned run was never started at the
    # deadline: its zero is an administrative censoring marker, not a cost.
    # A median exists only when every planned run returned a known count: found (exact) or censored/stopped
    # (lower bounds). Interrupted, not-started and anomalous runs leave it unavailable; they are never zeros.
    all_started = (
        len(rows) == planned
        and all(x["status"] in ("found", "censored", "stopped") and x["conflicts"] != "" for x in rows)
    )
    counts = [int(x["conflicts"]) for x in rows if x["conflicts"] != ""]
    # The median is exact only if it is the same however far each lower bound (censored, stopped) really
    # lies: its least value puts every bound at its recorded count, its greatest value puts them at infinity.
    # Raymond's example: stopped at 5, solved at 10 and 20 -> the median lies between 10 and 20.
    median = median_hi = None
    if all_started:
        exact = [int(x["conflicts"]) for x in rows if x["status"] == "found" and x["verified"] == "1"]
        median = statistics.median(counts)
        tail = exact + [math.inf] * (len(counts) - len(exact))
        median_hi = statistics.median(tail)
    median_censored = median is not None and median_hi != median
    invalid = sum(x["status"] in ("invalid", "unsat") for x in rows)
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
        "invalid": invalid,
        "unknown": unknown,
    }


def report():
    path = os.path.join(OUT, "results.csv")
    data = read_rows(path)
    print("\nTEST 14 — FIXED-VOLUME GEOMETRY REPORT")
    print("No scaling-law fit or exponential/polynomial verdict is calculated.")
    for pair, shapes in PAIRS.items():
        planned = RUNS[pair]
        print(f"\n{pair}-cell pair; {planned} paired starting configurations")
        summaries = {}
        for solver_name in SOLVERS:
            print(f"  Solver: {solver_name}")
            for L in shapes:
                s = summarize_geometry(data, pair, L, solver_name, planned)
                summaries[(solver_name, name(L))] = s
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
                    + (f"; {s['invalid']} anomalous" if s["invalid"] else "")
                )

            # Paired ratios are calculated only for replicate IDs solved and
            # verified in both geometries; censored runs are never treated as exact.
            left, right = [name(L) for L in shapes]
            lmap = {
                int(x["run"]): int(x["conflicts"])
                for x in data
                if x["pair"] == pair and x["geometry"] == left
                and x["solver"] == solver_name
                and x["status"] == "found" and x["verified"] == "1"
            }
            rmap = {
                int(x["run"]): int(x["conflicts"])
                for x in data
                if x["pair"] == pair and x["geometry"] == right
                and x["solver"] == solver_name
                and x["status"] == "found" and x["verified"] == "1"
            }
            common = sorted(set(lmap) & set(rmap))
            if common:
                ratios = [lmap[i] / max(rmap[i], 1) for i in common]
                print(
                    f"    paired {left}/{right} conflict ratio: "
                    f"median {statistics.median(ratios):.3f} "
                    f"({len(common)} complete matched pairs)"
                )
            else:
                print("    paired conflict ratio: unavailable (no complete matched pairs)")

        if pair == "216":
            print("  NOTE: this is a 3-pair exploratory pilot, not a confirmatory comparison.")
        print("  Compare completion proportions alongside conflict medians; do not interpret")
        print("  censored conflict counts as exact solving costs.")


if __name__ == "__main__":
    if sys.argv[1:2] == ["run"] and len(sys.argv) == 3:
        run(sys.argv[2])
    elif sys.argv[1:] == ["draw"]:
        draw()
    elif sys.argv[1:] == ["report"]:
        report()
    else:
        raise SystemExit("usage: ea_test14.py draw | run 144 | run 216 | report")
