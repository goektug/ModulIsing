"""F3 (exploratory): field against zero field with BOTH the starting and the target density matched.

Low-activity control, frozen 23 Dec 2026 (agreed with Raymond Chang) and run after F4. Test 14, F1 and F2 are untouched.

Why: F2 matched the target density only; its field instances started at 51.6-89.1% live cells and their partners at
4.7-37.5%. The forward map (ea_field_map.py, field_map.csv) shows that field and zero field reach overlapping target
densities from the same starting density only at low starting densities (up to about 0.25-0.4 for f = -1/3 and
-2/3, about 0.5 for f = -1/6), never at the rule's own starting density. F3 therefore works at low starting densities.

Design:
  * Sizes 16^2, 32^2, 4^3, 5^3; field arms f = -2/3, -1/3, -1/6; starting densities s = 1/8, 3/16, 1/4, inside the
    overlap for every size and arm in the map.
  * Both members of a pair start with exactly k = s * n live cells (start density matched exactly), placed uniformly.
  * Field instance: seed sha256("F3|field|d|L|delta|s|r"). Zero-field partner: the same k, candidates with seed
    sha256("F3|zero|d|L|delta|s|r|c"), c = 0, 1, ..., until the target density is within TOL = 0.02 (absolute) of the
    field instance's; the first match is used; at most 500 candidates, else the pair is reported as unmatched and not
    solved. The criteria are not relaxed for unmatched pairs.
  * 5 pairs per size, arm and s: 180 pairs, 360 solver runs.
  * Attacker, budget, verification and report rules as in F2 (ea_field_matched.py): CaDiCaL 1.5.3, 2,000,000
    conflicts, every predecessor verified; censored runs as bounds; unknown counts never 0; unverified and UNSAT
    runs excluded and listed; undefined ratios omitted; sign test on established, untied pairs; reruns resume and
    duplicate slots are refused. Every predecessor found is saved to f3_witnesses.jsonl.
  * Report per size, arm and s, and pooled per arm over sizes and s. Exploratory; no verdict.
  * Caveat: this compares fields at low starting densities, not at the rule's own; matching both densities still
    does not match spatial correlations or the structure of the predecessor set.
Usage: python3 ea_field_f3.py draw | pairs | run [out.csv] | report [out.csv]
"""
import csv, hashlib, json, math, multiprocessing as mp, os, statistics, sys, time
from fractions import Fraction as Fr
import numpy as np
from pysat.solvers import Solver
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "escalation"))
import ea_core as K
import ea_field2 as F
import ea_field_matched as M          # report helpers only: cost, median_bounds, fmt, ratio_bounds, direction

CFG = {2: (1 / 8, ((0, 1),)), 3: (6 / 27, ((0, 1),))}
SIZES = [(2, 16), (2, 32), (3, 4), (3, 5)]
ARMS = [Fr(-2, 3), Fr(-1, 3), Fr(-1, 6)]
STARTS = [Fr(1, 8), Fr(3, 16), Fr(1, 4)]
RUNS = 5
TOL = 0.02
MAX_CAND = 500
BUDGET = M.BUDGET
INST = os.path.join(HERE, "f3_instances.json")
PAIRS = os.path.join(HERE, "f3_pairs.json")
WITNESS = os.path.join(HERE, "f3_witnesses.jsonl")    # per SAT: the predecessor found, for independent re-verification
FIELDS = ["d", "L", "arm", "s", "run", "kind", "delta", "start_live", "target_density", "status", "conflicts", "seconds",
          "verified"]


def seed(*parts):
    return int.from_bytes(hashlib.sha256("|".join(map(str, parts)).encode()).digest()[:8], "big")


def lattice(n, k, sd):
    rng = np.random.default_rng(sd); c = np.zeros(n, bool); c[rng.choice(n, k, replace=False)] = True
    return [bool(x) for x in c]


def step(c0, d, L, delta):
    q, pl = CFG[d]
    return F.field_drive_step(K.CNF(), c0, [False] * (L ** d), d, (L,) * d, q, pl, delta=delta)


