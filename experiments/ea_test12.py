"""Pre-registered test 12: does the escalation step from 3D to 4D keep up with the step from 2D to 3D?

Fixed on Thu 17 Dec 2026 at 15:43 Berlin, approved by the author, before any run of this test. Amended by the author
at 15:53, still before any run: no conflict cap on the 4D budget, a 13-day time limit instead, 10 workers in the 4D
phase, runs executed in chunks (below). Nothing below may change afterwards.

Question. When the automaton escalates from 3D to 4D, does the attacker's relative cost grow by at least as much as
it did from 2D to 3D? This is test 10's question, restricted to the step a large conflict budget can decide. 5D is
left out: test 10's analysis showed that an unsolved 5D run can never settle the 4D->5D step (author, 17 Dec 15:43).

What a verdict means (tenet 9 of HANDOFF.md). It describes how two SAT solvers' costs behave across these dimensions,
in this setting, on these instances. It is not a statement about the complexity of the predecessor problem, it says
nothing about the encryption (tenet 1). It is not a result about growth in the number of cells (test 11 asked that
within 3D). Only KEEPS UP may be described as consistent with exponential growth in the number of dimensions, in the
public line below; no other outcome uses the word "exponential" (author and Claude, 17 Dec 15:59).

  setting    test 10's, in experiments/escalation (ea_core.py): coupling p(1-p) = K_d (2D: 1/8), the dense root
             (2D 0.854, 3D 2/3, 4D 0.819), one drive plane per pair of axes (x-y; x-y and z-w in 4D), one step,
             periodic boundaries, side 4: 4^2, 4^3, 4^4; compact encoding (compact_step), every solution checked
             with the reference rule (drive_step).
  instances  RUNS = 5 starting lattices per dimension, each cell alive with probability p, drawn from the physical
             jitter source (no seeded generator); all written to instances.json before any solving, never redrawn.
  solvers    CaDiCaL 1.5.3 and Glucose 4 (python-sat), each on every instance.
  budget     2D and 3D: 512,000,000 conflicts per run. 4D, per solver, by this rule: once that solver's 2D and 3D
             runs are done, its bar is b_s = C_3^2 / C_2 and its 4D budget is max(512,000,000, ceil(b_s)), with no cap
             (author, 15:42 and 15:53: a higher budget, applied to both solvers alike). Time limit: every 4D run
             stops at the deadline, 13 days after the budgets are fixed. The budgets and the deadline are written to
             budgets.json before any 4D run starts and never recomputed. A run that reaches its budget or the
             deadline is censored: its cost is only known to be at least the conflicts it reached. A solver whose
             4D median stays below its bar at the deadline is UNDECIDED.
  chunks     every run is executed on one solver object in chunks of CHUNK = 10,000,000 conflicts; the solver keeps
             its learned clauses between chunks, and the deadline is checked between chunks (about every 2 hours in
             4D). 2D and 3D runs normally finish inside the first chunk.
  measure    per solver and dimension: median conflicts C_d over the RUNS instances; a median is censored when
             fewer than a majority of runs were solved. Defender's reads per forward step: cells x 3^d (144, 1,728,
             20,736). Relative cost R_d = C_d / reads_d; factors f_23 = R_3 / R_2, f_34 = R_4 / R_3.
             f_34 >= f_23 is the same as C_4 >= C_3^2 / C_2.
  verdict    per solver:
               KEEPS UP       f_34 >= f_23 (also when C_4 is censored and its lower bound already gives f_34 >= f_23)
               FALLS BEHIND   C_4 uncensored and f_34 < f_23
               NOT SHOWN TO FALL BEHIND (undecided)
                              C_4 censored (budget or deadline) and its lower bound gives f_34 < f_23; reported with
                              the lower bound reached and the bar
               UNDECIDED      C_2 or C_3 censored (then that solver's 4D runs are not started)
             Overall: KEEPS UP only if both say KEEPS UP; FALLS BEHIND only if both say FALLS BEHIND; MIXED if one
             says KEEPS UP and the other FALLS BEHIND; otherwise NOT SHOWN TO FALL BEHIND (undecided) if neither says
             FALLS BEHIND, else UNDECIDED.
  public line if KEEPS UP: "From 2D to 4D, each added dimension raised the relative cost for CaDiCaL and Glucose by
             at least the same factor, which is consistent with exponential growth in the number of dimensions
             (pre-registered test 12, five instances per dimension); this is solver evidence, not a proof."
  amended at 15:59, before any run: verdict names and public line as above.
Descriptive line (added 17 Dec 16:10, after the 2D/3D phase; not part of the verdict and changes no rule): per solver,
  the step multipliers in conflicts, M_23 = C_3 / C_2 (measured) and M_34 = C_4 / C_3 (a lower bound where C_4 is
  censored). Since every step multiplies the defender's reads by 12, M_34 >= M_23 is the same as KEEPS UP.
  machine    the author's Mac (Intel, 8 physical cores, 16 threads): WORKERS = 6 in the 2D/3D phase and 10 in the 4D
             phase, so all ten 4D runs start together; each at nice 19, beside the Lean work; recorded in the results.
Changes from test 10: jitter instances instead of seeds; 5 instances instead of 3; two solvers instead of one; a
  budget rule instead of 10 M; 5D removed; the verdict names only the 3->4 step.
Expected cost (from pilot speeds, not part of the test): a censored 4D run takes about 100 h for CaDiCaL at 512 M,
  and for Glucose about 300 h at a bar near 1.1 billion, up to about 555 h at the cap.

Usage: python3 experiments/ea_test12.py draw | run | status | report     (results in experiments/ea_test12/)
"""
import csv, json, math, multiprocessing as mp, os, statistics, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "escalation")); sys.path.insert(0, os.path.join(HERE, ".."))
import ea_core as K

