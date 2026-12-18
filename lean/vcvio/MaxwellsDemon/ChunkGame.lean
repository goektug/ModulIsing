/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.Chunk

/-!
# Maxwell's Demon: a forgery on one chunk, in the whole game

Step 3 of the forgery link (PROOF.md section 10), part 3c. In the game with listed tries
(`Tries.lean`), the chance that a listed try on chunk `c` passes the tag check is at most
`M · (2 (d + 1))³ / p³`, plus the chance that the lazy game ends with a guess (`Chunk.lean`).

* `chunk_none_le`: if the honest object of `c` is never made, its key stays uniform, and
  `Forge.forge_raw_le` bounds the tries.
* `Capped`, `InvAll`, `gameC_invAll`: the accounting of rejected objects caps the tries on each
  chunk at `M` (in the code: at most `MAX_FAIL` failed tags per key), in every reachable state.
* `prEvent_bind_le_add`: a bound that holds outside an event `G` holds for the whole draw, plus
  the chance of `G`.
* `forged_chunk_le`: the assembly. By `Post.chunk_lazy` the tries game is the lazy game followed
  by the draw of the key of `c`; outside a guess, every end state of the lazy game gives the bound.
-/

open OracleSpec OracleComp OracleComp.UniformPreimage
open Polynomial
open scoped ENNReal

noncomputable section

namespace MaxwellsDemon.Hops

open MaxwellsDemon.Forge

/-! ## A bound that fails only on an event -/

open Classical in
/-- If every draw outside the event `G` gives `E` with probability at most `ε`, the whole
computation gives `E` with probability at most `ε` plus the chance of `G`. -/
theorem prEvent_bind_le_add {α β : Type} (mx : ProbComp α) (f : α → ProbComp β)
    (E : β → Prop) (G : α → Prop) (ε : ℝ≥0∞) (h : ∀ a, ¬G a → Pr{let b ← f a}[E b] ≤ ε) :
    Pr{let b ← mx >>= f}[E b] ≤ ε + Pr{let a ← mx}[G a] := by
  have hstep : ∀ a, Pr{let b ← f a}[E b] ≤
      Pr{let o ← (if G a then (pure none : ProbComp (Option β)) else some <$> f a)}[
        ∃ b, o = some b ∧ E b] + Pr{let a' ← (pure a : ProbComp α)}[G a'] := by
    intro a
    by_cases hG : G a
    · refine (prEvent_le_one _).trans ?_
      simp [hG]
    · simp [hG]
  have key := prEvent_bind_le_add_of_forall_le mx f
    (fun a => if G a then (pure none : ProbComp (Option β)) else some <$> f a)
    (fun a => (pure a : ProbComp α)) E (fun o => ∃ b, o = some b ∧ E b) G hstep
  refine key.trans (add_le_add ?_ (le_of_eq ?_))
  · refine prEvent_bind_le_of_forall_le _ _ _ fun a => ?_
    by_cases hG : G a
    · simp [hG]
    · simpa [hG, prEvent_map] using h a hG
  · simp

variable {p : ℕ} [Fact p.Prime] [NeZero p]
variable {R Msg Obj Acc Kp Body Out : Type} {N : ℕ}
variable (P : Params R Msg Obj Acc (KeyC p Kp N) Out) (S : Shape p R Msg Obj Kp Body N)
  (V : Check p Obj N)

/-! ## A chunk whose honest object is never made -/

