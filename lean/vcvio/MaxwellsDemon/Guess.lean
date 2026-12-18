/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.ChunkGame

/-!
# Maxwell's Demon: a guess of one chunk's honest object

Step 3 of the forgery link (PROOF.md section 10), part 3b. `ChunkGame.forged_chunk_le` leaves the
chance that the lazy game ends with a guess: a listed try on chunk `c` that carries the
polynomials and the tags of the honest object of `c`. An object is determined by its number, its
polynomials and its tags, so once the honest object is made a try equal to it is delivered, not
listed (`deliverT_guess`). A guess is therefore listed before the honest object is made, and the
tags of that object come from a key drawn afresh at that moment.

* `card_lane_fiber_le`, `card_fiber_le`, `tag_point_le`: a fresh raw key gives any three fixed
  tags with probability at most `8 / (p + 1)³`.
* `guess_draw_le`: with at most `M` tries on `c` listed, a fresh key meets the tags of one of them
  with probability at most `8 M / (p + 1)³`.
* `phi`, `guess_step`, `guess_run_le`: a bound for every attacker, by induction over its queries.
  Before the honest object of `c` is made the bound is `8 M / (p + 1)³`; after, it is `1` or `0`
  as a guess is listed or not. No query raises it on average.
* `forged_chunk_bound`: from a start where nothing of `c` is made, a listed try on `c` passes with
  probability at most `M · (2 (d + 1))³ / p³ + 8 M / (p + 1)³`.
-/

open OracleSpec OracleComp OracleComp.UniformPreimage
open Polynomial
open scoped ENNReal

noncomputable section

namespace MaxwellsDemon.Hops

open MaxwellsDemon.Forge

variable {p : ℕ}

/-! ## A fresh key meets fixed tags rarely -/

/-- On one lane, at most `2 (p + 1)` raw pairs `(k, s)` give the polynomial `B` the tag `t`: for
each `k` the pad `s` is met by at most two raw values. -/
theorem card_lane_fiber_le (B : (ZMod p)[X]) (t : ZMod p) :
    (Finset.univ.filter fun ab : Fin (p + 1) × Fin (p + 1) =>
      B.eval (raw ab.1) + raw ab.2 = t).card ≤ (p + 1) * 2 := by
  rw [Finset.card_filter, Fintype.sum_prod_type]
  calc (∑ a : Fin (p + 1), ∑ b : Fin (p + 1),
          if B.eval (raw a) + raw b = t then 1 else 0)
      ≤ ∑ _a : Fin (p + 1), 2 := Finset.sum_le_sum fun a _ => ?_
    _ = (p + 1) * 2 := by simp
  refine le_trans (le_of_eq (Finset.card_filter _ _).symm) ?_
  refine (Finset.card_le_card fun b hb => ?_).trans
    ((card_raw_mem_le {t - B.eval (raw a)}).trans (by simp))
  simp only [Finset.mem_filter, Finset.mem_univ, true_and, Finset.mem_singleton] at hb ⊢
  linear_combination hb

/-- At most `8 (p + 1)³` raw keys give the polynomials `A` the three tags `τ`. -/
theorem card_fiber_le (A : Fin 3 → (ZMod p)[X]) (τ : Fin 3 → ZMod p) :
    (Finset.univ.filter fun Kr : RawChunk p => psi A Kr = τ).card ≤ (p + 1) ^ 3 * 8 := by
  have hset : (Finset.univ.filter fun Kr : RawChunk p => psi A Kr = τ) =
      Fintype.piFinset fun j => Finset.univ.filter fun ab : Fin (p + 1) × Fin (p + 1) =>
        (A j).eval (raw ab.1) + raw ab.2 = τ j := by
    ext Kr
    simp [Fintype.mem_piFinset, funext_iff, psi, tags]
  rw [hset, Fintype.card_piFinset]
  calc ∏ j : Fin 3, (Finset.univ.filter fun ab : Fin (p + 1) × Fin (p + 1) =>
          (A j).eval (raw ab.1) + raw ab.2 = τ j).card
      ≤ ∏ _j : Fin 3, (p + 1) * 2 :=
        Finset.prod_le_prod fun j _ => card_lane_fiber_le (A j) (τ j)
    _ = (p + 1) ^ 3 * 8 := by
        simp only [Finset.prod_const, Finset.card_univ, Fintype.card_fin]
        ring

