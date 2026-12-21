"""Pre-registered test 13: how the attack cost grows with lattice size, within 4D, in the escalation setting.

Fixed on Fri 18 Dec 2026, approved by the author, before any run of this test. Nothing below may change afterwards.
First run: the author's Mac.

Question. Test 11's question, asked in 4D: inside four dimensions, does the cost of running the automaton backwards
grow exponentially or polynomially in the number of cells?

What a verdict means (tenet 9 of HANDOFF.md). It describes how the cost of two SAT solvers, CaDiCaL and Glucose, grows across
the sizes tested, in this setting. It is not a statement about the complexity of the predecessor problem, it says nothing
about the encryption (tenet 1), and it concerns growth in cells within 4D, not growth in the number of dimensions.

  setting    the escalation setting of experiments/escalation (ea_core.py): 4D, coupling p(1-p) = K_4 = 4/27 with
             the dense root p = 0.819, drive planes x-y and z-w, one step, periodic boundaries; compact encoding
             (compact_step), solutions checked with the reference rule (drive_step).
  sizes      the boxes in SIDES: 3x3x3x3 (81 cells), 3x3x3x4 (108), 3x3x3x5 (135), 3x3x4x4 (144), 3x3x3x6 (162)
             and 3x4x4x4 (192). 135 and 162 lengthen the fourth side, so the shapes differ; the fits use the number
             of cells, as in test 11. They are there so that each solver has five sizes it can solve even if the
             192-cell median is not solved. 4x4x4x4 (256) is out of reach (pilot, below).
  instances  RUNS starting lattices per size, each cell alive with probability p, drawn from the physical jitter
             source (no seeded generator), all written to instances.json before any solving, never redrawn.
  solvers    CaDiCaL 1.5.3 and Glucose 4 (python-sat), each on every instance, budget BUDGET conflicts per run; a
             run that hits it is censored. MapleChrono is left out: in the pilot one 192-cell run did not finish in
             over 3 h at a fifth of its usual speed (author's decision, 18 Dec).
  deadline   no run starts later than DEADLINE_H hours after the first `run`; a run not started by then counts as
             censored at 0 conflicts. A run that has started finishes or hits its budget.
  measure    per solver and box: the median conflicts over the RUNS instances; censored when fewer than a majority were solved.
  verdict    per solver, on the sizes with uncensored medians (at least 4 such sizes, else UNDECIDED):
               fit E: ln C = a + b n        (exponential in cells)
               fit P: ln C = a + k ln n     (polynomial in cells)
             by least squares on ln(median); R = RSS_P / RSS_E.
               R >= 2 and b > 0  -> EXPONENTIAL
               R <= 1/2          -> POLYNOMIAL
               otherwise         -> UNDECIDED
             A censored size can only rule out: if its lower bound exceeds fit P's prediction for that size,
             POLYNOMIAL is excluded and a POLYNOMIAL verdict becomes UNDECIDED.
  reporting  per solver only, no overall verdict (author, 17 Dec): the two verdicts are always reported together,
             side by side; one is never quoted without the other.
  public line for a solver whose verdict is EXPONENTIAL, always followed by the other's verdict: "In the 4D
             escalation setting, [solver]'s cost grew exponentially with lattice size from 81 to 192 cells
             (pre-registered test 13); [other solver]: [verdict]. This is solver evidence, not a proof."
  known limit, stated before running: the range is 2.4x (test 11: 3.4x), or 2x if the 192-cell median is not
             solved (likely for Glucose: its single pilot run there was not solved at 20,000,000 conflicts). Over a
             short range the two fits can look alike, so UNDECIDED remains possible.
  machine    the author's Mac (Intel, 8 physical cores), WORKERS parallel runs at lowest priority.
PILOT (size and budget selection only, excluded from the verdict; ea_test13_pilot.md): one instance per box, run on
  17-18 Dec 2026 before this file was fixed. CaDiCaL: 81 cells 70,744 conflicts, 108 190,170, 144 821,198, 192 not
  solved at 20,000,000 (6.5 h). Glucose: 242,857, 370,055, 4,151,731, and 192 not solved at 20,000,000 (10 h).
  The budget below is five times the pilot's.

Usage: python3 experiments/ea_test13.py draw | run | report     (results in experiments/ea_test13/)
"""
import csv, json, math, multiprocessing as mp, os, statistics, sys, time
import numpy as np

