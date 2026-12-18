/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.Tag

/-!
# Maxwell's Demon: tagged bytes as tag polynomials

The code tags bytes (SPEC.md section 8, docs/TAG_ENCODING.md section 1). For a message of `n`
bytes, cut into `L = ⌈n / 7⌉` blocks of 7 bytes (the last one filled with zeros), each lane
computes

    t = s + m₁·k^(L+1) + m₂·k^L + … + m_L·k² + n·k,   m_j = (block j, little-endian) + 2^56,

so `t = s + P(k)` for the polynomial `poly` below. `Tag.lean` bounds a forgery when the genuine
polynomial `A` and a try's polynomial `B` satisfy `B − A ≠ 0` and `(B − A)(0) = 0`. This file
checks that the encoding gives exactly that:

* `poly_injective`: different messages give different polynomials, when `p > 2^57` and both
  lengths are below `p` (in the code `p = 2^61 − 1` and a message has at most 87,035 bytes);
* `coeff_poly_zero`: no constant term;
* `natDegree_poly_le`: degree at most `L + 1`;
* `forge_hyps`: the hypotheses of `Tag.lean` for any two different messages.
-/

open Polynomial

namespace MaxwellsDemon.Encoding

variable {p : ℕ}

/-- The number of 7-byte blocks of a message of `n` bytes. -/
def nblocks (n : ℕ) : ℕ := (n + 6) / 7

/-- Block `j` of a message: its bytes `7j, …, 7j + 6`, zero past the end. -/
def block (m : List (Fin 256)) (j : ℕ) : Fin 7 → Fin 256 := fun t => m.getD (7 * j + t) 0

/-- A block's value, its bytes read little-endian: `∑ t, byte t · 256^t`. -/
def blockVal (m : List (Fin 256)) (j : ℕ) : ℕ := (finFunctionFinEquiv (block m j) : ℕ)

/-- The tag polynomial of a message. -/
noncomputable def poly (m : List (Fin 256)) : (ZMod p)[X] :=
  (∑ j ∈ Finset.range (nblocks m.length),
      C ((blockVal m j + 2 ^ 56 : ℕ) : ZMod p) * X ^ (nblocks m.length + 1 - j)) +
    C (m.length : ZMod p) * X

theorem blockVal_lt (m : List (Fin 256)) (j : ℕ) : blockVal m j < 2 ^ 56 :=
  (finFunctionFinEquiv (block m j)).isLt.trans_eq (by norm_num)

theorem sum_coeff (s : Finset ℕ) (f : ℕ → (ZMod p)[X]) (n : ℕ) :
    (∑ j ∈ s, f j).coeff n = ∑ j ∈ s, (f j).coeff n := by
  refine Finset.induction_on s (by simp) fun a s ha ih => ?_
  rw [Finset.sum_insert ha, Finset.sum_insert ha, coeff_add, ih]

theorem natCast_inj_lt {a b : ℕ} (ha : a < p) (hb : b < p) (h : (a : ZMod p) = (b : ZMod p)) :
    a = b := by
  have := congrArg ZMod.val h
  rwa [ZMod.val_natCast_of_lt ha, ZMod.val_natCast_of_lt hb] at this

/-- The coefficient of `k` is the length. -/
theorem coeff_poly_one (m : List (Fin 256)) :
    (poly m : (ZMod p)[X]).coeff 1 = (m.length : ZMod p) := by
  rw [poly, coeff_add, sum_coeff, coeff_C_mul_X, Finset.sum_eq_zero fun j hj => ?_]
  · simp
  · have := Finset.mem_range.1 hj
    rw [coeff_C_mul_X_pow, ite_eq_right]
    omega

/-- The coefficient of `k^(L+1−j)` is block `j` with its marker. -/
theorem coeff_poly_block (m : List (Fin 256)) (j₀ : ℕ) (hj₀ : j₀ < nblocks m.length) :
    (poly m : (ZMod p)[X]).coeff (nblocks m.length + 1 - j₀) =
      ((blockVal m j₀ + 2 ^ 56 : ℕ) : ZMod p) := by
  rw [poly, coeff_add, sum_coeff, coeff_C_mul_X,
    ite_eq_right (show ¬(nblocks m.length + 1 - j₀ = 1) by omega), add_zero,
    Finset.sum_eq_single j₀]
  · rw [coeff_C_mul_X_pow, ite_eq_left rfl]
  · intro j hj hne
    have := Finset.mem_range.1 hj
    rw [coeff_C_mul_X_pow, ite_eq_right]
    omega
  · intro h
    exact absurd (Finset.mem_range.2 hj₀) h

/-- **No constant term.** -/
theorem coeff_poly_zero (m : List (Fin 256)) : (poly m : (ZMod p)[X]).coeff 0 = 0 := by
  rw [poly, coeff_add, sum_coeff, coeff_C_mul_X, Finset.sum_eq_zero fun j hj => ?_]
  · simp
  · have := Finset.mem_range.1 hj
    rw [coeff_C_mul_X_pow, ite_eq_right]
    omega

/-- **Degree at most `L + 1`.** -/
theorem natDegree_poly_le (m : List (Fin 256)) :
    (poly m : (ZMod p)[X]).natDegree ≤ nblocks m.length + 1 := by
  refine (natDegree_add_le _ _).trans (max_le ?_ ?_)
  · refine natDegree_sum_le_of_forall_le _ _ fun j _ => ?_
    exact (natDegree_C_mul_X_pow_le _ _).trans (by omega)
  · have h1 : (C (m.length : ZMod p) * X).natDegree ≤ 1 := by
      simpa using natDegree_C_mul_X_pow_le (m.length : ZMod p) 1
    exact h1.trans (by omega)