/-- A fresh raw key gives the polynomials `A` the tags `τ` with probability at most
`8 / (p + 1)³`. -/
theorem tag_point_le (A : Fin 3 → (ZMod p)[X]) (τ : Fin 3 → ZMod p) :
    Pr{let K ← $ᵗ (RawChunk p)}[psi A K = τ] ≤
      ((8 : ℕ) : ℝ≥0∞) / (((p + 1) ^ 3 : ℕ) : ℝ≥0∞) := by
  rw [SampleableType.prEvent_uniformSample, card_rawChunk]
  calc ((Finset.univ.filter fun K : RawChunk p => psi A K = τ).card : ℝ≥0∞) /
        (((p + 1) ^ 3 * (p + 1) ^ 3 : ℕ) : ℝ≥0∞)
      ≤ (((p + 1) ^ 3 * 8 : ℕ) : ℝ≥0∞) / (((p + 1) ^ 3 * (p + 1) ^ 3 : ℕ) : ℝ≥0∞) :=
        ENNReal.div_le_div (Nat.cast_le.mpr (card_fiber_le A τ)) le_rfl
    _ = ((8 : ℕ) : ℝ≥0∞) / (((p + 1) ^ 3 : ℕ) : ℝ≥0∞) := by
        rw [Nat.cast_mul, Nat.cast_mul]
        exact ENNReal.mul_div_mul_left _ _ (by positivity) (ENNReal.natCast_ne_top _)

variable [Fact p.Prime]
variable {R Msg Obj Acc Kp Body Out : Type} {N : ℕ}
variable (P : Params R Msg Obj Acc (KeyC p Kp N) Out) (S : Shape p R Msg Obj Kp Body N)
  (V : Check p Obj N)

/-- With at most `M` tries on `c` listed, a fresh raw key gives the polynomials `A` the tags of
one of them with probability at most `8 M / (p + 1)³`. -/
theorem guess_draw_le {M : ℕ} (c : Fin N) (A : Fin 3 → (ZMod p)[X]) (l : List Obj)
    (hM : (l.filter fun x => decide (V.numOf x = c)).length ≤ M) :
    Pr{let K ← $ᵗ (RawChunk p)}[guess V c l A (psi A K)] ≤
      ((M * 8 : ℕ) : ℝ≥0∞) / (((p + 1) ^ 3 : ℕ) : ℝ≥0∞) := by
  set T := l.filter fun x => decide (V.numOf x = c) with hTdef
  let t : Fin M → Fin 3 → ZMod p := fun i =>
    if h : (i : ℕ) < T.length then V.tagOf T[(i : ℕ)] else 0
  have hpt : ∀ i, Pr{let K ← $ᵗ (RawChunk p)}[psi A K = t i] ≤
      ((8 : ℕ) : ℝ≥0∞) / (((p + 1) ^ 3 : ℕ) : ℝ≥0∞) := fun i => tag_point_le A (t i)
  have hex := prEvent_exists_le_card_mul ($ᵗ (RawChunk p)) (fun i K => psi A K = t i) hpt
  refine le_trans (prEvent_mono _ _ _ fun K hg => ?_) (hex.trans (le_of_eq ?_))
  · obtain ⟨x, hxl, hxc, -, hxt⟩ := hg
    have hxT : x ∈ T := by
      rw [hTdef, List.mem_filter]
      simpa using (⟨hxl, hxc⟩ : x ∈ l ∧ V.numOf x = c)
    obtain ⟨i, hi, hix⟩ := List.getElem_of_mem hxT
    refine ⟨⟨i, hi.trans_le hM⟩, ?_⟩
    simp only [t, hi, dite_true, hix, hxt]
  · rw [Fintype.card_fin, Nat.cast_mul, mul_div_assoc]

/-! ## The bound, state by state -/

/-- The bound for a guess while the honest object of `c` is not made: `8 M / (p + 1)³`. -/
abbrev epsG (p M : ℕ) : ℝ≥0∞ := ((M * 8 : ℕ) : ℝ≥0∞) / (((p + 1) ^ 3 : ℕ) : ℝ≥0∞)

open Classical in
/-- The bound left for a guess from a state of the lazy game: `ε` before the honest object of
`c` is made; after, `1` if a guess is already listed and `0` if not. -/
def phi (ε : ℝ≥0∞) (c : Fin N) (z : CSt p R Obj Acc Kp N) : ℝ≥0∞ :=
  match z.2 with
  | none => ε
  | some (A, K₀) => if guess V c z.1.2 A (psi A K₀) then 1 else 0

