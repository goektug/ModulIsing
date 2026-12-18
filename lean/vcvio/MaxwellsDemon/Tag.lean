/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
module

public import Mathlib

/-!
# Maxwell's Demon: the tag bound of PROOF.md (assumption A4), by counting

Each tag lane is a polynomial-evaluation tag over `ZMod p` (in the code `p = 2^61 − 1`, a Mersenne
prime; its primality is not checked here). A lane key is a pair `(k, s)` of field elements, used
for one genuine object only (A3). The genuine object's coefficients form a polynomial `A` without
constant term, and its tag is `A(k) + s`. The attacker sees that one genuine object and its tag
`t`, then offers other objects with polynomials `B i` and tags `t' i`.

Every pair `(k, s)` agrees with what the attacker saw, `A(k) + s = t`, for exactly `p` pairs
(`card_view`), and each pair is equally likely, because the key is uniform. So the probability
that a try is accepted, given what the attacker saw, is the number of keys that accept it divided
by `p`:

* `card_eval_eq_le`: a nonzero polynomial without constant term takes a given value at no more
  points than its degree.
* `card_forge_le`: one try on one lane is accepted by at most `deg(B − A)` of the `p` keys.
* `card_tries_le`: `Q` tries on one lane, together, by at most `Q · d` keys.
* `card_view3`, `card_tries3_le`: with three independent lanes, the keys that agree with the view
  number `p³`, and those that accept any of `Q` tries at most `Q · d³`. This is the bound
  `Q · ((L + 2)/p)³` for `d = L + 2`, for uniform keys. The code's keys are 61-bit values, so 0
  is twice as likely as any other value; docs/TAG_ENCODING.md shows this costs a factor of at
  most 8, the 8 in A4.

The tries of `card_tries_le` and `card_tries3_le` are fixed before the key: the attacker's `i`-th
try depends only on what it has seen, and while no try has been accepted it has seen the genuine
object, its tag and `i` rejections. That the code's encoding of an object gives such polynomials
(distinct objects give distinct polynomials, without constant term, of degree at most `L + 2`) is
argued on paper, not checked here.

Build (inside the VCVio clone): `lake env lean MaxwellsDemon/Tag.lean`.
-/

public section

open Polynomial

namespace MaxwellsDemon.Tag

variable {p : ℕ} [Fact p.Prime] [NeZero p]