def draw():
    inst = []
    for d, L in SIZES:
        n = L ** d; B = 2 * 3 ** (d - 1)
        for f in ARMS:
            delta = int(f * B)
            for s in STARTS:
                k = int(s * n) if (s * n).denominator == 1 else round(float(s * n))
                for r in range(RUNS):
                    c0 = lattice(n, k, seed("F3", "field", d, L, delta, s, r))
                    goal = sum(step(c0, d, L, delta)) / n; match = None
                    for c in range(MAX_CAND):
                        z0 = lattice(n, k, seed("F3", "zero", d, L, delta, s, r, c))
                        zt = sum(step(z0, d, L, 0)) / n
                        if abs(zt - goal) <= TOL + 1e-12:
                            match = dict(start=[int(x) for x in z0], candidates=c + 1, target_density=round(zt, 6)); break
                    inst.append(dict(d=d, L=L, arm=str(f), s=str(s), run=r, delta=delta, start_live=k,
                                     start=[int(x) for x in c0], target_density=round(goal, 6), match=match))
                    print(f"{L}^{d} f={str(f):>5} s={str(s):>4} r{r}: start {k}/{n}, target {goal:.3f}; "
                          + (f"matched after {match['candidates']}" if match else "UNMATCHED"), flush=True)
    json.dump(inst, open(INST, "w"))
    um = sum(x["match"] is None for x in inst)
    print(f"saved {len(inst)} pairs to {INST}; unmatched {um}")


def pairs():
    inst = json.load(open(INST)); out = []
    for x in inst:
        n = x["L"] ** x["d"]
        ft = sum(step([bool(v) for v in x["start"]], x["d"], x["L"], x["delta"])) / n
        row = dict(d=x["d"], L=x["L"], arm=x["arm"], s=x["s"], run=x["run"], delta=x["delta"],
                   field_start_live=sum(x["start"]), field_target_density=round(ft, 6), zero_start_live=None,
                   zero_target_density=None, difference=None, within_tol=None, candidates=None)
        if x["match"]:
            zt = sum(step([bool(v) for v in x["match"]["start"]], x["d"], x["L"], 0)) / n
            row.update(zero_start_live=sum(x["match"]["start"]), zero_target_density=round(zt, 6),
                       difference=round(zt - ft, 6), within_tol=abs(zt - ft) <= TOL + 1e-12,
                       candidates=x["match"]["candidates"])
        out.append(row)
    json.dump(dict(tolerance=TOL, pairs=out), open(PAIRS, "w"), indent=1)
    m = [r for r in out if r["difference"] is not None]
    print(f"saved {PAIRS}: {len(out)} pairs, {len(m)} matched, all within tolerance: {all(r['within_tol'] for r in m)}, "
          f"start counts equal: {all(r['field_start_live'] == r['zero_start_live'] for r in m)}, "
          f"max |difference| {max(abs(r['difference']) for r in m):.4f}")


def solve(job):
    d, L, arm, s, r, kind, delta, start = job
    n = L ** d; q, pl = CFG[d]; tgt = step([bool(x) for x in start], d, L, delta)
    so = Solver(name="cadical153"); cnf = K.CNF(); cnf.clauses = K.Sink(so)
    v = [cnf.var() for _ in range(n)]
    out = F.field_compact_step(cnf, v, [False] * n, d, (L,) * d, q, pl, delta=delta); cnf.cache.clear()
    bad = False
    for lit, want in zip(out, tgt):
        if isinstance(lit, bool): bad |= lit != want
        else: so.add_clause([lit if want else -lit])
    t0 = time.perf_counter()
    if bad: res = False; conf = ""
    else:
        so.conf_budget(BUDGET); res = so.solve_limited()
        c = so.accum_stats().get("conflicts"); conf = "" if c is None else int(c)
    ok = ""; witness = None
    if res:
        pos = set(x for x in so.get_model() if x > 0); pred = [x in pos for x in v]
        ok = int(step(pred, d, L, delta) == tgt); witness = "".join("1" if b else "0" for b in pred)
    so.delete()
    return dict(d=d, L=L, arm=arm, s=s, run=r, kind=kind, delta=delta, start_live=sum(start),
                target_density=round(sum(tgt) / n, 4), status="found" if res else "unsat" if res is False else "unsolved",
                conflicts=conf, seconds=round(time.perf_counter() - t0, 2), verified=ok), witness


def slot(x):
    return (int(x["d"]), int(x["L"]), str(x["arm"]), str(x["s"]), int(x["run"]), x["kind"])


def read(path):
    if not os.path.exists(path): return []
    rows = list(csv.DictReader(open(path)))
    if rows and list(rows[0].keys()) != FIELDS: raise SystemExit(f"{path}: unexpected header")
    seen = set()
    for x in rows:
        if slot(x) in seen: raise SystemExit(f"{path}: duplicate slot {slot(x)}; refusing to report")
        seen.add(slot(x))
    return rows


