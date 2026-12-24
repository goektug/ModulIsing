# Test 15: open axes at fixed volume in 4D (draft protocol)

**Status: draft, 24 December 2026, with its script `ea_test15.py`, for checking by Raymond Chang before the freeze.
Nothing has been drawn or run.** The protocol and the script are frozen together, with their sha256 hashes and the
freezing commit recorded in this file, and only then are the instances drawn.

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
  unsigned 16-bit value u, and is live if and only if u < p · 65536.
- **Axis order, frozen:** closed axes first, then open axes in increasing length, exactly as written in the table.
- **Drive planes, frozen:** x-y = axes (0, 1) and z-w = axes (2, 3). Each pair therefore also changes the side lengths
  inside the drive planes (Stage 1: z-w is 3×8 against 4×6; Stage 2: x-y is 3×3 against 3×4, z-w 4×8 against 4×6).
  This is recorded, not separated: the conclusion is limited to these exact geometries.
- **Write order, frozen:** the raster order of `ea_test14.py`, unchanged.
- **Budget:** 100,000,000 conflicts per run.
- **Execution:** the stages run one after the other on the author's Mac with 8 workers; the script refuses to start
  Stage 2 until every Stage 1 run has a row and none is still running.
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
  runs; the file's own sha256 is written to `instances.sha256` and reported.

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

## Faults

Every target has a known predecessor, so an UNSAT result or a failed verification is unexpected; so is a row the
script cannot trust (a duplicate, a malformed row). None of these is treated as censoring. If a stage has one, the
script withholds that stage's verdict and prints what the registered rule would give with the faulty pairs
unresolved, marked as not to be issued. Before any verdict is issued the fault is investigated and the investigation
written up with the results: the instance, the solver's output, and a check of the encoding and the verifier on that
instance. If the investigation finds a fault in the encoding, the verifier or the script, the stage gives no verdict,
and a corrected test needs fresh registration. If it finds the fault confined to that run, the verdict is issued with
the pair unresolved, as registered; any re-solve made during the investigation is reported but never counted.

## Power

The test's power is limited and is stated with the result. If all nine pairs are decisive and independent, and each
favours the prediction with probability 0.8, the chance of at least 8 of 9 is about 43.6%; at 0.9 it is about 77.5%.
Unresolved pairs lower it further. An UNDECIDED result therefore does not rule out an open-axis effect.

**What a verdict does not mean:** CONFIRMED says the more-open shape cost more for these solvers, sizes and instances.
It is not a scaling result and not a complexity result, and it says nothing about shapes or axis placements not
tested. The word "exponential" is not used.

## Expected running time (rough, from Tests 13 and 14)

Stage 1: 36 runs, the longest Glucose runs on 3×3×4×6 near 8 hours; about 1 to 1.5 days. Stage 2: 18 CaDiCaL runs;
at about 2,300 conflicts per second, a run at the full budget takes about 12 hours, so about 1 to 1.5 days.

## Script

`experiments/ea_test15.py`, built from the frozen `ea_test14.py` (sha256 d4eb2bef…). The rule, encoding,
verification, solvers, budget, random source and thresholding, CSV columns, row checks, STOP handling and crash
recovery are Test 14's, unchanged. New: the two comparisons and their solver sets, the fresh-instance check, the shape
measurements, the wait for Stage 1, and the decision rule above in `report`. `ea_test15_smoke.sh` repeats Test 14's
smoke checks (resources, STOP, kill and resume) for both stages; its output is not data.

| File | sha256 |
| --- | --- |
| ea_test15.py | (recorded at the freeze) |
| ea_test15_protocol.md | (recorded at the freeze) |
| instances.json | (recorded after the draw) |

## Agreed changes

Suggested by Raymond Chang and taken in: both solvers in Stage 1, CaDiCaL alone in Stage 2; closed axes first, with
the full axis order, drive planes and write order frozen; Stage 3 deferred; decisive and unresolved pairs reported
separately with a conservative sensitivity analysis; Stage 2's criterion revised for one solver; fresh,
non-overlapping instances; the threshold p < 0.05, two-sided, for Stage 2 as the primary test; faults investigated
before any verdict; Test 14's exact density and thresholding; the start window kept apart from run length; the power
stated with the result.
