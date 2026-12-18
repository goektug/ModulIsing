# Maxwell's Demon: proof (version 5)

Status: draft. Nobody outside the project has checked it. It is written so that every step can be checked, and later machine-checked in Lean (section 10). It addresses the point raised in feedback on the NIST PQC Forum: the joint distribution of the secrets across the 128 rows and C keys that share A, and whether each simulation in the hybrid argument is sound. Once checked, it replaces the confidentiality section of [PROOF_SKETCH.md](PROOF_SKETCH.md).

Short answer to that point: the simulations are sound only after the receiver's secret keys have been removed from the attacker's view. In the real game, decryption outcomes depend on all 128 rows of a key, and a reduction that has embedded an LWE challenge in one row cannot compute them. The sketch skipped this. Here it is closed by two explicit hops before the hybrids: authentication (section 4) and correctness (section 5). After them, the view depends on the secrets only through the public keys, and conditioned on A the rows are independent. That conditional independence is what each simulation uses (sections 6 and 7).

## 1. Setting and notation

q = 3329, n = 768, ℓ = 128, χ = centred binomial with η = 2 on Z_q. One installation has one public matrix A and C keys (conversations). An envelope has at most 64 blocks.

- A ← U(Z_q^{n×n}).
- Key j: S_j ← χ^{n×ℓ}, E_j ← χ^{ℓ×n}, Bt_j = S_jᵀAᵀ + E_j (in the code `St @ A.T`). Row i of Bt_j is (A s_{j,i} + e_{j,i})ᵀ. Then Bt_j·r = S_jᵀAᵀr + E_j r cancels against S_jᵀu = S_jᵀAᵀr + S_jᵀe1 in decryption.
- Block b of the envelope under key j: r ← χ^n, e1 ← χ^n, e2 ← χ^ℓ, u = Aᵀr + e1, v = Bt_j·r + e2 + Enc(k_b), where k_b is 128 bits of the envelope's random key K.
- Payload: (message ‖ inner tag) XOR K[0 : paylen + 24]. Inner-tag key: a later slice of K, disjoint from the pad. Outer tag over the whole envelope with pre-shared-key chunk (j, 1); public-key tag with chunk (j, 0); A tagged with the setup key.

**Independence.** All of A, S_j, E_j (for every j), and r, e1, e2 (for every block) are sampled independently. In the implementation this is the ideal-randomness assumption (A2).

## 2. Assumptions

- **A1, LWE.** Normal-form decision LWE. For a matrix M ← U(Z_q^{m×n}), secret s ← χ^n and error e ← χ^m, no efficient R distinguishes (M, M s + e) from (M, U(Z_q^m)) with more than advantage Adv_m(R). It is used with m = 768 (section 6) and m = 896 (section 7).
- **A2, ideal randomness.** Every value above is sampled exactly from its stated distribution, independently.
- **A3, one-time use.** Each key j encrypts at most one envelope (version 5), and each pre-shared-key chunk tags at most one genuine object. Enforced by the write-ahead journal. This relies on:
  - an fsync that returns only after the entry is on stable storage;
  - one process writing the journal, enforced since 17 Dec: an exclusive lock on `<journal>.lock`, held until the program ends, refuses a second process (tested);
  - entries appended, never rewritten or removed;
  - a write cut off by a crash never merges with the next entry. Without a check, a cut-off line such as `12` (from `123`) followed by the next entry `124` would read as `12124`, so 124 would be used but not recorded. **Fixed (17 Dec):** if the last line has no newline, or a line is not a number, the program refuses until a person has checked the journal; three tests cover it;
  - the journal never restored from an older backup.

  If one of these fails, so does A3, and with it the bound.
- **A4, tags.** Pre-shared-key chunks are uniform and secret. A tag over L blocks of 7 bytes is forged in one try with probability at most ε(L) = 8 · ((L + 2)/(2^61 − 1))^3. The factor 8 covers the tag keys' 61-bit values, which make 0 twice as likely as any other value mod p (docs/TAG_ENCODING.md); Tag.lean proves the bound without it, for uniform keys.

