/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.Post

/-!
# Maxwell's Demon: a forgery on one chunk, at the end of the lazy game

Step 3 of the forgery link (PROOF.md section 10), part 3a. At the end of the lazy game of
`Post.lean`, chunk `c` has kept the polynomials `A` of its honest object and a witness key `K₀`;
the key of `c` is then drawn from the raw keys that give the tags `ψ_A(K₀)`. A listed try on `c`
is accepted when its tags are those of its own polynomials under that key.

* `chunk_end_le`: with at most `M` tries on `c` listed, the chance that one is accepted is at
  most `M · (2 (d + 1))³ / p³`, plus `1` if some listed try already carries the polynomials and
  the tags of the honest object (`guess`). Tries with other polynomials are bounded by
  `Forge.post_forge_le`; a try with the same polynomials is accepted only if its tags are the
  honest object's.

A try that equals the honest object can only have been listed before that object was made (once
made, it is delivered, not listed): `guess` is a guess made before the tags were drawn. Part 3b
bounds it.
-/

open OracleComp OracleComp.UniformPreimage
open Polynomial
open scoped ENNReal

noncomputable section

namespace MaxwellsDemon.Hops

open MaxwellsDemon.Forge

variable {p : ℕ} [Fact p.Prime] [NeZero p] {Obj : Type} {N : ℕ}

/-- How an offered object is checked: its conversation number, its lane polynomials, its tags. -/
structure Check (p : ℕ) (Obj : Type) (N : ℕ) where
  numOf : Obj → Fin N
  polyOf : Obj → Fin 3 → (ZMod p)[X]
  tagOf : Obj → Fin 3 → ZMod p

variable (V : Check p Obj N)

/-- Some listed try on chunk `c` is accepted under the key `K`. -/
def accepted (c : Fin N) (l : List Obj) (K : RawChunk p) : Prop :=
  ∃ x ∈ l, V.numOf x = c ∧ V.tagOf x = psi (V.polyOf x) K

/-- Some listed try on chunk `c` carries the polynomials `A` and the tags `τ`. -/
def guess (c : Fin N) (l : List Obj) (A : Fin 3 → (ZMod p)[X]) (τ : Fin 3 → ZMod p) : Prop :=
  ∃ x ∈ l, V.numOf x = c ∧ V.polyOf x = A ∧ V.tagOf x = τ

