"""External-field pilot (exploratory, 23 Dec 2026): does a uniform static field change the cost of running the
Ising automaton one step backwards, in 2D and 3D, against the zero-field baseline?

Not Test 14 and not a growth test: no exponential or polynomial verdict is drawn. Test 14 is untouched.

Design, fixed before the first run:
  * Rule: the escalation rule (experiments/escalation/ea_core.py, CFG of escalation.py: 2D q = 1/8, 3D q = 6/27,
    plane (0, 1)), with the uniform field of ea_field2.py: birth iff g > B - delta, survival iff g <= B + delta,
    B = 2 * 3^(d-1) (6 in 2D, 18 in 3D). delta = 0 is the original rule exactly (ea_field2.py check).
  * Field scale: f = delta / B, so 2D and 3D get the same relative field. Arms f = -2/3, -1/3, -1/6, 0, +1/6, +1/3,
    +2/3 (2D delta = -4, -2, -1, 0, 1, 2, 4; 3D delta = -12, -6, -3, 0, 3, 6, 12).
  * Sizes: 2D 16^2 and 32^2; 3D 4^3 and 5^3. One step backwards.
  * Paired instances: for each (d, L, r) one starting lattice, drawn at the rule's density p with numpy seed
    20261223 + 1000 d + 10 L + r, is run one step forward under every arm. So arms differ only by the field.
    3 instances per size (r = 0, 1, 2).
  * Attacker: CaDiCaL 1.5.3 (pysat), the field's compact encoding, budget 2,000,000 conflicts; every predecessor
    found is checked by running it forward.
  * Measures: conflicts (primary; seconds are recorded but this machine is shared and has 2 cores), target
    density, status (found, unsat, unsolved at the budget). A run at the budget counts as >= 2,000,000.
  * Report: per size and arm, the median of conflicts and the median target density. Exploratory only.
Usage: python3 ea_field_pilot.py run [out.csv]  |  python3 ea_field_pilot.py report [out.csv]
"""
import csv, math, multiprocessing as mp, os, statistics, sys, time
from fractions import Fraction as Fr
import numpy as np
from pysat.solvers import Solver
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "escalation"))
import ea_core as K
import ea_field2 as F

CFG = {2: (1 / 8, ((0, 1),)), 3: (6 / 27, ((0, 1),))}
SIZES = [(2, 16), (2, 32), (3, 4), (3, 5)]
ARMS = [Fr(-2, 3), Fr(-1, 3), Fr(-1, 6), Fr(0), Fr(1, 6), Fr(1, 3), Fr(2, 3)]
RUNS = 3
BUDGET = 2_000_000
FIELDS = ["d", "L", "run", "f", "delta", "start_density", "target_density", "status", "conflicts", "seconds", "verified"]


def instance(d, L, r, f):
    q, pl = CFG[d]; p = (1 + math.sqrt(1 - 4 * q)) / 2; n = L ** d; B = 2 * 3 ** (d - 1)
    delta = int(f * B); assert delta == f * B
    rng = np.random.default_rng(20261223 + 1000 * d + 10 * L + r)
    c0 = [bool(v) for v in rng.random(n) < p]
    tgt = F.field_drive_step(K.CNF(), c0, [False] * n, d, (L,) * d, q, pl, delta=delta)
    return q, pl, n, delta, c0, tgt


def work(job):
    d, L, r, f = job
    q, pl, n, delta, c0, tgt = instance(d, L, r, f)
    s = Solver(name="cadical153"); cnf = K.CNF(); cnf.clauses = K.Sink(s)
    v = [cnf.var() for _ in range(n)]
    out = F.field_compact_step(cnf, v, [False] * n, d, (L,) * d, q, pl, delta=delta); cnf.cache.clear()
    contradiction = False
    for lit, want in zip(out, tgt):
        if isinstance(lit, bool):
            if lit != want: contradiction = True
        else:
            s.add_clause([lit if want else -lit])
    t0 = time.perf_counter()
    if contradiction:
        res = False
    else:
        s.conf_budget(BUDGET); res = s.solve_limited()
    conf = s.accum_stats().get("conflicts", 0); ok = ""
    if res:
        pos = set(x for x in s.get_model() if x > 0)
        ok = int(F.field_drive_step(K.CNF(), [x in pos for x in v], [False] * n, d, (L,) * d, q, pl, delta=delta) == tgt)
    s.delete()
    status = "found" if res else "unsat" if res is False else "unsolved"
    return dict(d=d, L=L, run=r, f=str(f), delta=delta, start_density=round(sum(c0) / n, 4),
                target_density=round(sum(tgt) / n, 4), status=status, conflicts=conf,
                seconds=round(time.perf_counter() - t0, 2), verified=ok)


def read(path):
    return list(csv.DictReader(open(path))) if os.path.exists(path) else []


def run(path):
    done = {(int(x["d"]), int(x["L"]), int(x["run"]), x["f"]) for x in read(path)}
    jobs = [(d, L, r, f) for d, L in SIZES for r in range(RUNS) for f in ARMS if (d, L, r, str(f)) not in done]
    new = not os.path.exists(path)
    with open(path, "a", newline="") as fh, mp.Pool(2) as pool:
        w = csv.DictWriter(fh, FIELDS)
        if new: w.writeheader()
        for row in pool.imap_unordered(work, jobs):
            w.writerow(row); fh.flush(); os.fsync(fh.fileno())
            print(f"{time.strftime('%H:%M:%S')} {row['L']}^{row['d']} r{row['run']} f={row['f']:>5}: {row['status']} "
                  f"{row['conflicts']:,} conflicts, target density {row['target_density']}", flush=True)


def report(path):
    rows = read(path)
    print("size   f       delta  median conflicts   median target density   found/unsat/unsolved")
    for d, L in SIZES:
        for f in ARMS:
            rs = [x for x in rows if int(x["d"]) == d and int(x["L"]) == L and x["f"] == str(f)]
            if not rs: continue
            c = statistics.median(int(x["conflicts"]) for x in rs)
            cens = any(x["status"] == "unsolved" for x in rs)
            dens = statistics.median(float(x["target_density"]) for x in rs)
            k = {s: sum(x["status"] == s for x in rs) for s in ("found", "unsat", "unsolved")}
            bad = [x for x in rs if x["status"] == "found" and x["verified"] != "1"]
            print(f"{L}^{d:<4} {str(f):>5}  {rs[0]['delta']:>5}  {('>= ' if cens and c >= BUDGET else '') + f'{c:,.0f}':>16}"
                  f"   {dens:>21.3f}   {k['found']}/{k['unsat']}/{k['unsolved']}{'  UNVERIFIED' if bad else ''}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "report"
    path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "field_pilot.csv")
    {"run": run, "report": report}[cmd](path)