**Lemma 2.1 (fewer samples).** Adv_768 ≤ Adv_896. Proof: a distinguisher on 768 samples becomes one on 896 by ignoring the last 128 columns. Dropping columns maps both the real and the random 896-sample distributions exactly onto the 768-sample ones.

## 3. What is claimed: the game

The attacker controls the network and plays against an honest sender and an honest receiver who share a pre-shared key. It gets A and its tag, and may call these interfaces in any order, adaptively:

- **NewKey():** the receiver makes key j and sends Bt_j with its tag.
- **Encrypt(j, m0, m1):** if the sender holds an accepted key j and |m0| = |m1|, it encrypts m_β, at most once per key. β is a hidden bit chosen at the start.
- **SendKey(j, bytes):** the attacker offers the sender a public key for conversation j. The sender accepts it only if its tag verifies.
- **Deliver(bytes):** the attacker hands the receiver any byte string. It sees the outcome: dropped, rejected, delivered (the message is not shown), or failure followed by a new key.

The attacker wins if it outputs β. Its advantage is |Pr[win] − 1/2|.

**Claim.** For every attacker,

    Adv ≤ ε_forge + C · 2^-296.46 + 128 C · Adv_768 + 64 C · Adv_896 ≤ ε_forge + ε_fail + 192 C · Adv_896

where ε_forge (section 4) and ε_fail = C · 2^-296.46 (section 5) need no computational assumption.

## 4. Hop G0 → G1: authentication

G1 is G0 with two changes. The receiver rejects every delivered envelope that Encrypt did not produce, without looking at its tag or decrypting it. The sender rejects every offered key that NewKey did not produce. Everything else stays as in G0: each such rejection is counted exactly as a failed tag is counted in G0, in the receiver's rate limit and MAX_FAIL count and in the sender's on-disk key-failure count, so refusals for rate and the retirement of a number happen at the same moments. Only the tag computation is skipped. G0 and G1 are therefore identical, in every output the attacker sees, unless some object not produced by the honest party passes its tag (event Forge). So |Pr_G0 − Pr_G1| ≤ Pr[Forge], with no conditioning on Forge anywhere: the bound is the fundamental lemma of game playing, applied to the joint distribution.

Bounding Forge:

- **Envelopes.** The rate limit and MAX_FAIL allow at most 2^17 counted tries per key. Each try succeeds with probability at most ε(L_max) ≤ 2^-139.2, even after one genuine tag on that chunk, because each chunk is used once (A3, A4). So at most C · 2^17 · 2^-139.2 = C · 2^-122.2.
- **Public keys at the sender.** The sender checks a key's tag before journalling its number, with the receiver's rate limit and at most MAX_FAIL = 2^17 tag checks per number. Each check is written to disk before the tag is computed, so the cap survives restarts and crashes: a try cut off by a crash is still counted (decided 17 Dec; docs/PROOF_TO_CODE.md). Each try succeeds with probability at most 2^-136.9, so at most 2^-119.9 per number and C · 2^-119.9 in total. A forged key no longer uses up a conversation number.
- **A.** Checked at installation: Q_A · 2^-127.9 for Q_A tries.

So ε_forge ≤ C · 2^-122.2 + C · 2^-119.9 + Q_A · 2^-127.9.

**Lemma 4.1 (rejections reveal nothing about the secret keys).** In G0, the receiver's reaction to a non-genuine envelope is fixed before any lattice work, by:
- the format rules on public bytes;
- the rate-limit state, a function of earlier outcomes and the clock;
- the tag check with chunk (j, 1).

None of these reads S_j or E_j. This is what "observable rejection behaviour" amounts to in this model. It holds only while the tag keys are secret (section 9).

## 5. Hop G1 → G2: correctness

In G1, the only remaining outputs that depend on S_j are the outcomes of decrypting genuine envelopes: delivered, or failure followed by a new key. G2 replaces decryption of a genuine envelope with "delivered", without decrypting. G1 and G2 are identical unless some genuine envelope fails to decrypt.

