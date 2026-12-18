/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.LWE
import VCVio.OracleComp.EvalDist.PiSampling

/-!
# Maxwell's Demon, stage 1: the public-key rows become uniform

Section 6 of docs/PROOF.md, machine-checked. This is the point raised in feedback on the forum:
many secret rows share one public matrix `A`, so the reduction must embed an LWE challenge in one
row while keeping the joint distribution of every row and of `A` exactly as in the hybrid games.

Setting. `C` keys of `ℓ` rows each share one uniform `A`; row `(c, i)` is the `i`-th row of key `c`,
either real, `A s + e` with its own `s, e ← χⁿ`, or uniform. Rows are replaced one at a time, in
the order `c * ℓ + i` given by `finProdFinEquiv`. After the authentication and correctness hops of
docs/PROOF.md (sections 4 and 5), everything else the attacker sees is computed from `A`, the
rows and fresh randomness, so the attacker together with that computation is one function `adv`
of `(A, rows)`.

* `hyb k`: rows before position `k` uniform, the rest real (`hyb 0` all real, `hyb (C * ℓ)` all
  uniform).
* `red k adv`: the reduction for step `k`. On an LWE challenge `(A, y)` it uses the challenge's
  `A` as the shared matrix, places `y` at row `idx k`, draws every other row itself, and runs `adv`.
* `sim_real`, `sim_unif`: on a real challenge the reduction's whole output has exactly the law of
  `hyb k`; on a uniform challenge, of `hyb (k + 1)`.
* `stage1`: all-real and all-uniform rows are told apart with at most the summed advantages.

Advantages are VCVio's Boolean biases (twice the textbook advantage).
-/

open OracleComp Matrix MeasureTheory

namespace MaxwellsDemon

variable (q : ℕ) [NeZero q] (n η C ℓ : ℕ)

/-- The rows of all keys: `rows c i` is row `i` of key `c`. -/
abbrev Rows := Fin C → Fin ℓ → Fin n → ZMod q

/-- What `adv` sees: the shared matrix and every key's rows. -/
abbrev RowsView := Matrix (Fin n) (Fin n) (ZMod q) × Rows q n C ℓ

/-- Step `k` replaces row `idx k`. -/
def idx (k : Fin (C * ℓ)) : Fin C × Fin ℓ := finProdFinEquiv.symm k

/-- The position of row `(c, i)` in the order of replacement. -/
def pos (p : Fin C × Fin ℓ) : ℕ := (finProdFinEquiv p : Fin (C * ℓ))

/-- Overwrite row `p` with `y`. -/
def upd {α : Type} (R : Fin C → Fin ℓ → α) (p : Fin C × Fin ℓ) (y : α) : Fin C → Fin ℓ → α :=
  Function.update R p.1 (Function.update (R p.1) p.2 y)

/-- A real row for the matrix `A`: `A s + e` with `s, e ← χⁿ`. -/
def realRow (A : Matrix (Fin n) (Fin n) (ZMod q)) : ProbComp (Fin n → ZMod q) := do
  let s ← ProbComp.sampleIID n (cbd q η)
  let e ← ProbComp.sampleIID n (cbd q η)
  return Matrix.mulVec A s + e

/-- Rows at positions below `k` from `U` (uniform), the rest from `R` (real). -/
def select (k : ℕ) (R U : Rows q n C ℓ) : Rows q n C ℓ :=
  fun c i => if pos C ℓ (c, i) < k then U c i else R c i

/-- Independent draws of every row. -/
def table {α : Type} (g : ProbComp α) : ProbComp (Fin C → Fin ℓ → α) :=
  Fin.mOfFn C (fun _ => Fin.mOfFn ℓ (fun _ => g))

/-- Hybrid `k`: one shared uniform `A`; rows before position `k` uniform, the rest real. -/
def hyb (k : ℕ) : ProbComp (RowsView q n C ℓ) := do
  let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
  let R ← table C ℓ (realRow q n η A)
  let U ← table C ℓ ($ᵗ (Fin n → ZMod q) : ProbComp (Fin n → ZMod q))
  return (A, select q n C ℓ k R U)

/-- The reduction for step `k`: the challenge `(A, y)` becomes the shared matrix and row `idx k`. -/
def red (k : Fin (C * ℓ)) (adv : RowsView q n C ℓ → ProbComp Bool) :
    NoisyLearning.Adversary (rowProblem q n η) := fun p => do
  let R ← table C ℓ (realRow q n η p.1)
  let U ← table C ℓ ($ᵗ (Fin n → ZMod q) : ProbComp (Fin n → ZMod q))
  adv (p.1, select q n C ℓ k (upd C ℓ R (idx C ℓ k) p.2) U)

/-- Row `idx k` sits at position `k`, and no other row does. -/
theorem pos_eq_iff (k : Fin (C * ℓ)) (p : Fin C × Fin ℓ) : pos C ℓ p = k ↔ p = idx C ℓ k := by
  unfold pos idx
  constructor
  · intro h
    exact (Equiv.eq_symm_apply _).mpr (Fin.ext h)
  · rintro rfl
    rw [Equiv.apply_symm_apply]

/-- Reading an overwritten row. -/
theorem upd_apply {α : Type} (R : Fin C → Fin ℓ → α) (p : Fin C × Fin ℓ) (y : α)
    (c : Fin C) (i : Fin ℓ) : upd C ℓ R p y c i = if (c, i) = p then y else R c i := by
  obtain ⟨c₀, i₀⟩ := p
  unfold upd
  by_cases hc : c = c₀
  · subst hc
    by_cases hi : i = i₀
    · subst hi; simp
    · simp [hi]
  · simp [hc]

