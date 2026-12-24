# Test 15: open axes at fixed volume in 4D (draft protocol)

**Status: draft, 24 December 2026, with its script `ea_test15.py`, revised after Raymond Chang's three reviews of the
implementation (points T15-S01 to T15-S07, T15-R01 to T15-R05 and T15-R3-A to T15-R3-C) and waiting for his check
before the freeze. Nothing has been frozen, drawn
or run.** The protocol, the script and the smoke script are frozen together in one commit; the freeze is then
recorded in a separate manifest (see "Freeze and order of steps"), and only then are the instances drawn.

## Hypothesis and where it came from

With periodic boundaries and a neighbourhood that reaches one step each way, an axis of length 3 is *closed*: every
cell already sees the whole axis. An axis of length 4 or more is *open*. Let m be the number of open axes.

The hypothesis: **at a fixed number of cells, the shape with more open axes costs more to run one step backwards.**

It was formed after looking at Tests 13 and 14 (every 4D CaDiCaL median so far fits it), so those results cannot
test it. Test 15 tests it on fresh instances only.

## Comparisons

| Stage | Shape with fewer open axes | Shape with more open axes | Cells | Pairs | Solvers | Role |
| --- | --- | --- | ---: | ---: | --- | --- |
| 1 | 3×3×3×8 (m = 1) | 3×3×4×6 (m = 2) | 216 | 9 | CaDiCaL 1.5.3, Glucose 4 | Two-solver replication of the Test 14 pilot |
| 2 | 3×3×4×8 (m = 2) | 3×4×4×6 (m = 3) | 288 | 9 | CaDiCaL 1.5.3 | Primary test of the hypothesis |

The prediction in every stage and for every solver: the shape with more open axes costs more.

**Deferred, not part of Test 15:** the exploratory 4×4×4×4 (m = 4) run. Without a comparator of the same volume it
could not test the hypothesis; whether to register it separately is decided after Stage 2 has been examined. Glucose
at 288 cells is likewise left to a separately registered follow-up.

## Fixed settings

- **Rule:** as in Tests 13 and 14: 4D, K₄ = 4/27, one forward step, periodic boundaries, compact encoding
  (`compact_step`), reference-rule verification (`drive_step`), zero field.
- **Starting density and thresholding, exactly as in Test 14:** p = (1 + √(1 − 4K₄))/2 = 0.8191423692521127 (the
  script refuses to run if its p differs from this value). Each cell takes 16 bits from `jitter.bits`, read as an
  unsigned 16-bit value u, and is live if and only if u < p · 65536. The threshold p · 65536 = 53683.31431130646
  accepts 53,684 of the 65,536 values, so with uniform jitter values a cell is live with probability
  0.81915283203125. This is the same thresholding as in Test 14.
- **Axis order, frozen:** closed axes first, then open axes in increasing length, exactly as written in the table.
- **Drive planes, frozen:** x-y = axes (0, 1) and z-w = axes (2, 3). Each pair therefore also changes the side lengths
  inside the drive planes (Stage 1: z-w is 3×8 against 4×6; Stage 2: x-y is 3×3 against 3×4, z-w 4×8 against 4×6).
  This is recorded, not separated: the conclusion is limited to these exact geometries.
- **Write order, frozen:** the raster order of `ea_test14.py`, unchanged.
- **Budget:** 100,000,000 conflicts per run.
- **Execution:** the stages run one after the other on the author's Mac with exactly 8 workers (the script refuses
  any other number in a formal run); the script refuses to start Stage 2 until every Stage 1 run has a row, none is
  still running, and every Stage 1 fault or untrusted row has a complete disposition concluding that it was confined
  to its run (see Faults; it might otherwise lie in the shared encoding or verifier). Workers, budget, replicates,
  solvers and the smoke flag are fixed at a stage's first `run`; a resume with any of them changed is refused.
- **Start record:** a stage's 120-hour window starts at its first `run`, recorded in `started_<stage>.json`, which is
  written atomically. If that record is missing while rows, start markers or fault evidence of the stage exist, `run`
  refuses rather than open a new window.
