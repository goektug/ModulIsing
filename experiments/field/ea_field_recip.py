"""F4 (exploratory): reciprocal same-target comparison of the field rule T_f and the zero-field rule T_0.

Proposed by Raymond Chang; design agreed 23 Dec 2026 and frozen before any study run. Test 14 and F1 to F3 are untouched.

Design:
  * Sizes 16^2, 32^2, 4^3, 5^3; field arms f = -2/3, -1/3, -1/6; starting densities s = 1/2, 5/8, 3/4, where the
    field changes 1-42% of target cells (ea_field_active.py); 5 lattices per size, arm and s: 180 lattices.
  * Shared starting lattice x: exactly k = round(s * n) live cells, placed uniformly, seed sha256("F4|x|d|L|delta|s|r").
  * Two targets: y_f = T_f(x) and y_0 = T_0(x). The Hamming distance between them is recorded for every lattice.
  * Four tasks per lattice (the third figure of Raymond's note):
        A  y_f under T_f   native: x is a known predecessor
        B  y_f under T_0   cross:  SAT, UNSAT or unknown
        C  y_0 under T_f   cross:  SAT, UNSAT or unknown
        D  y_0 under T_0   native: x is a known predecessor
    Identical (target, rule) tasks are solved once (for example A and C when y_f = y_0) and keep every provenance.
  * Attacker: CaDiCaL 1.5.3 (pysat), budget 2,000,000 conflicts, the same configuration for every task (native and
    cross): DRAT proof recording on. Every SAT answer is verified by stepping the found predecessor forward under the
    task's rule, and the predecessor is saved to f4_witnesses.jsonl for independent re-verification. Every UNSAT
    answer is checked with drat-trim (commit 2e3b2dc0ecf938addbd779d42877b6ed69d9a985, 3,600 s limit); the exact
    CNF, the DRAT proof (both gzipped) and the checker output are kept in f4_artifacts/. Solving time and
    proof-checking time are recorded separately. An UNSAT that the encoding
    already decides before solving (a cell whose next state is a constant against the target) is recorded as
    "unsat-encoding", with the cell, and reported separately; it is not counted as validated.
  * Outcomes per task: sat-verified, sat-unverified, unsat-validated, unsat-unvalidated, unsat-encoding, unknown
    (budget reached; a lower bound on cost, never a reachability result). A native task (A, D) that is not
    sat-verified points to an encoding or solver fault and is listed.
  * Report 1, reachability: per size, arm and s, the outcome counts of B and C.
  * Report 2, inversion cost: for each target with verified predecessors under both rules (A with B, C with D), the
    paired conflicts T_f / T_0 on the same target; medians, paired ratios and a two-sided sign test on established,
    untied pairs, as in F2. Exploratory; no verdict.
  * The F3 pairs (ea_field_f3.py) stay as a low-activity control and are run with their own rules.
Usage: python3 ea_field_recip.py draw | run [out.csv] | report [out.csv] | verify
"""
import csv, hashlib, json, math, multiprocessing as mp, os, statistics, subprocess, sys, tempfile, time
from fractions import Fraction as Fr
import numpy as np
from pysat.solvers import Solver
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "escalation"))
import ea_core as K
import ea_field2 as F
import ea_field_matched as M          # report helpers only: median_bounds, fmt, ratio_bounds, direction

CFG = {2: (1 / 8, ((0, 1),)), 3: (6 / 27, ((0, 1),))}
SIZES = [(2, 16), (2, 32), (3, 4), (3, 5)]
ARMS = [Fr(-2, 3), Fr(-1, 3), Fr(-1, 6)]
STARTS = [Fr(1, 2), Fr(5, 8), Fr(3, 4)]
RUNS = 5
BUDGET = 2_000_000
DRAT = os.environ.get("DRAT_TRIM", "drat-trim")
DRAT_TIMEOUT = 3600
NAME = "F4"
INST = os.path.join(HERE, "f4_instances.json")
FIELDS = ["task", "d", "L", "rule_delta", "target_sha", "provenance", "status", "conflicts", "solve_seconds",
          "check_seconds", "artifact", "detail"]
ART = os.path.join(HERE, "f4_artifacts")          # per UNSAT: <key>.cnf.gz, <key>.drat.gz, <key>.check.txt
WITNESS = os.path.join(HERE, "f4_witnesses.jsonl")  # per SAT: the predecessor found, for independent re-verification


def seed(*parts):
    return int.from_bytes(hashlib.sha256("|".join(map(str, parts)).encode()).digest()[:8], "big")


