"""External field, step 2 (exploratory): a zero-field baseline matched to the field arms' target density.

Fixed 23 Dec 2026 before any solver run of this step, with the report rules agreed with Raymond Chang. Test 14 and the pilot (ea_field_pilot.py) are untouched.

Question: is a field arm easier than zero field at the same target density?

Feasibility (calibration, no solver, separate seeds): at zero field the mean target density observed over starting
densities 0.02 to 0.98 stays below about 0.54 (16^2, 32^2) and 0.62 (4^3, 5^3); single pilot instances reached 0.7031
(4^3) and 0.6800 (5^3). These are observed ranges, not proven bounds. The positive field arms of the pilot reached
0.66 to 0.97, beyond what zero field reaches in practice, so F2 covers the negative arms only (f = -1/6, -1/3, -2/3)
and reports the positive arms as unmatched.

Design:
  * Field arms: fresh instances, not the pilot's. For each size and negative f, 5 instances drawn as in the pilot
    (starting density p of the rule), seed 20261224 + 1000 d + 10 L + 100 * arm + r.
  * Matched zero-field partner for each field instance: start density chosen on the rising branch of the calibration
    (p <= 0.5) to give that instance's target density; candidates drawn with seeds 30000000 + ... until the target
    density is within TOL = 0.02 (absolute) of the field instance's, at most 500 candidates; the first that matches
    is used. An instance with no match within 500 candidates is reported as unmatched and not solved.
  * Attacker, budget and verification as in the pilot: CaDiCaL 1.5.3, 2,000,000 conflicts, every predecessor checked.
  * Costs: a verified solution is exact; a run at the budget is a lower bound (>= its count); a missing count is
    unknown, never 0. Unverified solutions and UNSAT results (unexpected: every target has a known predecessor) are
    excluded from the comparisons and listed separately.
  * Medians: computed with censored runs at their bound and at infinity; exact only if both agree, otherwise shown
    as a lower bound or an interval. Paired ratio field / zero field the same way; a ratio with a zero denominator
    is undefined and omitted.
  * Sign test, two-sided: only pairs whose direction is established (exact against exact, or a bound that settles it)
    and not tied. With 5 pairs per arm even 5 of 5 gives p = 0.0625: exploratory, no verdict.
  * Reruns resume: a slot already in the CSV is never run again, and the report refuses a CSV with duplicate slots.
  * Pairs file: python3 ea_field_matched.py pairs writes matched_pairs.json with the calibration curves and, per pair,
    both target densities and their difference, so the 0.02 tolerance can be checked independently.
  * Caveat: matching density does not match spatial correlations or the structure of the predecessor set.
Usage: python3 ea_field_matched.py draw | pairs | run [out.csv] | report [out.csv]
"""
import csv, json, math, multiprocessing as mp, os, statistics, sys, time
from fractions import Fraction as Fr
import numpy as np
from pysat.solvers import Solver
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "escalation"))
import ea_core as K
import ea_field2 as F

CFG = {2: (1 / 8, ((0, 1),)), 3: (6 / 27, ((0, 1),))}
SIZES = [(2, 16), (2, 32), (3, 4), (3, 5)]
ARMS = [Fr(-2, 3), Fr(-1, 3), Fr(-1, 6)]
RUNS = 5
TOL = 0.02
MAX_CAND = 500
BUDGET = 2_000_000
INST = os.path.join(HERE, "matched_instances.json")
FIELDS = ["d", "L", "arm", "run", "kind", "delta", "start_p", "target_density", "status", "conflicts", "seconds", "verified"]


def step(c0, d, L, delta):
    q, pl = CFG[d]
    return F.field_drive_step(K.CNF(), c0, [False] * (L ** d), d, (L,) * d, q, pl, delta=delta)


def rule_p(d):
    q = CFG[d][0]; return (1 + math.sqrt(1 - 4 * q)) / 2


def calibrate(d, L):
    """Mean zero-field target density for start densities 0.01..0.50 (rising branch), separate seeds."""
    n = L ** d; rng = np.random.default_rng(424242 + 10 * d + L); grid = np.linspace(0.01, 0.50, 50); out = []
    for p in grid:
        out.append(np.mean([sum(step([bool(v) for v in rng.random(n) < p], d, L, 0)) / n for _ in range(6)]))
    return grid, np.maximum.accumulate(np.array(out))


