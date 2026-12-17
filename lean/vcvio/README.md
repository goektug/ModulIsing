# Lean proof of PROOF.md on VCVio

These files check the confidentiality argument of [docs/PROOF.md](../../docs/PROOF.md) in Lean 4 with
[VCVio](https://github.com/Verified-zkEVM/VCVio), a framework for game-based cryptographic proofs on Mathlib.
They are built inside a clone of VCVio as one extra library. `lean/Hybrid.lean`, one folder up, is the earlier
arithmetic-only check and is built separately.

| File | Checks | Status |
| --- | --- | --- |
| `MaxwellsDemon/LWE.lean` | the two LWE problems as VCVio `NoisyLearning.Problem` instances: one public-key row (768 samples) and one ciphertext block (896 samples), both with secrets from the centred binomial distribution | builds |
| `MaxwellsDemon/Stage1.lean` | section 6: `N` secret rows sharing one matrix `A` become uniform row by row; the reduction embeds the challenge in one row, and its output has exactly the law of hybrid `k` (real challenge) or `k + 1` (uniform challenge): `sim_real`, `sim_unif`, `stage1` | builds, no `sorry` |
| `MaxwellsDemon/Stage2.lean` | section 7: with uniform keys, `K` ciphertext blocks become uniform block by block; the reduction embeds the 896-sample challenge into the shared pair `(A, B*)` and simulates every other key and block: `sim2_real`, `sim2_unif`, `stage2` | builds, no `sorry` |
| `Games.lean`, `Main.lean` | sections 4, 5 and 7.2 (the authentication and correctness hops, the last hybrid) and the assembled bound | to do |

What is machine-checked so far: both hybrid stages, for any attacker that sees the shared matrix, the keys and the
blocks, and computes the rest of its view from them and fresh randomness. That the scheme's view after the
authentication and correctness hops has this form is argued in PROOF.md and will be checked in `Games.lean`. LWE
hardness, the tag bound and the decryption-failure probability stay assumptions.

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