def step(c0, d, L, delta):
    q, pl = CFG[d]
    return F.field_drive_step(K.CNF(), c0, [False] * (L ** d), d, (L,) * d, q, pl, delta=delta)


def bits_sha(bits):
    return hashlib.sha256(bytes(int(b) for b in bits)).hexdigest()


def draw(name=NAME, sizes=SIZES, arms=ARMS, starts=STARTS, runs=RUNS, path=INST):
    lattices, tasks = [], {}
    for d, L in sizes:
        n = L ** d; B = 2 * 3 ** (d - 1)
        for f in arms:
            delta = int(f * B)
            for s in starts:
                k = round(float(s * n))
                for r in range(runs):
                    rng = np.random.default_rng(seed(name, "x", d, L, delta, s, r))
                    x = np.zeros(n, bool); x[rng.choice(n, k, replace=False)] = True; x = [bool(v) for v in x]
                    yf, y0 = step(x, d, L, delta), step(x, d, L, 0)
                    lat = dict(d=d, L=L, arm=str(f), delta=delta, s=str(s), run=r, k=k, x=[int(v) for v in x],
                               yf=[int(v) for v in yf], y0=[int(v) for v in y0],
                               hamming=sum(a != b for a, b in zip(yf, y0)), yf_density=round(sum(yf) / n, 6),
                               y0_density=round(sum(y0) / n, 6))
                    lattices.append(lat)
                    tag = f"{L}^{d}|f={f}|s={s}|r{r}"
                    for code, tgt, rd in (("A", yf, delta), ("B", yf, 0), ("C", y0, delta), ("D", y0, 0)):
                        key = (d, L, rd, bits_sha(tgt))
                        t = tasks.setdefault(key, dict(d=d, L=L, rule_delta=rd, target=[int(v) for v in tgt],
                                                       target_sha=key[3], provenance=[]))
                        t["provenance"].append(f"{tag}|{code}")
    out = dict(name=name, lattices=lattices, tasks=list(tasks.values()))
    json.dump(out, open(path, "w"))
    hd = [l["hamming"] / (l["L"] ** l["d"]) for l in lattices]
    print(f"saved {len(lattices)} lattices and {len(out['tasks'])} distinct tasks (of {4 * len(lattices)}) to {path}; "
          f"Hamming share median {statistics.median(hd):.3f}, min {min(hd):.3f}, max {max(hd):.3f}; "
          f"identical targets (y_f = y_0): {sum(l['hamming'] == 0 for l in lattices)}")
    return out


class Recorder:
    """Adds clauses to the solver and keeps a copy for the proof checker."""
    def __init__(self, s, keep): self.s = s; self.keep = keep; self.cls = []
    def __iadd__(self, cls):
        for c in cls:
            self.s.add_clause(c)
            if self.keep: self.cls.append(list(c))
        return self


def drat_check(key, nvars, clauses, proof):
    """Write the exact CNF and DRAT proof, check them with drat-trim, and keep all three (gzipped CNF and proof,
    plain checker output) under f4_artifacts/. Returns (verified, detail, check_seconds)."""
    import gzip, shutil
    os.makedirs(ART, exist_ok=True)
    cnf_p, prf_p, out_p = (os.path.join(ART, key + e) for e in (".cnf", ".drat", ".check.txt"))
    with open(cnf_p, "w") as fh:
        fh.write(f"p cnf {nvars} {len(clauses)}\n")
        for c in clauses: fh.write(" ".join(map(str, c)) + " 0\n")
    with open(prf_p, "w") as fh:
        for line in proof: fh.write(line.strip() + ("\n" if line.strip().endswith("0") else " 0\n"))
    t0 = time.perf_counter()
    try:
        r = subprocess.run([DRAT, cnf_p, prf_p, "-t", str(DRAT_TIMEOUT)], capture_output=True, text=True,
                           timeout=DRAT_TIMEOUT + 60)
        out = r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        out = "drat-trim: timeout (harness limit)\n"
    dt = round(time.perf_counter() - t0, 2)
    with open(out_p, "w") as fh: fh.write(out)
    for pth in (cnf_p, prf_p):
        with open(pth, "rb") as a, gzip.open(pth + ".gz", "wb") as b: shutil.copyfileobj(a, b)
        os.remove(pth)
    ok = any(l.strip() == "s VERIFIED" for l in out.splitlines())
    verdict = [l for l in out.splitlines() if l.startswith("s ")]
    return ok, "drat-trim: " + (verdict[-1][2:] if verdict else "no verdict line")[:120], dt