cells = lambda L: int(np.prod(L))
name = lambda L: "x".join(map(str, L))

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "escalation")); sys.path.insert(0, os.path.join(HERE, ".."))
import ea_core as K

D, Q, PLANES = 4, 4 / 27, ((0, 1), (2, 3))
P = (1 + math.sqrt(1 - 4 * Q)) / 2                          # dense root: 0.819
SIDES = [(3, 3, 3, 3), (3, 3, 3, 4), (3, 3, 3, 5), (3, 3, 4, 4), (3, 3, 3, 6), (3, 4, 4, 4)]
RUNS = 9
BUDGET = 100_000_000
DEADLINE_H = 120
SOLVERS = ["cadical153", "glucose4"]
WORKERS = int(os.environ.get("T13_WORKERS", 14))
OUT = os.environ.get("T13_OUT", os.path.join(HERE, "ea_test13"))
if os.environ.get("T13_SMOKE"):                            # self-test only: tiny budget
    SIDES, RUNS, BUDGET = [(3, 3, 3, 3), (3, 3, 3, 4)], 2, 20_000
FIELDS = ["solver", "L", "run", "status", "conflicts", "seconds", "verified", "clock"]


def draw_lattice(n):
    import jitter
    u = jitter.bits(16 * n).reshape(-1, 16).astype(np.uint32) @ (np.uint32(1) << np.arange(16, dtype=np.uint32))
    return [bool(v) for v in (u < P * 65536)]


def draw():
    os.makedirs(OUT, exist_ok=True); path = os.path.join(OUT, "instances.json")
    if os.path.exists(path):
        sys.exit("instances.json exists; instances are never redrawn")
    inst = {}
    for L in SIDES:
        n = cells(L)
        for r in range(RUNS):
            c0 = draw_lattice(n)
            tgt = K.drive_step(K.CNF(), c0, [False] * n, D, L, Q, PLANES)
            inst[f"{name(L)}-{r}"] = {"start": "".join("1" if v else "0" for v in c0),
                                "target": "".join("1" if v else "0" for v in tgt)}
    json.dump({"setting": {"d": D, "q": Q, "p": P, "planes": PLANES, "boxes": [list(L) for L in SIDES], "runs": RUNS},
               "drawn": time.strftime("%Y-%m-%d %H:%M:%S"), "instances": inst}, open(path, "w"))
    print(f"drew {len(inst)} instances into {path}")


def solve_one(solver, L, target, budget):
    from pysat.solvers import Solver
    n = cells(L)
    s = Solver(name=solver); cnf = K.CNF(); cnf.clauses = K.Sink(s)
    v = [cnf.var() for _ in range(n)]
    out = K.compact_step(cnf, v, [False] * n, D, L, Q, PLANES); cnf.cache.clear()
    tgt = [ch == "1" for ch in target]
    for lit, want in zip(out, tgt):
        if isinstance(lit, bool):
            if lit != want:
                s.delete(); return "unsat", 0, 0.0, ""
        else:
            s.add_clause([lit if want else -lit])
    t0 = time.perf_counter(); s.conf_budget(budget); res = s.solve_limited()
    conf = s.accum_stats().get("conflicts", 0); sec = time.perf_counter() - t0; ok = ""
    if res:
        pos = set(x for x in s.get_model() if x > 0)
        ok = int(K.drive_step(K.CNF(), [x in pos for x in v], [False] * n, D, L, Q, PLANES) == tgt)
    s.delete()
    return ("found" if res else "unsat" if res is False else "censored"), conf, sec, ok


def work(job):
    solver, L, r, target, path, deadline = job
    try:
        os.nice(19)
    except OSError:
        pass
    if time.time() > deadline:                              # not started before the deadline: censored at 0
        status, conf, sec, ok = "censored", 0, 0.0, ""
    else:
        status, conf, sec, ok = solve_one(solver, L, target, BUDGET)
    row = dict(solver=solver, L=name(L), run=r, status=status, conflicts=conf, seconds=round(sec, 1), verified=ok,
               clock=time.strftime("%Y-%m-%d %H:%M:%S"))
    line = ",".join(str(row[f]) for f in FIELDS) + "\n"
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT); os.write(fd, line.encode()); os.close(fd)
    print(f"{row['clock']}  {solver} {name(L)} run {r}: {status} at {conf:,} conflicts ({sec:.0f} s)", flush=True)


