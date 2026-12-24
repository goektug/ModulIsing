"""
Test 15: open axes at fixed volume in 4D.
DRAFT for checking before the freeze (protocol: ea_test15_protocol.md). Nothing has been drawn or run.
Revised for review points T15-S01 to T15-S07, T15-R01 to T15-R05 and T15-R3-A to T15-R3-C.

Built from the frozen Test 14 script (experiments/ea_test14.py, sha256
d4eb2befcca7068be3bdb5f7c5b4c314f6c9a95555f4f72bb96bd516e6473546). The rule, encoding, verification, solvers,
budget, random source and thresholding, CSV columns, row checks, STOP handling and crash recovery are Test 14's.
What is new: the two comparisons, one solver set per stage, the fresh-instance check, the shape measurements,
Stage 2's wait for Stage 1, the registered decision rule in `report`, and the safeguards below.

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

Order of the formal steps, from the repository root (each refuses if the step before it is missing):
    1. commit the frozen script, protocol and smoke script            (the freeze commit)
    2. python3 experiments/ea_test15.py freeze                          writes experiments/ea_test15_manifest.json
       then commit the manifest
    3. python3 experiments/ea_test15.py draw                            writes experiments/ea_test15/instances.json,
       then commit instances.json, instances.sha256 and the record        instances.sha256 and the pre-run record
                                                                          experiments/ea_test15_prerun.json
    4. python3 experiments/ea_test15.py run 216                         Stage 1
    5. python3 experiments/ea_test15.py run 288                         Stage 2; only after Stage 1 has finished
    6. python3 experiments/ea_test15.py report                          at any time; also on a copy, with T15_OUT
`draw` and `run` check that the frozen files (this script, the protocol, the smoke script, ea_core.py, jitter.py and
securemem.py, which jitter.py imports) and the manifest are committed and unchanged, that the modules in use are those
repository copies, and that the Python, NumPy and python-sat versions are the manifest's; `run` also checks that instances.json, instances.sha256 and the pre-run
record are committed, unchanged and agree with each other and the manifest. `run` and `report` verify the instances
before anything else (T15-S01). The pre-run record binds the manifest's sha256 to the instances' sha256 (T15-R04).

Safeguards:
  Instances (T15-S01): before every run, resume and report, instances.json must match instances.sha256, hold exactly
      the registered stages, replicates, shapes and setting (solvers, budget, smoke flag), every start and target must
      have the right length and its recorded sha256, every target must equal drive_step of its start, and every start
      must be distinct and absent from Test 14. Any mismatch stops the program.
  Untrusted rows (T15-S02): a row that fails its checks withholds its stage's verdict; a row that cannot be assigned
      to a stage withholds the whole report.
  One process at a time (T15-S03): `draw` and `run` hold an exclusive lock on <output>/run.lock, and every solver
      worker holds a shared lock on <output>/workers.lock. The operating system releases a lock when its process ends,
      so a lock left by a crash is never mistaken for a live one, and a live run (or a worker left behind by a killed
      parent) is never mistaken for a crash. Recovery: if `run` says another process holds run.lock, that process is
      alive; let it finish or stop it with STOP. If it says workers are still alive, end those processes (they cannot
      record results; their runs are recorded as interrupted on the next `run`). Nothing else needs clearing.
      Stage 2 refuses to start while Stage 1 has an unresolved fault (see Dispositions).
  Smoke isolation (T15-S04, T15-R03): T15_SMOKE must be unset, 0 or 1. A smoke test needs its own T15_OUT, apart from
      the formal folder; a formal `draw` or `run` uses only experiments/ea_test15 and exactly 8 workers; instances
      record their smoke flag and the other mode refuses them. Budget, replicates, solvers, workers and smoke flag are
      fixed at a stage's first `run` and every resume must match them. A stage's start record (started_<stage>.json,
      written atomically) is made only when the stage has left no trace yet: if rows, markers or fault evidence of the
      stage exist without it, `run` refuses rather than open a new 120-hour window.
  Fault evidence (T15-S06, T15-R02): an UNSAT result or a failed verification writes <output>/faults/<run>.json with
      the start, target, returned predecessor, its forward image, the solver, its status, conflicts and versions, and
      the commits, before the parent records the row. If the parent dies in between, the next `run` records the slot
      with the fault status from that file, never as an ordinary interruption. Every fault file, every fault row and
      every left-over partial fault file counts as a fault of its stage, whatever results.csv says, until disposed of.
  Dispositions (T15-R01): a stage with faults or untrusted rows gives a verdict, and Stage 2 starts after Stage 1,
      only once <output>/investigation_<stage>.json identifies every one of them by the id and the two hashes that
      `report` prints (the canonical sha256 of the slot's CSV rows and the sha256 of its evidence file, each null
      where it does not exist, so that a change to either invalidates the disposition; every copy of a duplicated
      row counts, so adding or removing one invalidates it too; T15-R3-A), with a finding and
      a conclusion for each, and names a non-empty write-up whose sha256 it records. If
      every conclusion is confined_to_run, the faulty pairs count as unresolved, as registered. If any is shared_fault
      (the encoding, the verifier or the script), the stage gives no verdict and Stage 2 never starts. In a formal run
      the disposition and its write-up must be committed.
  One exclusion set (T15-R3-B): every run with a fault row, complete or partial evidence or an untrusted row is left
      out of verified counts, geometry medians, paired ratios, the sign test and the sensitivity analysis alike. A
      confined_to_run disposition lets the analysis go on without those runs; it never brings them back.
  Official and diagnostic reports (T15-R04): `report` issues verdicts only as an OFFICIAL REPORT: formal mode, the
      formal folder, the manifest matching the files and versions in use, the pre-run record matching the manifest and
      the instances, and all of these (and any disposition) committed and unchanged. Otherwise it prints an UNVERIFIED
      DIAGNOSTIC REPORT, says why, and gives readings, not verdicts.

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
    T15_WORKERS=8             # formal runs: exactly 8; smoke tests: any number from 1 to 999
    T15_OUT=/path/to/output   # smoke tests and `report` on a copy only
    T15_SMOKE=1               # the real shapes with a tiny budget and two replicates; NOT experimental data
    T15_SMOKE_BUDGET=20000    # smoke tests only

Stopping runs early without losing their counts:
    touch <output folder>/STOP
As in Test 14: every running Glucose run is interrupted within about 10 s and recorded as "stopped" with the count
it reached; a running CaDiCaL run cannot be interrupted through python-sat and continues to its end; no new run starts
while STOP exists. Do not kill the processes instead: a killed solver never reports its conflict count.

Fixed setting inherited from Tests 13 and 14:
  4D, K4 = 4/27, dense root p = 0.8191423692521127 (16 jitter bits per cell, live iff the 16-bit value < p * 65536,
  which accepts 53,684 of the 65,536 values: 0.81915283203125), x-y and z-w drive planes, one forward step, periodic
  boundaries, compact_step encoding, drive_step verification, zero field, CaDiCaL 1.5.3 and Glucose 4,
  100,000,000 conflicts per solver run.
"""