/-- With the key of `c` uniform and nothing seen of it, at most `M` tries on `c` are accepted with
probability at most `M · (2 (d + 1))³ / p³`. -/
theorem chunk_none_le {M d : ℕ} (hd1 : 1 ≤ d) (c : Fin N) (l : List Obj)
    (hx0 : ∀ x ∈ l, ∀ j, (V.polyOf x j).coeff 0 = 0)
    (hxd : ∀ x ∈ l, ∀ j, (V.polyOf x j).natDegree ≤ d)
    (hxne : ∀ x ∈ l, ∀ j, V.polyOf x j ≠ 0)
    (hM : (l.filter fun x => decide (V.numOf x = c)).length ≤ M) :
    Pr{let K ← $ᵗ (RawChunk p)}[accepted V c l K] ≤
      ((M * (2 * (d + 1)) ^ 3 : ℕ) : ℝ≥0∞) / ((p ^ 3 : ℕ) : ℝ≥0∞) := by
  set T := l.filter fun x => decide (V.numOf x = c) with hTdef
  have hmemT : ∀ y ∈ T, y ∈ l ∧ V.numOf y = c := by
    intro y hy
    rw [hTdef, List.mem_filter] at hy
    simpa using hy
  let B : (Fin 3 → ZMod p) → Fin 3 → Fin M → (ZMod p)[X] := fun _ j i =>
    if h : (i : ℕ) < T.length then V.polyOf T[(i : ℕ)] j else X
  let t' : (Fin 3 → ZMod p) → Fin 3 → Fin M → ZMod p := fun _ j i =>
    if h : (i : ℕ) < T.length then V.tagOf T[(i : ℕ)] j else 0
  have hB : ∀ τ j i, B τ j i - (0 : Fin 3 → (ZMod p)[X]) j ≠ 0 := by
    intro τ j i
    simp only [B, Pi.zero_apply, sub_zero]
    split_ifs with h
    · exact hxne _ (hmemT _ (List.getElem_mem h)).1 j
    · exact X_ne_zero
  have h0 : ∀ τ j i, (B τ j i - (0 : Fin 3 → (ZMod p)[X]) j).coeff 0 = 0 := by
    intro τ j i
    simp only [B, Pi.zero_apply, sub_zero]
    split_ifs with h
    · exact hx0 _ (hmemT _ (List.getElem_mem h)).1 j
    · simp
  have hd : ∀ τ j i, (B τ j i - (0 : Fin 3 → (ZMod p)[X]) j).natDegree ≤ d := by
    intro τ j i
    simp only [B, Pi.zero_apply, sub_zero]
    split_ifs with h
    · exact hxd _ (hmemT _ (List.getElem_mem h)).1 j
    · simp [natDegree_X, hd1]
  refine le_trans (prEvent_mono _ _ _ fun K hacc => ?_)
    (forge_raw_le (0 : Fin 3 → (ZMod p)[X]) B t' hB h0 hd)
  obtain ⟨x, hxl, hxc, hxt⟩ := hacc
  have hxT : x ∈ T := by
    rw [hTdef, List.mem_filter]
    simpa using (⟨hxl, hxc⟩ : x ∈ l ∧ V.numOf x = c)
  obtain ⟨i, hi, hix⟩ := List.getElem_of_mem hxT
  refine ⟨⟨i, hi.trans_le hM⟩, fun j => ?_⟩
  simp only [B, t', hi, dite_true, hix]
  exact (congrFun hxt j).symm

/-! ## The tries on each chunk are capped -/

/-- The accounting caps the tries per chunk: `fails acc j` counts the rejected objects of number
`j`, an object whose number has `M` of them is refused, and a delivered object changes no count. -/
structure Capped (fails : Acc → Fin N → ℕ) (M : ℕ) : Prop where
  gate : ∀ acc x, M ≤ fails acc (V.numOf x) → P.gate acc x = true
  count : ∀ acc x j, fails (P.count acc x) j = fails acc j + if V.numOf x = j then 1 else 0
  retire : ∀ acc x j, fails (P.retire acc x) j = fails acc j

/-- What every reachable state of the lazy game for chunk `c` satisfies: at most `fails` tries on
`c` are listed, `fails` is at most `M`, and the polynomials kept for `c` are those of a body. -/
abbrev InvAll (fails : Acc → Fin N → ℕ) (M d : ℕ) (c : Fin N) (z : CSt p R Obj Acc Kp N) :
    Prop :=
  (z.1.2.filter fun x => decide (V.numOf x = c)).length ≤ fails z.1.1.acc c ∧
    fails z.1.1.acc c ≤ M ∧
    ∀ A K₀, z.2 = some (A, K₀) →
      (∀ j, (A j).coeff 0 = 0) ∧ (∀ j, (A j).natDegree ≤ d) ∧ ∀ j, A j = A 0

omit [Fact p.Prime] [NeZero p] in
theorem produceT_acc_tries (jm : Fin N × Msg) (t : TSt R Obj Acc (KeyC p Kp N) N) :
    (produceT P jm t).2.1.acc = t.1.acc ∧ (produceT P jm t).2.2 = t.2 := by
  unfold produceT produce
  split_ifs <;> exact ⟨rfl, rfl⟩

omit [NeZero p] in
theorem gameC_invAll {fails : Acc → Fin N → ℕ} {M d : ℕ} (hcap : Capped P V fails M)
    (hbody : ∀ b j, (S.poly b j).coeff 0 = 0 ∧ (S.poly b j).natDegree ≤ d ∧
      S.poly b j = S.poly b 0)
    (c : Fin N) : QueryImpl.PreservesInv (gameC P S c) (InvAll V fails M d c) := by
  refine QueryImpl.PreservesInv.add (coins_preservesInv _ _) (QueryImpl.PreservesInv.add ?_ ?_)
  · intro jm z hz w hw
    obtain ⟨⟨s, l⟩, o⟩ := z
    change w ∈ support (prodC P S c jm ((s, l), o)) at hw
    unfold prodC at hw
    split_ifs at hw with h
    · rw [mem_support_bind_iff] at hw
      obtain ⟨K₀, -, hw⟩ := hw
      rw [mem_support_pure_iff] at hw
      subst hw
      refine ⟨by simpa [Gc, setC] using hz.1, by simpa [Gc, setC] using hz.2.1, ?_⟩
      intro A K₀' hAK
      simp only [Option.some.injEq, Prod.mk.injEq] at hAK
      obtain ⟨rfl, -⟩ := hAK
      exact ⟨fun j => (hbody _ j).1, fun j => (hbody _ j).2.1, fun j => (hbody _ j).2.2⟩
    · rw [mem_support_pure_iff] at hw
      subst hw
      obtain ⟨ha, ht⟩ := produceT_acc_tries P jm ((s, l), o).1
      refine ⟨?_, ?_, hz.2.2⟩
      · simpa [ha, ht] using hz.1
      · simpa [ha] using hz.2.1
  · refine det_preservesInv _ _ fun x z hz => ?_
    obtain ⟨⟨s, l⟩, o⟩ := z
    obtain ⟨hl, hM, hA⟩ := hz
    simp only [deliverC, deliverT]
    by_cases h1 : P.gate s.acc x = true
    · simp only [h1, ↓reduceIte]
      exact ⟨hl, hM, hA⟩
    · have hlt : fails s.acc (V.numOf x) < M := by
        by_contra hge
        exact h1 (hcap.gate _ _ (not_lt.mp hge))
      simp only [h1, Bool.false_eq_true, ↓reduceIte]
      split_ifs with h2 h3
      · exact ⟨by simpa [hcap.retire] using hl, by simpa [hcap.retire] using hM, hA⟩
      · exact ⟨by simpa [hcap.retire] using hl, by simpa [hcap.retire] using hM, hA⟩
      · refine ⟨?_, ?_, hA⟩
        · by_cases hx : V.numOf x = c
          · simp [hx, hcap.count]
            omega
          · simp [hx, hcap.count]
            omega
        · by_cases hx : V.numOf x = c
          · rw [hx] at hlt
            simp [hcap.count, hx]
            omega
          · simp [hcap.count, hx]
            omega

/-! ## The assembly -/

/-- The lazy game for chunk `c` ends with a guess of its honest object. -/
def guessEnd (c : Fin N) (z : CSt p R Obj Acc Kp N) : Prop :=
  match z.2 with
  | none => False
  | some (A, K₀) => guess V c z.1.2 A (psi A K₀)

/-- **A forgery on one chunk, in the game with listed tries.** If honest objects are tagged with
the key of their number, offered objects are checked with the key of theirs, the accounting caps
the tries per chunk at `M`, and all polynomials are nonzero, without constant term, of degree at
most `d`, the same on the three lanes, then a listed try on `c` passes with probability at most
`M · (2 (d + 1))³ / p³` plus the chance that the lazy game ends with a guess. -/
theorem forged_chunk_le {fails : Acc → Fin N → ℕ} {M d : ℕ} (hd1 : 1 ≤ d) (hT : Tagged P S)
    (hcap : Capped P V fails M)
    (hbody : ∀ b j, (S.poly b j).coeff 0 = 0 ∧ (S.poly b j).natDegree ≤ d ∧
      S.poly b j = S.poly b 0)
    (hobj : ∀ x j, (V.polyOf x j).coeff 0 = 0 ∧ (V.polyOf x j).natDegree ≤ d ∧
      V.polyOf x j = V.polyOf x 0 ∧ V.polyOf x j ≠ 0)
    (hver : ∀ kp psk x, P.verify (kp, psk) x =
      decide (V.tagOf x = psi (V.polyOf x) (psk (V.numOf x))))
    (c : Fin N) {α : Type} (A : OracleComp (Spec N Msg Obj Out) α) (z : CSt p R Obj Acc Kp N)
    (hz : InvC S c z) (hz' : InvAll V fails M d c z) :
    Pr{let y ← fillC c z >>= fun u => (simulateQ (gameT P) A).run u}[
        ∃ x ∈ y.2.2, V.numOf x = c ∧ P.verify y.2.1.key x = true] ≤
      ((M * (2 * (d + 1)) ^ 3 : ℕ) : ℝ≥0∞) / ((p ^ 3 : ℕ) : ℝ≥0∞) +
        Pr{let y ← (simulateQ (gameC P S c) A).run z}[guessEnd V c y.2] := by
  rw [← (chunk_lazy P S hT c A z hz).prEvent_eq]
  refine (prEvent_bind_le_add _ _ _
    (fun y => guessEnd V c y.2 ∨ ¬InvAll V fails M d c y.2)
    (((M * (2 * (d + 1)) ^ 3 : ℕ) : ℝ≥0∞) / ((p ^ 3 : ℕ) : ℝ≥0∞)) ?_).trans ?_
  · rintro ⟨a, ⟨⟨s, l⟩, o⟩⟩ hy
    have hg : ¬guessEnd V c ((s, l), o) := fun h => hy (Or.inl h)
    have hinv : InvAll V fails M d c ((s, l), o) := by
      by_contra h
      exact hy (Or.inr h)
    have hM : (l.filter fun x => decide (V.numOf x = c)).length ≤ M := hinv.1.trans hinv.2.1
    have hmap : (drawC o >>= fun K => (pure (a, (setC c s K, l)) :
        ProbComp (α × TSt R Obj Acc (KeyC p Kp N) N))) =
        (fun K => (a, (setC c s K, l))) <$> drawC o := by
      rw [map_eq_bind_pure_comp]
      rfl
    simp only [fillC, bind_assoc, pure_bind]
    rw [hmap, prEvent_map]
    have hacc : ∀ K, (∃ x ∈ l, V.numOf x = c ∧ P.verify (setC c s K).key x = true) →
        accepted V c l K := by
      rintro K ⟨x, hxl, hxc, hv⟩
      have hv' : P.verify (s.key.1, Function.update s.key.2 c K) x = true := hv
      rw [hver, hxc, Function.update_self] at hv'
      exact ⟨x, hxl, hxc, of_decide_eq_true hv'⟩
    refine (prEvent_mono _ _ _ hacc).trans ?_
    cases o with
    | none =>
      simp only [drawC]
      exact chunk_none_le V hd1 c l (fun x _ j => (hobj x j).1) (fun x _ j => (hobj x j).2.1)
        (fun x _ j => (hobj x j).2.2.2) hM
    | some AK =>
      obtain ⟨A', K₀⟩ := AK
      obtain ⟨hA0, hAd, hAc⟩ := hinv.2.2 A' K₀ rfl
      have hg' : ¬guess V c l A' (psi A' K₀) := hg
      have h := chunk_end_le V hd1 c A' K₀ l hA0 hAd hAc (fun x _ j => (hobj x j).1)
        (fun x _ j => (hobj x j).2.1) (fun x _ j => (hobj x j).2.2.1) hM
      simp only [hg', ↓reduceIte, add_zero] at h
      simp only [drawC]
      exact h
  · have h0 : Pr{let y ← (simulateQ (gameC P S c) A).run z}[¬InvAll V fails M d c y.2] = 0 :=
      prEvent_eq_zero_of_forall_mem_support _ _ fun y hy hn =>
        hn (simulateQ_run_preservesInv _ _ (gameC_invAll P S V hcap hbody c) A z hz' y hy)
    have hor := prEvent_or_le ((simulateQ (gameC P S c) A).run z) (fun y => guessEnd V c y.2)
      (fun y => ¬InvAll V fails M d c y.2)
    rw [h0, add_zero] at hor
    exact add_le_add le_rfl hor

end MaxwellsDemon.Hops
