/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.Stage1

/-!
# Maxwell's Demon, stage 2: the ciphertext blocks become uniform

Section 7 of docs/PROOF.md, machine-checked. After stage 1 every public key `Bt` is uniform and
independent of `A` and of the other keys. Each ciphertext block uses one key and its own fresh
`r, e₁, e₂`. The point made in feedback on the forum: the reduction must embed the 896-sample LWE
instance into the shared pair `(A, Bt)` while it simulates every other key and block consistently.

Setting. `C` uniform keys and `K` blocks share one uniform `A`; block `j` uses key `κ j` (in the
scheme, at most 64 blocks per key). A real block is `(Aᵀr + e₁, Bt·r + e₂)`, before the message is
added, computed from its own randomness `(r, e₁, e₂)`; adding the message is done by `adv`, like
everything else the attacker sees.

* `hyb2 k`: blocks below `k` uniform, the rest real (`hyb2 0` all real, `hyb2 K` all uniform).
* `red2 k adv`: on an LWE challenge `((A, B*), y)` it uses `A` as the shared matrix, `B*` as the key
  of block `k`, draws every other key uniformly, places `y` at block `k`, and draws every other
  block itself (uniform below `k`, real above, each with the key it belongs to).
* `sim2_real`, `sim2_unif`: on a real challenge the reduction's whole output has the law of
  `hyb2 k`; on a uniform one, of `hyb2 (k + 1)`.
* `stage2`: all-real and all-uniform blocks are told apart with at most the summed advantages.
-/

open OracleComp Matrix MeasureTheory

namespace MaxwellsDemon

variable (q : ℕ) [NeZero q] (n ℓ η C K : ℕ) (κ : Fin K → Fin C)

/-- A block before the message: `(Aᵀr + e₁, Bt·r + e₂)`. -/
abbrev Blk := (Fin n → ZMod q) × (Fin ℓ → ZMod q)

/-- What `adv` sees: the shared matrix, the `C` keys and the `K` blocks. -/
abbrev BlocksView :=
  Matrix (Fin n) (Fin n) (ZMod q) × (Fin C → Matrix (Fin ℓ) (Fin n) (ZMod q)) ×
    (Fin K → Blk q n ℓ)

/-- The fresh randomness of one block: `(r, e₁, e₂)`. -/
abbrev Noise := (Fin n → ZMod q) × (Fin n → ZMod q) × (Fin ℓ → ZMod q)

/-- Draw one block's randomness: `r, e₁ ← χⁿ`, `e₂ ← χ^ℓ`. -/
def noise : ProbComp (Noise q n ℓ) := do
  let r ← ProbComp.sampleIID n (cbd q η)
  let e₁ ← ProbComp.sampleIID n (cbd q η)
  let e₂ ← ProbComp.sampleIID ℓ (cbd q η)
  return (r, e₁, e₂)

/-- A real block from its randomness: `(Aᵀr + e₁, Bt·r + e₂)`. -/
def mkBlock (A : Matrix (Fin n) (Fin n) (ZMod q)) (Bt : Matrix (Fin ℓ) (Fin n) (ZMod q))
    (z : Noise q n ℓ) : Blk q n ℓ :=
  (vecMul z.1 A + z.2.1, Bt *ᵥ z.1 + z.2.2)

/-- The real blocks: block `j` from its randomness and its key `κ j`. -/
def blocks (A : Matrix (Fin n) (Fin n) (ZMod q)) (Bs : Fin C → Matrix (Fin ℓ) (Fin n) (ZMod q))
    (w : Fin K → Noise q n ℓ) : Fin K → Blk q n ℓ :=
  fun j => mkBlock q n ℓ A (Bs (κ j)) (w j)

/-- Blocks below `k` from `u` (uniform), the rest from `r` (real). -/
def selectB (k : ℕ) (r u : Fin K → Blk q n ℓ) : Fin K → Blk q n ℓ :=
  fun i => if (i : ℕ) < k then u i else r i

/-- Hybrid `k`: uniform `A` and keys; blocks below `k` uniform, the rest real. Each real block is
computed from its own randomness, drawn independently of everything else. -/
def hyb2 (k : ℕ) : ProbComp (BlocksView q n ℓ C K) := do
  let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
  let Bs ← Fin.mOfFn C (fun _ =>
    ($ᵗ Matrix (Fin ℓ) (Fin n) (ZMod q) : ProbComp (Matrix (Fin ℓ) (Fin n) (ZMod q))))
  let w ← Fin.mOfFn K (fun _ => noise q n ℓ η)
  let u ← Fin.mOfFn K (fun _ => ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ)))
  return (A, Bs, selectB q n ℓ K k (blocks q n ℓ C K κ A Bs w) u)