/-- Two messages of one length with the same blocks are the same message. -/
theorem eq_of_blocks {m₁ m₂ : List (Fin 256)} (hn : m₁.length = m₂.length)
    (hb : ∀ j < nblocks m₁.length, block m₁ j = block m₂ j) : m₁ = m₂ := by
  refine List.ext_getElem hn fun i h1 h2 => ?_
  have hj : i / 7 < nblocks m₁.length := by
    unfold nblocks
    omega
  have := congrFun (hb (i / 7) hj) ⟨i % 7, Nat.mod_lt _ (by norm_num)⟩
  simp only [block, Nat.div_add_mod] at this
  simpa [h1, h2] using this

/-- **Different messages give different tag polynomials.** -/
theorem poly_injective (hp : 2 ^ 57 < p) (m₁ m₂ : List (Fin 256)) (h₁ : m₁.length < p)
    (h₂ : m₂.length < p) (h : (poly m₁ : (ZMod p)[X]) = poly m₂) : m₁ = m₂ := by
  have hn : m₁.length = m₂.length := by
    have := congrArg (fun P : (ZMod p)[X] => P.coeff 1) h
    simp only [coeff_poly_one] at this
    exact natCast_inj_lt h₁ h₂ this
  refine eq_of_blocks hn fun j hj => ?_
  have e1 := coeff_poly_block (p := p) m₁ j hj
  have e2 := coeff_poly_block (p := p) m₂ j (hn ▸ hj)
  rw [← hn] at e2
  have hc := congrArg (fun P : (ZMod p)[X] => P.coeff (nblocks m₁.length + 1 - j)) h
  rw [e1, e2] at hc
  have b1 := blockVal_lt m₁ j
  have b2 := blockVal_lt m₂ j
  have hv : blockVal m₁ j + 2 ^ 56 = blockVal m₂ j + 2 ^ 56 :=
    natCast_inj_lt (by omega) (by omega) hc
  have hv' : blockVal m₁ j = blockVal m₂ j := by omega
  exact finFunctionFinEquiv.injective (Fin.ext hv')

/-- **The hypotheses of `Tag.lean`** for a genuine message `m₁` and a try `m₂ ≠ m₁`: the
difference of their polynomials is nonzero and has no constant term. -/
theorem forge_hyps (hp : 2 ^ 57 < p) (m₁ m₂ : List (Fin 256)) (h₁ : m₁.length < p)
    (h₂ : m₂.length < p) (hne : m₁ ≠ m₂) :
    (poly m₂ : (ZMod p)[X]) - poly m₁ ≠ 0 ∧ ((poly m₂ : (ZMod p)[X]) - poly m₁).coeff 0 = 0 := by
  refine ⟨sub_ne_zero.2 fun h => hne (poly_injective hp m₂ m₁ h₂ h₁ h).symm, ?_⟩
  rw [coeff_sub, coeff_poly_zero, coeff_poly_zero, sub_zero]

/-- **A nonempty message has a nonzero tag polynomial**: its coefficient of `k` is its length. -/
theorem poly_ne_zero (m : List (Fin 256)) (h0 : 0 < m.length) (hp : m.length < p) :
    (poly m : (ZMod p)[X]) ≠ 0 := by
  intro h
  have h1 := coeff_poly_one (p := p) m
  rw [h, coeff_zero] at h1
  have h2 := natCast_inj_lt (p := p) (h0.trans hp) hp (by rw [Nat.cast_zero]; exact h1)
  omega

/-- The code's tag: the three lanes tag the same bytes. -/
noncomputable def encOf {B : Type} (bytes : B → List (Fin 256)) : B → Fin 3 → (ZMod p)[X] :=
  fun b _ => poly (bytes b)

/-- **The hypotheses of `FinalTag.final_tag` for the code's encoding**: if the tagged bytes of an
envelope determine it and have a fixed length `Lb` with `0 < Lb < p`, and `p > 2^57`, the
encoding has no constant term, degree at most `⌈Lb / 7⌉ + 1`, the same polynomial on the three
lanes, no zero polynomial, and different envelopes have different polynomials. -/
theorem encOf_hyps (hp : 2 ^ 57 < p) {B : Type} (bytes : B → List (Fin 256)) {Lb : ℕ}
    (hlen : ∀ b, (bytes b).length = Lb) (hL0 : 0 < Lb) (hLp : Lb < p)
    (hinj : Function.Injective bytes) :
    (∀ b j, (encOf (p := p) bytes b j).coeff 0 = 0 ∧
      (encOf (p := p) bytes b j).natDegree ≤ nblocks Lb + 1 ∧
      encOf (p := p) bytes b j = encOf bytes b 0 ∧ encOf (p := p) bytes b j ≠ 0) ∧
      Function.Injective (encOf (p := p) bytes) := by
  refine ⟨fun b j => ⟨coeff_poly_zero _, ?_, rfl, ?_⟩, fun b₁ b₂ h => hinj ?_⟩
  · rw [← hlen b]
    exact natDegree_poly_le _
  · exact poly_ne_zero (bytes b) (by rw [hlen]; exact hL0) (by rw [hlen]; exact hLp)
  · exact poly_injective hp _ _ (by rw [hlen]; exact hLp) (by rw [hlen]; exact hLp)
      (congrFun h 0)

end MaxwellsDemon.Encoding