/-- Once the honest object of `c` is made, it is among the made objects, with the number `c`, the
polynomials kept and the tags of the witness key kept. -/
abbrev InvMade (c : Fin N) (z : CSt p R Obj Acc Kp N) : Prop :=
  ∀ A K₀, z.2 = some (A, K₀) →
    ∃ y b, (y, b) ∈ z.1.1.made ∧ V.numOf y = c ∧ V.polyOf y = A ∧ V.tagOf y = psi A K₀

/-- What every reachable state of the lazy game for chunk `c` satisfies, for the guess bound. -/
abbrev InvG (fails : Acc → Fin N → ℕ) (M d : ℕ) (c : Fin N) (z : CSt p R Obj Acc Kp N) : Prop :=
  (InvC S c z ∧ InvMade V c z) ∧ InvAll V fails M d c z

theorem phi_of_none (ε : ℝ≥0∞) (c : Fin N) (z : CSt p R Obj Acc Kp N) (h : z.2 = none) :
    phi V ε c z = ε := by
  obtain ⟨t, o⟩ := z
  cases o with
  | none => rfl
  | some AK => simp at h

open Classical in
theorem phi_of_some (ε : ℝ≥0∞) (c : Fin N) (z : CSt p R Obj Acc Kp N)
    (A : Fin 3 → (ZMod p)[X]) (K₀ : RawChunk p) (h : z.2 = some (A, K₀)) :
    phi V ε c z = if guess V c z.1.2 A (psi A K₀) then 1 else 0 := by
  obtain ⟨t, o⟩ := z
  simp only at h
  subst h
  rfl

theorem phi_eq_of (ε : ℝ≥0∞) (c : Fin N) (z₁ z₂ : CSt p R Obj Acc Kp N) (h1 : z₁.2 = z₂.2)
    (h2 : z₁.1.2 = z₂.1.2) : phi V ε c z₁ = phi V ε c z₂ := by
  obtain ⟨⟨s₁, l₁⟩, o₁⟩ := z₁
  obtain ⟨⟨s₂, l₂⟩, o₂⟩ := z₂
  simp only at h1 h2
  subst h1 h2
  rfl

/-! ## After the honest object is made, no guess is listed -/

omit [Fact p.Prime] in
theorem produceT_made_mono (jm : Fin N × Msg) (t : TSt R Obj Acc (KeyC p Kp N) N)
    (e : Obj × Bool) (h : e ∈ t.1.made) : e ∈ (produceT P jm t).2.1.made := by
  unfold produceT produce
  split_ifs <;> simp [h]

omit [Fact p.Prime] in
theorem deliverT_made (x : Obj) (t : TSt R Obj Acc (KeyC p Kp N) N) :
    (deliverT P x t).2.1.made = t.1.made := by
  unfold deliverT
  split_ifs <;> rfl

/-- If an object is determined by its number, its polynomials and its tags, a try that carries
those of a made object is that object, and `deliver` does not list it. -/
theorem deliverT_guess
    (hinj : ∀ x y, V.numOf x = V.numOf y → V.polyOf x = V.polyOf y → V.tagOf x = V.tagOf y →
      x = y)
    (c : Fin N) (x : Obj) (t : TSt R Obj Acc (KeyC p Kp N) N) (A : Fin 3 → (ZMod p)[X])
    (τ : Fin 3 → ZMod p)
    (hm : ∃ y b, (y, b) ∈ t.1.made ∧ V.numOf y = c ∧ V.polyOf y = A ∧ V.tagOf y = τ)
    (hg : guess V c (deliverT P x t).2.2 A τ) : guess V c t.2 A τ := by
  obtain ⟨y, b, hyb, hy1, hy2, hy3⟩ := hm
  obtain ⟨s, l⟩ := t
  obtain ⟨x', hx', h1, h2, h3⟩ := hg
  simp only [deliverT] at hx'
  split_ifs at hx' with g1 g2 g3
  · exact ⟨x', hx', h1, h2, h3⟩
  · exact ⟨x', hx', h1, h2, h3⟩
  · exact ⟨x', hx', h1, h2, h3⟩
  · have hx'' : x' ∈ x :: l := hx'
    rcases List.mem_cons.mp hx'' with hxx | hxl
    · subst hxx
      have hxy := hinj _ _ (h1.trans hy1.symm) (h2.trans hy2.symm) (h3.trans hy3.symm)
      subst hxy
      cases b
      · exact absurd hyb g3
      · exact absurd hyb g2
    · exact ⟨x', hxl, h1, h2, h3⟩

