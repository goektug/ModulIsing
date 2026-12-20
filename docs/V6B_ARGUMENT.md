# Version 6b (one key for many envelopes): outline of the security argument

Status: outline for review. Nothing here is a claim yet. It answers the points raised in feedback on the NIST PQC
Forum about key reuse: the hybrid sequence and its assumptions, adaptive messages, independent randomness, compromise
of the tag keys, observable rejections, repeated use of one key, and fixed-key versus average failure bounds.

## Setting

As version 5, with one change: the receiver's key `j` serves up to `M` envelopes (or `T` seconds), each envelope with
its own pre-shared-key chunk for its tags and its own fresh randomness. The game of [PROOF.md](PROOF.md) section 3 is
unchanged, except that `Encrypt(j, m₀, m₁)` may be called up to `M` times per key, adaptively.

## The hops, and what changes

1. **Authentication (PROOF.md section 4).** Unchanged in form. Each envelope has its own one-time chunk, and the
   rate limit and the lifetime cap of `2^17` failed tags apply per key, over all its envelopes. Forgery stays at most
   `2^17 · 2^-139.19 = 2^-122.19` per key. Lemma 4.1 holds as before: the receiver's reaction to a non-genuine envelope is
   fixed before any lattice work and never reads the secret key. **Observable rejections therefore reveal nothing
   about the key**, however many envelopes share it, as long as the tag keys are secret.
2. **Correctness (section 5).** The hop is "identical until a genuine envelope fails to decrypt". Its probability is
   taken over the whole game's randomness, keys included, and a union bound over all genuine envelopes needs no
   independence between them. So the bound is `(number of genuine envelopes) × (per-envelope failure averaged over
   keys)`: at most `C · M · 2^-182.2` with rounding (6a), or `C · M · 2^-296.46` without. **For the hop, the average
   over keys is the right quantity**, even with reuse. A failure-rate bound for a fixed key answers a different
   question, covered under point 5.
3. **Stage 1** (public keys uniform): unchanged, `128 · C` steps.
4. **Stage 2** (ciphertext blocks uniform): `64 · M` blocks per key, so `64 · M · C` steps. Nothing else changes:
   every block has fresh randomness and is simulated from `A` and its key. **This is already machine-checked**: the
   Lean files take any number of blocks `K` and any assignment `κ` of blocks to keys, and `main_bound_adaptive`
   covers messages chosen after earlier blocks. Total loss `C · (128 + 64 · M)`, as stated in V6_DESIGN.md.
5. **What is not covered by the hops: compromise of the tag keys.** An attacker who holds the pre-shared key can build
   envelopes that pass the outer tag and reach decryption, and can watch whether each is delivered. Then Lemma 4.1
   fails, and with key reuse this becomes a chosen-ciphertext attack on the secret key: attacks of this kind are known
   to recover the secret of a plain-LWE scheme reused without a chosen-ciphertext transform, from failure reactions to
   crafted ciphertexts. In version 5 such an attacker gets at most one crafted decryption per key, because the key is
   wiped after it. In version 6b without a transform it gets up to `M`.

## What this means for the design

**Decided (17 Dec): 6b uses the Fujisaki–Okamoto transform**, with SHA-3/SHAKE, so that crafted ciphertexts reveal nothing even if the pre-shared key leaks. The two options as they were weighed:

- **Without the Fujisaki–Okamoto transform**, 6b is secure in the pre-shared-key model by the hops above, but loses the
  secret key, and with it every message under that key, to an attacker who has the pre-shared key. Version 5 does not
  have this weakness. The threat model would have to say so.
- **With the Fujisaki–Okamoto transform**, decryption re-encrypts and rejects any ciphertext that is not honestly
  formed, so a crafted ciphertext reveals nothing even when the tag keys leak. This was not possible before the hash
  decision; with SHA-3/SHAKE decided, it is. It costs one re-encryption per decryption, the hash, and a proof step in
  the random-oracle model (the standard setting for this transform).
- In both cases, a leak of the secret key itself still exposes every envelope sent under it until rotation (the
  window `M`, `T`); this goes into the threat model.

## Fixed-key failure bound (supplementary)

The security bound needs only the average (point 2). A fixed-key figure is still worth stating, for operators and for
the compromise case: for a given key, how likely is a genuine envelope to fail, and how many keys are unusually bad? The
plan: compute the failure probability as a function of the key's row norms, which set the noise variance, and report
the share of keys whose per-envelope failure exceeds a threshold, for example `2^-160`. This is a computation in the
style of `tools/failure_bound.py`.

### Results (17 Dec, `tools/failure_fixed_key.py`)

| | Typical key, per coefficient | All but 2^-31 of keys, per envelope | All but 2^-55 of keys, per envelope |
| --- | --- | --- | --- |
| Version 5, no rounding | 2^-340.0 | ≤ 2^-212.7 | ≤ 2^-191.8 |
| Version 6a, rounding 10 / 5 | 2^-207.7 | ≤ 2^-127.7 | ≤ 2^-115.2 |

Readings:
- The average over keys (2^-296.46 and 2^-182.2 per envelope) is far worse than the typical key, because rare keys
  with many large entries carry most of the failure mass. The tail bounds are conservative: they put all four counts
  at their extreme together.
- With rounding and reuse, a rare key is much weaker than the average suggests: for all but 2^-55 of keys, at most
  2^-115.2 per envelope, so about 2^-105 over 1,000 envelopes. This does not change the security bound (point 2 uses
  the average), and the Fujisaki–Okamoto bound uses the average over keys as well. It matters for operations and for
  the choice of rounding: with key reuse, 11 / 5 or no rounding of `u` gives more room. To be decided with 6b's
  parameters.
- Checked: failure grows with each of the four counts along each axis. Not checked: the joint worst case beyond the
  corner, and the small asymmetry (3·10^-4) of the rounding error, treated as symmetric.

## Order of work

1. Decided: 6b with the Fujisaki–Okamoto transform.
2. The fixed-key computation.
3. The proof text for hops 1 and 2 with reuse, and for the transform. Variant and fit drafted in [V6B_FO.md](V6B_FO.md): implicit rejection as in ML-KEM; three points decided 17 Dec: the hash derivation of the randomness is allowed as an exception, 6b rounds 11 / 5, the re-encryption cost is accepted.
4. Code, tests and the threat-model row, after the proof.
