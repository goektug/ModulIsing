# Version 6b: which Fujisaki–Okamoto transform, and how it fits

Status: design draft. No code, no claim. It follows the decision of 17 Dec to give 6b (one key for many envelopes) the
Fujisaki–Okamoto transform with SHA-3/SHAKE ([V6B_ARGUMENT.md](V6B_ARGUMENT.md)).

Sources, each DOI checked against Crossref (none retracted). What this note says about them comes from their abstracts
and standard summaries, not a full reading; the proof text will be checked against the papers themselves.
- Fujisaki, E., Okamoto, T. (1999). Secure integration of asymmetric and symmetric encryption schemes. *CRYPTO 1999*. https://doi.org/10.1007/3-540-48405-1_34
- Hofheinz, D., Hövelmanns, K., Kiltz, E. (2017). A modular analysis of the Fujisaki-Okamoto transformation. *TCC 2017*. https://doi.org/10.1007/978-3-319-70500-2_12
- Bindel, N., Hamburg, M., Hövelmanns, K., Hülsing, A., Persichetti, E. (2019). Tighter proofs of CCA security in the quantum random oracle model. *TCC 2019*. https://doi.org/10.1007/978-3-030-36033-7_3
- D'Anvers, J.-P., Guo, Q., Johansson, T., Nilsson, A., Vercauteren, F., Verbauwhede, I. (2019). Decryption failure attacks on IND-CCA secure lattice-based schemes. *PKC 2019*. https://doi.org/10.1007/978-3-030-17259-6_19
- NIST (2024). FIPS 203 (already in the README references): ML-KEM applies the same transform to Kyber's encryption.

## The choice: implicit rejection, as ML-KEM does

The modular analysis of Hofheinz, Hövelmanns and Kiltz splits the transform into two steps: derandomise the encryption
and check by re-encrypting (their `T`), then derive the shared key by hashing (their `U`), either rejecting openly or
returning a pseudorandom key on failure ("implicit rejection"). ML-KEM uses implicit rejection, and the tighter proofs in
the quantum random oracle model are stated for it. **Proposed: implicit rejection.** In this scheme it costs nothing in
behaviour: a rejected envelope gets a pseudorandom key, its inner tag then fails, and it is not delivered, exactly as now.

## How it fits the envelope

Today the sender draws `K` from the jitter source, encodes it into the blocks with fresh randomness, and uses `K` as the
pad and inner-tag key. With the transform:

1. **Sender.** Draw `m` (the bits the blocks carry) from the jitter source, as `K` is drawn now. Derive all of the
   blocks' randomness `r, e₁, e₂` from `SHAKE256("MD6-G" ‖ m ‖ SHA3-256(public key) ‖ header)`, sampling the centred
   binomial distribution from that stream. Encrypt `m` into the blocks with that randomness. Derive the pad and the
   inner-tag key from `K = SHAKE256("MD6-K" ‖ m ‖ SHA3-256(blocks))`.
2. **Receiver.** After the outer tag passes (unchanged, checked first), decrypt the blocks to `m'`, derive the randomness
   from `m'` exactly as the sender did, and re-encrypt. If the result equals the received blocks, byte for byte and in
   constant time, use `K = SHAKE256("MD6-K" ‖ m' ‖ SHA3-256(blocks))`; otherwise use
   `SHAKE256("MD6-J" ‖ z ‖ blocks)`, where `z` is a secret random value kept with the key.
3. **Hash inputs** follow the README rules: a label per purpose, the public key's hash in every derivation (key
   prefixing), the header (key number, envelope number, block count, payload length) bound into the randomness, and
   every input of fixed length or length-prefixed.

The outer pre-shared-key tag stays and is still checked before any lattice work. The transform only matters when that
tag can be forged, that is when the pre-shared key has leaked.

## Three points decided by the author (17 Dec)

Decided: (1) the hash derivation is allowed as an explicit exception to the rule on deterministic randomness, for the transform only; (2) 6b rounds `u` to 11 bits and `v` to 5; (3) the re-encryption cost is accepted. The points as they were put:

1. **Deterministic randomness.** The transform derives the blocks' randomness from `m` with SHAKE. `m` itself still
   comes from the jitter source, but the rule "there is no deterministic randomness anymore" would need an explicit
   exception for this derivation, as it did for the audited hash. Without it, the transform cannot be built.
2. **Rounding for 6b.** The transform's bound includes a term in the decryption-failure probability `δ` (averaged over
   keys, for the worst message), multiplied by a power of the number of hash queries; in the quantum random oracle model
   the dependence is worse than linear. With `δ = 2^-182.2` per envelope (rounding 10 / 5) and `2^64` hash queries, the
   linear term alone is `2^-118`. Keeping 11 bits for `u` (`δ = 2^-223.2`) or not rounding `u` gives far more room, and
   also helps the rare weak keys found in V6B_ARGUMENT.md. **Proposed for 6b: rounding 11 / 5.** The exact bound comes
   from the theorem used in the proof text.
3. **Cost.** The receiver re-encrypts every envelope it opens: in the current Python, sealing costs 1.1 to 4.9 seconds
   per envelope, so opening roughly doubles that. It is the price ML-KEM pays too.

## What the proof text then needs

- The transform's theorem, applied to the version 6 lattice layer, whose passive (IND-CPA) security is what Lean already
  checks (`main_bound_adaptive`), with `δ` from `tools/failure_bound.py`.
- The composition with the pre-shared-key tags: while they are secret the outer tag gives the bound of PROOF.md; when
  they leak, the transform gives chosen-ciphertext security on its own.
- The random-oracle step stated plainly: SHAKE is modelled as a random oracle, which is an assumption about the hash.