- **One process at a time:** `draw` and `run` hold an exclusive lock on the output folder, and every solver worker
  holds a shared lock for its whole life. The operating system releases these locks when their processes end, so a
  crashed run's start markers are recognised as left over (and recorded as interrupted) only when no process of it is
  alive, and a live run, or a worker whose parent was killed, is never mistaken for a crash. If `run` reports another
  live process, that process is let finish or stopped with STOP; if it reports surviving workers, they are ended
  (they cannot record results) and `run` is started again. Nothing else needs clearing.
- **Start window and run length, two separate things.** Each stage has a 120-hour *start* window from its first
  `run`. The window decides only whether a run may begin: a run that starts inside it is never cut off by it and
  continues to its own end (solved, UNSAT or the conflict budget), however long that takes. There is no wall-clock
  limit on a single run; the conflict budget is its only limit. A run not started inside the window is recorded as
  `not_started_deadline` and its pair is unresolved. The stage ends when its last started run ends.

## Instances

- For each pair and replicate, one starting bitstring is drawn from `jitter.bits` (16 bits per cell, thresholded at
  p; no deterministic seed) and reused for both shapes; each shape's target is computed separately.
- Fresh and non-overlapping: before anything is saved, every starting state is checked against every Test 14
  starting state (read from the frozen `experiments/ea_test14/instances.json`, whose sha256 4b2c957c… the script
  checks first) and against the other Test 15 replicates; any repeat aborts the draw and nothing is written. With
  physical randomness a repeat is not expected; the check makes it verifiable. (Stage 2's 288-cell states cannot equal
  a Test 14 state, which has 144 or 216 cells; they are still checked against each other.)
- Starting states, targets, their densities and a sha256 for each are saved in `instances.json` before any solver
  runs; the file's own sha256 is written to `instances.sha256` and reported. Both files are committed before the first
  `run`, which refuses otherwise.
- **Integrity before every run, resume and report:** `instances.json` must match `instances.sha256`; hold exactly the
  registered stages, 18 starting states and 36 targets; record the registered setting (shapes, solvers, budget,
  replicates, smoke flag); and every start and target must be a bitstring of the right length with its recorded
  sha256. Every target is recomputed from its start with `drive_step` and must agree; every start must be distinct and
  absent from Test 14. Any mismatch stops the program before anything is solved or reported.
- **Smoke tests apart:** a smoke test needs its own output folder, apart from `experiments/ea_test15/`; a formal
  `draw` or `run` uses only that folder; the instances record whether they are a smoke test, and the other mode
  refuses them. `T15_SMOKE` must be unset, 0 or 1.

## Measurements

Per run: status, conflicts (empty if unknown, never 0), seconds (recorded, not compared), CNF variables, encoding
clauses, target clauses and total clauses. Per instance and shape: target density (live share of the target), the
aspect ratio (longest side / shortest side) and the drive-plane side lengths. Target density is a covariate, because
F2 showed that density can mimic an effect.

CSV, median and censoring rules exactly as in Test 14: a censored run is a lower bound; a median is exact only if the
medians with censored runs at their bound and at infinity agree, else a lower bound or an interval.

## Decision rule (registered)

**Decisive pair:** a pair whose direction is established. Both runs exact, and the two counts different; or one run
censored (a lower bound) and its partner solved below that bound (the censored one then counts as dearer). A pair is
**unresolved** if both runs are censored, if the counts tie, if the solved run is not below its partner's bound, or if
a run is missing, interrupted or not started. A run that is UNSAT or fails verification is a **fault** (see Faults).

**Test:** exact two-sided sign test on the decisive pairs, at p < 0.05. The values that meet it:

| Decisive pairs | In one direction | p |
| ---: | ---: | ---: |
| 9 | 9 | 0.00390625 |
| 9 | 8 | 0.0390625 |
| 8 | 8 | 0.0078125 |
| 7 | 7 | 0.015625 |
| 6 | 6 | 0.03125 |