The probability is taken over all of the game's randomness, keys included. A key is fresh for each envelope and is used once (A3), so the per-envelope bound applies to each of the C envelopes: |Pr_G1 − Pr_G2| ≤ C · 2^-296.46.

**The attacker chooses which keys to use (no conditioning).** The attacker sees Bt_j, which depends on S_j and E_j, before it decides whether to call Encrypt under key j. It could try to pick keys whose secrets fail more often. This does not help it: sample, when key j is made, the randomness its envelope would use (r, e1, e2 and the lattice-encrypted key K, which is fresh and uniform and never chosen by the attacker), and let Fail_j be the event that this envelope would fail to decrypt. Fail_j is fixed before the attacker acts, and Pr[Fail_j] ≤ 2^-296.46 over all the randomness, whatever the attacker does. Every failure in the game is some Fail_j of a used key, so Pr[some genuine envelope fails] ≤ Σ_j Pr[Fail_j] ≤ C · 2^-296.46, for every way of choosing keys. Because K is uniform and independent of the attacker, the average over bits in the figure is the right one; the worse-bit figure 2^-296.28 would also do. The 2^-296.46 rounds up the exact figure, log2 = −296.468 averaged over the key bits and −296.287 for the worse bit (recomputed with exact integer coefficients by Raymond Chang); it is computed exactly from the noise distributions by tools/failure_bound.py. Averaging over keys is valid here only because of one-time use. Version 6 with key reuse needs a bound for a fixed key instead (section 9).

What the failure figure is, and what it is not:
- It is an average over the receiver's secret key, the block randomness and a uniformly random bit per coefficient (SPEC.md uses this average; the worse of the two bit values gives 2^-296.28). The per-envelope figure is a union bound over 128 × 64 coefficients.
- It is not a bound under adversarial conditions: it assumes honestly generated ciphertexts. In the pre-shared-key model that is the only case, because an outsider's crafted envelope never reaches decryption (Lemma 4.1). If the tag keys leak, crafted ciphertexts can reach decryption, and this figure says nothing about them (section 9).
- For version 6's rounded envelopes (2^-182.2), it also assumes that the rounded values are uniform, the assumption of Kyber's own analysis.

**Consequence.** In G2, S_j and E_j are used only to form Bt_j. The attacker's view is a function of:
- A and the Bt_j;
- the (u, v) blocks, the payloads and the tags;
- the pre-shared key and the rate-limit state, both independent of the lattice secrets.

## 6. Stage 1: public keys become uniform

Order the C · ℓ rows by (j, i) and number them 0, 1, …. In hybrid H1_k (k = 0 … Cℓ), rows numbered below k are replaced by independent uniform vectors; the rest are real. H1_0 = G2.

**Reduction R1_k**, on an LWE challenge (M, y) with M ∈ Z_q^{n×n} and y ∈ Z_q^n (m = 768):

1. Set A := M.
2. For each row t < k, sample a uniform row. Set row k := y. For each row t > k, sample s, e ← χ and set the row to (A s + e)ᵀ.
3. Sample the pre-shared key itself and answer every interface as G2 does. Encrypt uses the full Bt_j, now known, with fresh r, e1, e2. Deliver needs no secret key, which is why sections 4 and 5 come first.
4. Output 1 if the attacker's guess equals β.

**Lemma 6.1 (simulation, stage 1).**
- If y = M s + e with s, e ← χ, the attacker's whole view under R1_k has exactly the distribution of H1_k.
- If y is uniform, it has exactly the distribution of H1_{k+1}.

Proof. In H1_k, A is uniform and row k is (A s_k + e_k)ᵀ, with (s_k, e_k) independent of everything else (independence in section 1). By section 5's consequence, no other part of the view uses s_k or e_k. The only link between rows, within a key or across keys, is A. Conditioned on A, the rows are independent, each a function of its own (s, e), or uniform. R1_k gets A from the challenge, uses the same A everywhere, and samples every other row from exactly its conditional distribution given A. Envelopes, tags and outcomes are then the same functions of the same inputs in both games. The uniform case is the same argument with row k uniform. ∎

