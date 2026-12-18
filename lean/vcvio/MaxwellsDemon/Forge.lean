/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.Tag
import VCVio.OracleComp.Constructions.SampleableType.Measure
import VCVio.OracleComp.Constructions.UniformPreimage

/-!
# Maxwell's Demon: the forgery bound as a probability

`Tag.lean` counts keys: of the `p⁶` keys of one chunk (three lanes of `(k, s)`), at most
`p³ · Q · d³` accept one of `Q` tries that depend only on the three genuine tags
(`card_adaptive3_le`). This file turns the count into a probability for a uniform key, drawn with
VCVio's sampler:

* `forge_le`: `Pr[some try is accepted] ≤ Q · d³ / p³`.

The code's keys are not uniform mod `p`: each `k` and `s` is a 61-bit value `0 … 2^61 − 1 = 0 … p`,
read mod `p`, so `0` is twice as likely as any other value (docs/TAG_ENCODING.md section 3). The
second part counts the code's raw values `Fin (p + 1)` instead:

* `card_raw_mem_le`: at most `|R| + 1` raw values land in a set `R` of residues.
* `card_lane_raw_le`: one try on one lane is accepted by at most `2 (d + 1)` raw pairs `(k, s)`
  that agree with the genuine tag, `d` bounding the degree of `B − A`.
* `forge_raw_le`: `Pr[some try is accepted] ≤ Q · (2 (d + 1))³ / p³ = 8 · Q · (d + 1)³ / p³`. With
  `d = L + 1` (`Encoding.lean`, `natDegree_poly_le`) this is the `8 · ((L + 2)/p)³` of A4.

The third part is the bound given what the attacker saw. The game will keep, for a chunk whose
honest object is made, only the three tags `τ` of that object, and draw the raw key at the end from
the keys that give those tags (VCVio's `sampleUniformPreimage`; `bind_uniform_fiber_observe` says
this keeps the joint law):

* `card_fiber_ge`: at least `p³` raw keys give any three tags.
* `post_forge_le`: drawn from that fiber, the key accepts one of `Q` fixed tries with probability at
  most `Q · (2 (d + 1))³ / p³`.

This is the first step of the forgery link (PROOF.md section 10): the next steps show that in the
game `G1` the attacker's tries on a chunk depend on that chunk's key only through its genuine tags.

Build (inside the VCVio clone): `lake build MaxwellsDemon`.
-/

open Polynomial
open scoped ENNReal

namespace MaxwellsDemon.Forge

open MaxwellsDemon.Tag

variable {p : ℕ} [Fact p.Prime] [NeZero p]

/-- The key of one chunk: three lanes, each a pair `(k, s)`. -/
abbrev ChunkKey (p : ℕ) := Fin 3 → ZMod p × ZMod p

/-- The three genuine tags of the object `A` under the chunk key `K`. -/
abbrev tags {p : ℕ} (A : Fin 3 → (ZMod p)[X]) (K : ChunkKey p) : Fin 3 → ZMod p :=
  fun j => (A j).eval (K j).1 + (K j).2

omit [Fact p.Prime] in
theorem card_chunkKey : Fintype.card (ChunkKey p) = p ^ 3 * p ^ 3 := by
  simp only [ChunkKey, Fintype.card_fun, Fintype.card_prod, ZMod.card, Fintype.card_fin]
  ring

