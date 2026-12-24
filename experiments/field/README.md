# External field: exploratory experiments F1 and F2

Does a uniform static field change the cost of running the Ising automaton one step backwards?
Exploratory only. No growth verdict, no claim about the scheme. Separate from Test 14, which stays unchanged.

Suggested by Raymond Chang (Codebat Technologies), who also checked the F1 results.

## Background

Barahona (1982, [doi:10.1088/0305-4470/15/10/028](https://doi.org/10.1088/0305-4470/15/10/028)) showed that finding
ground states of particular Ising spin-glass problems is polynomial in 2D without a field and NP-hard with one, and
NP-hard in 3D. That concerns those spin-glass problems, not the automaton's predecessor problem; it motivates the 2D
against 3D comparison and predicts nothing for this rule.

## The field

`ea_field2.py` adds the field to the escalation rule (`experiments/escalation/ea_core.py`; 2D q = 1/8, 3D q = 6/27,
plane (0, 1)). With g the Moore count and B = 2·3^(d−1) (6 in 2D, 18 in 3D):

- a dead cell is born iff g > B − δ
- a live cell stays alive iff g ≤ B + δ

δ = 0 is the original rule exactly. The field is scaled as f = δ/B, so 2D and 3D get the same relative field.
`python3 ea_field2.py check` confirms both: δ = 0 equals the original forward step, and the SAT encoding inverts the
field step.

## F1: common-start pilot (done, 23 Dec 2026)

- Sizes 16², 32², 4³, 5³; arms f = −2/3, −1/3, −1/6, 0, +1/6, +1/3, +2/3; 3 instances per size.
- Each starting lattice (rule density p, seed 20261223 + 1000d + 10L + r) is stepped forward under every arm, so arms
  differ only by the field.
- CaDiCaL 1.5.3 (pysat), 2,000,000 conflicts, every predecessor verified by running it forward.
- Result (`field_pilot.csv`, `field_pilot_report.txt`): 82 of 84 found and verified, 2 at the budget (5³, f = 0).
  Zero field was the hardest arm at every size. The field also moved the target density from 0.34–0.66 to
  0.06–0.97, so field and density are confounded.

## F2: zero-field baseline at matched density (frozen and run 23 Dec 2026)

**Question.** Is a field instance easier than a zero-field instance with the same target density?

**Feasibility, checked before fixing the design** (forward steps only, separate seeds, no solver). At zero field the
mean target density observed over starting densities 0.02 to 0.98 stays below about 0.54 in 2D and 0.62 in 3D; single
F1 instances reached 0.7031 (4³) and 0.6800 (5³). These are observed ranges, not proven bounds. The positive arms
reached 0.66–0.97 in F1, beyond what zero field reaches in practice, so F2 covers the negative arms only; the positive
arms are reported as unmatched.

**Design.**

| Item | Value |
| --- | --- |
| Sizes | 16², 32², 4³, 5³ |
| Field arms | f = −2/3, −1/3, −1/6 |
| Instances | 5 fresh per size and arm (60 field instances), rule density p, seed 20261224 + 1000d + 10L + 100a + r |
| Partner | one zero-field instance per field instance; start density read from a zero-field calibration curve (rising branch, p ≤ 0.5); candidates drawn until the target density is within 0.02 (absolute); first match used; at most 500 candidates, else reported unmatched and not solved |
| Attacker | CaDiCaL 1.5.3, 2,000,000 conflicts; every predecessor verified |
| Measure | conflicts (primary); seconds recorded, not compared |

**Drawn instances** (`matched_instances.json`): all 60 field instances found a partner, after 1 to 20 candidates
(median 2). The draw is deterministic: `python3 ea_field_matched.py draw` rebuilds the same file.
`matched_pairs.json` (`python3 ea_field_matched.py pairs`, no solver) holds the zero-field calibration curve per size
and, for every pair, both target densities and their difference: all 60 within 0.02, largest |difference| 0.0195.

**Report rules** (agreed with Raymond Chang before the run):

- A verified solution is an exact cost; a run at the budget is a lower bound (≥ its count); a missing count is
  unknown, never 0.
- Unverified solutions and UNSAT results are excluded from all comparisons and listed separately. Every target has a
  known predecessor, so an UNSAT result would point to the encoding.
- Medians are computed with censored runs at their bound and at infinity: exact only if both agree, otherwise shown
  as a lower bound or an interval. The paired ratio field / zero field the same way; a ratio with a zero denominator
  is undefined and omitted.
- Sign test, two-sided, on pairs whose direction is established (exact against exact, or a bound that settles it) and
  not tied. With five pairs per arm even 5 of 5 gives p = 0.0625, so the analysis stays exploratory.
- Per size and arm the report gives: usable pairs, the median conflicts of field instances and of their partners,
  the median paired ratio, pairs where the field is cheaper / dearer / tied / not established, and the sign test.
  No verdict.
- A rerun resumes: a slot already in the CSV is never run again, and the report refuses a CSV with duplicate slots.

**Reading.** Field arms still clearly cheaper at matched density: the field does something beyond density. Similar
costs: F1's effect was mostly density. Either way, matching density does not match spatial correlations or the
structure of the predecessor set, so this narrows the question without settling it.

**Result (run 23 Dec 2026, 17:42–17:46 CET, cloud machine, 2 workers; `field_matched.csv`, `f2_run.log`,
`field_matched_report.txt`).** All 120 runs found a predecessor and all were verified; none hit the budget, none
UNSAT, nothing excluded. The frozen files were unchanged after the run.

| Size | f | Field median | Matched zero-field median | Median ratio field / zero | Field cheaper / dearer | Sign test p |
| --- | --- | --- | --- | --- | --- | --- |
| 16² | −2/3 | 1,182 | 5,033 | 0.256 | 5 / 0 | 0.0625 |
| 16² | −1/3 | 1,348 | 5,017 | 0.274 | 5 / 0 | 0.0625 |
| 16² | −1/6 | 7,820 | 5,996 | 0.941 | 3 / 2 | 1.0000 |
| 32² | −2/3 | 1,644 | 23,672 | 0.069 | 5 / 0 | 0.0625 |
| 32² | −1/3 | 1,940 | 19,894 | 0.083 | 5 / 0 | 0.0625 |
| 32² | −1/6 | 48,040 | 32,470 | 1.381 | 0 / 5 | 0.0625 |
| 4³ | −2/3 | 2,795 | 43,806 | 0.064 | 5 / 0 | 0.0625 |
| 4³ | −1/3 | 7,571 | 11,265 | 0.672 | 4 / 1 | 0.3750 |
| 4³ | −1/6 | 25,400 | 31,786 | 1.359 | 2 / 3 | 1.0000 |
| 5³ | −2/3 | 7,238 | 138,743 | 0.048 | 5 / 0 | 0.0625 |
| 5³ | −1/3 | 1,835 | 137,267 | 0.013 | 5 / 0 | 0.0625 |
| 5³ | −1/6 | 61,436 | 182,223 | 0.272 | 5 / 0 | 0.0625 |

All medians are exact; no ties and no open pairs.

**Reading (exploratory).** For the stronger fields (f = −1/3 and −2/3), the field instances were cheaper than their
density-matched zero-field partners in 39 of 40 pairs, by 1.5 to 77 times at the median (all but 4³ at f = −1/3 by 3.6 times or more). So F1's effect is not
explained by density alone: low density at zero field is not easy here (5³ partners near 0.15 needed about 137,000
conflicts). The weak field (f = −1/6) has no consistent direction: dearer in all 5 pairs at 32², cheaper in all 5 at
5³, mixed at 16² and 4³. Limits: five pairs per arm, so no single arm can reach p < 0.0625; density matching does not
match spatial correlations; and the partners start from sparse lattices (p ≈ 0.05–0.34) while the field instances
start at the rule's density, so the planted predecessors differ in kind, not only the field.

**Disclosure: seed overlap with F1** (found by Raymond Chang after the run, confirmed here). The F2 field seeds
(20261224 + 1000d + 10L + 100a + r) coincide with the F1 seeds (20261223 + 1000d + 10L + r) when a = 0 (f = −2/3) and
the F1 run number is one higher. So F2 runs 0 and 1 at f = −2/3 are the same field instances as F1 runs 1 and 2, at all
four sizes: 8 instances, with identical conflict counts and target densities. The zero-field partners use separate
seeds (30,000,000 and up) and do not overlap. The frozen data stay unchanged; both result sets are reported:

| Set | Pairs where the stronger fields (−1/3, −2/3) were cheaper |
| --- | --- |
| All F2 pairs | 39 of 40 (97.5%) |
| Without the 8 overlapping pairs | 31 of 32 (96.9%) |

At f = −2/3 without the overlap (runs 2 to 4, three pairs per size), the field was cheaper in 3 of 3 pairs at every
size; median ratios 0.256 (16²), 0.061 (32²), 0.066 (4³), 0.057 (5³); sign test p = 0.25 each. Later experiments take
their seeds from separate, named ranges so that no two experiments can share an instance.

**Starting densities** (Raymond Chang, from the lattice bits in `matched_instances.json`): the field instances start
at 51.6–89.1% live cells and their zero-field partners at 4.7–37.5%, with no overlap. F2 matched the target density
only; the next step looks at the starting density.

**After F2:** F3, matching starting and target density together (below), before any random-field arm; then larger
sizes. Each step is fixed in writing before its first solver run.

## F3: matching starting and target density (low-activity control; frozen 23 Dec 2026, run 24 Dec after F4)

**Step 1, forward map** (`ea_field_map.py`, `field_map.csv`, `field_map_overlap.txt`; forward steps only). For each
size and field (f = 0, −1/6, −1/3, −2/3), lattices with an exact number of live cells (33 counts from 0 to n, 20
lattices each, seeds from the named range `F3-map`) were stepped forward. Leaving out the trivial all-dead and
all-alive starts, field and zero field reach overlapping target densities from the same starting count only at low
starting densities: up to about 0.25–0.38 for f = −2/3, 0.38–0.50 for f = −1/3 and 0.50–0.59 for f = −1/6, plus a thin
band near full lattices in 3D. At the rule's own starting density (0.85 in 2D, 0.67 in 3D) there is no overlap.

**Where the field acts** (`ea_field_active.py`, `field_active.txt`). On the same starting lattice, the share of target
cells the field changes (median of 10 lattices):

| Start density | f = −2/3 | f = −1/3 | f = −1/6 |
| --- | --- | --- | --- |
| 1/8 to 1/4 | 0–3% | 0% | 0% |
| 3/8 | 9–11% | 0–3% | 0–1% |
| 1/2 | 22–26% | 12–16% | 1–5% |
| 5/8 | 34–42% | 24–41% | 13–26% |
| 3/4 | 27–38% | 27–34% | 22–28% |

So the region where both densities can be matched and the region where the field changes the step barely overlap:
where a zero-field partner exists, the field has hardly acted; where it acts, zero field does not reach the same
densities. A drawn F3 at starting densities 1/8, 3/16 and 1/4 (`ea_field_f3.py`, `f3_instances.json`,
`f3_pairs.json`; seeds from the named range `F3`, exact equal live counts, tolerance 0.02, at most 500 candidates)
matched 179 of 180 pairs, mostly at the first candidate (one pair at 16², f = −2/3 unmatched). Because the field
barely acts there, those pairs would compare the two rules' backward problems on targets the field hardly shaped,
not field-shaped targets against zero-field ones. Agreed with Raymond Chang: these pairs are kept as a low-activity control under the F2 report rules, frozen now and
run after F4 so that the two do not compete for the machine. Every predecessor found is saved to
`f3_witnesses.jsonl`. Disclosure: while testing the witness saving, one real F3 pair was solved before the freeze
(16², f = −2/3, s = 1/8, run 0: 2,573 conflicts for the field instance, 7,139 for its partner, both verified).
Solving is deterministic, so the frozen run reproduces it; nothing else in F3 has been solved. The narrow window (start 3/8 for f = −2/3, 1/2 for f = −1/3) is left for a possible supplementary
study; at 32² its smallest observed target-density gaps in the map were 0.06055 and 0.07617, above the tolerance.
`field_active.csv` keeps all 960 individual measurements behind the activity table (Hamming distance per lattice and
field), not only their medians.

## F4: reciprocal same-target comparison (proposed by Raymond Chang; frozen 23 Dec 2026, 23:30 CET; run 23–24 Dec)

**Question.** Separating reachability from inversion cost: can a target made by one rule be produced by the other at
all, and where both rules can produce the same target, which one is cheaper to invert?

**Design** (`ea_field_recip.py`; Raymond Chang's figure of the four tasks):

| Item | Value |
| --- | --- |
| Lattices | sizes 16², 32², 4³, 5³; f = −2/3, −1/3, −1/6; starting density s = 1/2, 5/8, 3/4 (where the field acts); 5 per cell: 180 lattices, exactly round(s·n) live cells, seeds from the named range `F4` |
| Targets | from each starting lattice x: y_f = T_f(x) and y_0 = T_0(x); the Hamming distance is recorded per lattice |
| Tasks | A: y_f under T_f (native); B: y_f under T_0 (cross); C: y_0 under T_f (cross); D: y_0 under T_0 (native). Identical (target, rule) tasks are solved once and keep every provenance |
| Attacker | CaDiCaL 1.5.3 (pysat 1.9.dev27), 2,000,000 conflicts, the same configuration for every task, native or cross: DRAT proof recording on. Solving time and proof-checking time recorded separately |
| SAT | every predecessor verified by stepping it forward under the task's rule, and saved to `f4_witnesses.jsonl`; `python3 ea_field_recip.py verify` re-checks them all independently of the run |
| UNSAT | every UNSAT checked by drat-trim (commit 2e3b2dc0ecf938addbd779d42877b6ed69d9a985, source sha256 d834b649f437e091597f5347f259b9f681087f89ca0844d0cee250a1a1a0c2ee, 3,600 s limit). The exact CNF, the DRAT proof (both gzipped) and the checker output are kept in `f4_artifacts/`. An UNSAT decided by the encoding before solving is recorded with the cell and reported separately, not as validated |
| Outcomes | sat-verified, sat-unverified, unsat-validated, unsat-unvalidated, unsat-encoding, unknown (budget reached: no reachability result) |
| Report 1 | reachability: outcome counts of B and C per size, arm and s; native tasks that are not sat-verified listed as possible faults |
| Report 2 | inversion cost of the same target under both rules, only where both are sat-verified (A with B, C with D): medians, paired ratios, sign test on established, untied pairs. With five pairs per cell the smallest two-sided p is 0.0625, so the reading stays descriptive |

**Drawn** (`f4_instances.json`, forward steps only): 180 lattices and 716 distinct tasks of 720 (two lattices give the
same target under both rules). The field changes a median of 26% of target cells (0% to 52%).

**Pipeline check, before any study run** (separate seeds `F4-smoke`, 12² and 4³, one lattice per cell, 72 tasks): all
native tasks sat-verified; all 15 cross-task UNSATs accepted by drat-trim. drat-trim refused a real proof with half the
target removed, an empty proof, and a fake proof of a satisfiable formula. Repeated with the frozen configuration
(proof recording on every task, artifacts and witnesses kept): the same 57 SAT and 15 UNSAT outcomes, all 15 artifact
sets kept, one re-checked from the kept files alone, and all 57 witnesses re-verified.

**F4 result** (run 23 Dec 23:31 to 24 Dec 01:38 CET, cloud machine, 2 workers; `field_recip.csv`, `f4_run.log`,
`field_recip_report.txt`, `f4_witnesses.jsonl`, `f4_artifacts_manifest.sha256`). The frozen files were unchanged
after the run. Of 716 tasks: 491 sat-verified, 200 unsat-validated, 25 unknown (budget); no unverified SAT, no
unvalidated UNSAT, no UNSAT decided by the encoding. All 491 witnesses pass `verify`; all 200 UNSATs have their CNF,
DRAT proof and checker output (600 files, 910 MB, too large for the repository: kept as a separate archive, with
the sha256 of every file in the manifest). The 22 native tasks that the report lists are all unknown at the budget,
none UNSAT or unverified, so they point to cost, not to a fault: all 22 are zero-field tasks D (20 at 5³, 2 at 4³),
the case F1 already found hardest.

Reachability (cross tasks; sat-verified / unsat-validated / unknown, of 45 per size):

| Size | B: field target, zero-field rule | C: zero-field target, field rule |
| --- | --- | --- |
| 16² | 14 / 31 / 0 | 17 / 28 / 0 |
| 32² | 3 / 42 / 0 | 7 / 38 / 0 |
| 4³ | 45 / 0 / 0 | 14 / 31 / 0 |
| 5³ | 44 / 0 / 1 | 13 / 30 / 2 |

In 3D, the zero-field rule reached every field target it settled (89 of 90, one unknown), while the field rule reached
27 of 90 zero-field targets and none at f = −2/3 (0 of 30). In 2D, most targets were unreachable in both directions
(17 of 90 and 24 of 90), and again none at f = −2/3 for the zero-field targets. Every "unreachable" here is a checked
DRAT proof.

Inversion cost of the same target, where both rules have a verified predecessor (the per-cell table is in
`field_recip_report.txt`; this pooled summary by dimension was not pre-specified, so it is descriptive, without
p-values):

| | Pairs | T_f cheaper / dearer | Median ratio T_f / T_0 |
| --- | --- | --- | --- |
| 2D, field targets (A against B) | 17 | 11 / 6 | 0.86 |
| 2D, zero-field targets (C against D) | 24 | 3 / 21 | 1.15 |
| 3D, field targets (A against B) | 89 | 86 / 3 | 0.17 |
| 3D, zero-field targets (C against D) | 25 | 18 / 7 | 0.36 |

Five pairs were left out because one side hit the budget (3 with T_0 unknown, 2 with T_f unknown). Reading
(descriptive): in 3D the field rule is cheaper to invert even on the identical target, so part of the field's effect
lies in the rule, not only in the targets it makes. In 2D there is no such effect; on zero-field targets the field
rule was slightly dearer. Limits: five lattices per cell; the cost comparison only covers targets both rules can
produce, a small and selected subset in 2D; one step, small sizes, no growth verdict.

**F3 result** (control, run 24 Dec 01:38–01:50 CET after F4, resumed once after an environment restart, nothing rerun;
`field_f3.csv`, `f3_run.log`, `field_f3_report.txt`, `f3_witnesses.jsonl`). All 358 runs found a predecessor and all
were verified; nothing excluded; all 358 witnesses re-verified independently. The pair solved before the freeze was
reproduced exactly. Pooled per arm (pre-specified):

| f | Pairs | Field cheaper / dearer | Median ratio field / zero | Sign test p |
| --- | --- | --- | --- | --- |
| −2/3 | 59 | 57 / 2 | 0.372 | < 0.0001 |
| −1/3 | 60 | 24 / 36 | 1.094 | 0.155 |
| −1/6 | 60 | 16 / 44 | 1.279 | 0.0004 |

Without the pair solved before the freeze (as recomputed by Raymond Chang), f = −2/3 gives 56 of 58 pairs favouring
the field, median ratio 0.375, two-sided p = 1.19 × 10⁻¹⁴ (with it: 57 of 59, 0.372, p = 6.14 × 10⁻¹⁵). Both analyses
are reported; the early run does not change the finding.

At these low starting densities the field barely changes the target (0–3% of cells), yet the strong field (−2/3)
was still cheaper in 57 of 59 pairs, while the weak field (−1/6) was dearer in 44 of 60. This matches F4: the strong
field makes the backward problem easier through the rule itself. It does not make zero field the hardest case in
general: the weak field was dearer here, and in 2D the field rule was dearer on zero-field targets in 21 of 24 F4 pairs.

**Independent checks** (Raymond Chang): the F4 and F3 CSVs agree with their run logs (716 of 716 and 358 of 358
records), and his recomputed paired statistics agree with the reports. He has checked the witness records and the
proof-file manifest but has not yet replayed the witnesses or the DRAT proofs.

**Figures** (`figures/`, by Raymond Chang, Codebat Technologies Inc., included with permission): the field activity by
starting density (Figure 1, drawn from the earlier medians; he has offered a version with the individual
observations from `field_active.csv`), the narrow-window coverage at 32² (Figure 2) and the four-task design of F4
(Figure 3).

## Fixed files (sha256)

| File | sha256 |
| --- | --- |
| ea_field2.py | 8abfecabba9aa55dfe56b831527ffd78e832f405aafd27b76312e959178f70d9 |
| ea_field_pilot.py | ad1d7336c60628cc00a0c13cc31330f4291557c77e5842207c9656d8f07d6f9f |
| ea_field_matched.py | ffded36c3ee0ea0d6f5a093cef7fec3e374e6991ecc2fe2f4be136fa0788bd9d |
| matched_instances.json | d4244bbac9b5ecfcfb6da9dc1d1fc953d6b5ecdf65d58e66dcbfa4119b8cbe5b |
| matched_pairs.json | a50864c9b87a7d1f81897bbde1bd2396b6976a745b85dcc1b4c58e0a76fdea25 |
| field_matched.csv (F2 results) | 279035989998f7d509a6c028eb11251076b506878dc04094ff7a238f46f095d3 |
| field_matched_report.txt (F2 report) | 44e911fe6fa6135c07cd9ced84067712fb5701c4d71cd4df4c3f741744e673e2 |
| field_pilot.csv (F1 results) | 3e8f3eee54e065616cc2e1d32ed7206dc8ba6216f8fad70834e17e27d4212044 |
| field_recip.csv (F4 results) | aec90c9043a840f35526c690fb0c6cf5dabb060f09019e9ab0dc7a41c9f31670 |
| field_recip_report.txt (F4 report) | 879621d5699b293588fb6841143679d7943a70c41bbda17cc3821ae47ed457e1 |
| f4_witnesses.jsonl (F4 SAT witnesses) | fc3c078a551d56495d43f9d37c48e0889f1672930f9de8419fdb0709fd8e6674 |
| f4_artifacts_manifest.sha256 (F4 proof files) | 36e214e315a98387d165a2be892a262676b74749881ab02adda0030cdbf038df |
| field_f3.csv (F3 results) | 783cd4621812f32b080ff1a8586e66fd67cea8ca4e12c2a2166e6379b7f160d4 |
| field_f3_report.txt (F3 report) | 8a0ced7a630f513b0741185f31109d64afeb55d3a4bb112158b27c93508008eb |
| f3_witnesses.jsonl (F3 SAT witnesses) | 3c807aaadbeb6ff851b0b3b84dfb2043eb31b9d63b2b7b9cf3cf0e17c30414fa |
| ea_field_recip.py (F4, frozen) | 2ade66ae6a9502e9b3dd9916ec165735fc53267c450ae785d0f354e6a2608fd5 |
| ea_field_f3.py (F3, frozen) | b6e26924d879f8ae8838c43aaf760b71ebd0e0831352af969b38b325717ec70a |
| f3_instances.json (F3 draw) | b09012d2c0f9269cb87c75d8892873a8b22e08dfd630afc9f3854beacfd5e7ce |
| f3_pairs.json (F3 pairs) | 698d9f4b84f278e35c744f04c88126e240e393eb28f9a3953ddebd1b8eb2bb72 |
| f4_instances.json (F4 draw) | ade06b620e82458ed92ea75daa1cedaedf019f4f805c0a0ac1293f4ecec29a09 |
| ea_field_active.py | 0e59683f6d6f83f409ec4883e3fee8b4359a90d63a6dce0e21fec8b5c484e6ef |
| field_active.csv | dfa8446240b7d1d2a4458ca0310cfe28715526b7ba2c9c21a3e82b25d09a692c |
| ../escalation/ea_core.py (unchanged) | ec506a30740889a4c46cae0cbfa5face67c7923a6b11f8e44e961f19acbbe9af |

## Commands

```bash
cd experiments/field
python3 ea_field2.py check                        # the field rule and its encoding
python3 ea_field_pilot.py report field_pilot.csv  # F1 table
python3 ea_field_matched.py run field_matched.csv # F2: run (2 workers; minutes)
python3 ea_field_matched.py report field_matched.csv
python3 ea_field_active.py                       # activity check, every measurement to field_active.csv
python3 ea_field_recip.py draw                    # F4 lattices and tasks (forward only)
DRAT_TRIM=/path/to/drat-trim python3 ea_field_recip.py run field_recip.csv   # F4
python3 ea_field_recip.py report field_recip.csv
python3 ea_field_recip.py verify                  # re-check every saved SAT witness
python3 ea_field_f3.py run field_f3.csv           # F3 control, after F4
```

F2 uses 2 worker processes. Do not run it on the machine running Test 14.