def rows(path):
    return list(csv.DictReader(open(path))) if os.path.exists(path) else []


def run():
    inst = json.load(open(os.path.join(OUT, "instances.json")))["instances"]
    path = os.path.join(OUT, "results.csv")
    if not os.path.exists(path):
        open(path, "w").write(",".join(FIELDS) + "\n")
    started = os.path.join(OUT, "started.txt")              # the deadline counts from the first run, across restarts
    if not os.path.exists(started):
        open(started, "w").write(str(time.time()))
    deadline = float(open(started).read()) + DEADLINE_H * 3600
    done = {(x["solver"], x["L"], int(x["run"])) for x in rows(path)}
    jobs = [(s, L, r, inst[f"{name(L)}-{r}"]["target"], path, deadline) for L in SIDES for r in range(RUNS)
            for s in SOLVERS
            if (s, name(L), r) not in done]                      # smallest sizes first; resumes after an interruption
    print(f"{len(jobs)} runs to do ({len(done)} done), {WORKERS} workers, budget {BUDGET:,}", flush=True)
    with mp.Pool(WORKERS) as pool:
        for _ in pool.imap_unordered(work, jobs):
            pass
    report()


def fits(ns, cs):
    y = np.log(cs); out = {}
    for name, x in (("E", np.array(ns, float)), ("P", np.log(ns))):
        A = np.vstack([np.ones_like(x), x]).T
        coef, *_ = np.linalg.lstsq(A, y, rcond=None)
        out[name] = (coef, float(((A @ coef - y) ** 2).sum()))
    return out


def verdict_for(solver, data):
    med, cens = {}, {}
    for L in SIDES:
        v = [x for x in data if x["solver"] == solver and x["L"] == name(L)]
        if len(v) < RUNS:
            return f"incomplete ({name(L)} has {len(v)} of {RUNS} runs)", None
        if any(x["status"] == "found" and x["verified"] != "1" for x in v):
            return f"INVALID: an unverified solution at {name(L)}", None
        med[L] = statistics.median(int(x["conflicts"]) for x in v)
        cens[L] = sum(x["status"] == "found" for x in v) < RUNS // 2 + 1
    good = [L for L in SIDES if not cens[L]]
    lines = [f"  {solver}: " + ", ".join(f"{name(L)} {'>=' if cens[L] else ''}{med[L]:,.0f}" for L in SIDES)]
    if len(good) < 4:
        return "UNDECIDED (fewer than 4 uncensored sizes)", lines
    ns = [cells(L) for L in good]; f = fits(ns, [max(med[L], 1) for L in good])
    (aE, bE), rssE = f["E"]; (aP, kP), rssP = f["P"]
    R = rssP / rssE if rssE > 0 else math.inf
    lines.append(f"    fit E: ln C = {aE:.3f} + {bE:.5f} n   RSS {rssE:.4f}")
    lines.append(f"    fit P: ln C = {aP:.3f} + {kP:.3f} ln n   RSS {rssP:.4f}   R = RSS_P/RSS_E = {R:.3f}")
    v = "EXPONENTIAL" if (R >= 2 and bE > 0) else "POLYNOMIAL" if R <= 0.5 else "UNDECIDED"
    for L in SIDES:
        if cens[L] and med[L] > math.exp(aP + kP * math.log(cells(L))):
            lines.append(f"    censored {name(L)}: lower bound {med[L]:,.0f} exceeds fit P's prediction, P excluded")
            if v == "POLYNOMIAL":
                v = "UNDECIDED"
    return v, lines


def report():
    data = rows(os.path.join(OUT, "results.csv")); per = {}
    print("Median conflicts per size ('>=' = censored):")
    for s in SOLVERS:
        v, lines = verdict_for(s, data); per[s] = v
        for ln in lines or []:
            print(ln)
        print(f"  verdict {s}: {v}")
    print("\nVERDICTS, per solver, always reported together: " + "; ".join(f"{k}: {v}" for k, v in per.items()))


if __name__ == "__main__":
    {"draw": draw, "run": run, "report": report}[sys.argv[1]]()