import csv
import fcntl
import hashlib
import re
import json
import math
import multiprocessing as mp
import os
import platform
import socket
import statistics
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "escalation"))
sys.path.insert(0, ROOT)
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
SOLVER_NAMES = {"cadical153": "CaDiCaL 1.5.3 (python-sat)", "glucose4": "Glucose 4 (python-sat)"}
BUDGET = 100_000_000
DEADLINE_H = 120
ALPHA = 0.05


def _env_exit(msg):
    sys.exit(f"ea_test15: {msg}")


# T15-S04: the mode is parsed explicitly; anything but unset, 0 or 1 is refused.
_smoke = os.environ.get("T15_SMOKE", "0")
if _smoke not in ("0", "1"):
    _env_exit(f"T15_SMOKE must be unset, 0 or 1, not {_smoke!r}")
SMOKE = _smoke == "1"
_workers = os.environ.get("T15_WORKERS", "8")
if not re.fullmatch(r"[1-9][0-9]{0,2}", _workers):
    _env_exit(f"T15_WORKERS must be a whole number from 1 to 999, not {_workers!r}")
WORKERS = int(_workers)
FORMAL_OUT = os.path.join(HERE, "ea_test15")
OUT = os.path.abspath(os.environ.get("T15_OUT", FORMAL_OUT))
MANIFEST = os.path.join(HERE, "ea_test15_manifest.json")
PRERUN = os.path.join(HERE, "ea_test15_prerun.json")
FORMAL_WORKERS = 8
CONCLUSIONS = ("confined_to_run", "shared_fault")

# The frozen Test 14 instances, against which every Test 15 starting state is checked.
T14_INSTANCES = os.path.join(HERE, "ea_test14", "instances.json")
T14_SHA256 = "4b2c957cfed628979cf73f542de9ad67521057ebde822f4735a8e2345b362269"

# Files whose sha256 the freeze manifest records, relative to the repository root.
FROZEN = ["experiments/ea_test15.py", "experiments/ea_test15_protocol.md", "experiments/ea_test15_smoke.sh",
          "experiments/escalation/ea_core.py", "jitter.py", "securemem.py"]   # jitter.py imports securemem.py

if SMOKE:
    # Smoke test only: the real shapes, a tiny budget and two replicates per stage.
    RUNS = {"216": 2, "288": 2}
    _b = os.environ.get("T15_SMOKE_BUDGET", "20000")
    if not re.fullmatch(r"[1-9][0-9]{0,9}", _b):
        _env_exit(f"T15_SMOKE_BUDGET must be a whole number, not {_b!r}")
    BUDGET = int(_b)
    DEADLINE_H = 1
elif "T15_SMOKE_BUDGET" in os.environ:
    _env_exit("T15_SMOKE_BUDGET is for smoke tests only; the formal budget is fixed")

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


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(s):
    return hashlib.sha256(s.encode()).hexdigest()


def bits(v):
    return "".join("1" if x else "0" for x in v)


def write_json_atomic(path, obj):
    """Write a JSON file so that a crash leaves either the old file or the whole new one, never a part."""
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


# ---------------------------------------------------------------------------------------------------------------
# Output folder, mode and lock (T15-S03, T15-S04)

def _inside(a, b):
    """True if path a is b or lies inside b."""
    a, b = os.path.realpath(a), os.path.realpath(b)
    return a == b or a.startswith(b.rstrip(os.sep) + os.sep)


def check_out(command):
    """Smoke tests use their own folder, never the formal one; formal draw and run use only the formal folder."""
    if SMOKE:
        if "T15_OUT" not in os.environ:
            _env_exit("a smoke test needs its own T15_OUT")
        if _inside(OUT, FORMAL_OUT) or _inside(FORMAL_OUT, OUT):
            _env_exit(f"T15_OUT {OUT} overlaps the formal folder {FORMAL_OUT}; smoke tests stay apart from it")
    elif command in ("draw", "run") and os.path.realpath(OUT) != os.path.realpath(FORMAL_OUT):
        _env_exit(f"a formal {command} uses only {FORMAL_OUT}; T15_OUT is for smoke tests and for report")


_LOCK_FD = None
_WORKER_LOCK = None


