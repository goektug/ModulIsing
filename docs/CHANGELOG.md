# Changelog

### 2026-12-20: envelope forgery figures rounded the safe way

The outer tag covers 87,011 bytes at most (the largest envelope without its tag), so L = 12,431 and log2 of the per-try bound is -139.194; over a key's life, -122.194. These were printed as 2^-139.2 and 2^-122.2, slightly below the computed values; they now read 2^-139.19 and 2^-122.19. The public-key and A figures were already rounded the safe way. A comment in the conformance test named the wrong case: check C9 uses the 8-byte, 5-block envelope. The code is unchanged.

### 2026-12-20: envelope forgery figures rounded the safe way

The outer tag covers 87,011 bytes at most (the largest envelope without its tag), so L = 12,431 and log2 of the per-try bound is -139.194; over a key's life, -122.194. These were printed as 2^-139.2 and 2^-122.2, slightly below the computed values; they now read 2^-139.19 and 2^-122.19. The public-key and A figures were already rounded the safe way. A comment in the conformance test named the wrong case: check C9 uses the 8-byte, 5-block envelope. The code is unchanged.

### 2026-12-19: renamed to ModulIsing

The project is now called ModulIsing, with the subtitle In Theory (In Practice once it has been assessed and tested in an app). The README, the website, the social card, the diagram and the documents use the new name. The code follows: `maxwells_demon.py` is now `modulising.py`, `mdemon.py` is `mising.py`, the class and the Lean namespace are `ModulIsing`, and the repository and website moved to github.com/goektug/ModulIsing and goektug.github.io/ModulIsing (old repository links redirect). Only names changed; what the code does is the same. Earlier entries below keep the name the project had then.

### 2026-12-19: conformance test covers every block count

The 18 December entry said the conformance test covered every block-count class. Its 13 message lengths covered 7 of the 60 envelope block counts (5, 6, 7, 8, 11, 36 and 64). The test now adds one length for each other count, so every count from 5 to 64 blocks is checked: 80 checks instead of 27. A comment that gave a 23-byte message 9 blocks now says 6. PROOF_SKETCH.md now gives the per-block failure bound as 2^-302.46, rounded the safe way, as PROOF.md does. The code is unchanged; version 5 stays frozen.

### 2026-12-19: forgery term machine-checked

The forgery terms of the Lean theorem `final` are now bounded in Lean, for every attacker: with the three-lane polynomial tag, a uniform pre-shared key and at most `MAX_FAIL` failed tags per key, both together are at most 2 · C · (M · (2(d+1))³ / p³ + 8M/(p+1)³) (`final_tag`, in the new files Guess.lean, Forged.lean and FinalTag.lean). The first part is the envelope term of PROOF.md section 4; the second covers a try made before an honest envelope that already carries its tags, at most 2^-163 per key. Encoding.lean adds `encOf_hyps`: the code's encoding meets the theorem's hypotheses. The tags on public keys and on A stay bounded on paper. The code is unchanged; version 5 stays frozen.

### 2026-12-18: code checked against the model

New test, tests/test_conformance.py: it runs the real code and recomputes every byte of keys and envelopes from the Lean model's definitions (key rows, blocks carrying K, payload = (m and inner tag) XOR K, tags as Encoding.lean's polynomial, retire on delivery, the sender's journal). All checks pass on every block-count class, and planted deviations are caught. The code is unchanged; version 5 stays frozen.

### 2026-12-18: model brought closer to the code

The Lean model now retires a key number when an object passes the tag check, as the code erases the key after the first envelope that passes, and carries the inner tag with the message under the pad, as the code does. The proof chain (`final`) builds again with both changes. New: MaxwellsDemon/Encoding.lean checks that the code's encoding of a chunk as a tag polynomial is injective and meets the hypotheses of the tag bound. The code is unchanged; version 5 stays frozen.

### 2026-12-18: failure figure rounded the safe way

The decryption-failure bound was quoted as 2^-296.5 per envelope. The exact value is 2^-296.468 averaged over the key bits and 2^-296.287 for the worse bit, so 2^-296.5 was slightly too small to be an upper bound. The documents now say 2^-296.46 (and 2^-296.28 for the worse bit). Nothing else changes; version 5 stays frozen.

### 2026-12-18: forgery figures corrected by a factor of 8 (3 bits)

