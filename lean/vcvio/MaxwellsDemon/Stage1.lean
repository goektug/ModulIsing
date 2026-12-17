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

Setting. `N` rows (in the scheme `N = 128 · C`: 128 rows for each of `C` keys) share one uniform
`A`. Row `i` is either real, `sᵢᵀA + eᵢᵀ` with its own `sᵢ, eᵢ ← χⁿ`, or uniform. After the
authentication and correctness hops of docs/PROOF.md (sections 4 and 5), everything else the
attacker sees is computed from `A`, the rows and fresh randomness. So the attacker together with
that remaining computation is one function `adv` of `(A, rows)`. Stage 1 bounds how much `adv` can
tell all-real rows from all-uniform rows.

* `hyb k`: rows below `k` uniform, the rest real (`hyb 0` all real, `hyb N` all uniform).
* `red k adv`: the reduction for step `k`. On an LWE challenge `(A, y)` it uses the challenge's
  `A` as the shared matrix, places `y` at row `k`, draws every other row itself (uniform below `k`,
  real above), and runs `adv`.
* `sim_real`, `sim_unif`: on a real challenge the reduction's whole output has exactly the law of
  `hyb k`; on a uniform challenge, of `hyb (k + 1)`. These are the distributional equivalences of
  each transition.
* `stage1`: the distance between all-real and all-uniform rows is at most the sum of the `N`
  reductions' LWE advantages.

Advantages are VCVio's Boolean biases (twice the textbook advantage); `boolDist` is
`|Pr[true] - Pr[true]|`.
-/

open OracleComp Matrix MeasureTheory

namespace MaxwellsDemon

variable (q : ℕ) [NeZero q] (n η N : ℕ)

/-- What `adv` sees: the shared matrix and the `N` rows. -/
abbrev RowsView := Matrix (Fin n) (Fin n) (ZMod q) × (Fin N → Fin n → ZMod q)

/-- A real row for the matrix `A`: `sᵀA + e` with `s, e ← χⁿ`. -/
def realRow (A : Matrix (Fin n) (Fin n) (ZMod q)) : ProbComp (Fin n → ZMod q) := do
  let s ← ProbComp.sampleIID n (cbd q η)
  let e ← ProbComp.sampleIID n (cbd q η)
  return vecMul s A + e

/-- Rows below `k` from `u` (uniform), the rest from `r` (real). -/
def select (k : ℕ) (r u : Fin N → Fin n → ZMod q) : Fin N → Fin n → ZMod q :=
  fun i => if (i : ℕ) < k then u i else r i

/-- Hybrid `k`: one shared uniform `A`; rows below `k` uniform, the rest real. -/
def hyb (k : ℕ) : ProbComp (RowsView q n N) := do
  let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
  let r ← Fin.mOfFn N (fun _ => realRow q n η A)
  let u ← Fin.mOfFn N (fun _ => ($ᵗ (Fin n → ZMod q) : ProbComp (Fin n → ZMod q)))
  return (A, select q n N k r u)

/-- The reduction for step `k`: the challenge `(A, y)` becomes the shared matrix and row `k`. -/
def red (k : Fin N) (adv : RowsView q n N → ProbComp Bool) :
    NoisyLearning.Adversary (rowProblem q n η) := fun p => do
  let r ← Fin.mOfFn N (fun _ => realRow q n η p.1)
  let u ← Fin.mOfFn N (fun _ => ($ᵗ (Fin n → ZMod q) : ProbComp (Fin n → ZMod q)))
  adv (p.1, select q n N k (Function.update r k p.2) u)