SIDE = 4
DIMS = {2: (1 / 8, ((0, 1),)), 3: (6 / 27, ((0, 1),)), 4: (4 / 27, ((0, 1), (2, 3)))}
RUNS = 5
BUDGET_LOW, CHUNK, DAYS = 512_000_000, 10_000_000, 13.0
SOLVERS = ["cadical153", "glucose4"]
WORKERS = int(os.environ.get("T12_WORKERS", 6)); WORKERS_4D = int(os.environ.get("T12_WORKERS_4D", 10))
OUT = os.environ.get("T12_OUT", os.path.join(HERE, "ea_test12"))
if os.environ.get("T12_SMOKE"):                            # self-test only: tiny budgets, 2 runs
    RUNS, BUDGET_LOW, CHUNK = 2, int(os.environ.get("T12_SMOKE_LOW", 20_000)), 5_000
    DAYS = float(os.environ.get("T12_SMOKE_DAYS", 13.0))
FIELDS = ["solver", "d", "run", "status", "conflicts", "budget", "stopped_by", "seconds", "verified", "clock"]

dense_root = lambda q: (1 + math.sqrt(1 - 4 * q)) / 2
cells = lambda d: SIDE ** d
reads = lambda d: cells(d) * 3 ** d


def draw_lattice(n, p):
    import jitter
    u = jitter.bits(16 * n).reshape(-1, 16).astype(np.uint32) @ (np.uint32(1) << np.arange(16, dtype=np.uint32))
    return [bool(v) for v in (u < p * 65536)]


def draw():
    os.makedirs(OUT, exist_ok=True); path = os.path.join(OUT, "instances.json")
    if os.path.exists(path):
        sys.exit("instances.json exists; instances are never redrawn")
    inst = {}
    for d, (q, planes) in DIMS.items():
        n, p = cells(d), dense_root(q)
        for r in range(RUNS):
            c0 = draw_lattice(n, p)
            tgt = K.drive_step(K.CNF(), c0, [False] * n, d, SIDE, q, planes)
            inst[f"{d}-{r}"] = {"start": "".join("1" if v else "0" for v in c0),
                                "target": "".join("1" if v else "0" for v in tgt)}
    json.dump({"setting": {"side": SIDE, "dims": {d: [q, planes] for d, (q, planes) in DIMS.items()}, "runs": RUNS},
               "drawn": time.strftime("%Y-%m-%d %H:%M:%S"), "instances": inst}, open(path, "w"))
    print(f"drew {len(inst)} instances into {path}")


