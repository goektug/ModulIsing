"""Pilot for test 13 (not part of any verdict): which 4D box sizes can be solved, and is the third solver usable?

Test 13 is to ask test 11's question in 4D: does the attack cost grow exponentially or polynomially with the number
of cells? A verdict needs at least four sizes whose median is solved, so the pilot tries 81, 108, 144 and 192 cells.

Draws one fresh instance per 4D box from the jitter source (these instances are never reused in test 13), then runs
CaDiCaL with a 20,000,000-conflict budget and the candidate third solver, MapleChrono, with 5,000,000
(Lingeling was dropped: python-sat cannot stop it at a conflict budget). Prints status, conflicts, propagations and seconds; writes experiments/ea_test13_pilot.csv.
Results decide the draft's open points before test 13 is fixed; they are reported as a pilot, not as evidence.

All 8 runs go at once, one process each, at lowest priority; each row is written to the CSV as it finishes.
Worst case (every run stopped at its budget, about 1,000 conflicts/s as in test 11): about 5.5 h; solved runs end sooner.

Glucose add-on (T13P_GLUCOSE=1): Glucose 4 alone at 20,000,000, 4 runs, written to ea_test13_pilot_glucose4.csv.

Usage: python3 experiments/ea_test13_pilot.py        (T13P_SMOKE=1: tiny budgets, for a quick self-test)
"""
import csv, math, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "escalation")); sys.path.insert(0, os.path.join(HERE, ".."))
import ea_core as K

D, Q, PLANES = 4, 4 / 27, ((0, 1), (2, 3))
P = (1 + math.sqrt(1 - 4 * Q)) / 2                          # dense root: 0.819
BOXES = [(3, 3, 3, 3), (3, 3, 3, 4), (3, 3, 4, 4), (3, 4, 4, 4)]          # 81, 108, 144, 192 cells
RUNS = [("cadical153", 20_000_000), ("maplechrono", 5_000_000)]
if os.environ.get("T13P_GLUCOSE"):                         # add-on: Glucose alone, own CSV (does not touch the main one)
    RUNS = [("glucose4", 20_000_000)]
if os.environ.get("T13P_SMOKE"):
    RUNS = [(s, 2_000) for s, _ in RUNS]
OUT = os.path.join(HERE, "ea_test13_pilot_glucose4.csv" if os.environ.get("T13P_GLUCOSE") else "ea_test13_pilot.csv")


def draw_lattice(n):
    import jitter
    u = jitter.bits(16 * n).reshape(-1, 16).astype(np.uint32) @ (np.uint32(1) << np.arange(16, dtype=np.uint32))
    return [bool(v) for v in (u < P * 65536)]


def solve(solver, L, target, budget):
    from pysat.solvers import Solver
    n = int(np.prod(L))
    s = Solver(name=solver); cnf = K.CNF(); cnf.clauses = K.Sink(s)
    v = [cnf.var() for _ in range(n)]
    out = K.compact_step(cnf, v, [False] * n, D, L, Q, PLANES); cnf.cache.clear()
    for lit, want in zip(out, target):
        if isinstance(lit, bool):
            if lit != want:
                s.delete(); return "unsat", 0, 0, 0.0, ""
        else:
            s.add_clause([lit if want else -lit])
    t0 = time.perf_counter(); s.conf_budget(budget); res = s.solve_limited()
    st = s.accum_stats(); sec = time.perf_counter() - t0; ok = ""
    if res:
        pos = set(x for x in s.get_model() if x > 0)
        ok = int(K.drive_step(K.CNF(), [x in pos for x in v], [False] * n, D, L, Q, PLANES) == target)
    s.delete()
    return ("found" if res else "unsat" if res is False else "censored"), st.get("conflicts", 0), \
        st.get("propagations", 0), sec, ok


def job(args):
    L, target, solver, budget = args
    try:
        os.nice(19)
    except OSError:
        pass
    try:
        status, conf, props, sec, ok = solve(solver, L, target, budget)
    except Exception as e:                             # a solver missing from this python-sat build
        status, conf, props, sec, ok = f"error: {e}", 0, 0, 0.0, ""
    return dict(box="x".join(map(str, L)), solver=solver, budget=budget, status=status, conflicts=conf,
                propagations=props, seconds=round(sec, 1), verified=ok)


def main():
    from concurrent.futures import ProcessPoolExecutor, as_completed
    jobs = []
    for L in BOXES:
        n = int(np.prod(L))
        c0 = draw_lattice(n)
        target = K.drive_step(K.CNF(), c0, [False] * n, D, L, Q, PLANES)
        jobs += [(L, target, solver, budget) for solver, budget in RUNS]
    fields = ["box", "solver", "budget", "status", "conflicts", "propagations", "seconds", "verified"]
    with open(OUT, "w", newline="") as f:
        csv.DictWriter(f, fieldnames=fields).writeheader()
    print(f"{time.strftime('%H:%M:%S')}  started {len(jobs)} runs at once", flush=True)
    with ProcessPoolExecutor(max_workers=len(jobs)) as ex:
        for fut in as_completed([ex.submit(job, j) for j in jobs]):
            r = fut.result()
            with open(OUT, "a", newline="") as f:
                csv.DictWriter(f, fieldnames=fields).writerow(r)
            print(f"{time.strftime('%H:%M:%S')}  {r['box']} {r['solver']}: {r['status']} at {r['conflicts']:,} "
                  f"conflicts, {r['propagations']:,} propagations ({r['seconds']:.0f} s)", flush=True)
    print("written", OUT)


if __name__ == "__main__":
    main()