open Classical in
/-- **A forgery on one chunk, given what the game kept.** -/
theorem chunk_end_le {M d : ℕ} (hd1 : 1 ≤ d) (c : Fin N) (A : Fin 3 → (ZMod p)[X])
    (K₀ : RawChunk p) (l : List Obj)
    (hA0 : ∀ j, (A j).coeff 0 = 0) (hAd : ∀ j, (A j).natDegree ≤ d) (hAc : ∀ j, A j = A 0)
    (hx0 : ∀ x ∈ l, ∀ j, (V.polyOf x j).coeff 0 = 0)
    (hxd : ∀ x ∈ l, ∀ j, (V.polyOf x j).natDegree ≤ d)
    (hxc : ∀ x ∈ l, ∀ j, V.polyOf x j = V.polyOf x 0)
    (hM : (l.filter fun x => decide (V.numOf x = c)).length ≤ M) :
    Pr{let K ← sampleUniformPreimage (psi A) (psi A K₀) (preimage_apply_nonempty _ _)}[
        accepted V c l K] ≤
      ((M * (2 * (d + 1)) ^ 3 : ℕ) : ℝ≥0∞) / ((p ^ 3 : ℕ) : ℝ≥0∞) +
        (if guess V c l A (psi A K₀) then 1 else 0) := by
  -- the tries on `c` with other polynomials, in a list of length at most `M`
  set T := l.filter fun x => decide (V.numOf x = c ∧ V.polyOf x ≠ A) with hTdef
  have hT : T.length ≤ M := by
    refine le_trans ?_ hM
    rw [hTdef, ← List.countP_eq_length_filter, ← List.countP_eq_length_filter]
    refine List.countP_mono_left fun x _ hx => ?_
    simp only [decide_eq_true_eq] at hx ⊢
    exact hx.1
  have hmemT : ∀ y ∈ T, y ∈ l ∧ V.numOf y = c ∧ V.polyOf y ≠ A := by
    intro y hy
    rw [hTdef, List.mem_filter] at hy
    simp only [decide_eq_true_eq] at hy
    exact ⟨hy.1, hy.2.1, hy.2.2⟩
  -- the tries as a family indexed by `Fin M`, padded with `A + X`
  let B : Fin 3 → Fin M → (ZMod p)[X] := fun j i =>
    if h : (i : ℕ) < T.length then V.polyOf T[(i : ℕ)] j else A j + X
  let t' : Fin 3 → Fin M → ZMod p := fun j i =>
    if h : (i : ℕ) < T.length then V.tagOf T[(i : ℕ)] j else 0
  have hlane : ∀ y ∈ T, ∀ j, V.polyOf y j ≠ A j := by
    intro y hy j hj
    obtain ⟨hyl, -, hne⟩ := hmemT y hy
    refine hne (funext fun j' => ?_)
    rw [hxc y hyl j', hAc j', ← hxc y hyl j, hj, ← hAc j]
  have hB : ∀ j i, B j i - A j ≠ 0 := by
    intro j i
    simp only [B]
    split_ifs with h
    · exact sub_ne_zero.mpr (hlane _ (List.getElem_mem h) j)
    · simp [X_ne_zero]
  have h0 : ∀ j i, (B j i - A j).coeff 0 = 0 := by
    intro j i
    simp only [B]
    split_ifs with h
    · rw [coeff_sub, hx0 _ (hmemT _ (List.getElem_mem h)).1 j, hA0 j, sub_zero]
    · simp
  have hd : ∀ j i, (B j i - A j).natDegree ≤ d := by
    intro j i
    simp only [B]
    split_ifs with h
    · exact (natDegree_sub_le _ _).trans
        (max_le (hxd _ (hmemT _ (List.getElem_mem h)).1 j) (hAd j))
    · simp [natDegree_X, hd1]
  -- an accepted try is a try with other polynomials, or a guess
  have hsplit : ∀ K ∈ support (sampleUniformPreimage (psi A) (psi A K₀)
      (preimage_apply_nonempty _ _)), accepted V c l K →
      (∃ i, ∀ j, (B j i).eval (rawKey K j).1 + (rawKey K j).2 = t' j i) ∨
        guess V c l A (psi A K₀) := by
    intro K hK hacc
    have hKτ : psi A K = psi A K₀ := mem_support_sampleUniformPreimage _ _ _ hK
    obtain ⟨x, hxl, hxc', hxt⟩ := hacc
    by_cases hpA : V.polyOf x = A
    · exact Or.inr ⟨x, hxl, hxc', hpA, by rw [hxt, hpA, hKτ]⟩
    · left
      have hxT : x ∈ T := by
        rw [hTdef, List.mem_filter]
        simp only [decide_eq_true_eq]
        exact ⟨hxl, hxc', hpA⟩
      obtain ⟨i, hi, hix⟩ := List.getElem_of_mem hxT
      refine ⟨⟨i, hi.trans_le hT⟩, fun j => ?_⟩
      simp only [B, t', hi, dite_true, hix]
      exact (congrFun hxt j).symm
  have hq : Pr{let K ← sampleUniformPreimage (psi A) (psi A K₀) (preimage_apply_nonempty _ _)}[
      guess V c l A (psi A K₀)] ≤ (if guess V c l A (psi A K₀) then 1 else 0) := by
    split_ifs with hg
    · exact prEvent_le_one _
    · simp [hg]
  calc Pr{let K ← sampleUniformPreimage (psi A) (psi A K₀) (preimage_apply_nonempty _ _)}[
          accepted V c l K]
      ≤ Pr{let K ← sampleUniformPreimage (psi A) (psi A K₀) (preimage_apply_nonempty _ _)}[
          (∃ i, ∀ j, (B j i).eval (rawKey K j).1 + (rawKey K j).2 = t' j i) ∨
            guess V c l A (psi A K₀)] :=
        prEvent_mono_of_support _ _ _ hsplit
    _ ≤ Pr{let K ← sampleUniformPreimage (psi A) (psi A K₀) (preimage_apply_nonempty _ _)}[
          ∃ i, ∀ j, (B j i).eval (rawKey K j).1 + (rawKey K j).2 = t' j i] +
        Pr{let K ← sampleUniformPreimage (psi A) (psi A K₀) (preimage_apply_nonempty _ _)}[
          guess V c l A (psi A K₀)] :=
        prEvent_or_le _ _ _
    _ ≤ _ := add_le_add (post_forge_le A (psi A K₀) _ B t' hB h0 hd) hq

end MaxwellsDemon.Hops