def run(path):
    done = {slot(x) for x in read(path)}; jobs = []
    for x in json.load(open(INST)):
        if x["match"] is None: continue
        for kind, delta, start in (("field", x["delta"], x["start"]), ("zero", 0, x["match"]["start"])):
            if (x["d"], x["L"], x["arm"], x["s"], x["run"], kind) not in done:
                jobs.append((x["d"], x["L"], x["arm"], x["s"], x["run"], kind, delta, start))
    print(f"{len(jobs)} runs pending, {len(done)} already recorded (never rerun)", flush=True)
    new = not os.path.exists(path)
    with open(path, "a", newline="") as fh, mp.Pool(2) as pool:
        w = csv.DictWriter(fh, FIELDS)
        if new: w.writeheader()
        for row, witness in pool.imap_unordered(solve, jobs):
            if witness is not None:
                with open(WITNESS, "a") as wf:
                    wf.write(json.dumps(dict(d=row["d"], L=row["L"], arm=row["arm"], s=row["s"], run=row["run"],
                                             kind=row["kind"], predecessor=witness)) + "\n")
                    wf.flush(); os.fsync(wf.fileno())
            w.writerow(row); fh.flush(); os.fsync(fh.fileno())
            c = f"{row['conflicts']:,}" if row["conflicts"] != "" else "unknown"
            print(f"{time.strftime('%H:%M:%S')} {row['L']}^{row['d']} f={row['arm']:>5} s={row['s']:>4} r{row['run']} "
                  f"{row['kind']:>5}: {row['status']} {c}, density {row['target_density']}", flush=True)


def summarise(label, pairs_):
    fb = [p[0] for p in pairs_]; zb = [p[1] for p in pairs_]
    rb = [b for b in (M.ratio_bounds(a, z) for a, z in zip(fb, zb)) if b is not None]
    dirs = [M.direction(a, z) for a, z in zip(fb, zb)]
    k = dirs.count(-1); up = dirs.count(1); tie = dirs.count(0); op = dirs.count(None); m = k + up
    pv = min(1.0, 2 * sum(math.comb(m, i) for i in range(0, min(k, up) + 1)) / 2 ** m) if m else None
    rtxt = M.fmt(*M.median_bounds(rb), ratio=True) if rb else "undefined"
    print(f"{label:<22} {len(pairs_):>5}  {M.fmt(*M.median_bounds(fb)):>13}   {M.fmt(*M.median_bounds(zb)):>13}   "
          f"{rtxt:>12}   {k} / {up} / {tie} / {op:<6}   {'n/a' if pv is None else f'{pv:.4f}'}")


def report(path):
    rows = read(path); excluded = [x for x in rows if M.cost(x) is None]
    by = {slot(x): x for x in rows}
    print("cell                   pairs  field median   zero median     med. ratio   cheaper / dearer / tie / open   sign p")
    pooled = {str(f): [] for f in ARMS}
    for d, L in SIZES:
        for f in ARMS:
            for s in STARTS:
                ps = []
                for r in range(RUNS):
                    a = by.get((d, L, str(f), str(s), r, "field")); z = by.get((d, L, str(f), str(s), r, "zero"))
                    if a and z and M.cost(a) is not None and M.cost(z) is not None:
                        ps.append((M.cost(a), M.cost(z)))
                if ps:
                    summarise(f"{L}^{d} f={f} s={s}", ps); pooled[str(f)] += ps
    print()
    for f in ARMS:
        if pooled[str(f)]: summarise(f"pooled f={f}", pooled[str(f)])
    print("\nExcluded from comparisons (reported separately):" if excluded else "\nExcluded from comparisons: none")
    for x in excluded:
        why = ("unexpected UNSAT: the target has a known predecessor, so check the encoding" if x["status"] == "unsat"
               else "unknown conflict count" if x["conflicts"] == ""
               else "unverified solution" if x["status"] == "found" else "unknown status")
        print(f"  {x['L']}^{x['d']} f={x['arm']} s={x['s']} r{x['run']} {x['kind']}: {x['status']}; {why}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "report"
    path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "field_f3.csv")
    if cmd == "draw": draw()
    elif cmd == "pairs": pairs()
    else: {"run": run, "report": report}[cmd](path)