def solve(task):
    """Every task, native or cross, runs with the same solver configuration: CaDiCaL 1.5.3 with DRAT proof
    recording, and the clauses kept for the checker."""
    d, L, rd = task["d"], task["L"], task["rule_delta"]; n = L ** d; q, pl = CFG[d]
    tgt = [bool(v) for v in task["target"]]
    key = f"{d}_{L}_{rd}_{task['target_sha'][:16]}"
    s = Solver(name="cadical153", with_proof=True); cnf = K.CNF(); rec = Recorder(s, True); cnf.clauses = rec
    v = [cnf.var() for _ in range(n)]
    out = F.field_compact_step(cnf, v, [False] * n, d, (L,) * d, q, pl, delta=rd); cnf.cache.clear()
    const_bad = None
    for i, (lit, want) in enumerate(zip(out, tgt)):
        if isinstance(lit, bool):
            if lit != want and const_bad is None: const_bad = i
        else:
            c = [lit if want else -lit]; s.add_clause(c); rec.cls.append(c)
    detail = ""; artifact = ""; witness = None; check_s = ""
    t0 = time.perf_counter()
    if const_bad is not None:
        status, conf = "unsat-encoding", ""; detail = f"cell {const_bad}: next state is constant {not tgt[const_bad]}"
        solve_s = 0.0
    else:
        s.conf_budget(BUDGET); res = s.solve_limited()
        solve_s = round(time.perf_counter() - t0, 2)
        c = s.accum_stats().get("conflicts"); conf = "" if c is None else int(c)
        if res:
            pos = set(x for x in s.get_model() if x > 0); pred = [x in pos for x in v]
            status = "sat-verified" if step(pred, d, L, rd) == tgt else "sat-unverified"
            witness = "".join("1" if b else "0" for b in pred)
        elif res is None:
            status = "unknown"
        else:
            ok, detail, check_s = drat_check(key, cnf.n, rec.cls, s.get_proof() or [])
            status = "unsat-validated" if ok else "unsat-unvalidated"; artifact = key
    s.delete()
    return dict(task="|".join(task["provenance"]), d=d, L=L, rule_delta=rd, target_sha=task["target_sha"],
                provenance=";".join(task["provenance"]), status=status, conflicts=conf, solve_seconds=solve_s,
                check_seconds=check_s, artifact=artifact, detail=detail), witness


def read(path):
    if not os.path.exists(path): return []
    rows = list(csv.DictReader(open(path)))
    if rows and list(rows[0].keys()) != FIELDS: raise SystemExit(f"{path}: unexpected header")
    seen = set()
    for x in rows:
        k = (x["d"], x["L"], x["rule_delta"], x["target_sha"])
        if k in seen: raise SystemExit(f"{path}: duplicate task {k}; refusing to report")
        seen.add(k)
    return rows


def run(path, inst=INST, workers=2):
    done = {(x["d"], x["L"], x["rule_delta"], x["target_sha"]) for x in read(path)}
    tasks = [t for t in json.load(open(inst))["tasks"]
             if (str(t["d"]), str(t["L"]), str(t["rule_delta"]), t["target_sha"]) not in done]
    print(f"{len(tasks)} tasks pending, {len(done)} already recorded (never rerun)", flush=True)
    import shutil
    if not (shutil.which(DRAT) or os.access(DRAT, os.X_OK)): raise SystemExit(f"drat-trim not found at {DRAT}")
    new = not os.path.exists(path)
    with open(path, "a", newline="") as fh, mp.Pool(workers) as pool:
        w = csv.DictWriter(fh, FIELDS)
        if new: w.writeheader()
        for row, witness in pool.imap_unordered(solve, tasks):
            if witness is not None:
                with open(WITNESS, "a") as wf:
                    wf.write(json.dumps(dict(d=row["d"], L=row["L"], rule_delta=row["rule_delta"],
                                             target_sha=row["target_sha"], predecessor=witness)) + "\n")
                    wf.flush(); os.fsync(wf.fileno())
            w.writerow(row); fh.flush(); os.fsync(fh.fileno())
            c = f"{row['conflicts']:,}" if row["conflicts"] != "" else "-"
            print(f"{time.strftime('%H:%M:%S')} {row['provenance'][:60]:<60} {row['status']:<18} {c} {row['detail']}", flush=True)