/-- The reduction for block `k`: the challenge `((A, B*), y)` becomes the shared matrix, the key of
block `k`, and block `k`. -/
def red2 (k : Fin K) (adv : BlocksView q n ℓ C K → ProbComp Bool) :
    NoisyLearning.Adversary (blockProblem q n ℓ η) := fun p => do
  let Bs0 ← Fin.mOfFn C (fun _ =>
    ($ᵗ Matrix (Fin ℓ) (Fin n) (ZMod q) : ProbComp (Matrix (Fin ℓ) (Fin n) (ZMod q))))
  let w ← Fin.mOfFn K (fun _ => noise q n ℓ η)
  let u ← Fin.mOfFn K (fun _ => ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ)))
  adv (p.1.1, Function.update Bs0 (κ k) p.1.2, selectB q n ℓ K k
    (Function.update (blocks q n ℓ C K κ p.1.1 (Function.update Bs0 (κ k) p.1.2) w) k p.2) u)

omit [NeZero q] in
/-- Placing `y` at block `k` gives the same blocks whether `y` is filed as real or as uniform. -/
theorem selectB_update (k : Fin K) (r u : Fin K → Blk q n ℓ) (y : Blk q n ℓ) :
    selectB q n ℓ K k (Function.update r k y) u =
      selectB q n ℓ K (k + 1) r (Function.update u k y) := by
  funext i
  unfold selectB
  rcases lt_trichotomy (i : ℕ) k with h | h | h
  · have hne : i ≠ k := fun he => by rw [he] at h; exact lt_irrefl _ h
    rw [ite_eq_left h, ite_eq_left (Nat.lt_succ_of_lt h), Function.update_of_ne hne]
  · have he : i = k := Fin.ext h
    rw [ite_eq_right (by omega), ite_eq_left (by omega), he, Function.update_self,
      Function.update_self]
  · have hne : i ≠ k := fun he => by rw [he] at h; exact lt_irrefl _ h
    rw [ite_eq_right (by omega), ite_eq_right (by omega), Function.update_of_ne hne]

omit [NeZero q] in
/-- Fresh randomness for block `k` gives block `k` computed from it, the rest unchanged. -/
theorem blocks_update (k : Fin K) (A : Matrix (Fin n) (Fin n) (ZMod q))
    (Bs : Fin C → Matrix (Fin ℓ) (Fin n) (ZMod q)) (w : Fin K → Noise q n ℓ) (z : Noise q n ℓ) :
    blocks q n ℓ C K κ A Bs (Function.update w k z) =
      Function.update (blocks q n ℓ C K κ A Bs w) k (mkBlock q n ℓ A (Bs (κ k)) z) := by
  funext j
  rcases eq_or_ne j k with rfl | h
  · simp [blocks]
  · simp [blocks, Function.update_of_ne h]