omit [Fact p.Prime] in
/-- The made object of `c` stays made, with its number, polynomials and tags. -/
theorem gameC_invMade
    (hpoly : ∀ b τ, V.polyOf (S.obj b τ) = S.poly b) (htag : ∀ b τ, V.tagOf (S.obj b τ) = τ)
    (hnum : ∀ kp r m τ, V.numOf (S.obj (S.body kp r m) τ) = S.num r) (c : Fin N) :
    QueryImpl.PreservesInv (gameC P S c) (fun z => InvC S c z ∧ InvMade V c z) := by
  refine QueryImpl.PreservesInv.add (coins_preservesInv _ _) (QueryImpl.PreservesInv.add ?_ ?_)
  · intro jm z hz w hw
    refine ⟨prodC_inv P S c jm z hz.1 w hw, ?_⟩
    obtain ⟨⟨s, l⟩, o⟩ := z
    change w ∈ support (prodC P S c jm ((s, l), o)) at hw
    unfold prodC at hw
    split_ifs at hw with h
    · rw [mem_support_bind_iff] at hw
      obtain ⟨K₀, -, hw⟩ := hw
      rw [mem_support_pure_iff] at hw
      subst hw
      intro A K₀' hAK
      simp only [Option.some.injEq, Prod.mk.injEq] at hAK
      obtain ⟨rfl, rfl⟩ := hAK
      refine ⟨_, _, List.mem_cons.2 (Or.inl rfl), ?_, hpoly _ _, htag _ _⟩
      exact (hnum _ _ _ _).trans ((hz.1.1 jm.1).trans h.1)
    · rw [mem_support_pure_iff] at hw
      subst hw
      intro A K₀ hAK
      obtain ⟨y, b, hyb, h1, h2, h3⟩ := hz.2 A K₀ hAK
      exact ⟨y, b, produceT_made_mono P jm (s, l) _ hyb, h1, h2, h3⟩
  · refine det_preservesInv _ _ fun x z hz => ?_
    obtain ⟨hp, hu⟩ := deliverT_pool_used P x z.1
    refine ⟨⟨fun j => ?_, fun hc => hz.1.2 ?_⟩, fun A K₀ hAK => ?_⟩
    · change S.num ((deliverT P x z.1).2.1.pool j).1 = j
      rw [hp]
      exact hz.1.1 j
    · change c ∉ (deliverT P x z.1).2.1.used at hc
      rwa [hu] at hc
    · obtain ⟨y, b, hyb, h1, h2, h3⟩ := hz.2 A K₀ hAK
      refine ⟨y, b, ?_, h1, h2, h3⟩
      change (y, b) ∈ (deliverT P x z.1).2.1.made
      rw [deliverT_made]
      exact hyb