Every other split fails it (7 of 9: p = 0.1796875; 7 of 8: p = 0.0703125); with five or fewer decisive pairs
p < 0.05 is impossible.

**Verdict per stage:**

| Stage | CONFIRMED | REVERSED | UNDECIDED |
| --- | --- | --- | --- |
| 1 (two solvers) | both solvers p < 0.05 in the predicted direction | both solvers p < 0.05 in the opposite direction | otherwise |
| 2 (CaDiCaL) | p < 0.05 in the predicted direction | p < 0.05 in the opposite direction | otherwise |

A verdict is issued only when every planned run of the stage has a row.

**Reported alongside the verdict, without changing it:** the number of decisive and unresolved pairs; a conservative
sensitivity analysis over all nine pairs that counts every pair that is not decisive against the direction the
decisive pairs favour (against the prediction for a confirmation, for it for a reversal), and whether the result
survives it; per-pair counts, ratios and target densities. Example: six decisive pairs, all as predicted, and three
unresolved give p = 0.03125 and CONFIRMED, but p = 0.5078125 in the sensitivity analysis, so the result is reported as
not surviving it.

**Untrusted rows:** a row the script cannot trust (malformed, a duplicate, an unknown geometry, solver or run number)
withholds the verdict of the stage it names; a row that cannot be assigned to a stage withholds every verdict. Either
way the row is investigated as a fault.

**Official report:** a verdict is issued only in an official report, which needs formal mode, the formal output
folder, the freeze manifest matching the files and versions in use, the pre-run record matching the manifest and the
instances, and all of these committed and unchanged. Anything else, such as a report on a copy of the results or with
another Python version, is printed as an unverified diagnostic report: it gives readings, not verdicts, and says why
it is not official.

## Faults

Every target has a known predecessor, so an UNSAT result or a failed verification is unexpected; so is a row the
script cannot trust (a duplicate, a malformed row). None of these is treated as censoring. If a stage has one, the
script withholds that stage's verdict and prints what the registered rule would give with the faulty pairs
unresolved, marked as not to be issued. A fault keeps the conflict count it reached, as evidence; the count never
enters a median, a ratio or a sign test.

A fault is recognised from its evidence file as well as from results.csv. The worker writes the evidence before the
parent records the row; if the parent dies in between, the next `run` records the slot with the fault status from the
evidence file, not as an interruption. Whatever results.csv says, every fault-evidence file, every fault row and any
partial evidence file left by a worker that died while writing counts as a fault of its stage until it is disposed of. Before any verdict is issued the fault is investigated and the investigation
written up with the results: the instance, the solver's output, and a check of the encoding and the verifier on that
instance. If the investigation finds a fault in the encoding, the verifier or the script, the stage gives no verdict,
and a corrected test needs fresh registration. If it finds the fault confined to that run, the verdict is issued with
the pair unresolved, as registered; any re-solve made during the investigation is reported but never counted.

**Disposition.** The investigation's conclusion is recorded in `investigation_<stage>.json` in the output folder,
next to its write-up, and committed. It names the stage, the write-up file and the write-up's sha256, and, for every
fault and untrusted row of the stage, the id and the two hashes that `report` prints for it: the canonical sha256 of
the run's rows in results.csv and the sha256 of its evidence file, each recorded as null where it does not exist. It
then gives a finding and one of two conclusions: `confined_to_run` or `shared_fault`. The script accepts it only if it
covers exactly the current faults, both hashes of every fault match and the write-up is not empty, so a later change
to a fault's CSV row or evidence invalidates it. The row hash binds every row of the run, identical duplicates
included (rows that name no readable run are bound with their multiplicity too), so adding or removing a copy of a
row also invalidates it.

