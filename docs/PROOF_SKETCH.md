# Maxwell's Demon: proof sketch

Dec 6, 2026 · @Göktuğ İslamoğlu

## Scope

*The model is the pre-shared-key model by design: the scheme is a post-quantum channel for parties who exchanged a key once. A protocol for strangers (public-key authentication by signatures, chosen-ciphertext security by the Fujisaki–Okamoto transform, a handshake) is the planned next stage and is not covered by anything below.*

If decision-LWE is hard at n = 768, q = 3329 with binomial noise (η = 2), and the randomness is ideal, an attacker learns essentially nothing about any message, and cannot forge an envelope without the pre-shared key. This is a sketch for reviewers, not a full proof; it covers wire format v4.

**The scheme in one paragraph.** One installation draws a public matrix A (768 × 768, uniform mod q) from physical noise and tags it with the setup key. A one-time key is Bt = SᵀAᵀ + E, with S (768 × 128) and E (128 × 768) drawn from the noise distribution χ. An envelope carries up to 64 blocks; each block picks a fresh r from χ and sends u = Aᵀr + e1 (768 values) and v = Bt·r + e2 + Encode(m) (128 values), where m is 16 bytes (128 bits) of the message key K, one bit per coefficient. The payload is XORed with K, carries an inner Wegman–Carter tag, and the whole envelope carries an outer tag keyed by a fresh slice of the pre-shared key. The receiver checks the outer tag before any lattice work, and erases the key after 2^17 failed tags (MAX\_FAIL), with failed tags rate-limited per key.

**Assumptions.**

- **LWE.** Decision-LWE in normal form (secret drawn from χ, not uniform) is hard for n = 768, q = 3329, χ = centred binomial with η = 2, given up to 896 samples per secret.
- **Ideal randomness.** A is uniform, and S, E, r, e1, e2 follow χ exactly. Phase 1's entropy work (SP 800-90B on several machines, health tests) is what backs this.
- **One-time use.** Each key Bt and each tag-key slice is used for one genuine envelope only; the journal enforces it.
- **Tag keys stay secret.** The outer tag's keys come from the pre-shared key and never travel.

## Confidentiality: a two-stage hybrid

*The step-by-step version, with the simulations written out and the gap they close, is in [PROOF.md](PROOF.md).*

An attacker's advantage in telling envelopes of two chosen messages apart is at most 192 × C times the advantage against one LWE instance, where C is the number of conversations (one-time keys) under one installation's A. The argument replaces real values with uniform ones in two stages, each step bounded by one LWE instance.

**Game 0, the real world.** The attacker sees A, every key Bt₁ … Bt\_C, and every envelope. It may choose the messages.

**Stage 1: keys become uniform.** Row i of key j is (A, s\_iᵀA + e\_iᵀ): one LWE instance with secret s\_i and 768 samples, the columns of A. The 128 rows of S are 128 separate secrets sharing A (multi-secret LWE). Replace the rows one at a time with uniform rows: 128 × C steps. At each step a reduction takes an LWE challenge (A, b), puts b in that row, and builds every other row, key and envelope itself, because all of them need only the public A. So each step costs at most one LWE advantage.

**Stage 2: ciphertexts become uniform.** With every Bt now uniform, a block's (u, v) without the message term is

```latex
\begin{pmatrix} u \\ v - \mathrm{Encode}(m) \end{pmatrix} = \begin{pmatrix} A^{T} \\ B^{t} \end{pmatrix} r + \begin{pmatrix} e_1 \\ e_2 \end{pmatrix}
```

That is one LWE instance with secret r and 768 + 128 = 896 samples from a uniform matrix. Each block has its own fresh r, so replace the blocks one at a time: at most 64 × C steps (one envelope per key, at most 64 blocks per envelope). Once v is uniform it hides Encode(m), so K is hidden, and the payload XORed with K is a one-time pad.

**The bound.** More samples can only help an attacker, so the 896-sample advantage bounds the 768-sample one too:

```latex
\mathrm{Adv}^{\mathrm{conf}} \le (128 + 64)\, C \cdot \mathrm{Adv}^{\mathrm{LWE}}_{n=768,\, m=896,\, q=3329,\, \eta=2} + \varepsilon_{\mathrm{forge}}
```

The last term covers active attackers: as long as no forged envelope passes the outer tag, the receiver never decrypts anything the attacker made, so the attacker gets no decryption oracle (next section).

One A shared by every key and ciphertext does not break the argument: the reductions only ever need A, which is public. Each installation draws its own A, so the factor C never spans installations.

## Integrity: one-time Wegman–Carter tags

Forging an envelope succeeds with probability at most 2^17 × C × ε\_WC, with no computational assumption. Here ε\_WC is the forging probability of one attempt against the tag's hash family, stated in SPEC.md section 8: 8 · ((L + 2)/(2^61 − 1))^3.