So |Pr_{H1_k} − Pr_{H1_{k+1}}| ≤ Adv_768(R1_k). R1_k runs the attacker once plus polynomial sampling.

## 7. Stage 2: ciphertext blocks become uniform

At the end of stage 1, every Bt_j is uniform and independent of A and of the other keys. Order all possible blocks by key and position: block k is position b = k mod 64 of the envelope under key j = ⌊k/64⌋, k = 0 … 64C − 1 (positions past an envelope's end, or keys never used, are skipped). The order is fixed before the run, not by time, so the reduction knows j* = ⌊k/64⌋ in advance, whenever the attacker calls Encrypt(j, …) and whichever keys it chooses: adaptive choice of keys costs nothing (A3: one envelope per key). In hybrid H2_k, the first k blocks have (u, v) replaced by independent uniform values. Then v no longer carries Enc(k_b).

**Reduction R2_k**, on a challenge (P, y) with P ∈ Z_q^{(n+ℓ)×n} and y ∈ Z_q^{n+ℓ} (m = 896 samples of a secret r ∈ Z_q^n):

1. Let j* = ⌊k/64⌋, the key of block k. Set Aᵀ := the top n rows of P and Bt_{j*} := the bottom ℓ rows.
2. Sample every other key's Bt_j uniformly.
3. Blocks before k: uniform. Block k: (y_top, y_bottom + Enc(k_b)). Blocks after k: honest, with fresh r, e1, e2, using the known A and Bt_j.
4. Answer everything else as in H1_{Cℓ}.

**Lemma 7.1 (simulation, stage 2).** If y = P·r + e with r ← χ^n and e ← χ^{n+ℓ}, the view is distributed as H2_k; if y is uniform, as H2_{k+1}.

Proof. In H2_k, A and the Bt_j are uniform and mutually independent. Block k's (r, e1, e2) is independent of everything else. Blocks are linked only through A and their key's Bt. R2_k embeds both in P, which is uniform as required, and builds every other block from its exact conditional distribution. ∎

So |Pr_{H2_k} − Pr_{H2_{k+1}}| ≤ Adv_896(R2_k).

**Lemma 7.2 (last hybrid).** In H2_{64C}, the view does not depend on β. Every v is uniform, so it carries no information about K. The pad slice of K is then uniform and used once, so the payload, (m_β ‖ inner tag) XOR pad, is uniform. The inner-tag key is a disjoint slice of K and appears nowhere else. Outer tags are functions of the view and the independent pre-shared key. Message lengths are equal by the game's rules. So Pr[win] = 1/2. ∎

## 8. The bound

Section 4 gives ε_forge, section 5 gives C · 2^-296.46, section 6 gives 128C steps and section 7 gives 64C steps. With Lemma 2.1 these combine into the claim in section 3, with a hybrid loss of 192 · C. lean/Hybrid.lean checks the arithmetic of the telescoping. Lemmas 6.1 and 7.1 are the parts it does not check.

## 9. What this does not cover

- **Compromise of the pre-shared key (the tag keys).** An attacker who holds it can deliver crafted envelopes that reach decryption, and Lemma 4.1 fails. In version 5 each key decrypts at most one envelope that passes the outer tag and is then wiped. So such an attacker gets at most one crafted decryption per key. That is not proven harmless, and it is outside the model.
- **Leaking a key after use, side channels, weak randomness:** outside the model, as in PROOF_SKETCH.md.
- **Version 6.**
  - Rounding (6a) is a public function applied to (u, v). In sections 6 and 7 the reductions apply it themselves, so confidentiality is unchanged. Only section 5's failure bound changes, to 2^-182.2 per envelope.
  - Key reuse (6b) changes three things:
    - Section 5 needs a bound that holds for a fixed key over its M envelopes, not an average over keys.
    - Stage 2 needs 64 · M steps per key.
    - Compromise of the tag keys now gives an attacker many crafted decryptions under one key, which is exactly where the Fujisaki–Okamoto transform matters.

  This is the argument that 6b needs before any claim.

## 10. Lean: plan for the machine-checked proof

**Three verification targets** (kept separate, as suggested in feedback): (1) the hybrid games are defined correctly: Scheme.lean and Games.lean; (2) each transition preserves the distribution exactly: Lemmas 2.1, 6.1, 7.1 and 7.2; (3) the resulting bound and its dependence on C (and, for version 6, on M): Hybrid.lean and Main.lean. Lean checking only (3) leaves (1) and (2) open; the plan below checks all three.

**Done.** lean/Hybrid.lean checks the telescoping arithmetic: hybrid_bound, step_count, conf_bound and total_bound. On VCVio ([lean/vcvio](../lean/vcvio/README.md)), 17 Dec, all with no `sorry`: the two LWE problems; both hybrid stages with their reductions and exact distributional equivalences (Lemmas 6.1 and 7.1, as `sim_real`/`sim_unif` and `sim2_real`/`sim2_unif`); the game against the lattice layer, with messages chosen after the keys; the joins between the stages; the last hybrid (Lemma 7.2 for the blocks); and the bound `main_bound`. Also `main_bound_adaptive`: the same bound for messages chosen after seeing earlier blocks. Also (17 Dec), in a model of the interactive game (MaxwellsDemon/Hops.lean): the authentication and correctness hops of sections 4 and 5 as identical-until-bad steps on VCVio, for any adaptive attacker with its own coins, with rejections counted the same way in both games (`hop4`, `forged_eq`, `hop5`), the pre-sampling argument (`failed_le`: whichever keys the attacker uses, a failure needs a pre-drawn failure flag) and the union bound (`some_fail_le`), together `hops`; and the tag bound by counting (MaxwellsDemon/Tag.lean: of the p³ keys that agree with what the attacker saw, at most Q·d³ accept one of Q tries). Also (18 Dec): the tag bound when the attacker's tries depend on the tags it has seen (`card_adaptive3_le`), and the payload pad (MaxwellsDemon/Pad.lean: `pad_uniform`, `pad_hides`). Also (18 Dec), the joins (G2_TO_LATTICE.md section 5): the attacker chooses conversation numbers and keys adaptively (MaxwellsDemon/Slots.lean); whole envelopes with their key K and the payload pad (MaxwellsDemon/Envelope.lean); G2's view depends only on a slim state, randomness may be drawn when it is used, and per-envelope hiding gives hiding of the whole game (MaxwellsDemon/Join.lean); and the whole chain from the real game G0 to the LWE reductions in one theorem, `final` (MaxwellsDemon/Final.lean). Also (18 Dec): the model retires a key number when an object passes the tag check, as the code erases the key, and packs the inner tag with the message under the pad (`retire`, `pack`); and the code's encoding of a chunk as a tag polynomial is injective and meets the hypotheses of the tag bound (MaxwellsDemon/Encoding.lean: `poly_injective`, `forge_hyps`). Also (18 Dec), the first two steps of the forgery link: the tag count as a probability, with the factor 8 for the code's 61-bit keys checked (MaxwellsDemon/Forge.lean: `forge_raw_le`), and a forgery in G1 as a listed try that passes the tag check (MaxwellsDemon/Tries.lean: `g1_tries`, `forged_tries`). Also: given the tags an honest object carries, the bound for a key drawn from the keys that give them (Forge.lean: `post_forge_le`), and that each chunk's key may be drawn that way at the end of the game, with the same law (MaxwellsDemon/Post.lean: `chunk_lazy`). And: a forgery on one chunk in the game with listed tries has probability at most M · (2(d+1))³ / p³ plus the chance of a guess, a try made before the chunk's honest object that already carries its polynomials and tags (MaxwellsDemon/Chunk.lean, ChunkGame.lean: `chunk_end_le`, `forged_chunk_le`). Tested, not proved: that the code builds what the model describes (tests/test_conformance.py, PROOF_TO_CODE.md). Also (19 Dec), the end of the forgery link: the guess has probability at most 8M/(p+1)³ for every attacker (MaxwellsDemon/Guess.lean: `forged_chunk_bound`); the forgery term of the hops is at most C · (M · (2(d+1))³ / p³ + 8M/(p+1)³) (MaxwellsDemon/Forged.lean: `forged_le`); and `final` with the polynomial tag has both forgery terms replaced by twice that (MaxwellsDemon/FinalTag.lean: `final_tag`), with the code's encoding meeting its hypotheses (Encoding.lean: `encOf_hyps`). With d = L + 1 the first part is the envelope term of section 4; the second adds at most 2^-163 per key. Still on paper: the tags on public keys at the sender and on A (section 4), which the game model does not include. Tested, not proved: that the pad and the inner tag key are disjoint bytes of K. The inner tag is not needed by the bound.

**Goal.** Check Lemmas 2.1, 6.1, 7.1 and 7.2 as equalities of probability distributions, and the hops in sections 4 and 5 as "identical until bad" steps. Then derive the claim in Lean from these and the stated assumptions. The LWE hardness itself (A1), the tag bound (A4) and the failure probability (the output of tools/failure_bound.py) stay hypotheses of the main theorem.

**Planned files.** None exists yet. Dimensions are generic (n, ℓ, q, number of keys and blocks), not fixed to 768.

| File | Contents |
| --- | --- |
| lean/LWE.lean | `lweReal n m χ`, `lweUnif n m` as distributions on (matrix, vector); `adv`; Lemma 2.1 `adv_drop_samples` |
| lean/Scheme.lean | KeyGen, Encrypt (block level) and the G2 view as distributions built from independent samples |
| lean/Stage1.lean | hybrid `H1 k`, reduction `R1 k`, Lemma 6.1 `sim1_real : R1 k <$> lweReal = H1 k` and `sim1_unif : R1 k <$> lweUnif = H1 (k+1)` |
| lean/Stage2.lean | the same for blocks: `sim2_real`, `sim2_unif`; Lemma 7.2 `last_hybrid_indep` |
| lean/Games.lean | G0, G1, G2 and the two "identical until bad" hops, with the forgery and failure probabilities as hypotheses |
| lean/Main.lean | `main_bound`, assembled with `hybrid_bound` from lean/Hybrid.lean |

**Main theorem, in outline:**

    theorem main_bound (adv : Attacker) (C : ℕ) (εLWE768 εLWE896 εforge εfail : ℝ)
        (hLWE768 : ∀ k, Adv768 (R1 adv k) ≤ εLWE768)
        (hLWE896 : ∀ k, Adv896 (R2 adv k) ≤ εLWE896)
        (hforge : Pr[Forge] ≤ εforge) (hfail : Pr[Fail] ≤ εfail) :
        |Pr[win adv] - 1/2| ≤ εforge + εfail + 128*C*εLWE768 + 64*C*εLWE896

**Framework (the author's decision).**
- **Plain Mathlib.** Distributions as `PMF`, the attacker as a function of its view. Fewer dependencies, but adaptive oracle access is awkward to model.
- **VCVio.** A Lean 4 framework on Mathlib for game-based proofs: oracle computations, probability semantics, a relational program logic. Its repository includes a lattice library. Check first whether it already defines LWE and a multi-sample hybrid we can reuse.

A proof framework is a checking tool like Mathlib, not cryptographic code inside the scheme. Whether the "no crypto from other people" rule covers it is the author's call.

**Order of work.**
1. LWE.lean with Lemma 2.1, the smallest useful step.
2. Scheme.lean and Stage1.lean: Lemma 6.1, the point raised in feedback.
3. Stage2.lean.
4. Games.lean.
5. Main.lean.

Each file builds with no `sorry` before the next starts. They are built on the author's Mac, as Hybrid.lean was (Lean 4 with Mathlib, `lake build`).