def solve_one(solver, d, target, budget, deadline=None):
    from pysat.solvers import Solver
    q, planes = DIMS[d]; n = cells(d)
    s = Solver(name=solver); cnf = K.CNF(); cnf.clauses = K.Sink(s)
    v = [cnf.var() for _ in range(n)]
    out = K.compact_step(cnf, v, [False] * n, d, SIDE, q, planes); cnf.cache.clear()
    tgt = [ch == "1" for ch in target]
    for lit, want in zip(out, tgt):
        if isinstance(lit, bool):
            if lit != want:
                s.delete(); return "unsat", 0, 0.0, ""
        else:
            s.add_clause([lit if want else -lit])
    t0 = time.perf_counter(); res, conf, why = None, 0, ""
    while True:                                             # chunks: same solver object, learned clauses kept
        s.conf_budget(min(CHUNK, budget - conf)); res = s.solve_limited()
        conf = s.accum_stats().get("conflicts", 0)
        if res is not None:
            break
        if conf >= budget:
            why = "budget"; break
        if deadline is not None and time.time() >= deadline:
            why = "deadline"; break
    sec = time.perf_counter() - t0; ok = ""
    if res:
        pos = set(x for x in s.get_model() if x > 0)
        ok = int(K.drive_step(K.CNF(), [x in pos for x in v], [False] * n, d, SIDE, q, planes) == tgt)
    s.delete()
    return ("found" if res else "unsat" if res is False else "censored"), conf, sec, ok, why


def work(job):
    try:
        os.nice(19)
    except OSError:
        pass
    solver, d, r, target, budget, deadline, path = job
    status, conf, sec, ok, why = solve_one(solver, d, target, budget, deadline)
    row = dict(solver=solver, d=d, run=r, status=status, conflicts=conf, budget=budget, stopped_by=why,
               seconds=round(sec, 1), verified=ok, clock=time.strftime("%Y-%m-%d %H:%M:%S"))
    line = ",".join(str(row[f]) for f in FIELDS) + "\n"
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT); os.write(fd, line.encode()); os.close(fd)
    print(f"{row['clock']}  {solver} {d}D run {r}: {status} at {conf:,} conflicts ({sec:.0f} s)", flush=True)


def rows():
    path = os.path.join(OUT, "results.csv")
    return list(csv.DictReader(open(path))) if os.path.exists(path) else []


def median_of(data, solver, d):
    v = [x for x in data if x["solver"] == solver and int(x["d"]) == d]
    if len(v) < RUNS:
        return None, None, f"{d}D has {len(v)} of {RUNS} runs"
    if any(x["status"] == "found" and x["verified"] != "1" for x in v):
        return None, None, f"INVALID: an unverified solution at {d}D"
    med = statistics.median(int(x["conflicts"]) for x in v)
    cens = sum(x["status"] == "found" for x in v) < RUNS // 2 + 1
    return med, cens, None


def budgets(data):
    """The 4D budget rule. Written once to budgets.json, before any 4D run, and never recomputed."""
    path = os.path.join(OUT, "budgets.json")
    if os.path.exists(path):
        return json.load(open(path))
    out = {}
    for s in SOLVERS:
        c2, z2, e2 = median_of(data, s, 2); c3, z3, e3 = median_of(data, s, 3)
        if e2 or e3:
            return None                                     # 2D/3D not finished yet
        if z2 or z3:
            out[s] = {"bar": None, "budget": None, "note": "2D or 3D median censored: UNDECIDED, no 4D runs"}
            continue
        bar = c3 * c3 / max(c2, 1)
        out[s] = {"bar": bar, "budget": max(BUDGET_LOW, math.ceil(bar)), "C2": c2, "C3": c3}
    deadline = time.time() + DAYS * 86400
    json.dump({"fixed": time.strftime("%Y-%m-%d %H:%M:%S"), "deadline": deadline,
               "deadline_local": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(deadline)), "budgets": out},
              open(path, "w"), indent=1)
    print("4D budgets fixed:", {s: v["budget"] for s, v in out.items()}, flush=True)
    return json.load(open(path))


def run_jobs(jobs, workers):
    if not jobs:
        return
    print(f"{len(jobs)} runs to do, {workers} workers", flush=True)
    with mp.Pool(workers) as pool:
        for _ in pool.imap_unordered(work, jobs):
            pass


