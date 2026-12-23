# Test 14 — fixed-volume 4D geometry effects

**Status: frozen on 23 December 2026, before any instance was drawn,** after review by Raymond Chang. The commit that adds this line pins the protocol and the script, `experiments/ea_test14.py`; neither changes after `draw`. Any later change is a deviation, disclosed in the report.

## Research question

At fixed cell count, does lattice geometry affect SAT solver performance in the 4D escalation setting? In particular, can geometry help explain why the 162-cell and 144-cell Test 13 medians were not monotonic?

This is a fixed-volume geometry experiment. It is **not** a lattice-size scaling experiment and will not produce an exponential/polynomial verdict.

It is a **combined geometry comparison**. In pair A, moving the length-4 axis changes both which drive plane it lies in and the raster write order that decides conflicted cells; Test 14 does not separate the two. A follow-up (for example with 4×4×3×3) can.

## Comparisons

| Pair | Geometry A | Geometry B | Cells | Purpose |
|---|---|---|---:|---|
| A | 3×3×4×4 | 3×4×3×4 | 144 | Moves a side length of 4 from axis 2 to axis 1, across the x-y / z-w drive-plane partition. |
| B | 3×3×3×8 | 3×3×4×6 | 216 | Changes the shape within the z-w axis pair while keeping volume fixed. |

The axis order is significant: the drive planes are axes (0,1) and (2,3).

## Fixed automaton and solver settings

Inherited from Test 13:

- Dimension: 4D.
- Coupling: \(K_4=4/27\).
- Density: dense root of \(p(1-p)=4/27\), \(p\approx0.819\).
- Drive planes: x-y and z-w.
- One forward step; periodic boundaries.
- SAT encoding: `compact_step`.
- Target generation and solution verification: reference rule `drive_step`.
- Solvers: CaDiCaL 1.5.3 (`cadical153`) and Glucose 4 (`glucose4`), through `python-sat`.
- Conflict budget: 100,000,000 per solver run, matching Test 13.

The script uses the same physical-jitter procedure as Tests 11–13: `jitter.bits(16*n)`, grouped into 16-bit integers and thresholded at \(p\cdot65536\). No deterministic PRNG seed is used.

## Paired-instance design

For each volume and replicate:

1. Draw one starting-state bitstring of the required cell count.
2. Reuse that exact bitstring for both geometries in the matched pair.
3. Recompute the target separately for each geometry with `drive_step`.
4. Save the starting bitstring and both geometry-specific targets in `instances.json` before solving.
5. Run both solvers on every saved geometry-specific instance.

This is a common-random-numbers / paired design: each geometry in a volume pair receives the same flat starting-state bitstring. The mapping of that bitstring onto lattice coordinates differs with shape, which is part of the geometry treatment. The saved instances—not newly generated jitter—are the replication source.

## Sample sizes and staged execution

Proposed defaults in `ea_test14.py`:

- 144-cell pair: 9 matched starting configurations.
- 216-cell pair: 3 matched starting configurations as an **exploratory pilot only**.

The 216-cell pilot is deliberately small because Test 13's 192-cell Glucose runs were already slow. It is not a confirmatory comparison and should not be used to claim a general geometry effect. If the pilot is feasible and motivates a larger study, preregister a separate confirmatory extension before generating/running its additional instances. Do not silently change the run count after inspecting pilot outcomes.

## Measurements

Primary:

1. **Verified completion proportion:** number of runs returning a found, reference-verified predecessor divided by the planned number of runs, reported separately by solver and geometry.
2. **Median conflicts:** calculated over the full planned set, only when every planned run has a known count: verified completions (exact) and budget-censored or stopped runs (lower bounds). If any planned run is interrupted or not started, the median is unavailable. The median is reported as exact, as a lower bound (`>=`) or as an interval, by the rule under *When the median is exact* below.

Secondary:

- Solver execution time (`solve_seconds`).
- Encoding construction time (`encode_seconds`).
- CNF variable count.
- CNF clause counts: encoding clauses, target-imposing clauses, and total clauses.

The script also reports paired conflict ratios only for replicate IDs that completed and verified in both geometries. Censored runs are never treated as exact solving costs in paired ratios.

## Execution