def draw():
    inst = []
    for d, L in SIZES:
        n = L ** d; B = 2 * 3 ** (d - 1); grid, dens = calibrate(d, L)
        for a, f in enumerate(ARMS):
            delta = int(f * B)
            for r in range(RUNS):
                rng = np.random.default_rng(20261224 + 1000 * d + 10 * L + 100 * a + r)
                c0 = [bool(v) for v in rng.random(n) < rule_p(d)]
                t = step(c0, d, L, delta); goal = sum(t) / n
                p0 = float(np.interp(goal, dens, grid))
                match = None
                for k in range(MAX_CAND):
                    rr = np.random.default_rng(30000000 + 100000 * d + 1000 * L + 100 * a + 10 * r + k * 7919)
                    z0 = [bool(v) for v in rr.random(n) < p0]
                    zt = step(z0, d, L, 0)
                    if abs(sum(zt) / n - goal) <= TOL:
                        match = dict(start=[int(x) for x in z0], start_p=round(p0, 4), candidates=k + 1); break
                inst.append(dict(d=d, L=L, arm=str(f), run=r, delta=delta, start=[int(x) for x in c0],
                                 target_density=round(goal, 4), match=match))
                m = f"matched after {match['candidates']} (p = {match['start_p']})" if match else "UNMATCHED"
                print(f"{L}^{d} f={str(f):>5} r{r}: target density {goal:.3f}; {m}", flush=True)
    json.dump(inst, open(INST, "w"))
    print(f"saved {len(inst)} field instances to {INST}")


PAIRS = os.path.join(HERE, "matched_pairs.json")
INF = float("inf")


def pairs():
    """Calibration curves and, for every pair, both target densities and their difference (no solver)."""
    inst = json.load(open(INST)); cal = {}
    for d, L in SIZES:
        grid, dens = calibrate(d, L)
        cal[f"{L}^{d}"] = dict(start_p=[round(float(x), 4) for x in grid], mean_target_density=[round(float(x), 4) for x in dens])
    out = []
    for x in inst:
        d, L = x["d"], x["L"]; n = L ** d
        ft = sum(step([bool(v) for v in x["start"]], d, L, x["delta"])) / n
        row = dict(d=d, L=L, arm=x["arm"], run=x["run"], delta=x["delta"], field_target_density=round(ft, 6),
                   zero_start_p=None, zero_target_density=None, difference=None, within_tol=None, candidates=None)
        if x["match"]:
            zt = sum(step([bool(v) for v in x["match"]["start"]], d, L, 0)) / n
            row.update(zero_start_p=x["match"]["start_p"], zero_target_density=round(zt, 6),
                       difference=round(zt - ft, 6), within_tol=abs(zt - ft) <= TOL + 1e-12, candidates=x["match"]["candidates"])
        out.append(row)
    json.dump(dict(tolerance=TOL, calibration=cal, pairs=out), open(PAIRS, "w"), indent=1)
    ok = sum(r["within_tol"] is True for r in out)
    print(f"saved {PAIRS}: {len(out)} pairs, {ok} within tolerance, max |difference| "
          f"{max(abs(r['difference']) for r in out if r['difference'] is not None):.4f}")


def solve(job):
    d, L, arm, r, kind, delta, start, p = job
    n = L ** d; q, pl = CFG[d]; tgt = step([bool(x) for x in start], d, L, delta)
    s = Solver(name="cadical153"); cnf = K.CNF(); cnf.clauses = K.Sink(s)
    v = [cnf.var() for _ in range(n)]
    out = F.field_compact_step(cnf, v, [False] * n, d, (L,) * d, q, pl, delta=delta); cnf.cache.clear()
    bad = False
    for lit, want in zip(out, tgt):
        if isinstance(lit, bool):
            bad |= lit != want
        else:
            s.add_clause([lit if want else -lit])
    t0 = time.perf_counter()
    if bad:
        res = False; conf = ""                                   # contradiction before solving: no count exists
    else:
        s.conf_budget(BUDGET); res = s.solve_limited()
        c = s.accum_stats().get("conflicts"); conf = "" if c is None else int(c)
    ok = ""
    if res:
        pos = set(x for x in s.get_model() if x > 0); ok = int(step([x in pos for x in v], d, L, delta) == tgt)
    s.delete()
    return dict(d=d, L=L, arm=arm, run=r, kind=kind, delta=delta, start_p=p, target_density=round(sum(tgt) / n, 4),
                status="found" if res else "unsat" if res is False else "unsolved", conflicts=conf,
                seconds=round(time.perf_counter() - t0, 2), verified=ok)


def slot(x):
    return (int(x["d"]), int(x["L"]), str(x["arm"]), int(x["run"]), x["kind"])


def read(path):
    if not os.path.exists(path): return []
    rows = list(csv.DictReader(open(path)))
    if rows and list(rows[0].keys()) != FIELDS: raise SystemExit(f"{path}: unexpected header")
    seen = set()
    for x in rows:
        k = slot(x)
        if k in seen: raise SystemExit(f"{path}: duplicate slot {k}; refusing to report")
        seen.add(k)
    return rows