omit [NeZero q] in
/-- Placing `y` at row `k` gives the same rows whether `y` is filed as real or as uniform. -/
theorem select_update (k : Fin N) (r u : Fin N → Fin n → ZMod q) (y : Fin n → ZMod q) :
    select q n N k (Function.update r k y) u = select q n N (k + 1) r (Function.update u k y) := by
  funext i
  unfold select
  rcases lt_trichotomy (i : ℕ) k with h | h | h
  · have hne : i ≠ k := fun he => by rw [he] at h; exact lt_irrefl _ h
    rw [ite_eq_left h, ite_eq_left (Nat.lt_succ_of_lt h), Function.update_of_ne hne]
  · have he : i = k := Fin.ext h
    rw [ite_eq_right (by omega), ite_eq_left (by omega), he, Function.update_self,
      Function.update_self]
  · have hne : i ≠ k := fun he => by rw [he] at h; exact lt_irrefl _ h
    rw [ite_eq_right (by omega), ite_eq_right (by omega), Function.update_of_ne hne]

/-- **Simulation, real challenge.** The reduction's output has the law of `hyb k`. -/
theorem sim_real (k : Fin N) (adv : RowsView q n N → ProbComp Bool) :
    NoisyLearning.realExperiment (rowProblem q n η) (red q n η N k adv) =ᵈ
      (hyb q n η N k >>= adv) := by
  simp only [NoisyLearning.realExperiment, NoisyLearning.distr, rowProblem, red, hyb,
    bind_assoc, pure_bind]
  refine EvalDistEq.bind_right _ fun A => ?_
  refine EvalDistEq.symm ?_
  -- draw row `k` afresh after the others (the law of independent rows is unchanged) ...
  refine (EvalDistEq.bind_left
    (Fin.mOfFn_resample (fun _ : Fin N => realRow q n η A) k).symm _).trans ?_
  simp only [bind_assoc, pure_bind]
  -- ... then draw it first, which is the LWE sample `sᵀA + e` of the challenge.
  refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
  simp only [realRow, bind_assoc, pure_bind]
  exact EvalDistEq.refl _

/-- **Simulation, uniform challenge.** The reduction's output has the law of `hyb (k + 1)`. -/
theorem sim_unif (k : Fin N) (adv : RowsView q n N → ProbComp Bool) :
    NoisyLearning.randomExperiment (rowProblem q n η) (red q n η N k adv) =ᵈ
      (hyb q n η N (k + 1) >>= adv) := by
  simp only [NoisyLearning.randomExperiment, NoisyLearning.uniformDistr, rowProblem, red, hyb,
    bind_assoc, pure_bind, select_update]
  refine EvalDistEq.bind_right _ fun A => ?_
  refine EvalDistEq.symm ?_
  -- draw uniform row `k` afresh after the other uniform rows ...
  refine (EvalDistEq.bind_right _ fun r => EvalDistEq.bind_left
    (Fin.mOfFn_resample (fun _ : Fin N =>
      ($ᵗ (Fin n → ZMod q) : ProbComp (Fin n → ZMod q))) k).symm _).trans ?_
  simp only [bind_assoc, pure_bind]
  -- ... then move it in front of the uniform rows and in front of the real rows.
  refine (EvalDistEq.bind_right _ fun r =>
    EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
  refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
  exact EvalDistEq.refl _

/-- **Stage 1.** All-real rows and all-uniform rows, every row sharing one `A`, are told apart by
`adv` with at most the summed LWE advantages of the `N` reductions. -/
theorem stage1 (adv : RowsView q n N → ProbComp Bool) :
    (𝒟[hyb q n η N 0 >>= adv]).boolDist 𝒟[hyb q n η N N >>= adv] ≤
      ∑ k : Fin N, NoisyLearning.advantage (rowProblem q n η) (red q n η N k adv) := by
  refine (Measure.boolDist_le_sum_range (fun i => 𝒟[hyb q n η N i >>= adv]) N).trans ?_
  rw [Finset.sum_range]
  refine le_of_eq (Finset.sum_congr rfl fun k _ => ?_)
  rw [NoisyLearning.advantage_eq_boolDist, (sim_real q n η N k adv).evalDist_eq,
    (sim_unif q n η N k adv).evalDist_eq]

end MaxwellsDemon