def run():
    inst = json.load(open(os.path.join(OUT, "instances.json")))["instances"]
    path = os.path.join(OUT, "results.csv")
    if not os.path.exists(path):
        open(path, "w").write(",".join(FIELDS) + "\n")
    done = lambda: {(x["solver"], int(x["d"]), int(x["run"])) for x in rows()}
    first = [(s, d, r, inst[f"{d}-{r}"]["target"], BUDGET_LOW, None, path) for d in (2, 3) for r in range(RUNS)
             for s in SOLVERS if (s, d, r) not in done()]
    run_jobs(first, WORKERS)                                          # phase 1: 2D and 3D (minutes)
    b = budgets(rows())
    if b is None:
        sys.exit("2D/3D runs incomplete; run again")
    if time.time() >= b["deadline"]:
        sys.exit("the 13-day deadline has passed; no new 4D runs (report shows the verdict)")
    second = [(s, 4, r, inst[f"4-{r}"]["target"], b["budgets"][s]["budget"], b["deadline"], path) for r in range(RUNS)
              for s in SOLVERS if b["budgets"][s]["budget"] and (s, 4, r) not in done()]
    second.sort(key=lambda j: -j[4])                         # largest budgets first, so the longest runs start first
    run_jobs(second, WORKERS_4D)                                         # phase 2: 4D
    report()


def verdict_for(solver, data, b):
    meds = {}
    for d in (2, 3, 4):
        med, cens, err = median_of(data, solver, d)
        if err:
            if d == 4 and not err.startswith("INVALID") and (meds[2][1] or meds[3][1]):
                break                                       # no 4D runs by rule: decided below
            return f"incomplete ({err})" if not err.startswith("INVALID") else err, []
        meds[d] = (med, cens)
    lines = [f"  {solver}: " + ", ".join(f"{d}D {'>=' if meds[d][1] else ''}{meds[d][0]:,.0f}" for d in meds)]
    if meds[2][1] or meds[3][1]:
        return "UNDECIDED (2D or 3D median censored)", lines
    (c2, z2), (c3, z3), (c4, z4) = meds[2], meds[3], meds[4]
    R = {d: meds[d][0] / reads(d) for d in (2, 3, 4)}
    f23, f34 = R[3] / R[2], R[4] / R[3]; bar = c3 * c3 / max(c2, 1)
    lines.append(f"    step multipliers: 2D->3D x{c3 / max(c2, 1):,.0f}; 3D->4D x{'>=' if z4 else ''}{c4 / c3:,.0f}"
                 f"{' (lower bound at the deadline)' if z4 else ''}")
    lines.append(f"    R_2 {R[2]:.4g}, R_3 {R[3]:.4g}, R_4 {'>=' if z4 else ''}{R[4]:.4g}; f_23 {f23:.4g}, "
                 f"f_34 {'>=' if z4 else ''}{f34:.4g}; bar C_3^2/C_2 = {bar:,.0f}; 4D budget {b['budgets'][solver]['budget']:,}")
    if f34 >= f23:
        return "KEEPS UP", lines
    if z4:
        return (f"NOT SHOWN TO FALL BEHIND (undecided): 4D cost at least {c4:,.0f} conflicts, bar {bar:,.0f}"), lines
    return "FALLS BEHIND", lines


def report():
    data = rows(); b = budgets(data)
    if b is None:
        print("2D/3D runs incomplete"); return
    per = {}
    print("Median conflicts per dimension ('>=' = censored):")
    for s in SOLVERS:
        v, lines = verdict_for(s, data, b); per[s] = v
        for ln in lines:
            print(ln)
        print(f"  verdict {s}: {v}")
    vals = list(per.values())
    nsfb = lambda v: v == "KEEPS UP" or v.startswith("NOT SHOWN TO FALL BEHIND")
    overall = ("KEEPS UP" if all(v == "KEEPS UP" for v in vals) else
               "FALLS BEHIND" if all(v == "FALLS BEHIND" for v in vals) else
               "MIXED" if "KEEPS UP" in vals and "FALLS BEHIND" in vals else
               "NOT SHOWN TO FALL BEHIND (undecided)" if all(nsfb(v) for v in vals) else "UNDECIDED")
    print("\nOVERALL:", overall)


def status():
    data = rows(); b = os.path.join(OUT, "budgets.json")
    for s in SOLVERS:
        for d in (2, 3, 4):
            v = [x for x in data if x["solver"] == s and int(x["d"]) == d]
            print(f"{s} {d}D: {len(v)} of {RUNS} done ({sum(x['status'] == 'found' for x in v)} found)")
    if os.path.exists(b):
        j = json.load(open(b)); print("budgets:", {s: v["budget"] for s, v in j["budgets"].items()}, "deadline:", j["deadline_local"])
    else:
        print("budgets: not fixed yet")


if __name__ == "__main__":
    {"draw": draw, "run": run, "status": status, "report": report}[sys.argv[1]]()
