# Experiments: can Equation Automata add to security?

Equation Automata carries no security in ModulIsing, which rests on LWE and the one-time tags alone. These experiments test, separately, whether the automaton could become a source of hardness. Every verdict below was fixed in its script before the runs. Scripts and raw results are in [`experiments/`](../experiments/).

## The machines, and what they rule out

Tests 1–10 used one cloud machine with **2 CPU cores and 8 GB of memory**. Tests 11–14 were separate follow-up experiments run on the author's **Intel Mac with 8 physical CPU cores**; their execution settings are documented in the test sections below. The machine limits the earlier cloud experiments:
The external-field experiments F1–F4 ran on a cloud machine with 2 CPU cores and 8 GB of memory, separate from the Mac running Test 14.
- **Memory caps the formula size.** Holding the 2D formula as Python lists ran out of memory at 128² and 160² (test 5 was restarted with a leaner encoder). In 4D, 4⁴ needs about 1.4 million variables per step; 5⁴ about 2.4 times more; **5D (4⁵, about 17 million variables) does not fit at all**, and 3⁵ is degenerate.
- **Two cores cap the number of runs.** At about 0.3 ms per conflict, a run with a 10 M conflict budget takes about an hour, so five instances at two sizes take a night. Week-long runs (4⁴ to test 7d's bar would need about 68 M conflicts) are out of reach, and so are full 4D size series.
- **The session stops background work when idle,** and the machine restarted once mid-test (test 8). Runs were resumed on the same fixed-seed instances, and each script records it.

So an "unsolved" or "censored" result here means "beyond this machine's budget", not "beyond any attacker". A larger machine, more instances, larger budgets and a second solver would all sharpen these verdicts.

## Pre-registered test 1: the original rule (not exponential)

Fixed before running, in `experiments/ea_decide.py`: if at least 3 of 4 runs at 10³ (1,000 cells, `equation-3D.py`, p = 6/27, 1 step) are solved within 40 minutes, growth is not exponential. Result: all 4 were solved in 2.0, 6.4, 6.7 and 6.9 min, and all 4 at 9³ in 1.6–5.5 min. **Verdict: not exponential.** The exponential fit had predicted about 3 hours at 10³. A simple patch attack, solving slab by slab with backtracking (`experiments/ea_patch.py`), was no faster: 8³ in 42 s, 9³ in 97 s, 10³ in 557 s. Smaller cube-shaped patches remain untried.

## The Frustrated Ising automaton: competing neighbourhoods tuned up

**What it is.** In an Ising model, frustration means couplings that cannot all be satisfied at once: around a triangle of antiferromagnetic bonds, at least one bond is always unhappy. Equation Automata has no energy function, so this is Ising-inspired rather than an Ising model. But its competing Moore and von Neumann conditions play the same role: a live cell writes 1s and 0s onto its neighbours, and when one cell receives both in the same step, the raster write order decides it. The **Frustrated Ising automaton** is `equation-3D.py` with the von Neumann gate lowered from H = 3 to H = 1 and the Moore threshold set to B = 12, which roughly doubles the number of such conflicted cells.

Frustration here means cells whose next state is decided by write order because they receive both a 0 and a 1 in the same step. It is controlled almost entirely by the von Neumann gate H (`experiments/ea_frustration_conflict.txt`):

| von Neumann gate H | 1 | 2 | 3 (original) | 4–6 |
| --- | --- | --- | --- | --- |
| Cells decided by write order | 23–28% | 16–19% | about 14% | about 13% |

The Moore threshold B barely matters. For H ≥ 3 the density settles at 0.219–0.221 for every B, essentially 6/27.

**Time to run one step backwards, Frustrated Ising (B = 12, H = 1) vs the original (B = 18, H = 3):**

| Lattice | Frustrated | Original |
| --- | --- | --- |
| 4³ (64 cells) | 5, 5, 28 s | 0.4–3.6 s |
| 5³ (125) | 50, 71, 183 s | 4–5 s |
| 6³ (216) | over 10 min (runs so far) | 7 s |
| 7³, 8³ | over 10 min | 9 s, 55 s |
| 9³ | over 10 min | 1.6–5.5 min |
| 10³ (1,000) | see test 2 | 2–7 min |

## Pre-registered test 2: the Frustrated Ising automaton

Fixed before running, in `experiments/ea_frustrated_decide.py`: 10³, four runs, 40-minute limit. At least 3 solved → not exponential; at least 3 timeouts and a small-size curve that fits exponential better → consistent with exponential; anything else → inconclusive. Phase A at 7³–9³ timed out everywhere. So a phase at 4³–6³ was added after seeing the data, and the deadline moved from 16:30 to 17:00; both changes are disclosed in the script.

**Phase B result:** the first 10³ run was still unsolved at 40 minutes. This showed a flaw in the design: with only two solvable sizes (4³ and 5³), both the exponential and a steep polynomial fit (cells^4) predict timeouts at 10³, so phase B could not separate them. The test was stopped and replaced by a sharper one.

## Pre-registered test 3: intermediate sizes (favours polynomial)

Fixed before running, in `experiments/ea_frust_middle.py`. Measure the Frustrated Ising automaton at 150 cells (5×5×6) and 180 cells (5×6×6), where the two models predict clearly different ratios: 3.69 if exponential, 2.06 if polynomial, dividing line 2.76. Result: 150 cells took 189 and 221 s, 180 cells 190, 292 and 317 s. The ratio of the medians is **1.42**. **Verdict: favours polynomial.** The test was stopped at 15:46 with 5 of 8 runs done; flipping the verdict would have needed both missing 150-cell runs to finish in under about 30 s, against over 3 minutes for every run so far.

**Conclusion.** Frustration makes the automaton 10 to 50 times harder to run backwards at the same size, but between 150 and 180 cells its cost grows like a polynomial, not an exponential. One caveat remains: cubes (6³ and up, all over 10 minutes) behave harder than boxes of similar size, which this test could not separate from a size effect.

## Benchmarks: median time to run one step backwards (3D, p = 6/27)

Generated by `experiments/ea_benchmarks.py` from every result file. Unsolved runs count at their time limit, so a median marked ≥ is a lower bound.

| Cells | Lattice | Original: median | unsolved | Frustrated Ising: median | unsolved |
| --- | --- | --- | --- | --- | --- |
| 64 | 4³ | 2 s | 0 of 2 | 5 s | 0 of 3 |
| 125 | 5³ | 4 s | 0 of 2 | 71 s | 0 of 3 |
| 150 | 5×5×6 | – | – | 3.4 min | 0 of 2 |
| 180 | 5×6×6 | – | – | 4.9 min | 0 of 3 |
| 216 | 6³ | 7 s | 0 of 2 | ≥ 10.0 min | 3 of 3 |
| 343 | 7³ | 9 s | 0 of 2 | ≥ 10.0 min | 1 of 1 |
| 512 | 8³ | 55 s | 0 of 1 | ≥ 10.0 min | 1 of 1 |
| 729 | 9³ | 4.8 min | 0 of 4 | ≥ 10.0 min | 1 of 1 |
| 1000 | 10³ | 6.4 min | 1 of 5 | ≥ 40.0 min | 1 of 1 |
| 1728 | 12³ | ≥ 5.0 min | 1 of 1 | – | – |

## 2D at the original size: where frustration takes effect

The original 2D rule (`equation.py`, p = cos²(π/8)) is already highly frustrated: 36–37% of cells are decided by write order at every size. Conflict clusters grow up to about 80 × 80 to 100 × 100 and then stop, at about 18–20 cells (`experiments/ea_2d_conflict.txt`). That matches the author's observation that neighbourhood and drive effects appear at 100 × 100. **A significant jump at 100 × 100.** Running 2 steps backwards took a median of about 5 s at 32 × 32, but **203 s at 100 × 100**: about 40 times longer for about 10 times the cells, and 4 times more than linear growth would give. At 100 × 100, **one of three instances was still unsolved after 10 minutes** (147 s, 203 s, unsolved), the first hard 2D instance seen. The author attributes the jump to **neighbourhood interactions and frustration**, which only take full effect once the lattice is large enough. The cluster data fits this: conflict clusters keep growing up to about 80 × 80 to 100 × 100 and level off there. The growth of the median is still polynomial: an exponential continuation of the small-lattice trend would predict years, not minutes. Whether the hard tail grows at larger sizes is an open question.

## Pre-registered test 4: the fully anisotropic regime, p = sigmoid(1/√2)

At p = sigmoid(1/√2) ≈ 0.670, the 2D rule forms long stripes along the drive axis, and about 45% of cells are decided by write order (37% at cos²(π/8)). Fixed before running, in `experiments/ea_sigmoid_decide.py`: fit polynomial and exponential curves through the medians at 32² and 64², and compare the median at 100² with the geometric mean of their two predictions (353 s).

| Lattice | Runs (2 steps) | Median |
| --- | --- | --- |
| 32² | 7, 7, 8 s | 7 s |
| 64² | 41, 37, 39 s | 39 s |
| 100² | 177 s, 186 s, unsolved after 10 min | 186 s |

**Verdict: polynomial.** The exponential fit had predicted about 18 minutes at 100². More frustration did not make the problem harder at the original size: at 100² both densities have a median near 3 minutes and one hard instance in three.

**The growth exponent rises with lattice size.** In our measurements, the local growth exponent of the attack time increased with lattice size in both density settings tested: from about 1.0–1.2 at small lattices to about 1.6–1.75 between 64² and 100² (cos²(π/8): about 1.05 from 16² to 32², about 1.6 from 32² to 100²; sigmoid(1/√2): about 1.24 from 32² to 64², about 1.75 from 64² to 100²). Each median rests on three runs. Whether this trend continues, and whether it reflects the model rather than solver or hardware effects (larger instances strain memory and caches), is open; repeating the sizes on another machine or with a second solver would separate the two. Test 5 below takes this up.

## Pre-registered test 5: is there a late bloom past 100²? (no)

The question: does the cost of inversion stay polynomial at small sizes and then turn exponential once the lattice is larger than the conflict clusters, like a late "grokking"-style change? Fixed before running, in `experiments/ea_bloom.py` (2026-12-04, 20:21 Berlin):
- **Setup:** the same 2D rule at p = sigmoid(1/√2), run 2 steps backwards. There was **no time limit**, so every instance ran until it was solved. 3 fresh instances at each of 48², 64², 80², 100², 128² and 160².
- **Primary measure:** CaDiCaL **conflicts**, which don't depend on the hardware.
- **Rule:** fit polynomial and exponential curves through the medians at 48²–80². At 128² and 160², compare each median with the geometric mean of the two predictions.

| Lattice | Conflicts (3 runs) | Median conflicts | Median time |
| --- | --- | --- | --- |
| 48² | 52 k, 132 k, 139 k | 132 k | 18 s |
| 64² | 143 k, 148 k, 166 k | 148 k | 33 s |
| 80² | 228 k, 538 k, 540 k | 538 k | 85 s |
| 100² | 635 k, 719 k, 721 k | 719 k | 164 s |
| 128² | 949 k, 2.11 M, 2.11 M | 2.11 M | 471 s |
| 160² | 2.46 M, 2.59 M, 2.79 M | 2.59 M | 938 s |

**Verdict: no late bloom; polynomial continues.** This holds on conflicts and on seconds. At 160², the polynomial fit predicted 2.60 M conflicts and the median was 2.59 M. The dividing line was 32.5 M, and the exponential fit predicted about 400 M. All 18 instances were solved, and every preimage was verified.

What the test also showed:
- **Conflicts grow in steps.** The local exponents alternate: 0.2, 2.9, 0.65, 2.2, 0.46. The overall exponent from 48² to 160² is about 1.24. Two 128² instances ended within 251 conflicts of each other (2,112,893 and 2,112,642), although their decisions and propagations differ widely. That points to the solver's restart schedule, so the steps may be a solver effect rather than a property of the model.
- **Seconds grow faster than conflicts.** Each conflict costs 139 µs at 48² and 362 µs at 160², because larger formulas strain memory and caches. Part of the rising exponent in seconds, reported under test 4, is therefore a hardware effect.
- **The solution space does not change character.** At every size, the preimage found differs from the planted lattice in 38–39% of cells, so there are many valid pasts. The jump near 64²–100² is real but finite: a step, not a phase transition into exponential cost.

*Execution note:* the first attempt ran out of memory at 128² and 160². Those 5 runs were restarted on the same instances with an encoder that streams clauses straight into the solver. Re-running one 48² instance gave the identical conflict count. Details are in the script.


## Pre-registered test 6: depth (stopped)

3D 4³ at p = 0.5, run backwards 1 to 6 steps (`experiments/ea_deep.py`). A pilot with 4 steps was not solved within 5 minutes. The test was stopped after 1 step when the machine's session ended: 1-step medians 34,444 conflicts (runs 5,954 to 141,726), and **every instance had at least 200 valid pasts** (the counting cap). **No verdict.** The number of pasts is the main obstacle: the solver never has to find *the* past, only one of very many.

## Pre-registered tests 7 and 7b: dimension (on an extrapolated rule)

One step back, generalised d-dimensional rule (`experiments/ea_dimensions.py`), p = K_d.

| Setting | 2D | 3D | 4D |
| --- | --- | --- | --- |
| Test 7, about 256 cells (16², 6³, 4⁴), median conflicts | 1,821 | 8,028 | 2,750 |
| Test 7b, side 4 (4², 4³, 4⁴), median conflicts | 24 | 1,240 | 2,750 |

**Verdicts: the factor per dimension shrinks** (7b: ×52 from 2D to 3D, ×2.2 from 3D to 4D). At 256 cells, 4⁴ costs 1.5 times 16². **Caveat, raised by the author:** the 2D and 4D rules here are extrapolations, not the author's. Only 3D reproduces `equation-3D.py`. The 4D rule drives only in the x–y plane, and the density falls with K_d (0.44, 0.22, 0.15), so its write-order conflict rate falls with dimension (0.48, 0.27, 0.14).

## Pre-registered tests 7c and 7d: the author's 4D settings (undecided)

Following the author's choices: coupling p(1−p) = K_d, the dense root (2D cos²(π/8), 3D 2/3, 4D 0.819), and a second drive plane (z–w) in 4D, which raises the 4D conflict rate to 0.77 (`experiments/ea_drive.py`, `ea_test7c.py`, `ea_test7d.py`).

| Test 7d, side 4 | 4² | 4³ | 4⁴ |
| --- | --- | --- | --- |
| Median conflicts | 19 | 36,835 | unsolved after 12–13 min (2 runs) |

The dense root made 4³ **30 times harder** than the earlier rule. The 4⁴ runs (7d) and the 7c run (p = 6/27, two planes, unsolved after 17.5 min) were stopped to free the machine. Reaching 7d's bar would have taken about a week. **Verdicts: undecided.**

## Pre-registered test 8: a logarithmic measure of growth (undecided)

Write the cost as ln C = a + c·n^α. Then α = 1 means exponential, 0 < α < 1 means between polynomial and exponential, and α → 0 means polynomial (`experiments/ea_test8.py`, 3D dense-root rule, 1 step, 7 box sizes, 5 instances each, budget 1,000,000 conflicts).

| Cells (box) | 64 (4³) | 80 | 100 | 125 (5³) | 150 | 180 | 216 (6³) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Solved within budget | 5/5 | 5/5 | 5/5 | 1/5 | 0/5 | 3/5 | 1/5 |
| Median conflicts | 139 k | 60 k | 138 k | ≥ 1 M | ≥ 1 M | 975 k | ≥ 1 M |

**Verdict: undecided.** Only 4 sizes have a median, too few to fit α. Two findings:
- **A hard wall between 100 and 125 cells.** Below it every run finishes, above it 20 of 25 do not.
- **The box shape matters, not just the cell count.** 5×6×6 was easier than 5×5×6. This led to test 9.

A Glucose check (2 runs at 4³: 341 k and 278 k conflicts) shows that CaDiCaL's tendency to finish at 137–144 k conflicts is a quirk of that solver.

## A ceiling for one step, and how to lift it (theory, not a verdict)

This is a mathematical bound, separate from the tests, and it does not decide anything about exponential hardness.

**The bound.** Running a local rule **a fixed number of steps** back on a **fixed-dimension** lattice can be done by sweeping a hyperplane through the lattice, remembering only its cross-section (dynamic programming over a tree decomposition). On an L^d lattice the cross-section has about T·L^(d−1) cells for T steps, so this attack costs at most about 2^(c·T·L^(d−1)). With T and d fixed, that is 2^(c·n^((d−1)/d)): α ≤ ½ in 2D, ⅔ in 3D, ¾ in 4D.

**How to lift it.** The bound assumes T and d stay fixed while the lattice grows. Let either grow with the lattice and it no longer applies:
- **Dimension:** each added dimension raises the ceiling toward α = 1. This is the precise sense in which the author's dimensional escalation helps. **The key idea is the author's dimensional approximation, K_d = 4/(9(d−1)).** It supplies the critical coupling for every dimension, with no new physics to work out, so the rule exists for any d: coupling p(1−p) = K_d, density at the dense root (real for every d ≥ 3, since K_d ≤ ¼ there). Escalation becomes a single parameter that the defender turns up, while the ceiling on the sweep attack rises as n^((d−1)/d). Running forwards still costs only about 3^d operations per cell.
- **Depth growing with size could, in principle, reach exponential.** With T growing like L, the cross-section term T·L^(d−1) grows like L^d = n, so the sweep attack costs 2^(c·n): fully exponential, and nothing here rules it out. Whether the automaton actually gets there (and does not, for example, fall into short cycles or multiply its valid pasts as it runs) is untested; test 6 was the first step and was cut short.

The bound also explains test 8's shape effect: a stretched box has a thin direction to sweep along. Whether a rule actually reaches its ceiling, or what happens when depth or dimension grows, is an experimental question.

## Pre-registered test 9: cubes against the ceiling

Fixed on 2026-12-05 at 01:13 Berlin, before any run, in `experiments/ea_test9.py`. Cubes only (4³, 5³, 6³) on test 8's rule and instances, budget 10 M conflicts: does the cost on cubes climb toward the one-step ceiling (ln C growing like L²) or stay polynomial (ln C growing like ln L)? **Stopped** on 2026-12-05 at 02:26 at the author's request, to move to test 10: neither first run (5³ and 6³, run 0) had finished after 72 minutes. **Verdict: none (no size complete).**

## Pre-registered test 10: escalating dimensions, 4² → 4³ → 4⁴ → 4⁵

The author's core idea: when an attack is detected, escalate the automaton from 2D to 3D to 4D to 5D, with the dimensional approximation K_d setting the coupling in every dimension (`experiments/ea_test10.py`, fixed 2026-12-05 02:39). Setup: coupling p(1−p) = K_d, dense root, one drive plane per pair of axes, 1 step, side 4. The attacker's formula uses the compact encoder (`experiments/ea_compact.py`, identical in result to the original rule), which brings 4⁵ down from over 8 GB to 0.7 GB. The defender's forward step can share partial sums too (`experiments/ea_forward.py`): 3d reads per cell instead of 3^d (5D: 15 instead of 242), 0.52 ms per step at 4⁵.

**Cloud machine (2 cores, 8 GB), budget 10 M conflicts:**

| Lattice | Run 0 | Run 1 | Run 2 |
| --- | --- | --- | --- |
| 4² | 37 | 271 | 87 |
| 4³ | 138,105 | 8,651 | 144,266 |
| 4⁴ | ≥ 10 M (unsolved) | ≥ 10 M (unsolved) | stopped |
| 4⁵ | ≥ 10 M (unsolved) | stopped | not started |

**Pilot on the author's computer** (one run per dimension, run 0; `escalation.py` from the Colab notebook, budgets climbing 10 → 20 → 40 → 80 → 160 → 320 M conflicts with checkpoints). Stopped by the author on 2026-12-05 at 20:01, after both 4⁴ and 4⁵ had passed 80 M conflicts unsolved. Results, from the run's log:

| Lattice | Result | Time |
| --- | --- | --- |
| 4² | found at 37 conflicts | 0 s |
| 4³ | found at 138,105 conflicts | 8 s |
| 4⁴ | unsolved at 10 M, 20 M, 40 M, 80 M conflicts | 0.7 h, 1.7 h, 5.7 h, 15.7 h |
| 4⁵ | unsolved at 10 M, 20 M, 40 M, 80 M conflicts | 0.8 h, 1.8 h, 5.2 h, 13.3 h |

The time per doubling of conflicts grew from ×2.3 to ×2.9 and then eased to ×2.6 (4⁵); for 4⁴ it went ×2.5, ×3.2, ×2.8. Pilot lean (rule of test 10, one run): f_23 = 311; f_34 ≥ 48 (the bar is 311); f_45 has no meaning, since 4⁴ and 4⁵ both stopped at the same 80 M lower bound. **Pilot verdict: undecided.** Reaching the bar at 4⁴ would take about 515 M conflicts, and the full test needs runs 1 and 2 as well.

| | |
| --- | --- |
| Computer | the author's Mac: 1 processor, 8-core Intel Core i9, 2.4 GHz, 32 GB of memory |
| Settings | `ESC_RUNS=1` (pilot: run 0 only), `ESC_WORKERS=2` (4⁴ and 4⁵ in parallel, one core each), `caffeinate -i` (no sleep) |
| Software | macOS Tahoe 26.5.2; Python 3.12; python-sat 1.9.dev25 (CaDiCaL 1.5.3 selected by name, as on the cloud machine) |
| Started | 2026-12-05 04:05 Berlin |
| Reproducibility check | 4² run 0: 37 conflicts and 4³ run 0: 138,105 conflicts, identical to the cloud machine |

A pilot with one run per dimension shows a lean, not test 10's pre-registered verdict (which uses the median of 3 runs).


## Follow-up solver experiments: Tests 11–13

Tests 11–13 are separate, later experiments. They use physical CPU-timing jitter to generate fixed instances, the compact SAT encoding, and two SAT solvers. Their measured costs are **empirical solver costs**, not proofs of the asymptotic complexity of the predecessor problem.

### Solver versions, encoding, and verification

| Component | Version / setting |
| --- | --- |
| CaDiCaL | 1.5.3 (`cadical153`) |
| Glucose | Glucose 4 (`glucose4`) |
| Python interface | `python-sat`, `pysat.solvers.Solver` |
| Encoding | Compact SAT encoding (`compact_step`) |
| Verification | Reference forward rule (`drive_step`) |
| Other solver | MapleChrono excluded from Test 13 after a pilot run failed to finish within the pilot's practical time window |

The instance-generation and reuse procedure is:

1. Generate a random starting lattice using the physical-jitter source, `jitter.bits`.
2. Convert the generated bits into cell states using the experiment's density parameter \(p\).
3. Calculate the target configuration by applying the forward automaton rule (`drive_step`).
4. Save the starting and target configurations in `instances.json`.
5. Give both solvers the same saved instances.

**Seed policy:** no deterministic PRNG seed was specified. The instances were generated before solving, saved, and never redrawn. Independent comparisons should therefore use the supplied `instances.json` files rather than regenerate the instances. The `jitter.py` source is in the repository root. Physical timing jitter and its health tests do not, by themselves, constitute a proof of entropy or cryptographic randomness; exact reproducibility comes from preserving the generated instances and the source/version used to create them.

### Experiment-wide settings

| Setting | Test 11 | Test 12 | Test 13 |
| --- | --- | --- | --- |
| Dimension | 3D | 2D, 3D, 4D | 4D |
| Instances per size/dimension | 9 | 5 | 9 |
| Boundary conditions | Periodic | Periodic | Periodic |
| Encoding | Compact | Compact | Compact |
| Coupling | 3D setting, \(K_3=2/9\) | Dimension-dependent | \(K_4=4/27\) |
| Density | Dense root, \(p=2/3\) | Dense root of \(p(1-p)=K_d\) | Dense root, \(p=0.819\) |
| Density source | Physical jitter | Physical jitter | Physical jitter |
| Solvers | CaDiCaL 1.5.3, Glucose 4 | Same | Same |

### Test 11: 3D within-dimension scaling

Test 11 measures solver cost as the 3D lattice volume increases, with the dimension fixed at three.

| Parameter | Setting |
| --- | --- |
| Jitter source | `jitter.py`, via `jitter.bits` |
| Random seed | None; saved instances are reused |
| Bits requested | 16 per cell |
| Alive probability | \(p=2/3\) |
| Instances | 9 per lattice size |
| Lattice sizes | \(4×4×4\), \(4×4×5\), \(4×5×5\), \(5×5×5\), \(5×5×6\), \(5×6×6\), \(6×6×6\) (64–216 cells) |
| Solvers | CaDiCaL 1.5.3, Glucose 4 |
| Conflict budget | 50,000,000 per run |
| Encoding | Compact (`compact_step`) |
| Boundaries | Periodic |
| Verification | Reference rule (`drive_step`) |
| Machine | Author's Intel Mac, 8 physical cores |
| Workers | `T11_WORKERS`, default 3 |

One forward step is used. The drive is the x-y plane. Each starting instance is generated once and saved before solving. Runs reaching the conflict budget are censored; a size's median is censored if fewer than a majority of its nine runs solve within budget.

| Lattice | Cells | CaDiCaL median conflicts | Glucose median conflicts |
| --- | ---: | ---: | ---: |
| 4×4×4 | 64 | 129,475 | 329,209 |
| 4×4×5 | 80 | 175,625 | 949,489 |
| 4×5×5 | 100 | 555,255 | 6,850,019 |
| 5×5×5 | 125 | 959,437 | 25,101,949 |
| 5×5×6 | 150 | 2,137,751 | ≥50,000,000 (censored) |
| 5×6×6 | 180 | 9,346,717 | ≥50,000,000 (censored) |
| 6×6×6 | 216 | ≥50,000,000 (censored) | ≥50,000,000 (censored) |

**Registered verdict:** CaDiCaL: exponential under the test's pre-registered comparison; Glucose: undecided because of censoring. The combined two-solver verdict remains undecided because the solvers do not both meet the criterion.

### Test 12: dimensional escalation, 2D → 3D → 4D

Test 12 asks whether the escalation from 3D to 4D maintains the cost increase observed from 2D to 3D. Side length is four, one forward step is used, and boundaries are periodic.

| Parameter | Setting |
| --- | --- |
| Side length | 4 |
| Dimensions | 2D, 3D, 4D |
| Coupling | 2D: \(1/8\); 3D: \(6/27\); 4D: \(4/27\) |
| Drive planes | 2D: x-y; 3D: x-y; 4D: x-y and z-w |
| Density | Dense root of \(p(1-p)=K_d\) |
| Starting configurations | 5 per dimension |
| Solvers | CaDiCaL 1.5.3, Glucose 4 |
| 2D/3D conflict budget | 512,000,000 per run |
| 4D conflict budget | Per solver, \(\max(512{,}000{,}000,\lceil C_3^2/C_2\rceil)\) |
| 4D time limit | 13 days after budgets were fixed |
| Execution | 10-million-conflict chunks; learned clauses retained between chunks |
| Workers | 6 for 2D/3D; 10 for 4D |
| Machine / priority | Author's Intel Mac, 8 physical cores; 4D jobs at `nice 19` |

The 4D budget was extrapolated from the 2D and 3D costs. The report records a very large calculated 4D budget, especially for CaDiCaL because the 2D reference cost was near zero. Runs are censored when they reach their conflict budget or the 4D deadline.

| Dimension | Cells | CaDiCaL median conflicts | Glucose median conflicts |
| --- | ---: | ---: | ---: |
| 2D | 16 | 0 | 58 |
| 3D | 64 | 190,332 | 520,426 |
| 4D | 256 | No verified median in the report | No verified median in the report |

**Status and data reconciliation note:** the stopped-test report (`ea_test12_stopped.md`) says the experiment stopped before any 4D run, but the CSV files contain three completed 4D CaDiCaL rows. A likely explanation: worker processes kept running after the main program was stopped (seven such orphaned workers, started on 17 Dec in the experiments folder, were found and ended on 20 Dec), and wrote those rows. Their timestamps are to be checked against the stop time before they are reported. Either way the test has no verdict: it was stopped, and its 4D budget could not have been reached.

### Test 13: 4D within-dimension scaling

Test 13 measures volume scaling with dimension fixed at four. It uses coupling \(K_4=4/27\), dense-root density \(p=0.819\), x-y and z-w drive planes, periodic boundaries, and one forward step.

| Parameter | Setting |
| --- | --- |
| Dimension | 4D |
| Coupling | \(K_4=4/27\) |
| Density | \(p=0.819\), dense root |
| Drive planes | x-y and z-w |
| Instances | 9 per lattice size |
| Conflict budget | 100,000,000 per run |
| Start deadline | No new run starts later than 120 hours after the first `run`; started runs finish or hit budget |
| Censoring | Budget reached, or a run not started by the deadline |
| Median | Across the 9 planned instances; censored if fewer than a majority solve |
| Machine | Author's Intel Mac, 8 physical cores |
| Workers | `T13_WORKERS`, default 14; low-priority execution |

MapleChrono was excluded after a pilot in which a 192-cell run did not finish within more than three hours at the pilot's observed speed. The 120-hour deadline is a start deadline: a run started before it is allowed to finish or hit its conflict budget.

| Lattice | Cells | CaDiCaL median conflicts | Glucose median conflicts |
| --- | ---: | ---: | ---: |
| 3×3×3×3 | 81 | 39,371 | 62,475 |
| 3×3×3×4 | 108 | 140,491 | 229,945 |
| 3×3×3×5 | 135 | 435,743 | 583,090 |
| 3×3×4×4 | 144 | 857,899 | 2,880,642 |
| 3×3×3×6 | 162 | 654,013 | 1,076,008 |
| 3×4×4×4 | 192 | 12,433,450 | ≥ 100,000,045 (censored: 7 of 9 reached the budget) |

All 108 runs have ended. Every CaDiCaL run was solved and verified. Glucose solved every run up to 162 cells and 2 of 9 at 192 cells (13,526,382 and 23,758,387 conflicts); the other 7 reached the 100 M-conflict budget between 21 and 23 December and are censored observations, kept with their conflict counts and elapsed times.

Fits through the medians, as pre-registered (R = RSS_P / RSS_E; a censored size enters only as a lower bound):

| Solver | Exponential fit, ln C = a + b·n | Polynomial fit, ln C = a + k·ln n | R | Censored size |
| --- | --- | --- | ---: | --- |
| CaDiCaL | 6.594 + 0.04774 n (RSS 1.275) | −15.994 + 5.966 ln n (RSS 2.082) | 1.633 | none |
| Glucose | 7.856 + 0.04150 n (RSS 1.625) | −10.427 + 4.890 ln n (RSS 1.409) | 0.867 | 192 cells: lower bound 100,000,045 exceeds the polynomial fit's prediction, which excludes the polynomial model |

**Registered verdicts, reported together: CaDiCaL: UNDECIDED; Glucose: UNDECIDED.** For CaDiCaL the exponential fit is better but by less than the registered factor of 2. For Glucose the censored 192-cell size rules out the polynomial model, but the five solved sizes do not establish the exponential one. Neither solver gives an exponential verdict, and there is no combined verdict.

The 144-cell sizes stand out: 3×3×4×4 costs more than the larger 3×3×3×6 for both solvers (CaDiCaL 857,899 vs 654,013; Glucose 2,880,642 vs 1,076,008). Shape and volume are confounded here, which is what Test 14 takes up.

*Execution note:* from 18 to 20 December, seven worker processes left over from an earlier stopped run (started 17 Dec, parent process gone) shared the CPU with test 13 until they were ended on 20 Dec at 09:49. Conflict counts, the measure of the verdict, are unaffected; elapsed times in that period are longer than on an otherwise idle machine.

The 162-cell median is lower than the 144-cell median despite the larger volume. These are different box shapes (\(3×3×3×6\) versus \(3×3×4×4\)); volume and shape are therefore confounded. This observation motivates matched-volume shape comparisons, but does not by itself establish a shape effect.

### Interpretation boundary

Tests 11 and 13 are within-dimension volume-scaling experiments: Test 11 fixes dimension at 3D, and Test 13 fixes it at 4D. They do **not** establish scaling with the number of dimensions. Test 12 is the dimensional-escalation experiment, but its 4D record requires reconciliation. More generally, an exponential-looking fit over a finite range and under particular solver, encoding, instance, and hardware conditions is evidence about observed solver cost—not a proof of an exponential lower bound for the underlying predecessor problem.



## Test 14: fixed-volume 4D geometry comparison (complete)

**Status: protocol frozen on 23 December 2026 before any instance was drawn (commit e62591c03b3ac1a3927966b6441ed4d130faf3b804cc9286507c93b3476d1c2b; `instances.json` sha256 4b2c957cfed628979cf73f542de9ad67521057ebde822f4735a8e2345b362269); both stages run on 23–24 December 2026. Results below.** The script is `experiments/ea_test14.py`; the detailed protocol is `ea_test14_protocol.md`.

Test 14 asks whether lattice geometry affects SAT solver performance when cell count is held fixed. It is not a scaling-law test and will not calculate an exponential/polynomial verdict.

| Pair | Geometry A | Geometry B | Cells | Intended contrast |
| --- | --- | --- | ---: | --- |
| A | 3×3×4×4 | 3×4×3×4 | 144 | Moves a side length of 4 from axis 2 to axis 1, across the x-y / z-w drive-plane partition. |
| B | 3×3×3×8 | 3×3×4×6 | 216 | Changes the shape within the z-w axis pair while holding volume fixed. |

The fixed setting is inherited from Test 13: 4D, \(K_4=4/27\), dense-root density \(p\approx0.819\), x-y and z-w drive planes, one forward step, periodic boundaries, compact encoding (`compact_step`), and reference-rule verification (`drive_step`). Solvers are CaDiCaL 1.5.3 and Glucose 4. The proposed conflict budget is 100,000,000 per run, matching Test 13.

The instance design is paired by volume. For each replicate, one starting-state bitstring is drawn from `jitter.bits` (16 bits per cell, no deterministic PRNG seed) and reused for both geometries in that pair. The target is recomputed separately for each shape. Starting states and targets are saved before solving; both solvers use the same saved instances.

Proposed sample sizes are 9 paired configurations for the 144-cell comparison and 3 paired configurations for the 216-cell comparison. The latter is an exploratory pilot only, reflecting the long Test 13 Glucose runs at 192 cells. Any larger 216-cell confirmatory study should be separately preregistered before generating additional instances.

Primary measurements are verified completion proportion and median conflicts; a median is reported as exact, as a lower bound or as an interval, depending on where its censored and stopped runs could lie. Execution time is secondary. The script also records encoding time, CNF variable count, encoding-clause count, target-imposing clause count, and total clause count. Paired conflict ratios are reported only for replicates completed and verified in both geometries. No scaling fit is performed; censored runs are reported as lower bounds, not exact costs.

Agreed with Raymond Chang: 9 runs at 144 cells, 3 pilot runs at 216 cells, 100 million conflicts per run, two stages (144 cells, then the 216-cell pilot) each with its own 120-hour start window, and 8 workers fixed within each stage, subject to a resource check after Test 13. Test 14 is a combined geometry comparison: in the 144-cell pair, the drive plane and the write order change together. The 216-cell pilot must not be presented as a confirmatory geometry result.


### Test 14 results

Both stages ran with 8 workers and a budget of 100,000,000 conflicts. Stage 144 ran from 12:20:45 to 15:19:15 CET on
23 December; stage 216 from 15:46:04 on 23 December to 00:07:41 on 24 December. All 48 runs found a predecessor and
all were verified; none was censored or stopped, so every median is exact. No scaling fit and no verdict, as
registered.

| Pair | Solver | Shape A median | Shape B median | Median paired ratio A / B | Pairs favouring A | Sign test p (two-sided) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 144: 3×3×4×4 against 3×4×3×4 | CaDiCaL | 1,809,312 | 1,994,847 | 0.841 | 5 of 9 | 1.00 |
| 144: 3×3×4×4 against 3×4×3×4 | Glucose | 2,406,461 | 3,161,087 | 0.651 | 6 of 9 | 0.508 |
| 216: 3×3×3×8 against 3×3×4×6 | CaDiCaL | 891,963 | 3,750,990 | 0.238 | 3 of 3 | 0.25 |
| 216: 3×3×3×8 against 3×3×4×6 | Glucose | 3,009,213 | 30,419,375 | 0.128 | 3 of 3 | 0.25 |

The two shapes of each pair give almost the same formula: 76,269 against 76,125 variables at 144 cells, and 114,617
against 114,619 at 216 cells, with clause counts within 0.2%.

**144 cells (9 pairs).** Both solvers lean towards 3×3×4×4 being cheaper, but the per-pair ratios scatter widely
(0.35 to 2.72 for CaDiCaL, 0.31 to 3.37 for Glucose) and the sign tests are far from significant. No geometry effect
is shown. In this pair the drive plane and the write order change together, so even a clear difference could not be
attributed to one of them.

**216 cells (3-pair pilot).** 3×3×3×8 was cheaper than 3×3×4×6 in all three pairs for both solvers: per-pair ratios
0.62, 0.24 and 0.086 for CaDiCaL, 0.16, 0.087 and 0.13 for Glucose. The longest run, Glucose on 3×3×4×6, took
34,416,746 conflicts (about 8.4 hours). With three pairs the smallest possible two-sided p is 0.25. This is a pilot:
it suggests that the shape within the z-w pair matters at fixed volume, and any confirmatory 216-cell study must be
registered separately before new instances are drawn.

Wall-clock times are recorded but not compared. Raymond Chang checked all 48 records against both stage logs,
confirmed the `instances.json` hash against the frozen value, and recomputed the medians, ratios and sign tests.

## External field: exploratory experiments F1–F4 (23–24 December 2026)

A separate line of work, suggested by Raymond Chang and kept apart from Test 14, adds a uniform static field to the 2D
and 3D escalation rule (birth iff g > B − δ, survival iff g ≤ B + δ, field f = δ/B) and asks how it changes the cost
of one step backwards. All four experiments are exploratory: small sizes (16², 32², 4³, 5³), one step, CaDiCaL with a
2,000,000-conflict budget, every predecessor verified, no growth verdict. Protocol, scripts, data, hashes and
disclosures are in `experiments/field/README.md`.

| Step | Question | Result (descriptive) |
| --- | --- | --- |
| F1 | Same start under every field (7 arms, 3 lattices) | Zero field was the hardest arm at every size; fields of a sixth of the threshold or more made instances easier, often by two orders of magnitude. Field and target density were confounded. |
| F2 | Zero-field partner with matched target density (negative arms, 60 pairs) | The stronger fields (−1/3, −2/3) were still cheaper in 39 of 40 pairs (31 of 32 without 8 pairs that, by a seed overlap found by Raymond Chang, repeated F1 instances). Weak field −1/6: no consistent direction. Starting densities did not overlap (field 51.6–89.1%, partners 4.7–37.5%). |
| F3 | Starting and target density both matched (low densities, 179 pairs; low-activity control) | The field changes only 0–3% of target cells there, yet f = −2/3 was cheaper in 57 of 59 pairs (p = 6.1 × 10⁻¹⁵; 56 of 58, p = 1.2 × 10⁻¹⁴, without one pair solved before the freeze); f = −1/3 mixed (24 of 60, p = 0.155); f = −1/6 dearer in 44 of 60 (p = 0.0004). |
| F4 | Reciprocal same-target design (Raymond Chang): each target inverted under both rules, 180 lattices, 716 tasks | Reachability: in 3D the zero-field rule reached 89 of 90 field targets it settled, the field rule 27 of 90 zero-field targets (0 of 30 at f = −2/3); in 2D most targets were unreachable both ways. All 200 UNSAT results are DRAT proofs checked by drat-trim. Same-target cost: in 3D the field rule was cheaper on 86 of 89 field targets (median ratio 0.17) and 18 of 25 zero-field targets; in 2D no such effect (11 of 17; 3 of 24). |

Reading: a strong negative field makes the backward problem easier, and F3 and F4 indicate that part of this comes
from the rule itself, not only from the targets it produces; the effect is clear in 3D and absent or reversed in 2D.
This does not make zero field the hardest case in general: the weak field (−1/6) was dearer in 44 of 60 F3 pairs, and
in 2D the field rule was dearer on zero-field targets in 21 of 24 F4 pairs. What the results support is narrower: a
strong field lowers the cost, clearly in 3D, while a weak field can raise it. In F4 the native zero-field tasks were
the costliest (22 in 3D reached the budget, against none for the field rule), but that is a statement about these
targets and sizes, not about every field.
Raymond Chang checked the F4 and F3 CSVs against their run logs and recomputed the paired statistics; the witnesses and
DRAT proofs have not yet been replayed independently.
Barahona's result that a field makes 2D spin-glass ground states NP-hard (1982,
[doi:10.1088/0305-4470/15/10/028](https://doi.org/10.1088/0305-4470/15/10/028)) concerns particular spin-glass problems,
not this predecessor problem, and these results neither test nor contradict it.

## Background and earlier sweeps

**Question.** Is it hard, given the lattice after T steps, to find any starting lattice that leads to it? If so, the automaton would be a candidate one-way function and could carry part of the security (for example in one-time signatures); if not, it cannot. Random constraint problems become hard exactly where their transition turns first-order (Monasson, Zecchina et al., *Nature* 1999), so the first-order points sin²(π/8) and cos²(π/8) were tested alongside β_c.

**Method** (`experiments/ea_inversion.py`). The exact rule, including the raster write order, the threefold z loop and the floating-point threshold (1 − p)·p, is turned into SAT clauses. That encoding is checked against the original code in 2D and 3D. An off-the-shelf solver (CaDiCaL) plays the attacker. Every preimage found is verified by running it forwards. Raw results: `experiments/ea_inversion_*.csv`.

**2D: not one-way.**

| Lattice (T = 2 steps) | 8 × 8 | 16 × 16 | 24 × 24 | 32 × 32 |
| --- | --- | --- | --- | --- |
| Median time to run backwards (14 densities × 3 runs) | 0.06 s | 1.0 s | 1.9 s | 4.7 s |

- **All 168 solved; time grows polynomially** (about cells^1.3). More steps cost more (12 × 12: median 0.03 s at T = 1, 6 s at T = 6), but never escape.
- **Within 10 to 100 steps, every 2D lattice falls into a fixed point or a short cycle** (period 1 to 12). From then on, running it backwards is trivial: step around the cycle to the right phase.
- **The solver nearly always found a different starting lattice** from the original (166 of 168). The map loses a great deal of information.

**3D: harder for the solver, at tiny sizes.** Time to run 2 steps backwards; t/o = no answer within 120–150 s:

| Initial density p | 4 × 4 × 4 | 5 × 5 × 5 | 6 × 6 × 6 |
| --- | --- | --- | --- |
| 0.1464 = sin²(π/8) | 5 s, 5 s | 12 s, 83 s | 119 s |
| 0.2222 = 6/27 | 7 s, 8 s | 34 s, t/o | t/o |
| 0.5 | 53 s, t/o | t/o, t/o | t/o |
| 0.8536 = cos²(π/8) | 9 s, 55 s | t/o, t/o | t/o |

- **Why 3D differs.** The 3D rule lets the previous lattice show through, and the original starts from an empty one. A state on a cycle is therefore not a valid starting point, so the cycle shortcut fails.
- **What it means.** This is suggestive, not evidence of hardness. The sizes are tiny, and many functions that defeat generic solvers fall to attacks that exploit their structure. The next tests would be longer limits, a step-by-step attack that exploits the rule's locality, and counting preimages.

**Higher dimensions** (`experiments/ea_dimensions.py`). The 3D rule is generalised to d dimensions: births above 2·3^(d−1), face counts against 3^(d−2), von Neumann condition h ≥ d, and p = K_d = 4/(9(d−1)) for both density and threshold, as in the 3D code. At d = 3 it reproduces `equation-3D.py` exactly. Time to run backwards, with a 120 s limit:

| Cells | 2D | 3D | 4D |
| --- | --- | --- | --- |
| about 64 (8², 4³, 3⁴), 2 steps | 0.1 s | 14 s | 2.4 s (3⁴ is degenerate: every neighbourhood covers the whole lattice) |
| 256 (16², 6³ = 216, 4⁴), 2 steps | 3.1 s | t/o | t/o (even 1 step: t/o) |

Running forwards stays cheap: 27 ms for 2 steps of 4⁴ in plain Python. So adding dimensions makes the attacker's generic solver fail much sooner while the defender barely notices. This is the asymmetry a one-way function needs, but only against this attack, at these sizes, and with no proof.

**Which knob grows the attacker's cost?** (`experiments/ea_scaling.py`, 3D at p = K₃ unless noted, two runs each):

| Knob | Measurement | Growth |
| --- | --- | --- |
| Lattice size, 1 step | 4³: 0.4–3.6 s · 5³: 4–5 s · 6³: 7 s · 7³: 9 s · 8³: 55 s · 10³ and 12³: not solved in 5 min | slow up to 343 cells, then steep |
| Number of steps, 4³ | 1: 0.4–3.6 s · 2: 7–14 s · 3: 80–227 s · 4: 60–86 s | rises, then saturates: each step loses information, so preimages multiply |
| Dimension, 1 step | 3D 6³ (216 cells): 7 s · 4D 4⁴ (256 cells): 42–229 s · 4D 5⁴ (625 cells): not solved in 10 min | a large factor; 4D at 625 cells beats a 10-minute limit |
| Density, 1 step at 5³ | p = K₃: 4–5 s · p = 0.5: 14–250 s | hardest near 0.5 |

**The defence hypothesis (open).** The defender adds dimensions and lattice size. Running forwards costs cells × 3^d × steps, which stays polynomial and cheap: 27 ms for 2 steps of 4⁴. The claim to test is that the attacker's cost grows exponentially at the same time. The evidence so far is mixed:
- **Dimension:** a large factor (4D is 6 to 30 times slower than 3D at similar size), but still solved in minutes.
- **Lattice size:** in 2D it does not protect: the original's full 100 × 100 falls in 24 s (1 step) and 203 s (2 steps). In 3D, growth is slow up to 7³, then steep: 8³ took 55 s, and 10³ and 12³ beat a 5-minute limit. In 4D, 5⁴ beat a 10-minute limit.
- **Steps:** cost saturates after about 3 steps.

**Status after the pre-registered tests:** the original rule is not exponential, and the Frustrated Ising automaton is much harder but favours polynomial growth. So Equation Automata carries no security in this scheme. ModulIsing rests on LWE and the one-time tags alone. The open challenge and the open problem below remain.

**Open challenge** (`experiments/ea_challenge.json`). Three targets: 3D 5³ at p = 0.5, 3D 6³ at p = K₃ and 4D 4⁴ at p = K₄, each after 2 steps. Their starting lattices came from physical timing noise and were discarded, so nobody holds a shortcut. Any starting lattice that reproduces a target counts; check it with `python3 experiments/ea_challenge.py verify <name> <file>`.

## Open problem: attack Equation Automata at full size with a local patch attack

The runs in the original repositories use side 100: 100² = 10,000 cells in 2D and 100³ = 1,000,000 in 3D. In 4D, side 100 would be 100⁴ = 100,000,000 cells; a lattice with the same 10,000 cells as the 2D runs is 10⁴. **Only the 2D case could be attacked here, and it fell in minutes.**

| Lattice | Cells | SAT variables for 1 step (measured rate) | Status |
| --- | --- | --- | --- |
| 2D 100 × 100 (the original `equation.py`, p = cos²(π/8)) | 10,000 | 1.1 million (1 step), 2.2 million (2 steps) | **attacked here: 1 step in 24 s; 2 steps median 203 s, 1 of 3 unsolved after 10 min** |
| 3D 100³ | 1,000,000 | about 660 million (about 660 per cell) | far beyond an 8 GB machine |
| 4D 10⁴ | 10,000 | about 55 million (about 5,500 per cell) | beyond an 8 GB machine |
| 4D 100⁴ | 100,000,000 | about 5.5 × 10¹¹ | no computer can hold the encoding |

**Why the attack could not be run.**
- **Size:** a generic SAT attack encodes the whole lattice. The variable count grows with cells × 3^d, so the encodings above exceed this machine's 8 GB, and the largest exceed any machine.
- **Solver time:** already at 10³ and 12³ in 3D, one step was not solved within 5 minutes, nor was 4D 5⁴ within 10 minutes.

**Why "too big to encode" is not security.** The rule is local: each cell after one step depends only on cells at most 2 away. A smarter attacker would invert small overlapping patches and stitch them together. That patch attack's cost may grow only in proportion to the number of cells, whatever the dimension. A simple slab-by-slab version was tried on the original 3D rule (`experiments/ea_patch.py`: 8³ in 42 s, 9³ in 97 s, 10³ in 557 s; 12³ not within 9 minutes). It still encodes the whole lattice, so it cannot reach 100³. A truly local patch attack, which encodes only one patch at a time, and any patch attack on the Frustrated Ising rule remain untried. They should be run before anyone calls the full-size targets hard.

**The open question: a truly local patch attack.** After one or two steps, every cell depends only on cells a few places away. So an attacker never needs the whole lattice in memory: encode one small window, solve it, fix the cells that can no longer change, slide the window on, and backtrack when two windows disagree. The memory stays the same at any size, and the time may grow only in proportion to the number of cells. The open question is:

> **Can a truly local patch attack run Equation Automata backwards at full size (3D 100³ and 4D 10⁴; 2D 100² already falls to the plain solver in minutes), for the original rule and the Frustrated Ising rule, at 1 or 2 steps?**

- **If yes:** the automaton is not a one-way function at any size, and the open challenge falls with it. "Yes" means a verified preimage for each target within **24 hours on one machine with 8 GB of memory**, with time growing at most polynomially in cells across at least three lattice sizes.
- **If it fails, or its cost grows exponentially with window size or lattice size:** that would be the first real evidence that frustration, dimension and size protect the automaton.

The slab attack in `experiments/ea_patch.py` is a starting point but not the answer, because it still encodes the whole lattice.

**Suggested setup, so attempts can be compared.** Sweep cube-shaped windows from 4³ to 8³, overlapping their neighbours by **2 × T cells** for T steps: after one step a cell depends on cells up to 2 away, so that overlap is the least that keeps windows consistent. A window much smaller is underdetermined and backtracking explodes; one much larger defeats the point. For each attempt, report the window size, the overlap, the number of backtracks, the time and the peak memory. Attempts, code and timings are welcome as issues or pull requests; the published challenge targets (`experiments/ea_challenge.json`) are the place to start.

**The physics points are not where the hardness is.** In both 2D and 3D, the hardest instances sit near p = 0.5, where the starting lattice carries the most information. sin²(π/8) is among the easiest densities, and β_c is no harder than its neighbours.

**A physics side result.** Transients are shortest at the first-order points and longest near 0.44–0.5, up to 98 steps at 32 × 32 in 2D. In 3D they reach 552 steps, with cycles of up to 1,680 steps at 16³. That is consistent with critical slowing down near β_c.