/-- **The forgery bound for a uniform chunk key.** The attacker sees the three genuine tags of `A`
and makes `Q` tries `(B τ j i, t' τ j i)` that depend on those tags `τ` only. The probability that
one of them is accepted on all three lanes is at most `Q · d³ / p³`. -/
theorem forge_le {Q d : ℕ} (A : Fin 3 → (ZMod p)[X])
    (B : (Fin 3 → ZMod p) → Fin 3 → Fin Q → (ZMod p)[X])
    (t' : (Fin 3 → ZMod p) → Fin 3 → Fin Q → ZMod p)
    (hB : ∀ τ j i, B τ j i - A j ≠ 0) (h0 : ∀ τ j i, (B τ j i - A j).coeff 0 = 0)
    (hd : ∀ τ j i, (B τ j i - A j).natDegree ≤ d) :
    Pr{let K ← $ᵗ (ChunkKey p)}[∃ i, ∀ j,
        (B (tags A K) j i).eval (K j).1 + (K j).2 = t' (tags A K) j i] ≤
      ((Q * d ^ 3 : ℕ) : ℝ≥0∞) / ((p ^ 3 : ℕ) : ℝ≥0∞) := by
  rw [SampleableType.prEvent_uniformSample, card_chunkKey]
  have hn : (Finset.univ.filter fun K : ChunkKey p => ∃ i, ∀ j,
        (B (tags A K) j i).eval (K j).1 + (K j).2 = t' (tags A K) j i).card ≤
      p ^ 3 * (Q * d ^ 3) := by
    convert card_adaptive3_le A B t' hB h0 hd
  have hc : ((Finset.univ.filter fun K : ChunkKey p => ∃ i, ∀ j,
        (B (tags A K) j i).eval (K j).1 + (K j).2 = t' (tags A K) j i).card : ℝ≥0∞) ≤
      ((p ^ 3 * (Q * d ^ 3) : ℕ) : ℝ≥0∞) := Nat.cast_le.mpr hn
  have hp : ((p ^ 3 : ℕ) : ℝ≥0∞) ≠ 0 := by
    exact_mod_cast pow_ne_zero 3 (NeZero.ne p)
  have hpt : ((p ^ 3 : ℕ) : ℝ≥0∞) ≠ ⊤ := ENNReal.natCast_ne_top _
  calc ((Finset.univ.filter fun K : ChunkKey p => ∃ i, ∀ j,
          (B (tags A K) j i).eval (K j).1 + (K j).2 = t' (tags A K) j i).card : ℝ≥0∞) /
        ((p ^ 3 * p ^ 3 : ℕ) : ℝ≥0∞)
      ≤ ((p ^ 3 * (Q * d ^ 3) : ℕ) : ℝ≥0∞) / ((p ^ 3 * p ^ 3 : ℕ) : ℝ≥0∞) :=
        ENNReal.div_le_div_right hc _
    _ = ((Q * d ^ 3 : ℕ) : ℝ≥0∞) / ((p ^ 3 : ℕ) : ℝ≥0∞) := by
        push_cast
        exact ENNReal.mul_div_mul_left _ _ (by exact_mod_cast hp) (by exact_mod_cast hpt)

/-! ## The code's raw key values -/

/-- A raw key value of the code, `0 … p` (61 bits for `p = 2^61 − 1`), read mod `p`. -/
abbrev raw {p : ℕ} (a : Fin (p + 1)) : ZMod p := ((a : ℕ) : ZMod p)

omit [Fact p.Prime] [NeZero p] in
/-- At most `|R| + 1` raw values land in a set `R` of residues: only `0` has two raw values,
`0` and `p`. -/
theorem card_raw_mem_le (R : Finset (ZMod p)) :
    (Finset.univ.filter fun a : Fin (p + 1) => raw a ∈ R).card ≤ R.card + 1 := by
  have hsub : (Finset.univ.filter fun a : Fin (p + 1) => raw a ∈ R) ⊆
      insert (Fin.last p) ((Finset.univ.filter fun a : Fin (p + 1) => raw a ∈ R).filter
        fun a => (a : ℕ) < p) := by
    intro a ha
    by_cases h : (a : ℕ) < p
    · exact Finset.mem_insert_of_mem (Finset.mem_filter.2 ⟨ha, h⟩)
    · have hlt := a.isLt
      have hl : a = Fin.last p := Fin.ext (by rw [Fin.val_last]; omega)
      rw [hl]
      exact Finset.mem_insert_self _ _
  refine (Finset.card_le_card hsub).trans ((Finset.card_insert_le _ _).trans ?_)
  refine Nat.add_le_add_right ?_ 1
  refine Finset.card_le_card_of_injOn raw ?_ ?_
  · intro a ha
    exact Finset.mem_coe.2 (Finset.mem_filter.1 (Finset.mem_filter.1 (Finset.mem_coe.1 ha)).1).2
  · intro a ha b hb hab
    have ha' : (a : ℕ) < p := (Finset.mem_filter.1 (Finset.mem_coe.1 ha)).2
    have hb' : (b : ℕ) < p := (Finset.mem_filter.1 (Finset.mem_coe.1 hb)).2
    have hv := congrArg ZMod.val (show ((a : ℕ) : ZMod p) = ((b : ℕ) : ZMod p) from hab)
    rw [ZMod.val_natCast_of_lt ha', ZMod.val_natCast_of_lt hb'] at hv
    exact Fin.ext hv

/-- One try on one lane, raw values: among the raw pairs `(k, s)` that give the genuine object
`A` the tag `t`, at most `2 (d + 1)` also give the object `B` the tag `t'`. The evaluation point
is a root of `(B − A)(k) = t' − t`, which has at most `d` roots, met by at most `d + 1` raw values;
for each, the pad `s = t − A(k)` is met by at most two raw values. -/
theorem card_lane_raw_le {d : ℕ} (A B : (ZMod p)[X]) (hAB : B - A ≠ 0)
    (h0 : (B - A).coeff 0 = 0) (hd : (B - A).natDegree ≤ d) (t t' : ZMod p) :
    (Finset.univ.filter fun ab : Fin (p + 1) × Fin (p + 1) =>
      A.eval (raw ab.1) + raw ab.2 = t ∧ B.eval (raw ab.1) + raw ab.2 = t').card ≤
        2 * (d + 1) := by
  set R := Finset.univ.filter fun k : ZMod p => (B - A).eval k = t' - t
  set S := Finset.univ.filter fun a : Fin (p + 1) => raw a ∈ R
  have hRc : R.card ≤ d := (card_eval_eq_le (B - A) hAB h0 (t' - t)).trans hd
  have hSc : S.card ≤ d + 1 := (card_raw_mem_le R).trans (Nat.add_le_add_right hRc 1)
  calc (Finset.univ.filter fun ab : Fin (p + 1) × Fin (p + 1) =>
          A.eval (raw ab.1) + raw ab.2 = t ∧ B.eval (raw ab.1) + raw ab.2 = t').card
      ≤ (S.biUnion fun a => (Finset.univ.filter fun b : Fin (p + 1) =>
          raw b ∈ ({t - A.eval (raw a)} : Finset (ZMod p))).image fun b => (a, b)).card := by
        apply Finset.card_le_card
        intro ab hab
        obtain ⟨a, b⟩ := ab
        have h := (Finset.mem_filter.1 hab).2
        have hk : (B - A).eval (raw a) = t' - t := by
          rw [eval_sub]
          linear_combination h.2 - h.1
        have hs : raw b = t - A.eval (raw a) := by linear_combination h.1
        refine Finset.mem_biUnion.2 ⟨a, ?_, Finset.mem_image.2 ⟨b, ?_, rfl⟩⟩
        · exact Finset.mem_filter.2 ⟨Finset.mem_univ _,
            Finset.mem_filter.2 ⟨Finset.mem_univ _, hk⟩⟩
        · exact Finset.mem_filter.2 ⟨Finset.mem_univ _, Finset.mem_singleton.2 hs⟩
    _ ≤ ∑ a ∈ S, ((Finset.univ.filter fun b : Fin (p + 1) =>
          raw b ∈ ({t - A.eval (raw a)} : Finset (ZMod p))).image fun b => (a, b)).card :=
        Finset.card_biUnion_le
    _ ≤ ∑ _a ∈ S, 2 := by
        refine Finset.sum_le_sum fun a _ => Finset.card_image_le.trans ?_
        exact (card_raw_mem_le _).trans (by simp)
    _ = 2 * S.card := by rw [Finset.sum_const, smul_eq_mul, mul_comm]
    _ ≤ 2 * (d + 1) := Nat.mul_le_mul_left 2 hSc

/-- A chunk key made from raw values. -/
abbrev rawKey {p : ℕ} (Kr : Fin 3 → Fin (p + 1) × Fin (p + 1)) : ChunkKey p :=
  fun j => (raw (Kr j).1, raw (Kr j).2)

/-- Three lanes, raw values, `Q` tries fixed before the key: at most `Q · (2 (d + 1))³` raw keys
that agree with the view accept one of the tries. -/
theorem card_tries3_raw_le {Q d : ℕ} (A : Fin 3 → (ZMod p)[X]) (t : Fin 3 → ZMod p)
    (B : Fin 3 → Fin Q → (ZMod p)[X]) (t' : Fin 3 → Fin Q → ZMod p)
    (hB : ∀ j i, B j i - A j ≠ 0) (h0 : ∀ j i, (B j i - A j).coeff 0 = 0)
    (hd : ∀ j i, (B j i - A j).natDegree ≤ d) :
    (Finset.univ.filter fun Kr : Fin 3 → Fin (p + 1) × Fin (p + 1) =>
      (∀ j, (A j).eval (rawKey Kr j).1 + (rawKey Kr j).2 = t j) ∧
        ∃ i, ∀ j, (B j i).eval (rawKey Kr j).1 + (rawKey Kr j).2 = t' j i).card ≤
      Q * (2 * (d + 1)) ^ 3 := by
  calc (Finset.univ.filter fun Kr : Fin 3 → Fin (p + 1) × Fin (p + 1) =>
          (∀ j, (A j).eval (rawKey Kr j).1 + (rawKey Kr j).2 = t j) ∧
            ∃ i, ∀ j, (B j i).eval (rawKey Kr j).1 + (rawKey Kr j).2 = t' j i).card
      ≤ (Finset.univ.biUnion fun i : Fin Q => Fintype.piFinset fun j =>
          Finset.univ.filter fun ab : Fin (p + 1) × Fin (p + 1) =>
            (A j).eval (raw ab.1) + raw ab.2 = t j ∧
              (B j i).eval (raw ab.1) + raw ab.2 = t' j i).card := by
        apply Finset.card_le_card
        intro Kr hKr
        obtain ⟨h₁, i, h₂⟩ := (Finset.mem_filter.1 hKr).2
        refine Finset.mem_biUnion.2 ⟨i, Finset.mem_univ _, Fintype.mem_piFinset.2 fun j => ?_⟩
        exact Finset.mem_filter.2 ⟨Finset.mem_univ _, h₁ j, h₂ j⟩
    _ ≤ ∑ i : Fin Q, (Fintype.piFinset fun j =>
          Finset.univ.filter fun ab : Fin (p + 1) × Fin (p + 1) =>
            (A j).eval (raw ab.1) + raw ab.2 = t j ∧
              (B j i).eval (raw ab.1) + raw ab.2 = t' j i).card :=
        Finset.card_biUnion_le
    _ ≤ ∑ _i : Fin Q, (2 * (d + 1)) ^ 3 := by
        refine Finset.sum_le_sum fun i _ => ?_
        rw [Fintype.card_piFinset]
        calc ∏ j : Fin 3, (Finset.univ.filter fun ab : Fin (p + 1) × Fin (p + 1) =>
                (A j).eval (raw ab.1) + raw ab.2 = t j ∧
                  (B j i).eval (raw ab.1) + raw ab.2 = t' j i).card
            ≤ ∏ _j : Fin 3, 2 * (d + 1) :=
              Finset.prod_le_prod fun j _ =>
                card_lane_raw_le (A j) (B j i) (hB j i) (h0 j i) (hd j i) (t j) (t' j i)
          _ = (2 * (d + 1)) ^ 3 := by simp
    _ = Q * (2 * (d + 1)) ^ 3 := by simp

/-- Tries that depend on the tags seen, raw values: at most `p³ · Q · (2 (d + 1))³` of all raw
keys accept one of them. -/
theorem card_adaptive3_raw_le {Q d : ℕ} (A : Fin 3 → (ZMod p)[X])
    (B : (Fin 3 → ZMod p) → Fin 3 → Fin Q → (ZMod p)[X])
    (t' : (Fin 3 → ZMod p) → Fin 3 → Fin Q → ZMod p)
    (hB : ∀ τ j i, B τ j i - A j ≠ 0) (h0 : ∀ τ j i, (B τ j i - A j).coeff 0 = 0)
    (hd : ∀ τ j i, (B τ j i - A j).natDegree ≤ d) :
    (Finset.univ.filter fun Kr : Fin 3 → Fin (p + 1) × Fin (p + 1) => ∃ i, ∀ j,
      (B (tags A (rawKey Kr)) j i).eval (rawKey Kr j).1 + (rawKey Kr j).2 =
        t' (tags A (rawKey Kr)) j i).card ≤ p ^ 3 * (Q * (2 * (d + 1)) ^ 3) := by
  calc (Finset.univ.filter fun Kr : Fin 3 → Fin (p + 1) × Fin (p + 1) => ∃ i, ∀ j,
          (B (tags A (rawKey Kr)) j i).eval (rawKey Kr j).1 + (rawKey Kr j).2 =
            t' (tags A (rawKey Kr)) j i).card
      ≤ (Finset.univ.biUnion fun τ : Fin 3 → ZMod p =>
          Finset.univ.filter fun Kr : Fin 3 → Fin (p + 1) × Fin (p + 1) =>
            (∀ j, (A j).eval (rawKey Kr j).1 + (rawKey Kr j).2 = τ j) ∧
              ∃ i, ∀ j, (B τ j i).eval (rawKey Kr j).1 + (rawKey Kr j).2 = t' τ j i).card := by
        apply Finset.card_le_card
        intro Kr hKr
        obtain ⟨i, hi⟩ := (Finset.mem_filter.1 hKr).2
        exact Finset.mem_biUnion.2 ⟨tags A (rawKey Kr), Finset.mem_univ _,
          Finset.mem_filter.2 ⟨Finset.mem_univ _, fun j => rfl, i, hi⟩⟩
    _ ≤ ∑ τ : Fin 3 → ZMod p, (Finset.univ.filter fun Kr : Fin 3 → Fin (p + 1) × Fin (p + 1) =>
          (∀ j, (A j).eval (rawKey Kr j).1 + (rawKey Kr j).2 = τ j) ∧
            ∃ i, ∀ j, (B τ j i).eval (rawKey Kr j).1 + (rawKey Kr j).2 = t' τ j i).card :=
        Finset.card_biUnion_le
    _ ≤ ∑ _τ : Fin 3 → ZMod p, Q * (2 * (d + 1)) ^ 3 :=
        Finset.sum_le_sum fun τ _ =>
          card_tries3_raw_le A τ (B τ) (t' τ) (hB τ) (h0 τ) (hd τ)
    _ = p ^ 3 * (Q * (2 * (d + 1)) ^ 3) := by simp

omit [Fact p.Prime] [NeZero p] in
theorem card_rawChunk :
    Fintype.card (Fin 3 → Fin (p + 1) × Fin (p + 1)) = (p + 1) ^ 3 * (p + 1) ^ 3 := by
  simp only [Fintype.card_fun, Fintype.card_prod, Fintype.card_fin]
  ring

/-- **The forgery bound for the code's keys.** Each `k` and `s` is a raw value `0 … p` drawn
uniformly (8 key bytes masked to 61 bits for `p = 2^61 − 1`) and read mod `p`. Tries that depend
only on the three genuine tags are accepted with probability at most
`Q · (2 (d + 1))³ / p³ = 8 · Q · (d + 1)³ / p³`. -/
theorem forge_raw_le {Q d : ℕ} (A : Fin 3 → (ZMod p)[X])
    (B : (Fin 3 → ZMod p) → Fin 3 → Fin Q → (ZMod p)[X])
    (t' : (Fin 3 → ZMod p) → Fin 3 → Fin Q → ZMod p)
    (hB : ∀ τ j i, B τ j i - A j ≠ 0) (h0 : ∀ τ j i, (B τ j i - A j).coeff 0 = 0)
    (hd : ∀ τ j i, (B τ j i - A j).natDegree ≤ d) :
    Pr{let Kr ← $ᵗ (Fin 3 → Fin (p + 1) × Fin (p + 1))}[∃ i, ∀ j,
        (B (tags A (rawKey Kr)) j i).eval (rawKey Kr j).1 + (rawKey Kr j).2 =
          t' (tags A (rawKey Kr)) j i] ≤
      ((Q * (2 * (d + 1)) ^ 3 : ℕ) : ℝ≥0∞) / ((p ^ 3 : ℕ) : ℝ≥0∞) := by
  rw [SampleableType.prEvent_uniformSample, card_rawChunk]
  have hn : (Finset.univ.filter fun Kr : Fin 3 → Fin (p + 1) × Fin (p + 1) => ∃ i, ∀ j,
        (B (tags A (rawKey Kr)) j i).eval (rawKey Kr j).1 + (rawKey Kr j).2 =
          t' (tags A (rawKey Kr)) j i).card ≤ p ^ 3 * (Q * (2 * (d + 1)) ^ 3) := by
    convert card_adaptive3_raw_le A B t' hB h0 hd
  have hc : ((Finset.univ.filter fun Kr : Fin 3 → Fin (p + 1) × Fin (p + 1) => ∃ i, ∀ j,
        (B (tags A (rawKey Kr)) j i).eval (rawKey Kr j).1 + (rawKey Kr j).2 =
          t' (tags A (rawKey Kr)) j i).card : ℝ≥0∞) ≤
      ((p ^ 3 * (Q * (2 * (d + 1)) ^ 3) : ℕ) : ℝ≥0∞) := Nat.cast_le.mpr hn
  have hle : ((p ^ 3 * p ^ 3 : ℕ) : ℝ≥0∞) ≤ (((p + 1) ^ 3 * (p + 1) ^ 3 : ℕ) : ℝ≥0∞) := by
    have h3 : p ^ 3 ≤ (p + 1) ^ 3 := Nat.pow_le_pow_left (Nat.le_succ p) 3
    exact Nat.cast_le.mpr (Nat.mul_le_mul h3 h3)
  have hp : ((p ^ 3 : ℕ) : ℝ≥0∞) ≠ 0 := by
    exact_mod_cast pow_ne_zero 3 (NeZero.ne p)
  have hpt : ((p ^ 3 : ℕ) : ℝ≥0∞) ≠ ⊤ := ENNReal.natCast_ne_top _
  calc ((Finset.univ.filter fun Kr : Fin 3 → Fin (p + 1) × Fin (p + 1) => ∃ i, ∀ j,
          (B (tags A (rawKey Kr)) j i).eval (rawKey Kr j).1 + (rawKey Kr j).2 =
            t' (tags A (rawKey Kr)) j i).card : ℝ≥0∞) /
        (((p + 1) ^ 3 * (p + 1) ^ 3 : ℕ) : ℝ≥0∞)
      ≤ ((p ^ 3 * (Q * (2 * (d + 1)) ^ 3) : ℕ) : ℝ≥0∞) /
          (((p + 1) ^ 3 * (p + 1) ^ 3 : ℕ) : ℝ≥0∞) :=
        ENNReal.div_le_div_right hc _
    _ ≤ ((p ^ 3 * (Q * (2 * (d + 1)) ^ 3) : ℕ) : ℝ≥0∞) / ((p ^ 3 * p ^ 3 : ℕ) : ℝ≥0∞) :=
        ENNReal.div_le_div_left hle _
    _ = ((Q * (2 * (d + 1)) ^ 3 : ℕ) : ℝ≥0∞) / ((p ^ 3 : ℕ) : ℝ≥0∞) := by
        push_cast
        exact ENNReal.mul_div_mul_left _ _ (by exact_mod_cast hp) (by exact_mod_cast hpt)

/-! ## The bound given the tags seen -/

/-- The raw key of one chunk. -/
abbrev RawChunk (p : ℕ) := Fin 3 → Fin (p + 1) × Fin (p + 1)

/-- On one lane, at least `p` raw pairs `(k, s)` give the object `A` the tag `t`: for each `k < p`
the residue `t − A(k)` has a raw value below `p`. -/
theorem card_lane_raw_ge (A : (ZMod p)[X]) (t : ZMod p) :
    p ≤ (Finset.univ.filter fun ab : Fin (p + 1) × Fin (p + 1) =>
      A.eval (raw ab.1) + raw ab.2 = t).card := by
  calc p = (Finset.univ : Finset (Fin p)).card := by simp
    _ ≤ _ := by
        refine Finset.card_le_card_of_injOn (fun i : Fin p => (Fin.castSucc i,
          (⟨(t - A.eval ((i : ℕ) : ZMod p)).val,
            Nat.lt_succ_of_lt (ZMod.val_lt _)⟩ : Fin (p + 1)))) ?_ ?_
        · intro i _
          refine Finset.mem_coe.2 (Finset.mem_filter.2 ⟨Finset.mem_univ _, ?_⟩)
          simp only [raw, Fin.val_castSucc, ZMod.natCast_zmod_val]
          ring
        · intro i _ j _ hij
          exact Fin.castSucc_injective _ (congrArg Prod.fst hij)

/-- At least `p³` raw keys give the object `A` any three tags `τ`. -/
theorem card_fiber_ge (A : Fin 3 → (ZMod p)[X]) (τ : Fin 3 → ZMod p) :
    p ^ 3 ≤ (Finset.univ.filter fun Kr : RawChunk p =>
      ∀ j, (A j).eval (rawKey Kr j).1 + (rawKey Kr j).2 = τ j).card := by
  have hset : (Finset.univ.filter fun Kr : RawChunk p =>
      ∀ j, (A j).eval (rawKey Kr j).1 + (rawKey Kr j).2 = τ j) =
      Fintype.piFinset fun j => Finset.univ.filter fun ab : Fin (p + 1) × Fin (p + 1) =>
        (A j).eval (raw ab.1) + raw ab.2 = τ j := by
    ext Kr
    simp [Fintype.mem_piFinset]
  rw [hset, Fintype.card_piFinset]
  calc p ^ 3 = ∏ _j : Fin 3, p := by simp
    _ ≤ ∏ j : Fin 3, (Finset.univ.filter fun ab : Fin (p + 1) × Fin (p + 1) =>
          (A j).eval (raw ab.1) + raw ab.2 = τ j).card :=
        Finset.prod_le_prod fun j _ => card_lane_raw_ge (A j) (τ j)

open OracleComp.UniformPreimage in
/-- **The bound given the tags seen.** Drawn uniformly from the raw keys that give the honest
object `A` the tags `τ`, the key accepts one of `Q` fixed tries `(B j i, t' j i)` with probability
at most `Q · (2 (d + 1))³ / p³`. -/
theorem post_forge_le {Q d : ℕ} (A : Fin 3 → (ZMod p)[X]) (τ : Fin 3 → ZMod p)
    (ha : Nonempty (Preimage (fun Kr : RawChunk p => tags A (rawKey Kr)) τ))
    (B : Fin 3 → Fin Q → (ZMod p)[X]) (t' : Fin 3 → Fin Q → ZMod p)
    (hB : ∀ j i, B j i - A j ≠ 0) (h0 : ∀ j i, (B j i - A j).coeff 0 = 0)
    (hd : ∀ j i, (B j i - A j).natDegree ≤ d) :
    Pr{let Kr ← sampleUniformPreimage (fun Kr : RawChunk p => tags A (rawKey Kr)) τ ha}[
        ∃ i, ∀ j, (B j i).eval (rawKey Kr j).1 + (rawKey Kr j).2 = t' j i] ≤
      ((Q * (2 * (d + 1)) ^ 3 : ℕ) : ℝ≥0∞) / ((p ^ 3 : ℕ) : ℝ≥0∞) := by
  let _ := ha
  let _ : SampleableType (Preimage (fun Kr : RawChunk p => tags A (rawKey Kr)) τ) :=
    SampleableType.ofFintype _
  simp only [sampleUniformPreimage]
  rw [prEvent_map, SampleableType.prEvent_uniformSample]
  have hnum : (Finset.univ.filter fun x : Preimage (fun Kr : RawChunk p => tags A (rawKey Kr)) τ =>
        ∃ i, ∀ j, (B j i).eval (rawKey x.1 j).1 + (rawKey x.1 j).2 = t' j i).card ≤
      Q * (2 * (d + 1)) ^ 3 := by
    refine le_trans ?_ (card_tries3_raw_le A τ B t' hB h0 hd)
    refine Finset.card_le_card_of_injOn Subtype.val ?_ ?_
    · intro x hx
      have hE := (Finset.mem_filter.1 (Finset.mem_coe.1 hx)).2
      exact Finset.mem_coe.2 (Finset.mem_filter.2 ⟨Finset.mem_univ _,
        fun j => congrFun x.2 j, hE⟩)
    · intro x _ y _ hxy
      exact Subtype.ext hxy
  have hden : p ^ 3 ≤
      Fintype.card (Preimage (fun Kr : RawChunk p => tags A (rawKey Kr)) τ) := by
    rw [Fintype.card_subtype]
    refine (card_fiber_ge A τ).trans (Finset.card_le_card ?_)
    intro Kr hKr
    exact Finset.mem_filter.2 ⟨Finset.mem_univ _, funext (Finset.mem_filter.1 hKr).2⟩
  exact ENNReal.div_le_div (Nat.cast_le.mpr hnum) (Nat.cast_le.mpr hden)

end MaxwellsDemon.Forge