def take_lock(command):
    """Exclusive lock on run.lock for this process; then make sure no solver worker of an earlier run is alive.
    flock locks belong to open files, so the system releases them when a process ends, however it ends."""
    global _LOCK_FD
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "run.lock")
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (BlockingIOError, PermissionError):
        owner = open(path).read().strip() or "owner not recorded"
        os.close(fd)
        sys.exit(f"another Test 15 process holds {path} ({owner}). It is alive: let it finish, or touch STOP. "
                 f"Nothing was done.")
    wpath = os.path.join(OUT, "workers.lock")
    wfd = os.open(wpath, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(wfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (BlockingIOError, PermissionError):
        os.close(wfd)
        os.close(fd)
        sys.exit(f"solver worker processes of an earlier run still hold {wpath}: their parent has ended, so they "
                 f"cannot record results. End them (for example: pgrep -fl ea_test15), then run again; their runs "
                 f"are then recorded as interrupted. Nothing was done.")
    fcntl.flock(wfd, fcntl.LOCK_UN)
    os.close(wfd)
    previous = os.pread(fd, 4096, 0).decode(errors="replace").strip()
    if previous:
        print(f"run.lock: last written by an earlier process ({previous}); that process has ended", flush=True)
    os.ftruncate(fd, 0)
    os.pwrite(fd, f"pid {os.getpid()} on {socket.gethostname()}, '{command}', since "
                  f"{time.strftime('%Y-%m-%d %H:%M:%S')}\n".encode(), 0)
    os.fsync(fd)
    _LOCK_FD = fd


def _worker_init(wpath):
    """Runs once in every solver worker: a shared lock held for the worker's whole life."""
    global _WORKER_LOCK
    _WORKER_LOCK = os.open(wpath, os.O_RDWR | os.O_CREAT, 0o644)
    fcntl.flock(_WORKER_LOCK, fcntl.LOCK_SH)


# ---------------------------------------------------------------------------------------------------------------
# Freeze manifest and provenance (T15-S07)

def git(*args):
    try:
        r = subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)
    return r.returncode, r.stdout.strip()


def uncommitted(paths):
    """None if every path is committed and unchanged; otherwise why not."""
    for p in paths:
        rc, _ = git("ls-files", "--error-unmatch", "--", p)
        if rc:
            return f"{p} is not committed"
    rc, out = git("status", "--porcelain", "--", *paths)
    if rc:
        return "git status failed"
    if out:
        return "these files differ from the last commit: " + "; ".join(out.splitlines())
    return None


def require_committed(paths, what):
    why = uncommitted(paths)
    if why:
        sys.exit(f"{why}; {what} needs them committed and unchanged. Nothing was done.")


def versions():
    import pysat
    return {"python": platform.python_version(), "numpy": np.__version__, "python-sat": pysat.__version__}


def file_hashes():
    return {p: sha256_file(os.path.join(ROOT, p)) for p in FROZEN}


def import_problems():
    """T15-R3-C: the modules in use must be the pinned repository copies, not others found on the path."""
    import jitter
    import securemem
    want = {"ea_core": os.path.join(HERE, "escalation", "ea_core.py"), "jitter": os.path.join(ROOT, "jitter.py"),
            "securemem": os.path.join(ROOT, "securemem.py")}
    out = []
    for mod, path in want.items():
        f = getattr(sys.modules.get(mod), "__file__", None)
        if f is None or os.path.realpath(f) != os.path.realpath(path):
            out.append(f"{mod} is imported from {f}, not from {os.path.relpath(path, ROOT)}")
    return out


def freeze():
    if SMOKE:
        sys.exit("freeze is never run in smoke mode")
    if os.path.exists(MANIFEST):
        sys.exit(f"{MANIFEST} already exists; the freeze is recorded once")
    require_committed(FROZEN, "the freeze")
    why = import_problems()
    if why:
        sys.exit("; ".join(why) + "; nothing was done")
    rc, head = git("rev-parse", "HEAD")
    if rc:
        sys.exit("git rev-parse HEAD failed; nothing was done")
    import pysat
    manifest = {
        "test": "Test 15: open axes at fixed volume in 4D",
        "frozen_commit": head,
        "frozen_at": time.strftime("%Y-%m-%d %H:%M:%S %z"),
        "files_sha256": file_hashes(),
        "versions": versions(),
        "solvers": {s: SOLVER_NAMES[s] for s in ("cadical153", "glucose4")},
        "platform": platform.platform(),
        "note": "Recorded after the freeze commit and committed on its own; draw and run compare against it. "
                "The instances' sha256 is recorded after the draw in experiments/ea_test15/instances.sha256.",
    }
    write_json_atomic(MANIFEST, manifest)
    print(f"Wrote {MANIFEST} for frozen commit {head}. Commit it on its own before `draw`.")


def manifest_problems():
    """(manifest or None, list of differences between it and the files and versions in use)."""
    if not os.path.exists(MANIFEST):
        return None, ["the freeze manifest does not exist"]
    try:
        m = json.load(open(MANIFEST))
    except (OSError, ValueError):
        return None, ["the freeze manifest is unreadable"]
    problems = []
    for p, h in file_hashes().items():
        if m.get("files_sha256", {}).get(p) != h:
            problems.append(f"{p}: sha256 {h} differs from the manifest's")
    for k, v in versions().items():
        if m.get("versions", {}).get(k) != v:
            problems.append(f"{k} {v} differs from the manifest's {m.get('versions', {}).get(k)}")
    return m, problems + import_problems()


def check_manifest(strict):
    """strict: draw and run refuse unless the manifest exists and matches; otherwise only say so."""
    m, problems = manifest_problems()
    if problems and strict:
        sys.exit("the frozen setup differs from the freeze manifest:\n  " + "\n  ".join(problems)
                 + "\nRun `freeze` after the freeze commit if it has not been run. Nothing was done.")
    print("manifest: " + ("matches the files and versions in use" if not problems
                          else "DIFFERS: " + "; ".join(problems)), flush=True)
    return m


def prerun_problems(inst_digest):
    """The pre-run record must bind this manifest to these instances (T15-R04)."""
    if not os.path.exists(PRERUN):
        return ["the pre-run record does not exist"]
    try:
        r = json.load(open(PRERUN))
    except (OSError, ValueError):
        return ["the pre-run record is unreadable"]
    out = []
    if not os.path.exists(MANIFEST) or r.get("manifest_sha256") != sha256_file(MANIFEST):
        out.append("the pre-run record names another manifest")
    if r.get("instances_sha256") != inst_digest:
        out.append("the pre-run record names other instances")
    return out


def formal_paths():
    rel = lambda q: os.path.relpath(q, ROOT)
    return FROZEN + [rel(MANIFEST), rel(PRERUN), rel(os.path.join(FORMAL_OUT, "instances.json")),
                     rel(os.path.join(FORMAL_OUT, "instances.sha256"))]


def official_problems(inst_digest):
    """Why a report cannot be official (T15-R04); empty if it can."""
    if SMOKE:
        return ["smoke test"]
    why = []
    if os.path.realpath(OUT) != os.path.realpath(FORMAL_OUT):
        why.append(f"results read from {OUT}, not the formal folder")
    why += manifest_problems()[1]
    why += prerun_problems(inst_digest)
    u = uncommitted(formal_paths())
    if u:
        why.append(u)
    return why


def provenance(manifest):
    rc, head = git("rev-parse", "HEAD")
    return {"script_sha256": sha256_file(os.path.abspath(__file__)),
            "ea_core_sha256": sha256_file(os.path.join(HERE, "escalation", "ea_core.py")),
            "frozen_commit": (manifest or {}).get("frozen_commit", "none (smoke test)"),
            "head_commit": head if rc == 0 else "unknown", **versions(), "smoke_test": SMOKE}


# ---------------------------------------------------------------------------------------------------------------
# Instances (T15-S01)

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


def test14_starts():
    """Every Test 14 starting state, from the frozen file only (its sha256 checked). Only a smoke test may run
    without the file, and then says so."""
    if not os.path.exists(T14_INSTANCES):
        if SMOKE:
            print(f"smoke test: {T14_INSTANCES} not found; the Test 14 comparison is skipped", flush=True)
            return set()
        sys.exit(f"{T14_INSTANCES} not found; Test 15 needs the frozen Test 14 instances")
    digest = sha256_file(T14_INSTANCES)
    if digest != T14_SHA256:
        sys.exit(f"{T14_INSTANCES}: sha256 {digest}, expected {T14_SHA256}; nothing was done")
    with open(T14_INSTANCES) as f:
        t14 = json.load(f)
    return {inst["start"] for runs in t14["pairs"].values() for inst in runs.values()}


def expected_setting():
    return {
        "dimension": D, "coupling": Q, "density": P,
        "thresholding": "16 jitter bits per cell as an unsigned 16-bit value u; live iff u < density * 65536",
        "drive_planes": [list(p) for p in PLANES], "boundary_conditions": "periodic", "steps": 1,
        "encoding": "compact_step", "verification": "drive_step", "solvers": SOLVERS, "conflict_budget": BUDGET,
        "pairs": {k: [list(L) for L in v] for k, v in PAIRS.items()},
        "shapes": {name(L): shape_info(L) for v in PAIRS.values() for L in v},
        "runs": RUNS, "paired_start_states": True,
        "random_source": "jitter.bits; 16 bits per cell; no deterministic PRNG seed",
        "smoke_test": SMOKE,
    }


def forward(start, L):
    return K.drive_step(K.CNF(), start, [False] * len(start), D, L, Q, PLANES)


def draw():
    check_out("draw")
    manifest = None
    if not SMOKE:
        manifest = check_manifest(strict=True)
        require_committed(FROZEN + [os.path.relpath(MANIFEST, ROOT)], "the draw")
    take_lock("draw")
    path = os.path.join(OUT, "instances.json")
    if (os.path.exists(path) or os.path.exists(os.path.join(OUT, "instances.sha256"))
            or (not SMOKE and os.path.exists(PRERUN))):
        sys.exit("instances already exist; instances are never redrawn")

    old = test14_starts()
    print(f"Test 14 instances: {len(old)} starting states" if old else "Test 14 instances: none loaded", flush=True)
    seen = set()
    saved = {}
    for pair, shapes in PAIRS.items():
        n = cells(shapes[0])
        pair_runs = {}
        for r in range(RUNS[pair]):
            # One common random starting state per replicate, shared by both shapes.
            start = draw_lattice(n)
            start_bits = bits(start)
            if start_bits in old or start_bits in seen:
                # Nothing has been written yet; the draw is aborted and reported.
                sys.exit(f"stage {STAGE_NO[pair]} replicate {r}: starting state repeats "
                         f"{'a Test 14 state' if start_bits in old else 'another Test 15 state'}; "
                         f"draw aborted, nothing saved")
            seen.add(start_bits)
            targets, density = {}, {}
            for L in shapes:
                target = forward(start, L)
                if len(target) != n:
                    raise RuntimeError(f"drive_step returned {len(target)} cells for {name(L)}")
                targets[name(L)] = bits(target)
                density[name(L)] = sum(target) / n
            pair_runs[str(r)] = {
                "start": start_bits,
                "start_density": sum(start) / n,
                "targets": targets,
                "target_density": density,
                "start_sha256": sha256_text(start_bits),
                "target_sha256": {g: sha256_text(t) for g, t in targets.items()},
            }
        saved[pair] = pair_runs

    setting = expected_setting()
    setting["fresh_check"] = {"test14_instances_sha256": T14_SHA256 if old else "skipped (smoke test)",
                              "test14_states": len(old), "repeats": 0}
    payload = {
        "protocol": "Test 15 open axes at fixed volume in 4D",
        "drawn": time.strftime("%Y-%m-%d %H:%M:%S %z"),
        "provenance": provenance(manifest),
        "setting": setting,
        "pairs": saved,
    }
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(payload, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    digest = sha256_file(path)
    with open(os.path.join(OUT, "instances.sha256"), "w") as f:
        f.write(f"{digest}  instances.json\n")
    verify_instances()
    if not SMOKE:
        rc, head = git("rev-parse", "HEAD")
        write_json_atomic(PRERUN, {
            "test": "Test 15: pre-run record",
            "manifest_sha256": sha256_file(MANIFEST),
            "frozen_commit": manifest["frozen_commit"],
            "manifest_commit": head if rc == 0 else "unknown",
            "instances_sha256": digest,
            "drawn_at": payload["drawn"],
            "note": "Written by draw; committed with instances.json and instances.sha256 before any run.",
        })
    print(f"Saved {sum(RUNS.values())} paired starting states to {path}; none repeats a Test 14 or Test 15 state")
    print(f"instances.json sha256 {digest}")
    if not SMOKE:
        print("Next: commit experiments/ea_test15/instances.json, instances.sha256 and "
              "experiments/ea_test15_prerun.json together, then `run 216`.")


def verify_instances():
    """T15-S01. Stops the program unless instances.json is exactly what the draw wrote for this protocol."""
    path = os.path.join(OUT, "instances.json")
    spath = os.path.join(OUT, "instances.sha256")
    if not os.path.exists(path) or not os.path.exists(spath):
        sys.exit("instances.json or instances.sha256 missing; run draw first")
    problems = []
    rec = open(spath).read().split()
    if len(rec) != 2 or rec[1] != "instances.json" or not re.fullmatch(r"[0-9a-f]{64}", rec[0]):
        sys.exit("instances.sha256 is not in the form '<sha256>  instances.json'; nothing was done")
    digest = sha256_file(path)
    if digest != rec[0]:
        sys.exit(f"instances.json sha256 {digest} differs from instances.sha256 ({rec[0]}); nothing was done")
    try:
        payload = json.load(open(path))
        setting = dict(payload["setting"])
        pairs = payload["pairs"]
    except (ValueError, KeyError, TypeError) as e:
        sys.exit(f"instances.json unreadable ({e}); nothing was done")
    setting.pop("fresh_check", None)
    exp = json.loads(json.dumps(expected_setting()))
    for k in sorted(set(exp) | set(setting)):
        if setting.get(k) != exp.get(k):
            problems.append(f"setting {k}: {setting.get(k)!r}, expected {exp.get(k)!r}")
    if not isinstance(pairs, dict) or set(pairs) != set(PAIRS):
        problems.append(f"stages {sorted(pairs) if isinstance(pairs, dict) else pairs}, expected {sorted(PAIRS)}")
        pairs = {}
    old = test14_starts()
    starts, ntargets = [], 0
    for stage, shapes in PAIRS.items():
        runs = pairs.get(stage, {})
        n = cells(shapes[0])
        if set(runs) != {str(r) for r in range(RUNS[stage])}:
            problems.append(f"stage {stage}: replicates {sorted(runs)}, expected 0 to {RUNS[stage] - 1}")
            continue
        for r, inst in runs.items():
            where = f"stage {stage} replicate {r}"
            s = inst.get("start")
            if not isinstance(s, str) or len(s) != n or set(s) - {"0", "1"}:
                problems.append(f"{where}: start is not a {n}-bit string")
                continue
            if inst.get("start_sha256") != sha256_text(s):
                problems.append(f"{where}: start sha256 differs")
            if s in old:
                problems.append(f"{where}: start repeats a Test 14 state")
            starts.append(s)
            start = [c == "1" for c in s]
            tg = inst.get("targets", {})
            if set(tg) != {name(L) for L in shapes}:
                problems.append(f"{where}: targets for {sorted(tg)}, expected {[name(L) for L in shapes]}")
                continue
            for L in shapes:
                t = tg[name(L)]
                if not isinstance(t, str) or len(t) != n or set(t) - {"0", "1"}:
                    problems.append(f"{where} {name(L)}: target is not a {n}-bit string")
                    continue
                ntargets += 1
                if inst.get("target_sha256", {}).get(name(L)) != sha256_text(t):
                    problems.append(f"{where} {name(L)}: target sha256 differs")
                if bits(forward(start, L)) != t:
                    problems.append(f"{where} {name(L)}: target is not drive_step of its start")
                if inst.get("target_density", {}).get(name(L)) != t.count("1") / n:
                    problems.append(f"{where} {name(L)}: target density differs")
    want = sum(RUNS.values())
    if len(starts) != want or len(set(starts)) != len(starts):
        problems.append(f"{len(set(starts))} distinct starting states of {len(starts)}, expected {want}")
    if ntargets != 2 * want:
        problems.append(f"{ntargets} targets, expected {2 * want}")
    if problems:
        sys.exit("instances.json failed its integrity check; nothing was done:\n  " + "\n  ".join(problems))
    print(f"instances: sha256 {digest} verified; {want} starting states, {2 * want} targets, setting as registered",
          flush=True)
    return payload, digest


# ---------------------------------------------------------------------------------------------------------------
# Solving (unchanged from Test 14 except the fault evidence it returns)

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
    them. This avoids retaining a potentially large CNF in RAM. The encoding is deterministic, so the same CNF can
    be rebuilt from the saved target for an investigation.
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
                "total_clauses": total_count, "verified": "",
                "_evidence": {"unsat_by": "target contradicts a constant output of the encoding (never solved)",
                              "predecessor": None, "forward_image": None}}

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
    evidence = None
    if result is True:
        positive = set(x for x in solver.get_model() if x > 0)
        predecessor = [x in positive for x in input_vars]
        target = [ch == "1" for ch in target_bits]
        image = forward(predecessor, L)
        verified = int(image == target)
        status = "found" if verified == 1 else "invalid"
        if status == "invalid":
            evidence = {"unsat_by": None, "predecessor": bits(predecessor), "forward_image": bits(image)}
    elif result is False:
        # Since target was generated from a known start state, UNSAT is a fault to investigate.
        status = "unsat"
        evidence = {"unsat_by": "solver", "predecessor": None, "forward_image": None}
    else:
        status = "stopped" if stopped else "censored"

    solver.delete()
    out = {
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
    if evidence:
        out["_evidence"] = evidence
    return out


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
    elif x["status"] in FAULTS:
        # An UNSAT result or a failed verification may carry the count it reached: kept as fault evidence, never
        # used in a median, a ratio or a sign test.
        if c != "" and whole(c) is None:
            return "fault's conflict count not a whole number"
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


def write_evidence(out, job_id, evidence):
    """T15-S06: everything needed to investigate a fault without relying on a re-solve. Written atomically."""
    folder = os.path.join(out, "faults")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, job_id + ".json")
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(evidence, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    return path


def work(job):
    """Runs in a worker process. It writes only a start marker and, for a fault, its evidence file; the parent
    writes every CSV row."""
    pair, L, run_id, start_bits, target_bits, solver_name, out, deadline, workers, prov = job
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
    job_id = marker_name(pair, name(L), solver_name, run_id)[:-len(".start")]
    marker = os.path.join(out, "running", job_id + ".start")
    with open(marker, "w") as f:
        f.write(f"{time.time()}\n{started}\n{os.getpid()}\n")
    result = solve_one(solver_name, L, target_bits, stop_path)
    evidence = result.pop("_evidence", None)
    if evidence is not None:
        try:
            write_evidence(out, job_id, {
                "slot": {"pair": pair, "geometry": name(L), "solver": solver_name, "run": run_id},
                "status": result["status"], **evidence,
                "conflicts": result["conflicts"], "budget": BUDGET,
                "solver": SOLVER_NAMES[solver_name], "start": start_bits, "target": target_bits,
                "cnf": {k: result[k] for k in ("variables", "encoding_clauses", "target_clauses", "total_clauses")},
                "provenance": prov, "started": started, "clock": time.strftime("%Y-%m-%d %H:%M:%S %z"),
                "note": "The CNF is rebuilt exactly from `target` by build_formula (deterministic compact_step).",
            })
        except OSError as e:
            # The row still records the fault, so it still withholds the verdict; the missing file is reported.
            print(f"{job_id}: fault evidence could not be written ({e})", file=sys.stderr, flush=True)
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


def slot_id(pair, geom, solver_name, run_id):
    return f"{pair}_{geom}_{solver_name}_{run_id}"


def parse_slot_id(sid):
    parts = sid.split("_")
    if len(parts) != 4 or not re.fullmatch(r"[0-9]{1,3}", parts[3]):
        return None
    return (parts[0], parts[1], parts[2], int(parts[3]))


def planned(k):
    return k is not None and k[0] in PAIRS and k in stage_slots(k[0])


def fault_files():
    """Every file in faults/: complete evidence (<slot>.json), partial evidence (<slot>.json.tmp, left by a worker
    that died while writing) and anything else."""
    folder = os.path.join(OUT, "faults")
    out = []
    if not os.path.isdir(folder):
        return out
    for f in sorted(os.listdir(folder)):
        path = os.path.join(folder, f)
        if f.endswith(".json"):
            kind, sid = "evidence", f[:-len(".json")]
        elif f.endswith(".json.tmp"):
            kind, sid = "partial", f[:-len(".json.tmp")]
        else:
            kind, sid = "unexpected", None
        out.append({"name": f, "path": path, "sha256": sha256_file(path) if os.path.isfile(path) else None,
                    "slot": parse_slot_id(sid) if sid else None, "kind": kind})
    return out


def read_evidence(path, payload):
    """(evidence, slot) if the file is complete and agrees with the instances; otherwise None."""
    try:
        ev = json.load(open(path))
        sl = ev["slot"]
        k = (sl["pair"], sl["geometry"], sl["solver"], int(sl["run"]))
        inst = payload["pairs"][k[0]][str(k[3])]
        cnf = ev["cnf"]
        ok = (planned(k) and os.path.basename(path) == slot_id(*k) + ".json" and ev["status"] in FAULTS
              and ev["start"] == inst["start"] and ev["target"] == inst["targets"][k[1]]
              and all(isinstance(cnf[c], int) for c in ("variables", "encoding_clauses", "target_clauses",
                                                         "total_clauses"))
              and (ev["conflicts"] == "" or isinstance(ev["conflicts"], int)))
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return (ev, k) if ok else None


def row_sha(x):
    """sha256 of one CSV row in a canonical form (the row as read, keys sorted)."""
    return sha256_text(json.dumps({str(k): v for k, v in x.items()}, sort_keys=True))


def rows_sha(xs):
    """sha256 binding every CSV row of one slot, in a canonical order; None if the slot has no row."""
    return sha256_text(json.dumps(sorted(row_sha(x) for x in xs))) if xs else None


def problems(stage, data, bad, payload):
    """T15-R02, T15-R3-A. Every fault and untrusted row that bears on a stage, each with an id and the two hashes its
    disposition must name: the canonical sha256 of the slot's CSV rows and the sha256 of its evidence file, each
    None (shown as "none") where it does not exist. Changing either afterwards invalidates the disposition. A fault
    is a fault row in results.csv or a fault-evidence file, complete or partial, whatever results.csv says; files
    and rows that belong to no planned run bear on every stage."""
    out = {}
    by_slot = {}
    for x in list(data) + [x for x, _ in bad]:
        try:
            by_slot.setdefault(slot(x), []).append(x)
        except (KeyError, TypeError, ValueError):
            pass

    def add(pid, k, evidence_sha, detail):
        out[pid] = {"id": pid, "slot": k, "row_sha256": rows_sha(by_slot.get(k, [])) if k else None,
                    "evidence_sha256": evidence_sha, "detail": detail}

    rows = {(x["pair"], x["geometry"], x["solver"], int(x["run"])): x for x in data}
    evidence = {}
    for f in fault_files():
        k = f["slot"]
        if f["kind"] == "unexpected" or not planned(k):
            add(f"file:{f['name']}", None, f["sha256"], "a file in faults/ that belongs to no planned run")
        elif f["kind"] == "partial":
            if k[0] == stage:
                add(f"file:{f['name']}", k, f["sha256"],
                    f"partial fault evidence for {slot_id(*k)}: a worker died while writing it")
        else:
            evidence[k] = f
    slots = ({k for k, x in rows.items() if k[0] == stage and x["status"] in FAULTS}
             | {k for k in evidence if k[0] == stage})
    for k in sorted(slots):
        x = rows.get(k)
        f = evidence.get(k)
        shown = x["status"] if x else "no trusted row"
        if f:
            detail = f"results.csv: {shown}; evidence faults/{f['name']}"
            if read_evidence(f["path"], payload) is None:
                detail += " (incomplete, or it does not match the instances)"
            if x is None or x["status"] not in FAULTS:
                detail += "; the CSV row does not show the fault"
            add(f"fault:{slot_id(*k)}", k, f["sha256"], detail)
        else:
            add(f"fault:{slot_id(*k)}", k, None, f"results.csv: {shown}; no evidence file")
    # Untrusted rows, grouped so that every copy counts (T15-R3-A): a readable slot is bound through all of its
    # rows, identical duplicates included; rows without a readable slot are grouped by content, each group bound
    # with its multiplicity. Adding or removing a copy therefore changes the hash and invalidates a disposition.
    groups = {}
    for x, why in bad:
        p = x.get("pair")
        if not (p == stage or p not in PAIRS):
            continue
        try:
            k = slot(x)
            key = ("slot", k)
        except (KeyError, TypeError, ValueError):
            k = None
            key = ("row", row_sha(x))
        g = groups.setdefault(key, {"slot": k, "rows": [], "why": set(), "stray": False})
        g["rows"].append(x)
        g["why"].add(why)
        g["stray"] = g["stray"] or p not in PAIRS
    for key, g in groups.items():
        if g["slot"] is not None:
            pid = f"rows:{slot_id(*g['slot'])}"
            bound = by_slot.get(g["slot"], [])
        else:
            pid = f"row:{key[1][:16]}"
            bound = g["rows"]
        while pid in out:                             # ids are labels; the hashes bind
            pid += "+"
        out[pid] = {"id": pid, "slot": g["slot"], "row_sha256": rows_sha(bound), "evidence_sha256": None,
                    "detail": f"{len(bound)} untrusted row(s) ({'; '.join(sorted(g['why']))})"
                              + ("; it belongs to no stage" if g["stray"] else "")}
    return [out[k] for k in sorted(out)]


def fault_slots(probs):
    """T15-R3-B. The one set of runs excluded from every count and statistic: every slot with a fault row, complete or
    partial evidence, or an untrusted row. A confined_to_run disposition lets the analysis go on without them; it
    never brings them back."""
    return {p["slot"] for p in probs if p["slot"] is not None}


def disposition(stage, probs, committed):
    """T15-R01. Returns (state, messages): 'clear' (no faults), 'none' or 'invalid' (faults not disposed of),
    'confined' (every fault confined to its run) or 'shared' (a fault in the encoding, the verifier or the script).
    `committed`: the disposition and its write-up must also be committed and unchanged (formal runs)."""
    if not probs:
        return "clear", []
    path = os.path.join(OUT, f"investigation_{stage}.json")
    if not os.path.exists(path):
        return "none", [f"{os.path.basename(path)} does not exist"]
    try:
        d = json.load(open(path))
        assert isinstance(d, dict)
    except (OSError, ValueError, AssertionError):
        return "invalid", [f"{os.path.basename(path)} is not a JSON object"]
    msgs = []
    if d.get("stage") != stage:
        msgs.append(f"stage is {d.get('stage')!r}, not {stage!r}")
    w = d.get("writeup")
    wpath = os.path.join(OUT, w) if isinstance(w, str) and w and os.sep not in w and w not in (".", "..") else None
    if wpath is None or not os.path.isfile(wpath):
        msgs.append("writeup must name an existing file in the output folder")
        wpath = None
    elif not open(wpath, errors="replace").read().strip():
        msgs.append(f"the write-up {w} is empty")
    elif d.get("writeup_sha256") != sha256_file(wpath):
        msgs.append(f"writeup_sha256 differs from the sha256 of {w}")
    want = {p["id"]: p for p in probs}
    got = {}
    items = d.get("items")
    if not isinstance(items, list) or not items:
        msgs.append("items must list every fault")
        items = []
    for it in items:
        if not isinstance(it, dict) or not isinstance(it.get("id"), str):
            msgs.append("an item without an id")
            continue
        pid = it["id"]
        if pid in got:
            msgs.append(f"{pid} is listed twice")
        got[pid] = it
        if pid not in want:
            msgs.append(f"{pid} is not a current fault of this stage")
            continue
        for h in ("row_sha256", "evidence_sha256"):
            if h not in it:
                msgs.append(f"{pid}: {h} missing (write null where the report shows none)")
            elif it[h] != want[pid][h]:
                msgs.append(f"{pid}: {h} differs from the current {'CSV rows' if h == 'row_sha256' else 'evidence'} "
                            f"({want[pid][h] or 'none'})")
        if it.get("conclusion") not in CONCLUSIONS:
            msgs.append(f"{pid}: conclusion must be one of {', '.join(CONCLUSIONS)}")
        if not isinstance(it.get("finding"), str) or not it["finding"].strip():
            msgs.append(f"{pid}: finding is missing")
    msgs += [f"{pid} is not covered" for pid in want if pid not in got]
    if committed and not msgs:
        why = uncommitted([os.path.relpath(path, ROOT), os.path.relpath(wpath, ROOT)])
        if why:
            msgs.append(why)
    if msgs:
        return "invalid", msgs
    if any(got[pid]["conclusion"] == "shared_fault" for pid in want):
        return "shared", [f"{pid}: {got[pid]['finding'].strip()}" for pid in want
                          if got[pid]["conclusion"] == "shared_fault"]
    return "confined", []


def fault_lines(probs):
    return [f"{p['id']}  row {p['row_sha256'] or 'none'}  evidence {p['evidence_sha256'] or 'none'}  {p['detail']}"
            for p in probs]


def run(stage):
    check_out("run")
    if stage not in PAIRS:
        sys.exit(f"stage must be one of {sorted(PAIRS)}")
    if not SMOKE and WORKERS != FORMAL_WORKERS:
        sys.exit(f"a formal run uses exactly {FORMAL_WORKERS} workers, not {WORKERS}; nothing was done")
    manifest = None
    if not SMOKE:
        manifest = check_manifest(strict=True)
        require_committed(formal_paths(), "a formal run")
    take_lock(f"run {stage}")
    payload, inst_digest = verify_instances()
    if not SMOKE:
        why = prerun_problems(inst_digest)
        if why:
            sys.exit("; ".join(why) + "; nothing was done")
    if os.path.exists(os.path.join(OUT, "STOP")):
        sys.exit("STOP exists; remove it to run")
    os.makedirs(os.path.join(OUT, "running"), exist_ok=True)
    result_path = os.path.join(OUT, "results.csv")
    repair_truncated(result_path)

    # Stage 2 starts only after Stage 1 has finished: every Stage 1 run recorded, none still running, and every fault
    # or untrusted row disposed of as confined to its run (T15-R01; a fault might lie in the shared encoding or
    # verifier).
    if stage == "288":
        missing = stage_slots("216") - recorded_slots(result_path)
        left = [m for m in os.listdir(os.path.join(OUT, "running")) if m.startswith("216_")]
        if missing or left:
            sys.exit(f"Stage 1 not finished ({len(missing)} runs unrecorded, {len(left)} markers); "
                     f"run 216 first")
        bad = []
        probs = problems("216", read_rows(result_path, bad), bad, payload)
        state, msgs = disposition("216", probs, committed=not SMOKE)
        if state == "shared":
            sys.exit("The Stage 1 investigation found a shared fault (encoding, verifier or script), so Stage 2 never "
                     "starts; a corrected test needs fresh registration:\n  " + "\n  ".join(msgs))
        if state in ("none", "invalid"):
            sys.exit("Stage 1 has faults or untrusted rows that are not disposed of; Stage 2 waits for "
                     "investigation_216.json (protocol, \"Faults\"):\n  " + "\n  ".join(fault_lines(probs))
                     + "\nDisposition: " + "; ".join(msgs))

    # This stage's own start window and configuration, fixed at its first run; every resume must match it. The start
    # record is made only for a stage that has left no trace yet, so a lost record never opens a new window (T15-R03).
    config = {"workers": WORKERS, "budget": BUDGET, "runs": RUNS[stage], "solvers": SOLVERS[stage],
              "smoke_test": SMOKE, "instances_sha256": inst_digest}
    started_path = os.path.join(OUT, f"started_{stage}.json")
    if not os.path.exists(started_path):
        traces = ([k for k in recorded_slots(result_path) if k[0] == stage]
                  + [m for m in os.listdir(os.path.join(OUT, "running")) if m.startswith(stage + "_")]
                  + [f["name"] for f in fault_files() if f["slot"] and f["slot"][0] == stage])
        if traces:
            sys.exit(f"stage {stage} has rows, markers or fault evidence but no start record "
                     f"(started_{stage}.json); a new one would open a new 120-hour window, so nothing was done. "
                     f"Restore the record from a backup, or treat it as a fault of the run.")
        write_json_atomic(started_path, {"start": time.time(), **config})
    try:
        stage_info = json.load(open(started_path))
        float(stage_info["start"])
    except (OSError, ValueError, KeyError, TypeError):
        sys.exit(f"started_{stage}.json is unreadable; nothing was done")
    changed = [f"{k}: {stage_info.get(k)!r} at the first run, now {v!r}" for k, v in config.items()
               if stage_info.get(k) != v]
    if changed:
        sys.exit(f"stage {stage} was started with another configuration; nothing was done:\n  " + "\n  ".join(changed))
    deadline = stage_info["start"] + DEADLINE_H * 3600

    # Runs left in progress by an earlier program (crash, power cut, kill): record them once, count unknown.
    # The lock guarantees that no process of an earlier run is alive, so every marker here is left over.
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
        row = {"pair": p_, "geometry": geom, "solver": solver_name, "run": int(run_id), "budget": BUDGET,
               "workers": WORKERS, **EMPTY, "status": "interrupted", "started": started,
               "clock": time.strftime("%Y-%m-%d %H:%M:%S"), "_marker": os.path.join(OUT, "running", m)}
        # T15-R02: a worker that found a fault wrote its evidence before the parent could record the row. The slot is
        # then recorded with the fault, never as an ordinary interruption; the evidence file stays a fault either way.
        ev_path = os.path.join(OUT, "faults", m[:-len(".start")] + ".json")
        found = read_evidence(ev_path, payload) if os.path.exists(ev_path) else None
        if found and found[1] == (p_, geom, solver_name, int(run_id)):
            ev = found[0]
            row.update({"status": ev["status"], "conflicts": ev["conflicts"],
                        "verified": "0" if ev["status"] == "invalid" else "", **ev["cnf"]})
            print(f"marker {m}: recorded as {ev['status']} from its fault evidence", flush=True)
        elif os.path.exists(ev_path):
            print(f"marker {m}: its fault evidence is incomplete; recorded as interrupted, and the evidence file "
                  f"still counts as a fault", flush=True)
        record(result_path, row)

    prov = provenance(manifest)
    prov["instances_sha256"] = inst_digest
    done = recorded_slots(result_path)
    jobs = []
    shapes = PAIRS[stage]
    for run_id, instance in payload["pairs"][stage].items():
        for L in shapes:
            geom = name(L)
            for solver_name in SOLVERS[stage]:
                if (stage, geom, solver_name, int(run_id)) not in done:
                    jobs.append((stage, list(L), int(run_id), instance["start"], instance["targets"][geom],
                                 solver_name, OUT, deadline, WORKERS, prov))

    print(f"Stage {STAGE_NO[stage]} ({stage} cells): {len(jobs)} solver runs pending; {len(done)} recorded; "
          f"{WORKERS} workers; budget {BUDGET:,}; start deadline "
          f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(deadline))} (starts only; started runs finish)",
          flush=True)
    ctx = mp.get_context("spawn")             # the same on macOS and Linux; workers inherit no open files
    with ctx.Pool(WORKERS, initializer=_worker_init, initargs=(os.path.join(OUT, "workers.lock"),)) as pool:
        for row in pool.imap_unordered(work, jobs):
            record(result_path, row)
    report()