Found while checking the hypotheses of the machine-checked tag bound against the code (docs/TAG_ENCODING.md). The wire format and the code are unchanged (version 5 stays frozen); only the stated figures change.

- **The tag keys are not exactly uniform mod p.** Each lane's k and s is 8 key bytes masked to 61 bits, a value from 0 to 2^61 − 1 = p, and p acts as 0, so 0 is twice as likely as any other value. The earlier figures assumed uniform keys. The corrected bound per try is 8 · ((L + 2)/(2^61 − 1))^3: 2^-139.2 for the largest envelope (was 2^-142.2), 2^-136.9 for a public key (was 2^-139.9), 2^-127.9 for the public matrix (was 2^-130.9); over a key's life 2^-122.2 (was 2^-125.2) and 2^-119.9 per number at the sender (was 2^-122.9). Version 6 can remove the factor by reading each value from 16 bytes reduced mod p.
- **The encoding meets the theorem's hypotheses.** Distinct objects give distinct tag polynomials without constant term, every coefficient below p, degree L + 1: argued in docs/TAG_ENCODING.md and checked by six new tests in `tests/test_tags.py` on 635 chosen messages.
- **PROOF_SKETCH.md** said "8 × C × ε_WC" where the cap allows 2^17 tries per key; it now says 2^17 × C × ε_WC.

### 2026-12-13: randomness gate and public matrix, after an automated review

Found by a focused run of the Strix security agent with a local model, then reproduced and fixed by hand. The wire format is unchanged (version 5).

- **No secrets without a calibration.** Code that used the library directly (`example.py`, the documented library API, the tests) made keys, the pre-shared secret and the public matrix at the default fold 16 without any calibration: about δ ≤ 2^-28 per conversation instead of the 2^-64 target. `jitter.fill_bits` and `public_matrix` now refuse (`jitter.NotCalibrated`) until a calibration has been applied; `entropy.use_profile(folder)` applies one for library use, as the `mdemon.py` commands already did. `jitter.bits` stays available without a calibration for public research draws only.
- **The target can only be stricter.** `mdemon.py assess --target 32` used to save a calibration that the gate then honoured, printing "Randomness check passed" at about 2^-52. Now `assess` refuses targets below 64, `entropy.check` never uses a stored target weaker than 64, and the gate refuses if the bound it is about to report is above 2^-64. The hint "consider --target lower" is gone. A failed check now also withdraws any earlier calibration, and the calibration is applied only after the source passes its re-check.
- **One validity rule for the public matrix.** At setup, `public_matrix()` accepted files that the later loader refused (float, boolean or complex values, negative numbers) and silently rebuilt and overwrote a file with the wrong shape or range. Both paths now share one check; an existing matrix is reused only on request (demos and tests), never overwritten, and `mdemon.py setup` starts only from empty profile folders. The tag check was never affected: a swapped matrix was refused before and still is.
- **Clear refusals instead of crashes.** Unreadable or malformed `calibration.json`, `public_A.npy` or tag files now give an error message instead of a Python traceback. Nothing insecure happened before; the tool already refused.
- **Tests:** 24 of 24 attack checks (new: malformed or existing matrix files, 11 cases) and 24 of 24 assessment checks (new: no secrets before calibration, weaker targets refused or ignored, malformed calibration files). The tests and laptop tools calibrate once per machine through the same gate (`tests/calibrate_here.py`, kept out of git).
- **Docs:** the threat model the agent worked from, with the instructions for its focused run, is in `docs/STRIX_THREAT_MODEL.md`. The quick start gains one line, `python3 mdemon.py assess --profile demo`; the results table in `docs/USAGE.md` had pre-version-5 numbers and is corrected.

### 2026-12-11: Lean check

- securemem.py runs on macOS: core dumps off everywhere; Linux keeps PR_SET_DUMPABLE and MADV_DONTDUMP; macOS refuses debuggers with PT_DENY_ATTACH (it has neither Linux call).
- lean/Hybrid.lean checked with Lean 4.36.0 and Mathlib on the author's Mac: no errors, no `sorry`.

### 2026-12-10, evening: per-key rate limit