- **One genuine tag per key slice.** Each outer tag uses a fresh slice of the pre-shared key, used once. A Wegman–Carter tag is then information-theoretically secure: seeing one tag does not help forge another beyond ε\_WC per try.
- **MAX\_FAIL caps the tries.** Failed tags on well-formed envelopes are rate-limited per key (8 at once, then 1 per second; over the limit, envelopes are dropped before the tag check) and a key is erased after 2^17 of them, so an attacker gets at most 2^17 counted attempts per key. A union bound gives 2^17 × ε\_WC ≤ 2^-122.2 per key and 2^17 × C × ε\_WC overall. Malformed envelopes are rejected on public format rules before the tag and teach the attacker nothing.
- **Tag before lattice.** The outer tag is checked before any LWE work, so without the pre-shared key no attacker-made envelope reaches decryption. That is what lets Stage 1 and 2 above treat the attacker as passive.
- **A is covered too.** A swapped (trapdoored) A fails the setup-key tag and is refused, so the proof's uniform A is the one in use.
- **Inner tag.** It adds a check on the payload under K. Its exact keying goes into SPEC.md; the bound above does not depend on it.

## What the bound costs in bits

The proof loses log2(192 × C) bits: about 18 at a thousand conversations and 28 at a million. That is a loss in what is proven, not a known attack. Reading the bound plainly against the estimated attack costs:

| Conversations per installation (C) | Bits lost | Proven level, classical (from 2^182.2) | Proven level, quantum (from 2^165.4) |
| --- | --- | --- | --- |
| 1 | 7.6 | about 2^174.6 | about 2^157.8 |
| 1,000 | 17.6 | about 2^164.6 | about 2^147.8 |
| 1,000,000 | 27.5 | about 2^154.7 | about 2^137.9 |

Even at a million conversations the proven level stays far above 2^128. The 2^182.2 and 2^165.4 figures are core-SVP from our own lattice-estimator run with 896 samples per secret, the number Stage 2 hands the attacker; 768 samples give the same figures ([PARAMETERS.md](PARAMETERS.md)).

## Correctness: one bit per coefficient (version 5)

Each coefficient of v carries one bit: 0 at round(q/8) = 416 (45°) and 1 at round(5q/8) = 2081 (225°), decoded by the half-circle boundaries at 3q/8 and 7q/8. Decryption fails only if the noise term ⟨e, r⟩ + e2 − ⟨s, e1⟩ moves a coefficient by more than about q/4. Computed exactly from the noise distributions with the code's own arithmetic (not simulated): 2^-309.5 per coefficient, at most 2^-302.46 per block and at most 2^-296.46 per 64-block envelope. The earlier 2-bit encoding gave 2^-83.5 per coefficient; it was dropped for this margin.

## Which attackers it stops

The scheme claims to stop an attacker who records traffic now and has a quantum computer later, and an active network attacker who lacks the pre-shared key. It makes no claim about the cases below.

| Attacker | Covered | Why |
| --- | --- | --- |
| Records everything, attacks later with a quantum computer, never holds the pre-shared key | Yes | Stages 1 and 2 reduce to LWE, believed hard for quantum attackers; core-SVP about 2^165.4 quantum ([PARAMETERS.md](PARAMETERS.md)) |
| Modifies, replays or forges envelopes without the pre-shared key | Yes | One-time Wegman–Carter tags; per-key rate limit (8 at once, then 1 per second) and at most 2^17 failed tags per key, so forgery stays below 2^-122.2 per key |
| Swaps the public matrix A for a trapdoored one | Yes | A carries the setup-key tag |
| Floods a key with junk | No | Availability only. The rate limit drops junk before the tag check and the key survives, but a sustained flood can hold back genuine envelopes. A puzzle gate is planned; it must be measured against distributed attackers before any claim |
| Measures timing or power on the device | No | The Python reference is not constant-time (Phase 3) |
| Exploits weak randomness | No | The proof assumes ideal randomness; Phase 1's entropy work backs it |
| Benefits from a bug that reuses a key or tag slice | No | One-time use is assumed by the proof. The write-ahead journal and a crash test (10,000 kill points, 0 invariant failures) back it, but tests are not proof |
| Learns a receiver's secret key (S) | Limited | Version 5: one key decrypts one envelope and is wiped after it, so a leak exposes at most that envelope. A key reused for many envelopes (planned version 6b) would expose every envelope sent under it until it is replaced; that exposure belongs to the threat model of 6b ([V6_DESIGN.md](V6_DESIGN.md)) |
| Holds the pre-shared key, or the device | No | Out of scope |
| Learns the pre-shared key later and reads past recorded traffic | Not claimed | The key only authenticates and the one-time keys are wiped, so past traffic should still rest on LWE. This is outside the model, and Python cannot guarantee that every copy is erased |
| Recorded the exchange of the pre-shared key | No | The setup channel is outside the scheme. In person, or by QR code from the server's own screen, there is nothing to record |
| Learns message length from envelope size | No | Block count is visible |

## Open points and credits

- **Tightness.** Whether the factor 192 × C can be reduced is open; the Stack Exchange answerer knew of no tighter reduction for multi-secret LWE with a shared matrix.
- **Done:** SPEC.md (Encode map, decryption failure computed exactly, ε\_WC from the tag parameters, inner-tag keying) and the estimator run with 896 samples per secret.
- **Lean.** The hybrid step is machine-checked: `lean/Hybrid.lean` proves the telescoping bound, the step count 128C + 64C = 192C and the total bound with the integrity hop (Lean 4.36.0 with Mathlib, 11 Dec 2026, no `sorry`). The reductions behind each single step remain pen and paper.

**Credits.** The shared-A hybrid argument and the multi-secret view of the key matrix were confirmed by Haotian Yin in an answer on Cryptography Stack Exchange. Written with Claude Opus 5.5 and Mistral.
