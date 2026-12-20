# Version 6 design: one key for many envelopes, rounded envelopes

Status: design only. No code, no claim. Each change below needs its proof step before the README states it as a property.

**6b's parameters (decided 17 Dec):** rounding 11 / 5 (failure at most 2^-223.2 per envelope), the Fujisaki–Okamoto transform with implicit rejection ([V6B_FO.md](V6B_FO.md)). 6a alone, with one-time keys, keeps 10 / 5.

**Order (decided after outside feedback):** the version 5 proof comes first: the joint distribution of the secret rows across keys that share A, step by step, and the persistence and atomicity assumptions behind the journal. Then the changes go in one at a time: **6a**, rounding alone (a public operation on public values; it changes only correctness); **6b**, key reuse, only with a security argument that covers how reuse, the missing Fujisaki–Okamoto transform and rounding interact: adaptive queries, compromise of the tag key, observable rejections, repeated use of one key, and a failure bound that holds for a fixed reused key rather than on average over keys. Exposure after a key compromise is part of the threat model.

## What changes from version 5

1. **Key reuse.** The receiver's public key (128 × 768 values, tagged with a pre-shared-key chunk as in version 5) serves up to M = 1,000 envelopes or T = 24 hours, whichever comes first. Then the receiver sends a new key under a new key number. M = 1 is version 5's behaviour and stays available as a setting.
2. **One chunk per envelope.** Envelope i under key j has its own pre-shared-key chunk for its outer tag and inner-tag key, reserved in the write-ahead journal before use, never reused. Fresh randomness (r, e1, e2) for every block, as now.
3. **Rounding.** Each block's u is sent with 10 bits per value and v with 5 bits, rounded the way ML-KEM rounds (Compress and Decompress). A block shrinks from 1,344 to 1,040 bytes; envelopes from 6,795–87,035 to 5,275–67,579 bytes. The public key stays at 12 bits per value (rounding it saves at most 17% and costs most of the failure margin).
4. **Limits enforced on both sides.** The sender refuses envelope i ≥ M or after T; the receiver rejects them on format rules, before the tag, without counting a failure.

## Whether the Fujisaki–Okamoto transform is needed here (decided: yes, for 6b)

Worked out in [V6B_ARGUMENT.md](V6B_ARGUMENT.md): inside the pre-shared-key model the hops go through without it, but an attacker who has the pre-shared key could send crafted envelopes that reach decryption and, under a reused key, recover the secret key. 6b therefore uses the transform, with SHA-3/SHAKE. The earlier reasoning below is kept for the record.

Outside feedback cautions against concluding that the outer tag replaces what the Fujisaki–Okamoto transform provides. What is needed is a precise interface model of the whole construction in the pre-shared-key model, and a reduction for the complete composition, including compromise of the tag keys and everything the attacker can observe of the receiver's responses. Until then, the reasoning below is a hypothesis.

The Fujisaki–Okamoto transform protects a reused key against an attacker who sends crafted ciphertexts and learns from the receiver's reactions. In this scheme the outer tag, keyed by a one-time chunk of the pre-shared key, is checked before any lattice work, so an outsider's crafted envelope never reaches decryption. What the reused key then needs is security for many ciphertexts under one key, which plain LWE gives. This is the expectation, to be confirmed by the proof (below), not a claim. The Fujisaki–Okamoto transform, and the hash it needs, stay in stage B, where no pre-shared key exists.

## Numbers (computed, not yet in the spec)

- **Decryption failure**, computed exactly from the noise distributions with the rounding error added, assuming rounded values are uniform (the assumption of Kyber's own analysis), worst bit value, union over 128 × 64 coefficients: at most 2^-182.2 per envelope, so at most 2^-172.2 over a key's 1,000 envelopes. Version 5 without rounding: 2^-296.28 on the same method (SPEC.md gives 2^-296.46, averaged over bit values). All 252 rounding combinations: [v6_compression_tradeoff.csv](v6_compression_tradeoff.csv), produced by `python3 tools/failure_bound.py docs/v6_compression_tradeoff.csv` (numpy, about 10 seconds), which also reproduces version 5's 2^-309.5 per coefficient.
- **Security of rounding.** Rounding is a public function of public values; an attacker can apply it themselves, so it cannot make the scheme easier to break. It costs only failure margin.
- **Proof loss (to be redone).** Version 5's two-stage hybrid loses 192 · C (128 key rows plus 64 ciphertext blocks per key). With one key for M envelopes, the expectation is 128 rows once per key plus 64 blocks per envelope: C · (128 + 64 · M), about 2^16 · C at M = 1,000, against core-SVP 2^165.4 quantum. The Lean hybrid lemma needs the new count.
- **Tags.** Each envelope has its own one-time tag key, so the per-attempt bound 2^-139.19 is unchanged. At one failure token per second, a 24-hour key admits at most about 86,408 failed tags, below MAX_FAIL = 2^17, so forgery over a key's life stays at most 2^-122.19.

## What it costs

- **Past messages under a key.** If a key's secret leaks before it is replaced, every envelope sent under it can be read. With version 5 a leak exposes at most one envelope. The window is set by M and T; M = 1 removes it.
- **Observable failures.** Honest decryption failures across a key's envelopes could in principle tell an observer something about that key. At 2^-172 per key lifetime none is expected; the target is set with this in mind.
- **State.** The sender stores the receiver's 147 kB key and an envelope counter per key.

## Open, decided separately

- The pre-shared pad layer (an independent second layer for message contents, from earlier notes) is not part of this design; it would consume up to 952 bytes of pre-shared material per message and is a separate decision.
- Wire format: a new magic and version, key number j and envelope number i in the authenticated header.

## Order of work (within each of 6a and 6b)

1. SPEC.md: the changes above (the failure computation is in tools/failure_bound.py).
2. Proof sketch: the hybrid with C · (128 + 64 · M); the argument that the outer tag removes the decryption oracle; Lean count updated.
3. Code: counter and limits, per-envelope chunks in the journal, Compress and Decompress, format rules.
4. Tests: test vectors, the attack suite, crash test over the new journal entries, fuzzing of the new format, and a measured failure rate with a deliberately tightened decoding threshold (a bug near the threshold can pass every test vector).

## Tag keys exactly uniform (18 Dec)

When the pre-shared file is made, any 8-byte value whose 61 bits equal p = 2^61 − 1 is drawn again. Each k and s is then exactly uniform mod p, the key size and the format stay as they are, and the factor 8 of docs/TAG_ENCODING.md goes away (suggested by Raymond Chang).