- Failed outer tags are rate-limited per key (8 at once, then 1 per second; FAIL_BURST, FAIL_RATE). Envelopes over the limit are dropped before the tag check and leave the key untouched. MAX_FAIL rises from 8 to 2^17, so forgery over a key's life stays at most 2^17 × 2^-142.2 = 2^-125.2. A flood no longer erases a key; it still holds back the genuine envelope while it lasts.
- Tests: 23 of 23 attack checks, including two new ones (the genuine envelope gets through after a flood; the lifetime cap erases the key).
- docs/SPEC.md finished (rate limit, exact tag formula, disjoint parts of K, conversation lifecycle, crash argument). lean/Hybrid.lean: the hybrid lemma and the 192 × C count, to be built with Mathlib.

### 2026-12-10 (v5): one bit per coefficient, for security margin

- **1-bit encoding.** Each coefficient of v now carries one bit instead of two: 0 at round(q/8) = 416 (45°), 1 at round(5q/8) = 2081 (225°), decoded by the half-circle boundaries at 3q/8 and 7q/8. Decryption failure, computed exactly with the code's own arithmetic, drops from 2^-83.5 to **2^-309.5 per coefficient** (at most 2^-296.5 per envelope).
- **Cost.** A block carries 16 bytes of K instead of 32, so an envelope has up to 64 blocks (was 32): envelopes **4.1–44 kB → 6.8–87 kB**, largest message unchanged at 952 bytes, public key unchanged at 147,493 bytes. The proof factor becomes (128 + 64) × C = 192 × C, about 0.3 bits more loss. Tag bound for the largest envelope: ε\_WC ≤ 2^-142.2.
- **Not taken:** ELL = 256 would keep envelope sizes but double every key.
- The wire format is now version 5 (`DBK5`, `DBE5`); version-4 keys and envelopes are refused. The public matrix file is unchanged.

### 2026-12-05 (v4): smaller keys and envelopes, lossless

- **12-bit packing.** Every number in a public key or an envelope is below q = 3329, so it now takes 12 bits instead of 16 (3 bytes per pair). Public key **196,645 → 147,493 bytes** (−25%); envelopes **5.4–58 kB → 4.1–44 kB**. Security, proofs and the decryption-failure bound are unchanged: the packing is lossless and the tags cover the packed bytes. The wire format is now version 4 (`DBK4`, `DBE4`); version-3 keys and envelopes are refused. The public matrix file is unchanged.
- **Tests:** the tamper tests now edit packed numbers (a check that each edit still parses and changes exactly one number); with them, 3 of 3 runs pass 21/21, and the tag, assessment and memory tests pass. Before that correction, 1 of 7 runs showed 20/21; its failing check was not captured and did not recur in the next 9 runs.
- **Equation Automata:** pre-registered tests 5–10 ([EXPERIMENTS.md](EXPERIMENTS.md)), a compact encoder that fits 4^5 in 0.7 GB (`experiments/ea_compact.py`), a fast forward step for the defender (`experiments/ea_forward.py`), and the escalation runner with a Colab notebook.

### 2026-12-04 (v3.1): per-machine randomness assessment and a tag cross-check

Prompted by Mistral's second round of feedback (Mistral AI, Le Chat, 2026; see [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md)). The scheme and its wire format are unchanged (version 3).