omit [NeZero q] in
/-- Placing `y` at row `idx k` gives the same rows whether `y` is filed as real or as uniform. -/
theorem select_update (k : Fin (C * ℓ)) (R U : Rows q n C ℓ) (y : Fin n → ZMod q) :
    select q n C ℓ k (upd C ℓ R (idx C ℓ k) y) U =
      select q n C ℓ (k + 1) R (upd C ℓ U (idx C ℓ k) y) := by
  funext c i
  unfold select
  rw [upd_apply, upd_apply]
  by_cases he : (c, i) = idx C ℓ k
  · have hp := (pos_eq_iff C ℓ k (c, i)).mpr he
    have h1 : ¬ pos C ℓ (c, i) < k := by omega
    have h2 : pos C ℓ (c, i) < k + 1 := by omega
    rw [ite_eq_left he, ite_eq_left he]
    simp only [h1, h2, ↓reduceIte]
  · have hp : pos C ℓ (c, i) ≠ k := fun h => he ((pos_eq_iff C ℓ k (c, i)).mp h)
    rw [ite_eq_right he, ite_eq_right he]
    by_cases hl : pos C ℓ (c, i) < k
    · have h2 : pos C ℓ (c, i) < k + 1 := by omega
      simp only [hl, h2, ↓reduceIte]
    · have h2 : ¬ pos C ℓ (c, i) < k + 1 := by omega
      simp only [hl, h2, ↓reduceIte]

/-- Redrawing one row of a table of independent rows leaves its law unchanged. -/
theorem table_resample {α : Type} (g : ProbComp α) (p : Fin C × Fin ℓ) :
    (do let R ← table C ℓ g; let x ← g; pure (upd C ℓ R p x)) =ᵈ table C ℓ g := by
  unfold table
  refine (EvalDistEq.bind_left
    (Fin.mOfFn_resample (fun _ : Fin C => Fin.mOfFn ℓ (fun _ => g)) p.1).symm _).trans ?_
  simp only [bind_assoc, pure_bind, upd, Function.update_self, Function.update_idem]
  refine EvalDistEq.trans ?_
    (Fin.mOfFn_resample (fun _ : Fin C => Fin.mOfFn ℓ (fun _ => g)) p.1)
  refine EvalDistEq.bind_right _ fun R₀ => ?_
  refine EvalDistEq.trans ?_
    (EvalDistEq.bind_left (Fin.mOfFn_resample (fun _ : Fin ℓ => g) p.2) _)
  simp only [bind_assoc, pure_bind]
  exact EvalDistEq.refl _

/-- **Simulation, real challenge.** The reduction's output has the law of `hyb k`. -/
theorem sim_real (k : Fin (C * ℓ)) (adv : RowsView q n C ℓ → ProbComp Bool) :
    NoisyLearning.realExperiment (rowProblem q n η) (red q n η C ℓ k adv) =ᵈ
      (hyb q n η C ℓ k >>= adv) := by
  simp only [NoisyLearning.realExperiment, NoisyLearning.distr, rowProblem, red, hyb,
    bind_assoc, pure_bind]
  refine EvalDistEq.bind_right _ fun A => ?_
  refine EvalDistEq.symm ?_
  -- draw row `idx k` afresh after the others (the law of independent rows is unchanged) ...
  refine (EvalDistEq.bind_left (table_resample C ℓ (realRow q n η A) (idx C ℓ k)).symm _).trans ?_
  simp only [bind_assoc, pure_bind]
  -- ... then draw it first, which is the LWE sample `A s + e` of the challenge.
  refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
  simp only [realRow, bind_assoc, pure_bind]
  exact EvalDistEq.refl _

/-- **Simulation, uniform challenge.** The reduction's output has the law of `hyb (k + 1)`. -/
theorem sim_unif (k : Fin (C * ℓ)) (adv : RowsView q n C ℓ → ProbComp Bool) :
    NoisyLearning.randomExperiment (rowProblem q n η) (red q n η C ℓ k adv) =ᵈ
      (hyb q n η C ℓ (k + 1) >>= adv) := by
  simp only [NoisyLearning.randomExperiment, NoisyLearning.uniformDistr, rowProblem, red, hyb,
    bind_assoc, pure_bind, select_update]
  refine EvalDistEq.bind_right _ fun A => ?_
  refine EvalDistEq.symm ?_
  -- draw uniform row `idx k` afresh after the other uniform rows ...
  refine (EvalDistEq.bind_right _ fun R => EvalDistEq.bind_left (table_resample C ℓ
    ($ᵗ (Fin n → ZMod q) : ProbComp (Fin n → ZMod q)) (idx C ℓ k)).symm _).trans ?_
  simp only [bind_assoc, pure_bind]
  -- ... then move it in front of the uniform rows and in front of the real rows.
  refine (EvalDistEq.bind_right _ fun R =>
    EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
  refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
  exact EvalDistEq.refl _

/-- **Stage 1.** All-real rows and all-uniform rows, every row sharing one `A`, are told apart by
`adv` with at most the summed LWE advantages of the `C * ℓ` reductions. -/
theorem stage1 (adv : RowsView q n C ℓ → ProbComp Bool) :
    (𝒟[hyb q n η C ℓ 0 >>= adv]).boolDist 𝒟[hyb q n η C ℓ (C * ℓ) >>= adv] ≤
      ∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η) (red q n η C ℓ k adv) := by
  refine (Measure.boolDist_le_sum_range (fun i => 𝒟[hyb q n η C ℓ i >>= adv]) (C * ℓ)).trans ?_
  rw [Finset.sum_range]
  refine le_of_eq (Finset.sum_congr rfl fun k _ => ?_)
  rw [NoisyLearning.advantage_eq_boolDist, (sim_real q n η C ℓ k adv).evalDist_eq,
    (sim_unif q n η C ℓ k adv).evalDist_eq]

end MaxwellsDemon