**One exclusion set.** Every run with a fault row, complete or partial fault evidence, or an untrusted row is left out
of every count and statistic alike: verified completions, geometry medians (a median needs every planned run, so it is
unavailable while one is excluded), paired ratios, the sign test and the sensitivity analysis. A `confined_to_run`
disposition lets the analysis go on with the remaining valid data; it does not restore the excluded runs. For
example, with nine pairs of which seven favour the prediction, one opposes it and one faulty pair favours it, the
test is on 7 of 8 decisive pairs, p = 0.0703125, not on 8 of 9, p = 0.0390625. If every
conclusion is `confined_to_run`, the verdict is issued with those pairs unresolved and, after Stage 1, Stage 2 may
start. If any is `shared_fault`, the stage gives no verdict and Stage 2 never starts. An empty or incomplete
disposition releases nothing.

The original evidence is kept, so the investigation does not rest on a re-solve: an UNSAT result or a failed
verification writes `faults/<run>.json` in the output folder with the starting state, the target, the returned
predecessor and its actual forward image (for a failed verification), whether the UNSAT came from the solver or from
a target that contradicts the encoding, the solver and its status, conflict count and CNF dimensions, the Python,
NumPy and python-sat versions, the sha256 of the script, of `ea_core.py` and of the instances, and the frozen and
current commits. The CNF itself is rebuilt exactly from the saved target, because the encoding is deterministic.

## Power

The test's power is limited and is stated with the result. If all nine pairs are decisive and independent, the
chance of a significant result in the predicted direction (at least 8 of 9) is:

| Probability that a pair favours the prediction | 0.60 | 0.70 | 0.75 | 0.80 | 0.90 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Power | 7.05% | 19.60% | 30.03% | 43.62% | 77.48% |

Unresolved pairs lower it further. An UNDECIDED result therefore does not rule out an open-axis effect. The sign test
also assumes that whether a pair is unresolved does not depend on the direction of the effect; censoring or stopping
could make it depend (the dearer shape is the one that reaches the budget), so the counts of unresolved pairs, and
which shape was censored in each, are reported with the verdict.

**What a verdict does not mean:** CONFIRMED says the more-open shape cost more for these solvers, sizes and instances.
It is not a scaling result and not a complexity result, and it says nothing about shapes or axis placements not
tested. The word "exponential" is not used.

## Expected running time (rough, from Tests 13 and 14)

Stage 1: 36 runs, the longest Glucose runs on 3×3×4×6 near 8 hours; about 1 to 1.5 days. Stage 2: 18 CaDiCaL runs;
at about 2,300 conflicts per second, a run at the full budget takes about 12 hours, so about 1 to 1.5 days.

## Script

`experiments/ea_test15.py`, built from the frozen `ea_test14.py` (sha256 d4eb2bef…). The rule, encoding,
verification, solvers, budget, random source and thresholding, CSV columns, row checks, STOP handling and crash
recovery are Test 14's; the core encoding, solving and sampling functions differ from Test 14's only in comments.
New: the two comparisons and their solver sets, the fresh-instance check, the shape measurements, the wait for
Stage 1, the decision rule above in `report`, and the safeguards described under Fixed settings, Instances and Faults:
the instance check, the lock, smoke isolation, fixed configuration on resume, the Stage 2 gate and the fault evidence.
Workers are started the same way on macOS and Linux (`spawn`).

`ea_test15_smoke.sh` is not data. Its log begins with the commit, the sha256 of the six frozen files and the Python,
NumPy and python-sat versions tested. It runs both stages with a tiny budget in its own folder and checks each
safeguard with an explicit PASS or FAIL, exiting with the number of failures; a check of a report requires its exit
status and its expected lines, not only the absence of a word. It covers: refused modes and folders, including a
formal run without 8 workers; every slot recorded once; a changed target, with and without recomputed hashes, refused
by `run` and `report`; untrusted rows withholding a stage's verdict or the whole report; a resume with another worker
count or budget, or without its start record, refused; the Stage 2 gate; a second process refused while a run is
active; STOP; a kill with one budget throughout, in which the parent dies while workers solve, a new `run` is refused
while they live, and after they are ended the killed runs are recorded as interrupted, every earlier row is kept,
every slot ends with one row and no marker is left; a parent crash after a worker wrote fault evidence, with Stage 2
refused for no disposition, an empty one, a wrong evidence hash, an empty write-up and a shared fault; a disposition
invalidated by a change to its fault row; partial fault evidence beside a trusted row, which excludes that run; and
the formal path in a scratch git repository, with an official report only when manifest, pre-run record and commits
match (a changed `ea_core.py` or `securemem.py` makes it diagnostic), and the 7-for, 1-against, 1-faulty example
above giving 7 of 8. The
memory it reports is the maximum resident set size of the process that `time` measured, not the combined peak of
all workers, and says nothing about the full 100,000,000-conflict budget.