- **`mdemon.py assess`** measures each machine's timing noise once and stores a calibration in the profile. It uses seven of the ten SP 800-90B estimators, written from the standard in `entropy.py`; on identical data they match NIST's own tool (collision 0.836918 vs 0.836919, compression 0.846120 vs 0.846124, the rest within 0.0001). From the result it derives the health-test cutoffs and the smallest XOR fold that reaches δ ≤ 2^-64 per conversation, and prints the bound and the margin for every fold.
- **A gate before every secret.** `setup`, `receive` and `send` refuse to run without a calibration made on this machine. Each time, they recompute the cutoffs and fold from the stored min-entropy (stored cutoffs are never trusted) and re-measure the source (up to 3 tries). If it has degraded, they refuse. The continuous health tests still run on every block and stop the generator if it fails.
- **The calibrated fold on the test machine is 32** (it was 16): δ ≤ 2^-73 per conversation instead of 2^-29.6. One-time keys take about twice as long to make.
- **Finding: the assessment is capped by the estimators, not the source.** NIST's tool scores a perfect coin at about 0.85 bits per bit (0.847 on a million fair bits), and our jitter scores 0.82–0.85. So the δ bound is pessimistic by construction.
- **`tests/test_tags.py`** checks the tags against an independent plain-Python implementation: 2,030 random inputs up to 196 kB, 528 extreme keys and data, 16,288 single-bit forgeries, and the exact best forger on a small prime (it never beats (L + 1)/p). Two planted arithmetic bugs are caught; random inputs alone miss the first.
- **`tests/test_assess.py`** checks the estimators on sources with known entropy. It also checks that the gate refuses stuck, biased, correlated and periodic sources, a calibration from another machine, and an entropy below the floor. Finally, it demonstrates the blind spot: a deterministic source that looks random passes everything.
- **Fix:** the public matrix A is now generated in chunks through the same calibrated health tests. Before, it used a cruder test, and at fold 32 it ran out of memory.
- **How to verify:** a one-command check with the community lattice estimator, for reviewers (see *How to verify* in the [README](../README.md#how-to-verify)).
- **Pre-registered exponential test, current rule** (`experiments/ea_decide.py`, rule fixed before the runs). All 4 runs at 10³ were solved in 2–7 min and all 4 at 9³ in 1.6–5.5 min: **not exponential**. A slab-by-slab patch attack (`experiments/ea_patch.py`) solved 8³ in 42 s, 9³ in 97 s and 10³ in 557 s.
- **Frustrated Ising automaton** (`experiments/ea_frustration.py`, `experiments/ea_frustrated_decide.py`). In an Ising model, frustration means bonds that cannot all be satisfied at once; in Equation Automata it means cells that receive both a 0 and a 1 in one step, so the write order decides them. The von Neumann gate H controls it: at H = 1, 23–28% of cells are decided by write order, against 14% for the original. The frustrated rule (B = 12, H = 1) resists the solver far longer at every size, and its own pre-registered test is reported below. Its pre-registered intermediate-size test **favours polynomial**: 10 to 50 times harder than the original, but not exponential. A fourth pre-registered test at p = sigmoid(1/√2), the fully anisotropic 2D regime with 45% conflicted cells, is also polynomial (median 186 s at 100²). Across both 2D densities, the local growth exponent rises with lattice size, from about 1.0–1.2 to about 1.6–1.75; whether that continues is open.
- **Pre-registered test 5: no late bloom** (`experiments/ea_bloom.py`, no time limit, 48² to 160²). At 160², the median of 2.59 M conflicts matches the polynomial prediction of 2.60 M, against 32.5 M for the dividing line. All 18 instances were solved. The cost rises in steps, and part of the rise in seconds comes from memory and cache effects, not from the model.
- **Experiment: running Equation Automata backwards** (`experiments/ea_inversion.py`). 2D is not one-way: a SAT solver inverts 32 × 32 lattices in seconds, and every lattice falls into a short cycle. 3D and 4D slow the solver by large factors; in 3D the cost turns steep beyond 7³, but full-size lattices (100² to 100⁴) could not be attacked here and are listed as an open problem. Hardness tracks density near 0.5, not the first-order points. Includes an open challenge. See [EXPERIMENTS.md](EXPERIMENTS.md).

### 2026-12-04: security proofs and a randomness threat model

Prompted by feedback from Mistral's Le Chat assistant (Mistral AI, Le Chat, 2026; see [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md)). No change to the scheme or its wire format (still version 3).

- **Proofs (textbook, Section 7).** Theorem 1: confidentiality from decision-LWE, with the explicit bound Adv ≤ 128·ε(n, n) + n_b·ε(n, n + 128) + 2δ. Lemma: the exact forgery bound of the one-time tags, including how their 61-bit keys are read. Theorem 2: an attacker who controls the network gains only the tag-forgery odds on top. Insiders and composable models are listed as open.
- **Dual attack estimated** (`tools/params.py`). It is slightly cheaper than the primal attack, so the estimate drops from 2^182 / 2^165 to **2^180 classical, 2^163.5 quantum**.
- **Randomness threat model (textbook, Section 5.5).** Under independent raw bits, δ ≤ 2^-29.6 per conversation with the current 16-fold XOR, or 2^-78 with a 32-fold XOR. The section covers which attackers the health tests catch and which they don't: a bias down to about 0.68 bits per sample goes unnoticed.
- **Textbook PDF** rebuilt with typeset formulas; the previous export showed raw LaTeX.
- README and website updated to match.

### First public release

The scheme (wire format version 3), command-line tool, attack suite, memory scan, textbook and project page.