/-- A nonzero polynomial without constant term takes any given value at no more points than its
degree. -/
theorem card_eval_eq_le (D : (ZMod p)[X]) (hD : D ≠ 0) (h0 : D.coeff 0 = 0) (c : ZMod p) :
    (Finset.univ.filter fun k : ZMod p => D.eval k = c).card ≤ D.natDegree := by
  have hne : D - C c ≠ 0 := by
    intro h
    have hDc : D = C c := sub_eq_zero.mp h
    have hc : D.coeff 0 = c := by rw [hDc, coeff_C_zero]
    have hc0 : c = 0 := by rw [← hc, h0]
    exact hD (by rw [hDc, hc0, map_zero])
  calc (Finset.univ.filter fun k : ZMod p => D.eval k = c).card
      ≤ (D - C c).roots.toFinset.card := by
        apply Finset.card_le_card
        intro k hk
        have hk' : D.eval k = c := (Finset.mem_filter.1 hk).2
        rw [Multiset.mem_toFinset, mem_roots hne]
        simp [hk']
    _ ≤ Multiset.card (D - C c).roots := Multiset.toFinset_card_le _
    _ ≤ (D - C c).natDegree := card_roots' _
    _ = D.natDegree := natDegree_sub_C

/-- The keys `(k, s)` that agree with one genuine object `A` and its tag `t` number exactly `p`:
for each `k` there is one `s`. -/
theorem card_view (A : (ZMod p)[X]) (t : ZMod p) :
    (Finset.univ.filter fun ks : ZMod p × ZMod p => A.eval ks.1 + ks.2 = t).card = p := by
  have hset : (Finset.univ.filter fun ks : ZMod p × ZMod p => A.eval ks.1 + ks.2 = t) =
      Finset.univ.image fun k => (k, t - A.eval k) := by
    ext ⟨k, s⟩
    simp only [Finset.mem_filter, Finset.mem_univ, true_and, Finset.mem_image, Prod.mk.injEq]
    constructor
    · intro h
      exact ⟨k, rfl, by rw [← h]; ring⟩
    · rintro ⟨k', rfl, rfl⟩
      ring
  rw [hset, Finset.card_image_of_injective _ (fun a b h => congrArg Prod.fst h),
    Finset.card_univ, ZMod.card]

/-- One try on one lane: among the keys that agree with the genuine object `A` and its tag `t`,
at most `deg(B − A)` also give the object `B` the tag `t'`. -/
theorem card_forge_le (A B : (ZMod p)[X]) (hAB : B - A ≠ 0) (h0 : (B - A).coeff 0 = 0)
    (t t' : ZMod p) :
    (Finset.univ.filter fun ks : ZMod p × ZMod p =>
      A.eval ks.1 + ks.2 = t ∧ B.eval ks.1 + ks.2 = t').card ≤ (B - A).natDegree := by
  refine le_trans ?_ (card_eval_eq_le (B - A) hAB h0 (t' - t))
  refine Finset.card_le_card_of_injOn Prod.fst ?_ ?_
  · intro ks hks
    have h : A.eval ks.1 + ks.2 = t ∧ B.eval ks.1 + ks.2 = t' := by
      exact (Finset.mem_filter.1 (Finset.mem_coe.1 hks)).2
    have hv : (B - A).eval ks.1 = t' - t := by
      rw [eval_sub]
      linear_combination h.2 - h.1
    exact Finset.mem_coe.2 (Finset.mem_filter.2 ⟨Finset.mem_univ _, hv⟩)
  · intro a ha b hb hab
    have h₁ : A.eval a.1 + a.2 = t := by
      exact (Finset.mem_filter.1 (Finset.mem_coe.1 ha)).2.1
    have h₂ : A.eval b.1 + b.2 = t := by
      exact (Finset.mem_filter.1 (Finset.mem_coe.1 hb)).2.1
    have hab' : a.1 = b.1 := hab
    have hs : a.2 = b.2 := by
      have h := h₁.trans h₂.symm
      rw [hab'] at h
      exact add_left_cancel h
    exact Prod.ext hab' hs

/-- `Q` tries on one lane, fixed before the key: at most `Q · d` of the keys that agree with the
view accept one of them. -/
theorem card_tries_le {Q d : ℕ} (A : (ZMod p)[X]) (t : ZMod p) (B : Fin Q → (ZMod p)[X])
    (t' : Fin Q → ZMod p) (hB : ∀ i, B i - A ≠ 0) (h0 : ∀ i, (B i - A).coeff 0 = 0)
    (hd : ∀ i, (B i - A).natDegree ≤ d) :
    (Finset.univ.filter fun ks : ZMod p × ZMod p =>
      A.eval ks.1 + ks.2 = t ∧ ∃ i, (B i).eval ks.1 + ks.2 = t' i).card ≤ Q * d := by
  calc (Finset.univ.filter fun ks : ZMod p × ZMod p =>
          A.eval ks.1 + ks.2 = t ∧ ∃ i, (B i).eval ks.1 + ks.2 = t' i).card
      ≤ (Finset.univ.biUnion fun i : Fin Q => Finset.univ.filter fun ks : ZMod p × ZMod p =>
          A.eval ks.1 + ks.2 = t ∧ (B i).eval ks.1 + ks.2 = t' i).card := by
        apply Finset.card_le_card
        intro ks hks
        obtain ⟨h₁, i, h₂⟩ := (Finset.mem_filter.1 hks).2
        exact Finset.mem_biUnion.2 ⟨i, Finset.mem_univ _,
          Finset.mem_filter.2 ⟨Finset.mem_univ _, h₁, h₂⟩⟩
    _ ≤ ∑ i : Fin Q, (Finset.univ.filter fun ks : ZMod p × ZMod p =>
          A.eval ks.1 + ks.2 = t ∧ (B i).eval ks.1 + ks.2 = t' i).card :=
        Finset.card_biUnion_le
    _ ≤ ∑ _i : Fin Q, d :=
        Finset.sum_le_sum fun i _ => (card_forge_le A (B i) (hB i) (h0 i) t (t' i)).trans (hd i)
    _ = Q * d := by simp

/-- Three independent lanes `j`: the keys that agree with the genuine object and its three tags
number exactly `p³`. -/
theorem card_view3 (A : Fin 3 → (ZMod p)[X]) (t : Fin 3 → ZMod p) :
    (Finset.univ.filter fun K : Fin 3 → ZMod p × ZMod p =>
      ∀ j, (A j).eval (K j).1 + (K j).2 = t j).card = p ^ 3 := by
  have hset : (Finset.univ.filter fun K : Fin 3 → ZMod p × ZMod p =>
      ∀ j, (A j).eval (K j).1 + (K j).2 = t j) =
      Fintype.piFinset fun j => Finset.univ.filter fun ks : ZMod p × ZMod p =>
        (A j).eval ks.1 + ks.2 = t j := by
    ext K
    simp [Fintype.mem_piFinset]
  rw [hset, Fintype.card_piFinset]
  simp [card_view]

/-- Three independent lanes and `Q` tries fixed before the key: at most `Q · d³` of the `p³` keys
that agree with the view accept one of the tries on all three lanes. -/
theorem card_tries3_le {Q d : ℕ} (A : Fin 3 → (ZMod p)[X]) (t : Fin 3 → ZMod p)
    (B : Fin 3 → Fin Q → (ZMod p)[X]) (t' : Fin 3 → Fin Q → ZMod p)
    (hB : ∀ j i, B j i - A j ≠ 0) (h0 : ∀ j i, (B j i - A j).coeff 0 = 0)
    (hd : ∀ j i, (B j i - A j).natDegree ≤ d) :
    (Finset.univ.filter fun K : Fin 3 → ZMod p × ZMod p =>
      (∀ j, (A j).eval (K j).1 + (K j).2 = t j) ∧
        ∃ i, ∀ j, (B j i).eval (K j).1 + (K j).2 = t' j i).card ≤ Q * d ^ 3 := by
  calc (Finset.univ.filter fun K : Fin 3 → ZMod p × ZMod p =>
          (∀ j, (A j).eval (K j).1 + (K j).2 = t j) ∧
            ∃ i, ∀ j, (B j i).eval (K j).1 + (K j).2 = t' j i).card
      ≤ (Finset.univ.biUnion fun i : Fin Q => Fintype.piFinset fun j =>
          Finset.univ.filter fun ks : ZMod p × ZMod p =>
            (A j).eval ks.1 + ks.2 = t j ∧ (B j i).eval ks.1 + ks.2 = t' j i).card := by
        apply Finset.card_le_card
        intro K hK
        obtain ⟨h₁, i, h₂⟩ := (Finset.mem_filter.1 hK).2
        refine Finset.mem_biUnion.2 ⟨i, Finset.mem_univ _, Fintype.mem_piFinset.2 fun j => ?_⟩
        exact Finset.mem_filter.2 ⟨Finset.mem_univ _, h₁ j, h₂ j⟩
    _ ≤ ∑ i : Fin Q, (Fintype.piFinset fun j =>
          Finset.univ.filter fun ks : ZMod p × ZMod p =>
            (A j).eval ks.1 + ks.2 = t j ∧ (B j i).eval ks.1 + ks.2 = t' j i).card :=
        Finset.card_biUnion_le
    _ ≤ ∑ _i : Fin Q, d ^ 3 := by
        refine Finset.sum_le_sum fun i _ => ?_
        rw [Fintype.card_piFinset]
        calc ∏ j : Fin 3, (Finset.univ.filter fun ks : ZMod p × ZMod p =>
                (A j).eval ks.1 + ks.2 = t j ∧ (B j i).eval ks.1 + ks.2 = t' j i).card
            ≤ ∏ _j : Fin 3, d :=
              Finset.prod_le_prod fun j _ =>
                (card_forge_le (A j) (B j i) (hB j i) (h0 j i) (t j) (t' j i)).trans (hd j i)
          _ = d ^ 3 := by simp
    _ = Q * d ^ 3 := by simp

/-- **Tries that depend on what the attacker saw.** The attacker sees the three genuine tags `τ` of
one chunk (`τ j = A_j(k_j) + s_j`) and, while no try has been accepted, only rejections; so its
`i`-th try on lane `j`, `(B τ j i, t' τ j i)`, is a function of `τ`. Over all `p⁶` keys, at most
`p³ · Q · d³` accept one of its tries. With the key uniform, the probability of a forgery on this
chunk is therefore at most `Q · d³ / p³`, however the tries are chosen from the tags seen. -/
theorem card_adaptive3_le {Q d : ℕ} (A : Fin 3 → (ZMod p)[X])
    (B : (Fin 3 → ZMod p) → Fin 3 → Fin Q → (ZMod p)[X])
    (t' : (Fin 3 → ZMod p) → Fin 3 → Fin Q → ZMod p)
    (hB : ∀ τ j i, B τ j i - A j ≠ 0) (h0 : ∀ τ j i, (B τ j i - A j).coeff 0 = 0)
    (hd : ∀ τ j i, (B τ j i - A j).natDegree ≤ d) :
    (Finset.univ.filter fun K : Fin 3 → ZMod p × ZMod p =>
      ∃ i, ∀ j, (B (fun j => (A j).eval (K j).1 + (K j).2) j i).eval (K j).1 + (K j).2 =
        t' (fun j => (A j).eval (K j).1 + (K j).2) j i).card ≤ p ^ 3 * (Q * d ^ 3) := by
  calc (Finset.univ.filter fun K : Fin 3 → ZMod p × ZMod p =>
          ∃ i, ∀ j, (B (fun j => (A j).eval (K j).1 + (K j).2) j i).eval (K j).1 + (K j).2 =
            t' (fun j => (A j).eval (K j).1 + (K j).2) j i).card
      ≤ (Finset.univ.biUnion fun τ : Fin 3 → ZMod p =>
          Finset.univ.filter fun K : Fin 3 → ZMod p × ZMod p =>
            (∀ j, (A j).eval (K j).1 + (K j).2 = τ j) ∧
              ∃ i, ∀ j, (B τ j i).eval (K j).1 + (K j).2 = t' τ j i).card := by
        apply Finset.card_le_card
        intro K hK
        obtain ⟨i, hi⟩ := (Finset.mem_filter.1 hK).2
        exact Finset.mem_biUnion.2 ⟨fun j => (A j).eval (K j).1 + (K j).2, Finset.mem_univ _,
          Finset.mem_filter.2 ⟨Finset.mem_univ _, fun j => rfl, i, hi⟩⟩
    _ ≤ ∑ τ : Fin 3 → ZMod p, (Finset.univ.filter fun K : Fin 3 → ZMod p × ZMod p =>
          (∀ j, (A j).eval (K j).1 + (K j).2 = τ j) ∧
            ∃ i, ∀ j, (B τ j i).eval (K j).1 + (K j).2 = t' τ j i).card :=
        Finset.card_biUnion_le
    _ ≤ ∑ _τ : Fin 3 → ZMod p, Q * d ^ 3 :=
        Finset.sum_le_sum fun τ _ =>
          card_tries3_le A τ (B τ) (t' τ) (hB τ) (h0 τ) (hd τ)
    _ = p ^ 3 * (Q * d ^ 3) := by simp

end MaxwellsDemon.Tag