def run(path):
    done = {slot(x) for x in read(path)}
    inst = json.load(open(INST)); jobs = []
    for x in inst:
        if x["match"] is None: continue
        for kind, delta, start, p in (("field", x["delta"], x["start"], round(rule_p(x["d"]), 4)),
                                      ("zero", 0, x["match"]["start"], x["match"]["start_p"])):
            if (x["d"], x["L"], x["arm"], x["run"], kind) not in done:
                jobs.append((x["d"], x["L"], x["arm"], x["run"], kind, delta, start, p))
    print(f"{len(jobs)} runs pending, {len(done)} already recorded (never rerun)", flush=True)
    new = not os.path.exists(path)
    with open(path, "a", newline="") as fh, mp.Pool(2) as pool:
        w = csv.DictWriter(fh, FIELDS)
        if new: w.writeheader()
        for row in pool.imap_unordered(solve, jobs):
            w.writerow(row); fh.flush(); os.fsync(fh.fileno())
            c = f"{row['conflicts']:,}" if row["conflicts"] != "" else "unknown"
            print(f"{time.strftime('%H:%M:%S')} {row['L']}^{row['d']} f={row['arm']:>5} r{row['run']} {row['kind']:>5}: "
                  f"{row['status']} {c}, density {row['target_density']}", flush=True)


def cost(x):
    """(lo, hi) bounds on the solving cost, or None if the run cannot enter a comparison.
    found + verified: exact; unsolved at the budget: >= its count; unsat, unverified or unknown count: excluded."""
    if x["conflicts"] == "": return None
    c = int(x["conflicts"])
    if x["status"] == "found" and x["verified"] == "1": return (c, c)
    if x["status"] == "unsolved": return (c, INF)
    return None


def median_bounds(bs):
    lo = statistics.median(b[0] for b in bs); hi = statistics.median(b[1] for b in bs)
    return lo, hi


def fmt(lo, hi, ratio=False):
    f = (lambda v: f"{v:.3f}") if ratio else (lambda v: f"{v:,.0f}")
    if lo == hi: return f(lo)
    if hi == INF: return ">= " + f(lo)
    return f"{f(lo)} to {f(hi)}"


def ratio_bounds(fb, zb):
    """Bounds on field/zero; None where undefined (a zero denominator)."""
    if zb[0] == 0: return None
    lo = fb[0] / zb[1] if zb[1] != INF else 0.0
    hi = fb[1] / zb[0]
    return lo, hi


def direction(fb, zb):
    """-1 field cheaper, +1 field dearer, 0 tie, None not established (overlapping bounds)."""
    if fb[1] < zb[0]: return -1
    if fb[0] > zb[1]: return 1
    if fb == zb and fb[0] == fb[1]: return 0
    return None


def report(path):
    rows = read(path); excluded = []
    print("size  f      pairs  field median     zero-field median   median ratio field/zero   field cheaper / dearer / tie / open   sign test p")
    for d, L in SIZES:
        for f in ARMS:
            rs = [x for x in rows if int(x["d"]) == d and int(x["L"]) == L and x["arm"] == str(f)]
            if not rs: continue
            byk = {k: {int(x["run"]): x for x in rs if x["kind"] == k} for k in ("field", "zero")}
            for x in rs:
                if cost(x) is None: excluded.append(x)
            usable = [r for r in sorted(set(byk["field"]) & set(byk["zero"]))
                      if cost(byk["field"][r]) is not None and cost(byk["zero"][r]) is not None]
            if not usable:
                print(f"{L}^{d:<3} {str(f):>5}  0 usable pairs"); continue
            fb = [cost(byk["field"][r]) for r in usable]; zb = [cost(byk["zero"][r]) for r in usable]
            rb = [b for b in (ratio_bounds(a, z) for a, z in zip(fb, zb)) if b is not None]
            dirs = [direction(a, z) for a, z in zip(fb, zb)]
            k = dirs.count(-1); up = dirs.count(1); tie = dirs.count(0); open_ = dirs.count(None); m = k + up
            pv = min(1.0, 2 * sum(math.comb(m, i) for i in range(0, min(k, up) + 1)) / 2 ** m) if m else None
            rtxt = fmt(*median_bounds(rb), ratio=True) if rb else "undefined"
            print(f"{L}^{d:<3} {str(f):>5}  {len(usable):>5}  {fmt(*median_bounds(fb)):>13}   {fmt(*median_bounds(zb)):>17}   "
                  f"{rtxt:>23}   {k} / {up} / {tie} / {open_:<24}   {'n/a' if pv is None else f'{pv:.4f}'}")
    print("\nExcluded from comparisons (reported separately):" if excluded else "\nExcluded from comparisons: none")
    for x in excluded:
        why = ("unexpected UNSAT: the target has a known predecessor, so check the encoding" if x["status"] == "unsat"
               else "unknown conflict count" if x["conflicts"] == ""
               else "unverified solution" if x["status"] == "found" else "unknown status")
        print(f"  {x['L']}^{x['d']} f={x['arm']} r{x['run']} {x['kind']}: {x['status']}, conflicts "
              f"{x['conflicts'] or 'unknown'}; {why}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "report"
    path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "field_matched.csv")
    if cmd == "draw": draw()
    elif cmd == "pairs": pairs()
    else: {"run": run, "report": report}[cmd](path)
