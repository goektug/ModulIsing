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
| `MaxwellsDemon/Tag.lean` | the tag bound of A4 by counting: of the `p³` keys that agree with one genuine object and its three tags, at most `Q · d³` accept one of `Q` tries fixed before the key (`card_view3`, `card_tries3_le`) | builds, no `sorry`, no warnings |
| `MaxwellsDemon/Hops.lean` | PROOF.md sections 4 and 5 in a model of the interactive game: an adaptive attacker with its own coins asks for honest objects and hands any object to the honest party; G0 (real), G1 (non-genuine objects rejected and counted as failed tags) and G2 (failing honest objects delivered) agree until a ghost flag goes up (`hop4`, `forged_eq`, `hop5`); honest randomness and failure flags are drawn in advance, so a failure needs a set flag whatever keys the attacker uses (`failed_le`), bounded by the union bound (`some_fail_le`); together `hops`: `Pr_G0[E] ≤ Pr_G2[E] + Pr[forged] + N · δ` | builds, no `sorry`, no warnings |

**What `main_bound` states.** An attacker sees the shared matrix and `C` real public keys, then chooses two
messages for every block, sees `K` blocks encrypted under their keys with fresh randomness and carrying one of
the two, and guesses which. The difference between its outputs in the two worlds is at most the sum of the LWE
advantages of the `C · 128` row reductions and the `K` block reductions, in both worlds. This is the bound of
PROOF.md sections 6 to 8 for the lattice layer: the game definitions, each transition's distributional
equivalence and the final bound are all checked by Lean.

`main_bound_adaptive` states the same bound for an attacker that picks each block's messages after seeing the
earlier blocks.

**What it does not cover yet.** That `maxwells_demon.py` implements the model of `Hops.lean` (traced in
docs/PROOF_TO_CODE.md); that the attacker's view leaves the tag key uniform, which links `Tag.lean` to the forgery
probability in `Hops.lean`; the encoding of objects as tag polynomials; the one-time pad on the payload and the inner
tag. LWE hardness, the primality of 2^61 − 1 and the decryption-failure probability stay assumptions. The block problem draws the key part of its
matrix as independent uniform rows; with the uniform `A` this is a uniform matrix, a fact stated here and not
checked in Lean.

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
