# Lean proof of PROOF.md on VCVio

These files check the confidentiality argument of [docs/PROOF.md](../../docs/PROOF.md) in Lean 4 with
[VCVio](https://github.com/Verified-zkEVM/VCVio), a framework for game-based cryptographic proofs on Mathlib.
They are built inside a clone of VCVio as one extra library. `lean/Hybrid.lean`, one folder up, is the earlier
arithmetic-only check and is built separately.

| File | Checks | Status |
| --- | --- | --- |
| `MaxwellsDemon/LWE.lean` | the two LWE problems as VCVio `NoisyLearning.Problem` instances: one public-key row (768 samples) and one ciphertext block (896 samples, the key part drawn as independent uniform rows), both with secrets from the centred binomial distribution | builds |
| `MaxwellsDemon/Stage1.lean` | section 6: the `C · 128` secret rows of `C` keys, all sharing one matrix `A`, become uniform one at a time; each reduction embeds the challenge in one row, and its output has exactly the law of hybrid `k` (real challenge) or `k + 1` (uniform challenge): `sim_real`, `sim_unif`, `stage1` | builds, no `sorry` |
| `MaxwellsDemon/Stage2.lean` | section 7: with uniform keys, the ciphertext blocks become uniform one at a time; each reduction embeds the 896-sample challenge into the shared pair `(A, B*)` and simulates every other key and block: `sim2_real`, `sim2_unif`, `stage2` | builds, no `sorry` |
| `MaxwellsDemon/Games.lean` | the game against the lattice layer, the joins between the stages, the last hybrid (uniform blocks hide the message) and the assembled bound: `main_bound` | builds, no `sorry` |
| `MaxwellsDemon/Adaptive.lean` | the same for an attacker that chooses each block's two messages after seeing every earlier block: `run_uniform` (by induction over the blocks: a uniform block shifted by a message chosen before it was drawn is uniform) and `main_bound_adaptive` | builds, no `sorry` |
| `MaxwellsDemon/Tag.lean` | the tag bound of A4 by counting: of the `p³` keys that agree with one genuine object and its three tags, at most `Q · d³` accept one of `Q` tries fixed before the key (`card_view3`, `card_tries3_le`); and when the tries depend on the tags seen, at most `p³ · Q · d³` of all `p⁶` keys accept one, so a forgery on a chunk has probability at most `Q · d³ / p³` (`card_adaptive3_le`) | builds, no `sorry`, no warnings |
| `MaxwellsDemon/Pad.lean` | the payload pad: a message plus a uniform pad is uniform, and two padded messages have the same distribution (`pad_uniform`, `pad_hides`); the inner tag is not needed by the bound | builds, no `sorry`, no warnings |
| `MaxwellsDemon/Hops.lean` | PROOF.md sections 4 and 5 in a model of the interactive game: an adaptive attacker with its own coins asks for honest objects under conversation numbers of its choice (each once) and hands any object to the honest party; G0 (real), G1 (non-genuine objects rejected and counted as failed tags) and G2 (failing honest objects delivered) agree until a ghost flag goes up (`hop4`, `forged_eq`, `hop5`); honest randomness and failure flags are drawn in advance, so a failure needs a set flag whatever keys the attacker uses (`failed_le`), bounded by the union bound (`some_fail_le`); together `hops`: `Pr_G0[E] ≤ Pr_G2[E] + Pr[forged] + N · δ` | builds, no `sorry`, no warnings |
| `MaxwellsDemon/Slots.lean` | the lattice game when the attacker also chooses, block by block, which key and position it gets (each slot once); the hybrids keep their order by (key, position): `runS_uniform`, `main_bound_slots` | builds, no `sorry`, no warnings |
| `MaxwellsDemon/Envelope.lean` | whole envelopes: the attacker names a key (each once) and two messages; the game draws a fresh `K = (kp, kr)`, writes it into the envelope's blocks and pads the message with `kp`; in the last hybrid the blocks are uniform, so `K` reaches the attacker only through the pad (`mOfFn_read`, `vec_shift`, `pad_bind`, `runE_uniform`, `main_bound_env`) | builds, no `sorry`, no warnings |
| `MaxwellsDemon/Join.lean` | G2 seen from outside: its view depends only on a slim state without ghost flags, failure flags or used randomness (`g2_proj`); drawing each conversation's randomness in advance or when it is used gives the same view (`slim_lazy`); if each honest object hides its message, so does the whole game (`lazy_hide`); all three by VCVio's `simulateQ_intertwine_of_invariant` | builds, no `sorry`, no warnings |
| `MaxwellsDemon/Final.lean` | the protocol plugged into the hop model, and the whole chain in one theorem, `final`: G0 → G2 (`hops_dep`), G2 → the lattice stages with no secrets or failure flags left (`g2_out`), stages 1 and 2 and the last hybrid (`main_bound_F`, `lastF`, `env_canon`), G2 → G0 in the other world (`hops_dep_rev`) | builds, no `sorry`, no warnings |
| `MaxwellsDemon/Encoding.lean` | the code's encoding of a chunk as a tag polynomial: 7-byte blocks, each plus 2^56, then the length; two different byte strings give different polynomials when `p > 2^57` (`poly_injective`), of degree at most one more than the number of blocks (`natDegree_poly_le`), so `Tag.lean`'s count applies to real chunks (`forge_hyps`) | builds, no `sorry`, no warnings |
| `MaxwellsDemon/Forge.lean` | the tag count as a probability: for a uniform chunk key, tries that depend only on the genuine tags are accepted with probability at most `Q · d³ / p³` (`forge_le`); for the code's keys, each `k` and `s` a raw value `0 … p` read mod `p` (61-bit values for `p = 2^61 − 1`), at most `Q · (2 (d + 1))³ / p³ = 8 · Q · (d + 1)³ / p³` (`card_lane_raw_le`, `forge_raw_le`): the factor 8 of A4, checked; and given the tags seen, with the key drawn from the at least `p³` raw keys that give them, the same bound for fixed tries (`card_fiber_ge`, `post_forge_le`) | builds, no `sorry`, no warnings |
| `MaxwellsDemon/Tries.lean` | in G1 every object that is not genuine is rejected whatever its tag, so G1 is a game that lists the tries and checks them at the end (`g1_tries`); a forgery in G1 is a listed try that passes the tag check (`forged_tries`) | builds, no `sorry`, no warnings |
| `MaxwellsDemon/Post.lean` | one chunk's key, drawn from the tags it gave: with an honest object tagged under the key of its own number (`Tagged`), the game with listed tries can draw the key of a chunk when its honest object is made, keep only the object's polynomials, and draw the key at the end from the raw keys that give its tags; same law (`chunk_lazy`, by VCVio's `bind_uniform_fiber_observe`) | builds, no `sorry`, no warnings |
| `MaxwellsDemon/Chunk.lean` | a forgery on one chunk at the end of the lazy game: with at most `M` tries on the chunk listed, probability at most `M · (2 (d + 1))³ / p³`, plus `1` if some listed try already carries the honest object's polynomials and tags (`chunk_end_le`) | builds, no `sorry`, no warnings |
| `MaxwellsDemon/ChunkGame.lean` | the same in the whole game with listed tries: the accounting caps the tries per chunk (`Capped`, `gameC_invAll`); a chunk whose honest object is never made keeps a uniform key (`chunk_none_le`); together, `Pr[a listed try on c passes] ≤ M · (2 (d + 1))³ / p³ + Pr[the lazy game ends with a guess]` (`forged_chunk_le`) | builds, no `sorry`, no warnings |

**What `main_bound` states.** An attacker sees the shared matrix and `C` real public keys, then chooses two
messages for every block, sees `K` blocks encrypted under their keys with fresh randomness and carrying one of
the two, and guesses which. The difference between its outputs in the two worlds is at most the sum of the LWE
advantages of the `C · 128` row reductions and the `K` block reductions, in both worlds. This is the bound of
PROOF.md sections 6 to 8 for the lattice layer: the game definitions, each transition's distributional
equivalence and the final bound are all checked by Lean.

`main_bound_adaptive` states the same bound for an attacker that picks each block's messages after seeing the
earlier blocks.

**What `final` states.** The real game G0: the attacker is given `A` and the `C` public keys; the game has drawn
every key's secret and error, the noise of every block, the pre-shared key and a fresh `K = (kp, kr)` for each key's
envelope, and a failure flag for each envelope that may be any function of all of these. The attacker asks, adaptively
and with its own coins, for honest envelopes under keys of its choice (each key once) carrying `m₀` or `m₁`, and hands
any object to the honest party, which shows only the status. An honest envelope is its key number, its `NB` blocks with
`K` written into them, the message and its inner tag packed (`pack`) and padded with `kp`, and a tag computed from the
pre-shared key. An object that passes the tag check retires its key number (`retire`), as the code erases the key. Then the probability
that the attacker outputs 1 in world `m₀` is at most that in world `m₁`, plus the probability of a forgery in each world,
plus `2 · C · δ` (each failure flag set with probability at most `δ`), plus the summed LWE advantages of the row and
block reductions in both worlds. Every step between is checked by Lean.

**What it does not cover yet.** That `maxwells_demon.py` implements the model of `Final.lean` is traced in
docs/PROOF_TO_CODE.md and tested byte by byte by tests/test_conformance.py, not proved: Lean does not read Python. The forgery terms of `final` are left as probabilities: `Tag.lean` bounds a forgery by counting,
and `Encoding.lean` shows real chunks meet its hypotheses; `Forge.lean` turns the count into a probability, with the
code's 61-bit keys, and `Tries.lean` reduces a forgery in G1 to a listed try. `Post.lean` shows that in that game each
chunk's key reaches the attacker only through its genuine tag. `Chunk.lean` and `ChunkGame.lean` bound a
forgery on one chunk in that game, up to the chance of a guess: a try, made before a chunk's honest object, that already
carries its polynomials and tags. Still on paper: the bound on that guess, and the sum over chunks in `final`. `final` takes every envelope with the same number of blocks and messages of
one length, as `|m₀| = |m₁|` requires. LWE hardness, the primality of 2^61 − 1 and the decryption-failure bound `δ` stay
assumptions. The block problem draws the key part of its matrix as independent uniform rows; with the uniform `A` this is
a uniform matrix, a fact stated here and not checked in Lean.

## Build

Checked against VCVio commit `17fee88aeef82af4e59466f95ee485aa662d384d` (Lean 4.36.0).

```
git clone https://github.com/Verified-zkEVM/VCVio.git && cd VCVio
git checkout 17fee88aeef82af4e59466f95ee485aa662d384d
lake exe cache get
cp -R /path/to/maxwells-demon/lean/vcvio/MaxwellsDemon /path/to/maxwells-demon/lean/vcvio/MaxwellsDemon.lean .
printf '\nlean_lib MaxwellsDemon\n' >> lakefile.lean
lake build MaxwellsDemon
```

The last line must end in `Build completed successfully`. The added `lean_lib` line stays in your local clone.