def report(path, inst=INST):
    rows = read(path); data = json.load(open(inst))
    res = {}
    for x in rows:
        for p in x["provenance"].split(";"): res[p] = x
    def cost(x):
        if x is None or x["conflicts"] == "" or x["status"] != "sat-verified": return None
        c = int(x["conflicts"]); return (c, c)
    print("Report 1: reachability of the cross tasks (B: y_f under T_0; C: y_0 under T_f)")
    cats = ["sat-verified", "unsat-validated", "unsat-unvalidated", "unsat-encoding", "unknown", "sat-unverified", "missing"]
    print("cell                      task  " + "  ".join(f"{c[:15]:>15}" for c in cats))
    faults = []
    for d, L in SIZES:
        for f in ARMS:
            for s in STARTS:
                for code in ("B", "C"):
                    cnt = {c: 0 for c in cats}
                    for r in range(RUNS):
                        x = res.get(f"{L}^{d}|f={f}|s={s}|r{r}|{code}")
                        cnt["missing" if x is None else x["status"]] += 1
                    print(f"{L}^{d} f={str(f):>5} s={str(s):>4}       {code}     " + "  ".join(f"{cnt[c]:>15}" for c in cats))
                for r in range(RUNS):
                    for code in ("A", "D"):
                        x = res.get(f"{L}^{d}|f={f}|s={s}|r{r}|{code}")
                        if x is None or x["status"] != "sat-verified": faults.append((f"{L}^{d}|f={f}|s={s}|r{r}|{code}", x and x["status"]))
    print("\nNative tasks not sat-verified (possible encoding or solver fault):", "none" if not faults else "")
    for p, st in faults: print(f"  {p}: {st}")
    print("\nReport 2: inversion cost of the same target, T_f against T_0, where both are sat-verified")
    print("cell                      target  pairs  T_f median      T_0 median      med. ratio   T_f cheaper / dearer / tie   sign p")
    for d, L in SIZES:
        for f in ARMS:
            for s in STARTS:
                for tname, fcode, zcode in (("y_f", "A", "B"), ("y_0", "C", "D")):
                    ps = []
                    for r in range(RUNS):
                        a = cost(res.get(f"{L}^{d}|f={f}|s={s}|r{r}|{fcode}"))
                        z = cost(res.get(f"{L}^{d}|f={f}|s={s}|r{r}|{zcode}"))
                        if a and z: ps.append((a, z))
                    if not ps:
                        print(f"{L}^{d} f={str(f):>5} s={str(s):>4}   {tname:>6}      0"); continue
                    fb = [p[0] for p in ps]; zb = [p[1] for p in ps]
                    rb = [b for b in (M.ratio_bounds(a, z) for a, z in ps) if b is not None]
                    dirs = [M.direction(a, z) for a, z in ps]
                    k = dirs.count(-1); up = dirs.count(1); tie = dirs.count(0); m = k + up
                    pv = min(1.0, 2 * sum(math.comb(m, i) for i in range(0, min(k, up) + 1)) / 2 ** m) if m else None
                    rt = M.fmt(*M.median_bounds(rb), ratio=True) if rb else "undefined"
                    print(f"{L}^{d} f={str(f):>5} s={str(s):>4}   {tname:>6}  {len(ps):>5}  {M.fmt(*M.median_bounds(fb)):>13}   "
                          f"{M.fmt(*M.median_bounds(zb)):>13}   {rt:>10}   {k} / {up} / {tie:<16}   {'n/a' if pv is None else f'{pv:.4f}'}")


def verify(inst=INST):
    """Re-verify every saved SAT witness independently of the run: step it forward under its rule and compare with
    the task's target from the instance file."""
    tasks = {(t["d"], t["L"], t["rule_delta"], t["target_sha"]): t for t in json.load(open(inst))["tasks"]}
    ok = bad = 0
    for line in open(WITNESS):
        w = json.loads(line); t = tasks[(int(w["d"]), int(w["L"]), int(w["rule_delta"]), w["target_sha"])]
        pred = [c == "1" for c in w["predecessor"]]
        if step(pred, t["d"], t["L"], t["rule_delta"]) == [bool(x) for x in t["target"]]: ok += 1
        else: bad += 1; print("FAILED:", w["d"], w["L"], w["rule_delta"], w["target_sha"][:16])
    print(f"witnesses re-verified: {ok} ok, {bad} failed")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "report"
    path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "field_recip.csv")
    if cmd == "draw": draw()
    elif cmd == "verify": verify()
    else: {"run": run, "report": report}[cmd](path)