# ---------------------------------------------------------------------------------------------------------------
# Report

def summarize_geometry(data, pair, L, solver_name, planned, bad=(), excluded=frozenset()):
    """`excluded`: the fault slots (T15-R3-B). Their runs count neither as verified nor in a median; a median then
    needs every planned run, as registered, so it is unavailable while any run of the geometry is excluded."""
    geom = name(L)
    nbad = sum(1 for x, _ in bad if x.get("pair") == pair and x.get("geometry") == geom
               and x.get("solver") == solver_name)
    nexcl = sum(1 for k in excluded if k[:3] == (pair, geom, solver_name))
    rows = [
        x for x in data
        if x["pair"] == pair and x["geometry"] == geom and x["solver"] == solver_name
        and (pair, geom, solver_name, int(x["run"])) not in excluded
    ]
    completed = [
        x for x in rows
        if x["status"] == "found" and x["verified"] == "1"
    ]
    # A median exists only when every planned run returned a known count: found (exact) or censored/stopped
    # (lower bounds). Interrupted, not-started and faulty runs leave it unavailable; they are never zeros.
    all_started = (
        nbad == 0
        and nexcl == 0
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
        "excluded": nexcl,
    }


def sign_p(k, n):
    """Exact two-sided sign test: k of n decisive pairs in one direction, chance 1/2 each."""
    if n == 0:
        return 1.0
    t = max(k, n - k)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(t, n + 1)) / 2 ** n)


