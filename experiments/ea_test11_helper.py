"""Helper for pre-registered test 11: more workers on the remaining runs, without interrupting the running test.

Added on 13 Dec 2026, while test 11 was running with 3 workers, so that the remaining (largest) runs finish sooner.
It changes nothing in ea_test11.py: same instances (instances.json), same solvers, same budget, same encoding,
same verification, same report and verdict rules. The verdict counts conflicts, not seconds, so how many runs share
the machine cannot change it.

How the two processes share the work:
  * the main test (ea_test11.py run) goes through its fixed list from the smallest sizes up, as before;
  * this helper takes runs from the other end of the same list, largest first, and never one that the main test
    has finished or is running (the main test's running jobs are always its first WORKERS unfinished jobs, because
    it hands them out in order);
  * the helper writes its rows to results_helper.csv, never to results.csv, so the main test's file is untouched.
When every run is finished in one of the two files, the helper says so. Stop the main test then (Ctrl-C; anything it
is still running is by then a repeat of a run the helper finished), and run `merge`: it appends the helper's rows to
results.csv, keeps the main test's row wherever both exist, and reports any pair that differs.

Usage (from the repository root, in the same folder as the running test):
  python3 experiments/ea_test11_helper.py check      # re-solve two finished 4x4x4 runs: are the solvers repeatable?
  T11H_WORKERS=3 python3 experiments/ea_test11_helper.py run
  python3 experiments/ea_test11_helper.py status     # who has done what
  python3 experiments/ea_test11_helper.py merge      # only after the main test has been stopped; then the report
"""
import concurrent.futures as cf, csv, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import ea_test11 as T

H_WORKERS = int(os.environ.get("T11H_WORKERS", 3))
MAIN = os.path.join(T.OUT, "results.csv")
HELP = os.path.join(T.OUT, "results_helper.csv")
POLL = 60                                                   # seconds between looks at the main test's progress


def order(inst):
    """The main test's job list, in its own order (ea_test11.run)."""
    return [(s, T.name(L), r, L, inst[f"{T.name(L)}-{r}"]["target"]) for L in T.SIDES for r in range(T.RUNS) for s in T.SOLVERS]


def keys(path):
    return {(x["solver"], x["L"], int(x["run"])) for x in T.rows(path)}


def solve(job):
    s, nm, r, L, target = job
    status, conf, sec, ok = T.solve_one(s, L, target, T.BUDGET)
    return dict(solver=s, L=nm, run=r, status=status, conflicts=conf, seconds=round(sec, 1), verified=ok,
                clock=time.strftime("%Y-%m-%d %H:%M:%S"))


def append(path, row):
    new = not os.path.exists(path)
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT)
    if new:
        os.write(fd, (",".join(T.FIELDS) + "\n").encode())
    os.write(fd, (",".join(str(row[f]) for f in T.FIELDS) + "\n").encode()); os.close(fd)


def instances():
    import json
    return json.load(open(os.path.join(T.OUT, "instances.json")))["instances"]


def pick(jobs, mine):
    """The largest run that nobody has finished, the main test is not running, and the helper is not running."""
    main_done, help_done = keys(MAIN), keys(HELP)
    unfinished_main = [j for j in jobs if j[:3] not in main_done]
    main_busy = {j[:3] for j in unfinished_main[:T.WORKERS]}
    for j in reversed(jobs):
        k = j[:3]
        if k not in main_done and k not in help_done and k not in main_busy and k not in mine:
            return j
    return None


def run():
    jobs = order(instances()); mine = {}
    print(f"helper: {H_WORKERS} workers beside the main test's {T.WORKERS}; rows go to {HELP}", flush=True)
    with cf.ProcessPoolExecutor(H_WORKERS) as ex:
        while True:
            while len(mine) < H_WORKERS:
                j = pick(jobs, {f for f in mine.values()})
                if j is None:
                    break
                mine[ex.submit(solve, j)] = j[:3]
                print(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  helper starts {j[0]} {j[1]} run {j[2]}", flush=True)
            if not mine:
                break
            done, _ = cf.wait(list(mine), timeout=POLL, return_when=cf.FIRST_COMPLETED)
            for f in done:
                row = f.result(); mine.pop(f); append(HELP, row)
                print(f"{row['clock']}  helper: {row['solver']} {row['L']} run {row['run']}: {row['status']} at "
                      f"{int(row['conflicts']):,} conflicts ({row['seconds']:.0f} s)", flush=True)
    left = [j for j in jobs if j[:3] not in keys(MAIN) | keys(HELP)]
    print(f"helper finished. Runs not yet in either file: {len(left)} (the main test is running them).", flush=True)
    while left:
        time.sleep(POLL)
        left = [j for j in jobs if j[:3] not in keys(MAIN) | keys(HELP)]
    print("ALL RUNS FINISHED. Stop the main test now (Ctrl-C in its window), then: "
          "python3 experiments/ea_test11_helper.py merge", flush=True)


def status():
    jobs = order(instances()); m, h = keys(MAIN), keys(HELP)
    for L in T.SIDES:
        nm = T.name(L); js = [j[:3] for j in jobs if j[1] == nm]
        print(f"  {nm}: main {sum(k in m for k in js):>2}, helper {sum(k in h for k in js):>2}, "
              f"left {sum(k not in m and k not in h for k in js):>2} of {len(js)}")


def check():
    """Re-solve the first finished 4x4x4 run of each solver and compare with results.csv."""
    inst = instances(); m = {(x["solver"], x["L"], int(x["run"])): x for x in T.rows(MAIN)}
    for s in T.SOLVERS:
        k = (s, "4x4x4", 0)
        if k not in m:
            print(f"  {s}: no finished 4x4x4 run 0 to compare"); continue
        row = solve((s, "4x4x4", 0, (4, 4, 4), inst["4x4x4-0"]["target"]))
        same = row["status"] == m[k]["status"] and int(row["conflicts"]) == int(m[k]["conflicts"])
        print(f"  {s} 4x4x4 run 0: {row['status']} {int(row['conflicts']):,} now, "
              f"{m[k]['status']} {int(m[k]['conflicts']):,} in results.csv -> {'identical' if same else 'DIFFERENT'}")


def merge():
    main = {(x["solver"], x["L"], int(x["run"])): x for x in T.rows(MAIN)}
    added = same = differ = 0
    for x in T.rows(HELP):
        k = (x["solver"], x["L"], int(x["run"]))
        if k in main:
            if (x["status"], x["conflicts"]) == (main[k]["status"], main[k]["conflicts"]):
                same += 1
            else:
                differ += 1; print(f"  repeat differs: {k}: main {main[k]['status']} {main[k]['conflicts']}, "
                                   f"helper {x['status']} {x['conflicts']} (main test's row kept)")
            continue
        append(MAIN, {f: x[f] for f in T.FIELDS}); main[k] = x; added += 1
    print(f"merge: {added} helper rows added to results.csv; {same} repeats identical, {differ} differing (main kept)")
    T.report()


if __name__ == "__main__":
    {"run": run, "status": status, "check": check, "merge": merge}[sys.argv[1]]()