/-- **Simulation, real challenge.** The reduction's output has the law of `hyb2 k`. -/
theorem sim2_real (k : Fin K) (adv : BlocksView q n ℓ C K → ProbComp Bool) :
    NoisyLearning.realExperiment (blockProblem q n ℓ η) (red2 q n ℓ η C K κ k adv) =ᵈ
      (hyb2 q n ℓ η C K κ k >>= adv) := by
  simp only [NoisyLearning.realExperiment, NoisyLearning.distr, blockProblem, red2, hyb2,
    bind_assoc, pure_bind, Prod.mk_add_mk]
  rw [SampleableType.uniformSample_prod_eq_bind (Matrix (Fin n) (Fin n) (ZMod q))
    (Matrix (Fin ℓ) (Fin n) (ZMod q))]
  simp only [bind_assoc, pure_bind]
  refine EvalDistEq.bind_right _ fun A => ?_
  refine EvalDistEq.symm ?_
  -- the key of block `k` drawn afresh after the other keys ...
  refine (EvalDistEq.bind_left (Fin.mOfFn_resample (fun _ : Fin C =>
    ($ᵗ Matrix (Fin ℓ) (Fin n) (ZMod q) : ProbComp (Matrix (Fin ℓ) (Fin n) (ZMod q))))
      (κ k)).symm _).trans ?_
  simp only [bind_assoc, pure_bind]
  -- ... and the randomness of block `k` drawn afresh after that of the other blocks
  refine (EvalDistEq.bind_right _ fun Bs0 => EvalDistEq.bind_right _ fun Bst =>
    EvalDistEq.bind_left (Fin.mOfFn_resample (fun _ : Fin K => noise q n ℓ η) k).symm _).trans ?_
  simp only [bind_assoc, pure_bind, blocks_update, Function.update_self]
  -- order: Bs0; B*; w; z  →  Bs0; B*; z; w  →  B*; Bs0; z; w  →  B*; z; Bs0; w
  refine (EvalDistEq.bind_right _ fun Bs0 => EvalDistEq.bind_right _ fun Bst =>
    EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
  refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
  refine (EvalDistEq.bind_right _ fun Bst =>
    EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
  simp only [noise, mkBlock, bind_assoc, pure_bind]
  exact EvalDistEq.refl _

/-- **Simulation, uniform challenge.** The reduction's output has the law of `hyb2 (k + 1)`. -/
theorem sim2_unif (k : Fin K) (adv : BlocksView q n ℓ C K → ProbComp Bool) :
    NoisyLearning.randomExperiment (blockProblem q n ℓ η) (red2 q n ℓ η C K κ k adv) =ᵈ
      (hyb2 q n ℓ η C K κ (k + 1) >>= adv) := by
  simp only [NoisyLearning.randomExperiment, NoisyLearning.uniformDistr, blockProblem, red2,
    hyb2, bind_assoc, pure_bind, selectB_update]
  rw [SampleableType.uniformSample_prod_eq_bind (Matrix (Fin n) (Fin n) (ZMod q))
    (Matrix (Fin ℓ) (Fin n) (ZMod q))]
  simp only [bind_assoc, pure_bind]
  refine EvalDistEq.bind_right _ fun A => ?_
  refine EvalDistEq.symm ?_
  -- the key of block `k` drawn afresh after the other keys ...
  refine (EvalDistEq.bind_left (Fin.mOfFn_resample (fun _ : Fin C =>
    ($ᵗ Matrix (Fin ℓ) (Fin n) (ZMod q) : ProbComp (Matrix (Fin ℓ) (Fin n) (ZMod q))))
      (κ k)).symm _).trans ?_
  simp only [bind_assoc, pure_bind]
  -- ... and uniform block `k` drawn afresh after the other uniform blocks
  refine (EvalDistEq.bind_right _ fun Bs0 => EvalDistEq.bind_right _ fun Bst =>
    EvalDistEq.bind_right _ fun w => EvalDistEq.bind_left (Fin.mOfFn_resample (fun _ : Fin K =>
      ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ))) k).symm _).trans ?_
  simp only [bind_assoc, pure_bind]
  -- order: Bs0; B*; w; v; y  →  B*; Bs0; w; v; y  →  B*; Bs0; w; y; v  →  B*; Bs0; y; w; v
  --        →  B*; y; Bs0; w; v
  refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
  refine (EvalDistEq.bind_right _ fun Bst => EvalDistEq.bind_right _ fun Bs0 =>
    EvalDistEq.bind_right _ fun w =>
      EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
  refine (EvalDistEq.bind_right _ fun Bst => EvalDistEq.bind_right _ fun Bs0 =>
    EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
  refine (EvalDistEq.bind_right _ fun Bst =>
    EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
  exact EvalDistEq.refl _

/-- **Stage 2.** All-real and all-uniform ciphertext blocks, under uniform keys sharing one `A`,
are told apart by `adv` with at most the summed LWE advantages of the `K` reductions. -/
theorem stage2 (adv : BlocksView q n ℓ C K → ProbComp Bool) :
    (𝒟[hyb2 q n ℓ η C K κ 0 >>= adv]).boolDist 𝒟[hyb2 q n ℓ η C K κ K >>= adv] ≤
      ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η) (red2 q n ℓ η C K κ k adv) := by
  refine (Measure.boolDist_le_sum_range (fun i => 𝒟[hyb2 q n ℓ η C K κ i >>= adv]) K).trans ?_
  rw [Finset.sum_range]
  refine le_of_eq (Finset.sum_congr rfl fun k _ => ?_)
  rw [NoisyLearning.advantage_eq_boolDist, (sim2_real q n ℓ η C K κ k adv).evalDist_eq,
    (sim2_unif q n ℓ η C K κ k adv).evalDist_eq]

end MaxwellsDemon