- Machine: author's Intel Mac, as in Tests 11–13. Test 14 starts only after Test 13 has finished, so the two never share the machine.
- **Two stages, run one after the other:** stage 1 is the 144-cell comparison (`run 144`), stage 2 the 216-cell pilot (`run 216`). Each stage has its **own 120-hour start window**, beginning at its first `run`.
- **Workers: 8**, fixed within each stage. The worker count is recorded when a stage starts, and the script refuses to continue that stage with a different count. Before stage 1, a short smoke test (`T14_SMOKE=1`, separate output folder) checks memory and CPU use at 8 workers.
- Processes run at low priority (`os.nice(19)`).
- **The parent process writes every CSV row.** Workers only return results; a worker writes nothing but a start marker for its run.
- **Interrupted runs are recorded.** A run in progress when the program ends (crash, power cut, kill) leaves its start marker; the next `run` records it once as `interrupted` with its start time and an unknown count, and does not rerun it.
- **Stopping cleanly:** a file named `STOP` in the output folder ends running Glucose runs within about 10 s with their conflict count and time recorded (`stopped`). CaDiCaL 1.5.3 cannot be interrupted through python-sat and finishes its current run. No new run starts while `STOP` exists.
- Output directory: `experiments/ea_test14/` by default, configurable with `T14_OUT`. Files: `instances.json`, `results.csv`, `started_144.json`, `started_216.json`, `running/`.

## Status values

Unknown counts are left **empty** in `results.csv`, never written as 0.

| Status | Conflicts | Enters the median |
|---|---|---|
| `found` (verified) | exact | yes |
| `censored` (budget reached) | count reached, a lower bound | yes, as a lower bound |
| `stopped` (STOP file) | count reached, a lower bound | yes, as a lower bound |
| `interrupted` | unknown (empty) | no: the median is then unavailable |
| `not_started_deadline`, `not_started_stop` | unknown (empty) | no: the median is then unavailable |
| `invalid`, `unsat` | anomaly | no: reported separately |

A median is computed only when every planned run of a geometry and solver has a known count.

**When the median is exact.** Censored and stopped runs are lower bounds, and a stopped run can lie below the budget. The script therefore computes two medians: one with every bound at its recorded count, one with every bound at infinity. If they agree, the median is exact; if the second is infinite, the median is reported as a lower bound (`>=`); otherwise it is reported as an interval. Example: stopped at 5, solved at 10 and 20 gives a median between 10 and 20. A majority of solved runs alone does not make a median exact.

**Recovery.** On every `run`, start markers are first reconciled with `results.csv`: a marker whose run already has a row (the program stopped between writing the row and removing the marker) is removed and not recorded again. Interrupted runs are kept as `interrupted` and never retried automatically, so completion rates stay comparable.

**Data checks.** Every read of `results.csv` checks each row before it can enter a median or a ratio:
- *Truncated rows:* rows are written with flush and fsync. A last line left without its newline by a crash is moved to `results.truncated.txt` (kept, never deleted) at the next `run`; the run's start marker then records it as `interrupted`.
- *Header:* the CSV must have exactly the protocol's columns, in order. Any other header (an extra, missing or renamed column) stops `run` and `report` with an error; nothing in the file is read.
- *Duplicate records:* duplicates are checked first, over every row whose run slot can be read, valid or not. If one run (pair, geometry, solver, run number) has more than one row, every copy is untrusted, even one that would pass on its own. The run is not started again, and its geometry and solver get no median.
- *Invalid conflict counts:* a count must be a whole number where the status has one (`found`, `censored`, `stopped`) and empty where it has none; `censored` must be at least the budget and `stopped` below it; `found` must be verified; the budget must match the protocol. Every number must be written as the script writes it: whole numbers as plain ASCII digits, at most 15 of them (so characters such as ² that pass `isdigit()` are refused, and so are very long integers), times as plain non-negative decimals. The four CNF counts are present together or absent together, and present wherever the status has a conflict count. A fuzz test of 300 randomly damaged files found no input that crashes the report. A row that fails is untrusted, as is a row with missing or extra fields, an unknown status, or an unknown pair, geometry, solver or run number.
- Untrusted rows are listed in the report with their reason, and the median of their geometry and solver is withheld.
- *Zero denominators:* a paired conflict ratio is computed only where the denominator is above zero; pairs left out for 0 conflicts are counted in the report.

**Smoke checks** (`experiments/ea_test14_smoke.sh`) use their own folders and are not experimental data: resources at 8 workers, the STOP file, and a hard kill followed by a resume.

## Interpretation

Analyze each fixed-volume pair separately and report both solvers side by side. Do not pool the 144- and 216-cell pairs into one scaling fit. Differences in conflicts, completion proportions, time, or CNF size can indicate geometry sensitivity under this particular update rule, encoding, solver pair, and instance-generation procedure. They do not by themselves establish a universal geometry law or change the asymptotic complexity of the predecessor problem.

## Settings agreed before freezing

Raymond Chang proposed the two comparisons, the fixed settings (density, update rule, encoding, conflict budget) and the measurements. Agreed with Raymond Chang:

- 9 matched replicates for 144 cells.
- 3 exploratory pilot replicates for 216 cells.
- 100,000,000 conflicts per run.
- A 120-hour start window for each stage.
- 8 worker processes, fixed within each stage.