/-- `deliver` never raises the bound. -/
theorem phi_deliver_le
    (hinj : ∀ x y, V.numOf x = V.numOf y → V.polyOf x = V.polyOf y → V.tagOf x = V.tagOf y →
      x = y)
    (ε : ℝ≥0∞) (c : Fin N) (x : Obj) (z : CSt p R Obj Acc Kp N) (hm : InvMade V c z) :
    phi V ε c (deliverC P x z).2 ≤ phi V ε c z := by
  obtain ⟨⟨s, l⟩, o⟩ := z
  cases o with
  | none =>
    rw [phi_of_none V ε c (deliverC P x ((s, l), none)).2 rfl,
      phi_of_none V ε c ((s, l), none) rfl]
  | some AK =>
    obtain ⟨A, K₀⟩ := AK
    rw [phi_of_some V ε c (deliverC P x ((s, l), some (A, K₀))).2 A K₀ rfl,
      phi_of_some V ε c ((s, l), some (A, K₀)) A K₀ rfl]
    by_cases hg : guess V c (deliverC P x ((s, l), some (A, K₀))).2.1.2 A (psi A K₀)
    · have hg' : guess V c l A (psi A K₀) :=
        deliverT_guess P V hinj c x (s, l) A (psi A K₀) (hm A K₀ rfl) hg
      simp [hg, hg']
    · simp [hg]

/-! ## No query raises the bound on average -/

/-- **One query.** From a state satisfying the invariant, if every continuation from a state the
query can reach is bounded by `phi` there, the query and its continuation are bounded by `phi`
here. -/
theorem guess_step {fails : Acc → Fin N → ℕ} {M d : ℕ}
    (hinj : ∀ x y, V.numOf x = V.numOf y → V.polyOf x = V.polyOf y → V.tagOf x = V.tagOf y →
      x = y)
    (c : Fin N) (t : (Spec N Msg Obj Out).Domain) (z : CSt p R Obj Acc Kp N)
    (hz : InvG S V fails M d c z) {β : Type}
    (k : (Spec N Msg Obj Out).Range t × CSt p R Obj Acc Kp N → ProbComp β) (E : β → Prop)
    (hk : ∀ w ∈ support ((gameC P S c t).run z),
      Pr{let y ← k w}[E y] ≤ phi V (epsG p M) c w.2) :
    Pr{let y ← (gameC P S c t).run z >>= k}[E y] ≤ phi V (epsG p M) c z := by
  obtain ⟨⟨s, l⟩, o⟩ := z
  rcases t with t | q | x
  · have hst : ∀ w ∈ support ((gameC P S c (Sum.inl t : (Spec N Msg Obj Out).Domain)).run
        ((s, l), o)), w.2 = ((s, l), o) :=
      fun w hw => coins_preservesInv _ (fun y => y = ((s, l), o)) t _ rfl w hw
    exact prEvent_bind_le_of_forall_le_of_support _ _ _ fun w hw =>
      (hk w hw).trans (le_of_eq (by rw [hst w hw]))
  · have hrun : (gameC P S c (Sum.inr (Sum.inl q) : (Spec N Msg Obj Out).Domain)).run
        ((s, l), o) = prodC P S c q ((s, l), o) := rfl
    rw [hrun] at hk ⊢
    by_cases h : q.1 = c ∧ q.1 ∉ s.used
    · have ho : o = none := hz.1.1.2 (h.1 ▸ h.2)
      subst ho
      have hM : (l.filter fun x => decide (V.numOf x = c)).length ≤ M := hz.2.1.trans hz.2.2.1
      simp only [prodC, ite_eq_left h, bind_assoc, pure_bind] at hk ⊢
      refine (prEvent_bind_le_add _ _ E
        (fun K₀ => guess V c l (Apoly S s q) (psi (Apoly S s q) K₀)) 0 fun K₀ hg => ?_).trans ?_
      · have hg' : ¬guess V c l (Apoly S s q) (psi (Apoly S s q) K₀) := hg
        refine (hk _ ?_).trans (le_of_eq ?_)
        · rw [mem_support_bind_iff]
          exact ⟨K₀, mem_support_uniformSample _, (mem_support_pure_iff _ _).2 rfl⟩
        · simp [phi, Gc, hg']
      · rw [zero_add]
        exact guess_draw_le V c (Apoly S s q) l hM
    · simp only [prodC, ite_eq_right h, pure_bind] at hk ⊢
      refine (hk _ ((mem_support_pure_iff _ _).2 rfl)).trans (le_of_eq ?_)
      exact phi_eq_of V _ c _ _ rfl (produceT_acc_tries P q (s, l)).2
  · have hrun : (gameC P S c (Sum.inr (Sum.inr x) : (Spec N Msg Obj Out).Domain)).run
        ((s, l), o) = pure (deliverC P x ((s, l), o)) := rfl
    rw [hrun] at hk ⊢
    rw [pure_bind]
    refine (hk _ ((mem_support_pure_iff _ _).2 rfl)).trans ?_
    exact phi_deliver_le P V hinj _ c x ((s, l), o) hz.1.2

/-- **A guess, for every attacker.** From a state satisfying the invariant, the lazy game ends
with a guess with probability at most `phi` of that state. -/
theorem guess_run_le {fails : Acc → Fin N → ℕ} {M d : ℕ} (hcap : Capped P V fails M)
    (hbody : ∀ b j, (S.poly b j).coeff 0 = 0 ∧ (S.poly b j).natDegree ≤ d ∧
      S.poly b j = S.poly b 0)
    (hinj : ∀ x y, V.numOf x = V.numOf y → V.polyOf x = V.polyOf y → V.tagOf x = V.tagOf y →
      x = y)
    (hpoly : ∀ b τ, V.polyOf (S.obj b τ) = S.poly b) (htag : ∀ b τ, V.tagOf (S.obj b τ) = τ)
    (hnum : ∀ kp r m τ, V.numOf (S.obj (S.body kp r m) τ) = S.num r)
    (c : Fin N) {α : Type} (A : OracleComp (Spec N Msg Obj Out) α) :
    ∀ z, InvG S V fails M d c z →
      Pr{let y ← (simulateQ (gameC P S c) A).run z}[guessEnd V c y.2] ≤
        phi V (epsG p M) c z := by
  have hI : QueryImpl.PreservesInv (gameC P S c) (InvG S V fails M d c) :=
    fun t z hz w hw => ⟨gameC_invMade P S V hpoly htag hnum c t z hz.1 w hw,
      gameC_invAll P S V hcap hbody c t z hz.2 w hw⟩
  induction A using OracleComp.inductionOn with
  | pure a =>
    intro z _
    classical
    rw [simulateQ_pure, StateT.run_pure, prEvent_pure]
    obtain ⟨⟨s, l⟩, o⟩ := z
    cases o with
    | none => simp [guessEnd]
    | some AK =>
      obtain ⟨A', K₀⟩ := AK
      rw [phi_of_some V _ c ((s, l), some (A', K₀)) A' K₀ rfl]
      by_cases hg : guess V c l A' (psi A' K₀)
      · simp [guessEnd, hg]
      · simp [guessEnd, hg]
  | query_bind t f ih =>
    intro z hz
    simp only [simulateQ_bind, simulateQ_query, OracleQuery.input_query,
      OracleQuery.cont_query, id_map, StateT.run_bind]
    exact guess_step P S V hinj c t z hz _ _ fun w hw => ih w.1 w.2 (hI t z hz w hw)

/-! ## A forgery on one chunk -/

/-- **A forgery on one chunk, in the game with listed tries, for every attacker.** Under the
hypotheses of `forged_chunk_le`, and if an object is determined by its number, polynomials and
tags and an honest object carries those of its body, a listed try on `c` passes with probability
at most `M · (2 (d + 1))³ / p³ + 8 M / (p + 1)³`, from a start where nothing of `c` is made. -/
theorem forged_chunk_bound [NeZero p] {fails : Acc → Fin N → ℕ} {M d : ℕ} (hd1 : 1 ≤ d)
    (hT : Tagged P S) (hcap : Capped P V fails M)
    (hbody : ∀ b j, (S.poly b j).coeff 0 = 0 ∧ (S.poly b j).natDegree ≤ d ∧
      S.poly b j = S.poly b 0)
    (hobj : ∀ x j, (V.polyOf x j).coeff 0 = 0 ∧ (V.polyOf x j).natDegree ≤ d ∧
      V.polyOf x j = V.polyOf x 0 ∧ V.polyOf x j ≠ 0)
    (hver : ∀ kp psk x, P.verify (kp, psk) x =
      decide (V.tagOf x = psi (V.polyOf x) (psk (V.numOf x))))
    (hinj : ∀ x y, V.numOf x = V.numOf y → V.polyOf x = V.polyOf y → V.tagOf x = V.tagOf y →
      x = y)
    (hpoly : ∀ b τ, V.polyOf (S.obj b τ) = S.poly b) (htag : ∀ b τ, V.tagOf (S.obj b τ) = τ)
    (hnum : ∀ kp r m τ, V.numOf (S.obj (S.body kp r m) τ) = S.num r)
    (c : Fin N) {α : Type} (A : OracleComp (Spec N Msg Obj Out) α) (z : CSt p R Obj Acc Kp N)
    (hz : InvC S c z) (hz' : InvAll V fails M d c z) (hnone : z.2 = none) :
    Pr{let y ← fillC c z >>= fun u => (simulateQ (gameT P) A).run u}[
        ∃ x ∈ y.2.2, V.numOf x = c ∧ P.verify y.2.1.key x = true] ≤
      ((M * (2 * (d + 1)) ^ 3 : ℕ) : ℝ≥0∞) / ((p ^ 3 : ℕ) : ℝ≥0∞) +
        ((M * 8 : ℕ) : ℝ≥0∞) / (((p + 1) ^ 3 : ℕ) : ℝ≥0∞) := by
  refine (forged_chunk_le P S V hd1 hT hcap hbody hobj hver c A z hz hz').trans
    (add_le_add le_rfl ?_)
  refine (guess_run_le P S V hcap hbody hinj hpoly htag hnum c A z
    ⟨⟨hz, fun A' K₀ h => by simp [hnone] at h⟩, hz'⟩).trans (le_of_eq ?_)
  exact phi_of_none V _ c z hnone

end MaxwellsDemon.Hops