## Freeze and order of steps

The freeze is recorded outside the protocol, so that no file has to contain its own hash:

1. The protocol, the script and the smoke script, as agreed, are committed: the **freeze commit**.
2. `ea_test15.py freeze` refuses unless those files, `ea_core.py`, `jitter.py` and `securemem.py` (which `jitter.py`
   imports) are committed and unchanged and are the copies the modules are imported from, and then writes
   `experiments/ea_test15_manifest.json`: the freeze commit, the time, the sha256 of those six files, and the
   Python, NumPy and python-sat versions with the two solvers. The manifest is committed on its own.
3. `draw` refuses unless the manifest is committed and the files and versions in use match it. It writes
   `instances.json`, `instances.sha256` and the **pre-run record** `experiments/ea_test15_prerun.json`, which binds
   the manifest's sha256 to the instances' sha256. All three are committed together before solving.
4. `run 216`, then `run 288`, each refusing unless the files and versions match the manifest, the pre-run record
   matches the manifest and the instances, and all of them are committed and unchanged.
5. `report` can run at any time. It is official only under the conditions above (see Decision rule); otherwise, for
   example on a copy of the results, it is an unverified diagnostic report with readings, not verdicts.

## Agreed changes

Suggested by Raymond Chang and taken in: both solvers in Stage 1, CaDiCaL alone in Stage 2; closed axes first, with
the full axis order, drive planes and write order frozen; Stage 3 deferred; decisive and unresolved pairs reported
separately with a conservative sensitivity analysis; Stage 2's criterion revised for one solver; fresh,
non-overlapping instances; the threshold p < 0.05, two-sided, for Stage 2 as the primary test; faults investigated
before any verdict; Test 14's exact density and thresholding; the start window kept apart from run length; the power
stated with the result.

From his review of the implementation: the instances verified before every run, resume and report (T15-S01);
untrusted rows withholding their stage's verdict, or every verdict when they belong to no stage (T15-S02); an
exclusive lock with documented recovery, and no Stage 2 while a Stage 1 fault is uninvestigated (T15-S03); smoke tests
kept apart, the mode parsed explicitly and the configuration fixed on resume (T15-S04); one budget throughout the
smoke kill-and-resume check, with explicit assertions (T15-S05); the original evidence of a fault kept (T15-S06); the
freeze recorded in a separate manifest (T15-S07); the effective starting probability and the power table recorded.

From his second review: Stage 2 released after a Stage 1 fault only by a complete, hash-bound disposition that confines
it to its run, and never after a shared fault (T15-R01); fault evidence reconciled with results.csv and start markers,
so that a fault survives a parent crash (T15-R02); exactly 8 workers in a formal run and no new start window without
the start record (T15-R03); official reports separated from diagnostic ones, with a pre-run record (T15-R04); smoke
checks that require exit status and expected output, fault counts kept as evidence, the tested commit, hashes and
versions at the head of each smoke log, and checks for the new cases (T15-R05).

From his third review: each disposition bound to both the canonical CSV rows and the evidence file of every fault,
with missing evidence recorded explicitly (T15-R3-A); one exclusion set for every count and statistic (T15-R3-B);
`securemem.py` in the freeze manifest, the protocol and the smoke log, with the imported modules checked to be the
pinned repository copies (T15-R3-C). From his fourth: identical duplicate rows bound with their multiplicity, so that
going from two copies to three, or from three back to two, invalidates the disposition, as does going from one copy
to two and back to one for identical rows without a readable run (T15-R3-A).