def classify(few, more, flagged):
    """One pair, one solver. Returns (class, detail); class is 'more' (the more-open shape cost more: the
    prediction), 'fewer' (the opposite), 'fault' or 'unresolved'. `few` and `more` are rows or None; `flagged`: a
    run of the pair has an untrusted row or fault evidence."""
    if flagged:
        return "fault", "fault evidence or untrusted row"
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
    check_out("report")
    payload, inst_digest = verify_instances()
    instances = payload["pairs"]
    # T15-R04: verdicts only in an official report; anything else is a diagnostic reading.
    why_not = official_problems(inst_digest)
    official = not why_not
    path = os.path.join(OUT, "results.csv")
    bad = []
    data = read_rows(path, bad)
    print("\nTEST 15 - OPEN AXES AT FIXED VOLUME, " + ("OFFICIAL REPORT" if official else
          "UNVERIFIED DIAGNOSTIC REPORT, NOT A VERDICT" + (" (SMOKE TEST, NOT DATA)" if SMOKE else "")))
    if not official:
        print("  Not official because: " + "; ".join(why_not))
    print("No scaling-law fit, exponential/polynomial verdict or complexity verdict is calculated.")
    for x, why in bad:
        print(f"  UNTRUSTED ROW ({why}): " + ",".join(str(x.get(k, "")) for k in FIELDS[:6]))
    stray = [f for f in fault_files() if f["kind"] == "unexpected" or not planned(f["slot"])]
    if any(x.get("pair") not in PAIRS for x, _ in bad) or stray:
        print("  REPORT WITHHELD: an untrusted row or a fault file belongs to no stage, so no stage's verdict is "
              "issued until it has been investigated and disposed of in every stage.")
    bad_slots = set()
    for x, _ in bad:
        try:
            bad_slots.add(slot(x))
        except (KeyError, TypeError, ValueError):
            pass

    for pair, shapes in PAIRS.items():
        planned_n = RUNS[pair]
        few_L, more_L = shapes
        left, right = name(few_L), name(more_L)
        probs = problems(pair, data, bad, payload)
        flagged = fault_slots(probs)
        print(f"\nStage {STAGE_NO[pair]} ({pair} cells): {left} (m = {open_axes(few_L)}) versus {right} "
              f"(m = {open_axes(more_L)}); {planned_n} paired starting configurations")
        for L in shapes:
            i = shape_info(L)
            print(f"  {name(L)}: aspect ratio {i['aspect_ratio']:.3f}; drive-plane sides "
                  f"{'x'.join(map(str, i['drive_plane_sides'][0]))} and {'x'.join(map(str, i['drive_plane_sides'][1]))}")
        results = {}
        for solver_name in SOLVERS[pair]:
            print(f"  Solver: {solver_name}")
            for L in shapes:
                s_ = summarize_geometry(data, pair, L, solver_name, planned_n, bad, flagged)
                lo, hi = s_["median"], s_["median_hi"]
                med_text = (
                    "not yet available" if lo is None
                    else f"{lo:,.0f} (exact)" if not s_["median_censored"]
                    else f">= {lo:,.0f} (lower bound)" if hi == math.inf
                    else f"between {lo:,.0f} and {hi:,.0f}"
                )
                print(
                    f"    {name(L)}: {s_['completed']}/{planned_n} verified; "
                    f"median conflicts {med_text}; {s_['formula']}"
                    + (f"; {s_['unknown']} unknown (interrupted or not started)" if s_["unknown"] else "")
                    + (f"; {s_['excluded']} excluded as fault(s)" if s_["excluded"] else "")
                    + (f"; {s_['bad']} untrusted row(s), median withheld" if s_["bad"] else "")
                )

            # Per pair: class, counts, ratio (exact counts only), target densities.
            get = lambda geom, r: next((x for x in data if x["pair"] == pair and x["geometry"] == geom
                                        and x["solver"] == solver_name and int(x["run"]) == r), None)
            tally = {"more": 0, "fewer": 0, "fault": 0, "unresolved": 0}
            ratios = []
            print(f"    pair  {left:>24}  {right:>24}  ratio {left}/{right}  target density  class")
            for r in range(planned_n):
                f_, m_ = get(left, r), get(right, r)
                is_flagged = ((pair, left, solver_name, r) in flagged or (pair, right, solver_name, r) in flagged)
                cls, detail = classify(f_, m_, is_flagged)
                tally[cls] += 1
                ratio = ""
                if (not is_flagged and f_ and m_ and f_["status"] == "found" and m_["status"] == "found"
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
            others = planned_n - n_dec
            if tally["more"] >= tally["fewer"]:
                sens_p = sign_p(tally["more"], planned_n)
                sens_ok = sens_p < ALPHA and tally["more"] > planned_n - tally["more"]
                sens_text = f"{tally['more']} of {planned_n}, the remaining {others} counted against the prediction"
            else:
                sens_p = sign_p(tally["fewer"], planned_n)
                sens_ok = sens_p < ALPHA and tally["fewer"] > planned_n - tally["fewer"]
                sens_text = (f"{tally['fewer']} of {planned_n} against the prediction, the remaining {others} "
                             f"counted for it")
            print(f"    decisive pairs {n_dec} ({tally['more']} as predicted, {tally['fewer']} against); "
                  f"unresolved {tally['unresolved']}; faults {tally['fault']}")
            print(f"    two-sided sign test on decisive pairs: p = {p:.7g} -> {verdict}")
            print(f"    sensitivity ({sens_text}): p = {sens_p:.7g}; "
                  + ("the result survives it" if sens_ok else "the result does not survive it"))
            if ratios:
                print(f"    median paired {left}/{right} ratio, exact pairs only: {statistics.median(ratios):.3f} "
                      f"({len(ratios)} pairs; below 1 means the more-open shape cost more)")
            results[solver_name] = (verdict, tally)

        verdicts = [v for v, _ in results.values()]
        recorded = {(x["pair"], x["geometry"], x["solver"], int(x["run"])) for x in data} | bad_slots
        unrecorded = len(stage_slots(pair) - recorded)
        if all(v == "CONFIRMED" for v in verdicts):
            stage_v = "CONFIRMED"
        elif all(v == "REVERSED" for v in verdicts):
            stage_v = "REVERSED"
        else:
            stage_v = "UNDECIDED"
        n = STAGE_NO[pair]
        state, msgs = disposition(pair, probs, committed=official)
        if probs:
            print(f"  Faults and untrusted rows of this stage (a disposition names each by id and sha256):")
            for line in fault_lines(probs):
                print(f"    {line}")
            print(f"  Disposition: {state}" + (": " + "; ".join(msgs) if msgs else ""))
        rule = "both solvers" if len(SOLVERS[pair]) > 1 else "CaDiCaL"
        head = f"STAGE {n} VERDICT" if official else f"STAGE {n} READING, NOT A VERDICT"
        if unrecorded == len(stage_slots(pair)) and not probs:
            print(f"  STAGE {n}: not yet run")
        elif state == "shared":
            print(f"  STAGE {n}: NO VERDICT. The investigation found a shared fault (encoding, verifier or script); "
                  f"a corrected test needs fresh registration.")
        elif state in ("none", "invalid"):
            print(f"  STAGE {n} {'VERDICT ' if official else ''}WITHHELD: {len(probs)} fault(s) or untrusted row(s) not "
                  f"disposed of. Investigate before any verdict is issued (protocol, \"Faults\"). Under the "
                  f"registered rule, with faulty pairs unresolved, it would read {stage_v}; not to be issued until "
                  f"the disposition is complete.")
        elif unrecorded:
            print(f"  STAGE {n}: {unrecorded} run(s) not yet recorded; no verdict until every planned "
                  f"run has a row (so far, under the registered rule, it would read {stage_v})")
        else:
            note = (f"; {len(probs)} fault(s) confined to their runs, those pairs unresolved "
                    f"(investigation_{pair}.json)" if state == "confined" else "")
            print(f"  {head} ({rule}, p < {ALPHA}{note}): {stage_v}")
        print("  CONFIRMED means the more-open shape cost more for these solvers, sizes and instances only.")
        print("  UNDECIDED does not rule out an open-axis effect: with nine pairs the power is limited.")


if __name__ == "__main__":
    if sys.argv[1:2] == ["run"] and len(sys.argv) == 3:
        run(sys.argv[2])
    elif sys.argv[1:] == ["draw"]:
        draw()
    elif sys.argv[1:] == ["report"]:
        report()
    elif sys.argv[1:] == ["freeze"]:
        freeze()
    else:
        raise SystemExit("usage: ea_test15.py freeze | draw | run 216 | run 288 | report")
