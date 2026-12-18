/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/

import VCVio.CryptoFoundations.HardnessAssumptions.NoisyLearning

/-!
# Maxwell's Demon: the two LWE problems of the proof

First file of the machine-checked proof planned in docs/PROOF.md, section 10.

It fixes the two decision problems that docs/PROOF.md reduces to, as instances of VCVio's generic
`NoisyLearning.Problem`, the same way VCVio's ML-KEM proof fixes its Module-LWE problems:

* `rowProblem`: one row of a public key (stage 1, section 6). The public challenge is the shared
  matrix `A`, the secret `s` and the error `e` are drawn from the centred binomial distribution,
  and the decision target is `A s + e` (768 samples, the rows of `A`) against a uniform row.
* `blockProblem`: one ciphertext block (stage 2, section 7). The public challenge is the pair
  `(A, Bt)`, the secret is the block's `r`, and the target is the pair `u = Aᵀr + e₁`,
  `v = Bt·r + e₂` (768 + 128 = 896 samples) against a uniform pair. `Bt` is drawn as `ℓ`
  independent uniform rows, which is how the public keys arise in the proof; together with the
  uniform `A` this is a uniform 896 × 768 matrix.

Both use the normal form of LWE: the secret comes from the noise distribution, not uniformly.
Nothing here says either problem is hard; that stays an assumption of the main theorem.
The non-degeneracy lemmas only rule out the trivial case in which real and uniform samples have
disjoint supports.

Build (inside the VCVio clone): `lake env lean MaxwellsDemon/LWE.lean`.
-/

open OracleComp Matrix

namespace MaxwellsDemon

variable (q : ℕ) [NeZero q]

/-- The centred binomial distribution CBD_η on `ZMod q`: the number of ones among `η` fair bits
minus the number of ones among another `η` fair bits. -/
def cbd (η : ℕ) : ProbComp (ZMod q) := do
  let x ← ProbComp.sampleIID η ($ᵗ Bool)
  let y ← ProbComp.sampleIID η ($ᵗ Bool)
  return (∑ i, if x i then (1 : ZMod q) else 0) - ∑ i, if y i then (1 : ZMod q) else 0

/-- **Stage 1: one row of a public key.** `(A, A s + e)` against `(A, u)`: row `i` of
`Bt = SᵀAᵀ + E`, as in the code (`St @ A.T`), so that it cancels against `u = Aᵀr` in decryption. -/
def rowProblem (n η : ℕ) :
    NoisyLearning.Problem (Matrix (Fin n) (Fin n) (ZMod q)) (Fin n → ZMod q) (Fin n → ZMod q)
    where
  sampleChallenge := $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
  sampleSecret := ProbComp.sampleIID n (cbd q η)
  sampleError := ProbComp.sampleIID n (cbd q η)
  noiseless := fun s A => A *ᵥ s
  sampleUniform := $ᵗ (Fin n → ZMod q)

/-- **Stage 2: one ciphertext block.** `((A, Bt), (Aᵀr + e₁, Bt·r + e₂))` against
`((A, Bt), (u₁, u₂))`. -/
def blockProblem (n ℓ η : ℕ) :
    NoisyLearning.Problem (Matrix (Fin n) (Fin n) (ZMod q) × Matrix (Fin ℓ) (Fin n) (ZMod q))
      (Fin n → ZMod q) ((Fin n → ZMod q) × (Fin ℓ → ZMod q)) where
  sampleChallenge := do
    let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
    let rows ← Fin.mOfFn ℓ (fun _ => ($ᵗ (Fin n → ZMod q) : ProbComp (Fin n → ZMod q)))
    return (A, Matrix.of rows)
  sampleSecret := ProbComp.sampleIID n (cbd q η)
  sampleError := do
    let e₁ ← ProbComp.sampleIID n (cbd q η)
    let e₂ ← ProbComp.sampleIID ℓ (cbd q η)
    return (e₁, e₂)
  noiseless := fun r AB => (vecMul r AB.1, AB.2 *ᵥ r)
  sampleUniform := $ᵗ ((Fin n → ZMod q) × (Fin ℓ → ZMod q))

/-- Real row samples are possible uniform samples. -/
theorem rowProblem_support_subset (n η : ℕ) :
    support (NoisyLearning.distr (rowProblem q n η)) ⊆
      support (NoisyLearning.uniformDistr (rowProblem q n η)) :=
  NoisyLearning.support_distr_subset_support_uniformDistr _
    (support_uniformSample (Fin n → ZMod q))

/-- Real block samples are possible uniform samples. -/
theorem blockProblem_support_subset (n ℓ η : ℕ) :
    support (NoisyLearning.distr (blockProblem q n ℓ η)) ⊆
      support (NoisyLearning.uniformDistr (blockProblem q n ℓ η)) :=
  NoisyLearning.support_distr_subset_support_uniformDistr _
    (support_uniformSample ((Fin n → ZMod q) × (Fin ℓ → ZMod q)))

/-- The parameters of version 5: q = 3329, n = 768, ℓ = 128, η = 2. -/
abbrev mdRow := rowProblem 3329 768 2
abbrev mdBlock := blockProblem 3329 768 128 2

end MaxwellsDemon
