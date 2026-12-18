/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.Tries
import MaxwellsDemon.Join
import MaxwellsDemon.Forge

/-!
# Maxwell's Demon: one chunk's key, drawn from the tags it gave

Step 3 of the forgery link (PROOF.md section 10), part 2. The pre-shared key is a key per
conversation number, each a raw chunk key (`Forge.lean`), and an honest object carries the tags of
its body under the key of its own number (`Tagged`). Fix one number `c`. In the game with listed
tries (`Tries.lean`) the key of chunk `c` is used once: to tag the honest object of `c`. So the
game can draw that key when the object is made and afterwards keep only the object's polynomials
`A` (a witness key `K0` gives the tags `ψ_A(K0)`, and nothing reads it again); at the end the key
is drawn afresh from the raw keys that give those tags (`fillC`, VCVio's `sampleUniformPreimage`).

* `produceT_setC`, `produceT_setC_c`, `deliverT_setC`: one query, with the key of chunk `c` set
  before or after.
* `chunk_lazy`: run the lazy game `gameC` and then draw the key of `c` from what it kept, or draw
  the key first and run `gameT`: the same law. One query at a time, by VCVio's
  `simulateQ_intertwine_of_invariant`; the step that makes the honest object of `c` is VCVio's
  `bind_uniform_fiber_observe`.

Part 3 bounds a forgery on chunk `c` at the end of the lazy game with `Forge.post_forge_le`.
-/

open OracleSpec OracleComp OracleComp.UniformPreimage
open Polynomial

noncomputable section

namespace MaxwellsDemon.Hops

open MaxwellsDemon.Forge

variable {p : ℕ}
variable {R Msg Obj Acc Kp Body Out : Type} {N : ℕ}

/-- The key: a public part and a raw chunk key per conversation number. -/
abbrev KeyC (p : ℕ) (Kp : Type) (N : ℕ) := Kp × (Fin N → RawChunk p)

/-- How honest objects are made: a body, its polynomials, and the object with its tags. -/
structure Shape (p : ℕ) (R Msg Obj Kp Body : Type) (N : ℕ) where
  /-- The conversation number of the randomness of an honest object. -/
  num : R → Fin N
  body : Kp → R → Msg → Body
  /-- The three lane polynomials of a body (`Encoding.lean` for the code's bytes). -/
  poly : Body → Fin 3 → (ZMod p)[X]
  /-- The object with the given body and tags. -/
  obj : Body → (Fin 3 → ZMod p) → Obj

/-- The tags of the polynomials `A` under the raw chunk key `K`. -/
abbrev psi (A : Fin 3 → (ZMod p)[X]) (K : RawChunk p) : Fin 3 → ZMod p := tags A (rawKey K)

variable (P : Params R Msg Obj Acc (KeyC p Kp N) Out) (S : Shape p R Msg Obj Kp Body N)

/-- An honest object carries the tags of its body under the key of its own number. -/
def Tagged : Prop :=
  ∀ kp psk r m, P.enc (kp, psk) r m =
    S.obj (S.body kp r m) (psi (S.poly (S.body kp r m)) (psk (S.num r)))

theorem tagged_eq (hT : Tagged P S) (k : KeyC p Kp N) (r : R) (m : Msg) :
    P.enc k r m = S.obj (S.body k.1 r m) (psi (S.poly (S.body k.1 r m)) (k.2 (S.num r))) :=
  hT k.1 k.2 r m

/-- Set the key of chunk `c`. -/
def setC (c : Fin N) (s : St R Obj Acc (KeyC p Kp N) N) (K : RawChunk p) :
    St R Obj Acc (KeyC p Kp N) N :=
  { s with key := (s.key.1, Function.update s.key.2 c K) }

theorem setC_setC (c : Fin N) (s : St R Obj Acc (KeyC p Kp N) N) (K₀ K : RawChunk p) :
    setC c (setC c s K₀) K = setC c s K := by
  simp [setC]

/-- The state of the lazy game: the state with listed tries, and for chunk `c` the polynomials of
its honest object with a witness key, once it is made. -/
abbrev CSt (p : ℕ) (R Obj Acc Kp : Type) (N : ℕ) :=
  TSt R Obj Acc (KeyC p Kp N) N × Option ((Fin 3 → (ZMod p)[X]) × RawChunk p)

/-- Draw the key of chunk `c`: uniform if its object is not made, else uniform among the keys
that give the tags it carries. -/
def drawC : Option ((Fin 3 → (ZMod p)[X]) × RawChunk p) → ProbComp (RawChunk p)
  | none => $ᵗ (RawChunk p)
  | some (A, K₀) => sampleUniformPreimage (psi A) (psi A K₀) (preimage_apply_nonempty _ _)

/-- From a lazy state, draw the key of chunk `c` and set it. -/
def fillC (c : Fin N) (z : CSt p R Obj Acc Kp N) : ProbComp (TSt R Obj Acc (KeyC p Kp N) N) :=
  drawC z.2 >>= fun K => pure (setC c z.1.1 K, z.1.2)

/-- The polynomials of the honest object of number `jm.1` with message `jm.2`. -/
def Apoly (s : St R Obj Acc (KeyC p Kp N) N) (jm : Fin N × Msg) : Fin 3 → (ZMod p)[X] :=
  S.poly (S.body s.key.1 (s.pool jm.1).1 jm.2)

/-- The result of making the honest object of `c`, with tags `τ`, and then setting the key of `c`
to `K`. -/
def Gc (c : Fin N) (jm : Fin N × Msg) (s : St R Obj Acc (KeyC p Kp N) N) (l : List Obj)
    (τ : Fin 3 → ZMod p) (K : RawChunk p) : Option Obj × TSt R Obj Acc (KeyC p Kp N) N :=
  (some (S.obj (S.body s.key.1 (s.pool jm.1).1 jm.2) τ),
    (setC c
      { s with used := jm.1 :: s.used,
               made := (S.obj (S.body s.key.1 (s.pool jm.1).1 jm.2) τ, (s.pool jm.1).2) ::
                 s.made } K, l))

theorem Gc_setC (c : Fin N) (jm : Fin N × Msg) (s : St R Obj Acc (KeyC p Kp N) N)
    (l : List Obj) (τ : Fin 3 → ZMod p) (K₀ K : RawChunk p) :
    ((Gc S c jm s l τ K₀).1, (setC c (Gc S c jm s l τ K₀).2.1 K, (Gc S c jm s l τ K₀).2.2)) =
      Gc S c jm s l τ K := by
  simp [Gc, setC_setC]

/-- `produce` of the lazy game: the honest object of `c` is made with a fresh key `K₀` (its tags
are `ψ_A(K₀)`, as `produceT` would give: `produceT_setC_c`), and its polynomials and `K₀` are kept
beside the state. -/
def prodC (c : Fin N) (jm : Fin N × Msg) (z : CSt p R Obj Acc Kp N) :
    ProbComp (Option Obj × CSt p R Obj Acc Kp N) :=
  if jm.1 = c ∧ jm.1 ∉ z.1.1.used then
    ($ᵗ (RawChunk p)) >>= fun K₀ =>
      pure ((Gc S c jm z.1.1 z.1.2 (psi (Apoly S z.1.1 jm) K₀) K₀).1,
        ((Gc S c jm z.1.1 z.1.2 (psi (Apoly S z.1.1 jm) K₀) K₀).2, some (Apoly S z.1.1 jm, K₀)))
  else pure ((produceT P jm z.1).1, ((produceT P jm z.1).2, z.2))

/-- `deliver` of the lazy game: that of `gameT`, which never reads the key. -/
def deliverC (x : Obj) (z : CSt p R Obj Acc Kp N) : Outcome Out × CSt p R Obj Acc Kp N :=
  ((deliverT P x z.1).1, ((deliverT P x z.1).2, z.2))

/-- The lazy game for chunk `c`. -/
abbrev gameC (c : Fin N) :
    QueryImpl (Spec N Msg Obj Out) (StateT (CSt p R Obj Acc Kp N) ProbComp) :=
  coins (CSt p R Obj Acc Kp N) +
    (rnd (spec := ((Fin N × Msg) →ₒ Option Obj)) (σ := CSt p R Obj Acc Kp N)
        (fun m (z : CSt p R Obj Acc Kp N) => prodC P S c m z) +
      det (spec := (Obj →ₒ Outcome Out)) (σ := CSt p R Obj Acc Kp N)
        (fun x (z : CSt p R Obj Acc Kp N) => deliverC P x z))

/-- What every reachable state satisfies: the randomness of number `j` belongs to `j`, and chunk
`c` has kept nothing while its number is unused. -/
abbrev InvC (c : Fin N) (z : CSt p R Obj Acc Kp N) : Prop :=
  (∀ j, S.num (z.1.1.pool j).1 = j) ∧ (c ∉ z.1.1.used → z.2 = none)

/-! ## One query, with the key of chunk `c` set before or after -/

theorem produceT_pool (jm : Fin N × Msg) (t : TSt R Obj Acc (KeyC p Kp N) N) :
    (produceT P jm t).2.1.pool = t.1.pool := by
  unfold produceT produce
  split_ifs <;> rfl

theorem produceT_used_mono (jm : Fin N × Msg) (t : TSt R Obj Acc (KeyC p Kp N) N) (j : Fin N)
    (h : j ∈ t.1.used) : j ∈ (produceT P jm t).2.1.used := by
  unfold produceT produce
  split_ifs <;> simp [h]

theorem produceT_used_new (jm : Fin N × Msg) (t : TSt R Obj Acc (KeyC p Kp N) N)
    (h : jm.1 ∉ t.1.used) : jm.1 ∈ (produceT P jm t).2.1.used := by
  unfold produceT produce
  simp [h]

theorem deliverT_pool_used (x : Obj) (t : TSt R Obj Acc (KeyC p Kp N) N) :
    (deliverT P x t).2.1.pool = t.1.pool ∧ (deliverT P x t).2.1.used = t.1.used := by
  unfold deliverT
  split_ifs <;> exact ⟨rfl, rfl⟩

/-- `deliver` never reads the key. -/
theorem deliverT_setC (c : Fin N) (x : Obj) (s : St R Obj Acc (KeyC p Kp N) N) (l : List Obj)
    (K : RawChunk p) :
    deliverT P x (setC c s K, l) =
      ((deliverT P x (s, l)).1,
        (setC c (deliverT P x (s, l)).2.1 K, (deliverT P x (s, l)).2.2)) := by
  by_cases h1 : P.gate s.acc x = true <;> by_cases h2 : (x, true) ∈ s.made <;>
    by_cases h3 : (x, false) ∈ s.made <;> simp [deliverT, setC, h1, h2, h3]

/-- `produce` of a used number, or of one whose object is not tagged with chunk `c`, does not read
the key of `c`. -/
theorem produceT_setC (hT : Tagged P S) (c : Fin N) (jm : Fin N × Msg)
    (s : St R Obj Acc (KeyC p Kp N) N) (l : List Obj) (K : RawChunk p)
    (h : jm.1 ∈ s.used ∨ S.num (s.pool jm.1).1 ≠ c) :
    produceT P jm (setC c s K, l) =
      ((produceT P jm (s, l)).1,
        (setC c (produceT P jm (s, l)).2.1 K, (produceT P jm (s, l)).2.2)) := by
  by_cases hu : jm.1 ∈ s.used
  · simp [produceT, produce, setC, hu]
  · have hn : S.num (s.pool jm.1).1 ≠ c := h.resolve_left hu
    simp [produceT, produce, setC, hu, tagged_eq P S hT, Function.update_of_ne hn]

/-- Making the honest object of `c` under the key `K` of `c`. -/
theorem produceT_setC_c (hT : Tagged P S) (c : Fin N) (jm : Fin N × Msg)
    (s : St R Obj Acc (KeyC p Kp N) N) (l : List Obj) (K : RawChunk p)
    (hu : jm.1 ∉ s.used) (hn : S.num (s.pool jm.1).1 = c) :
    produceT P jm (setC c s K, l) =
      Gc S c jm s l (psi (Apoly S s jm) K) K := by
  simp [produceT, produce, setC, Gc, Apoly, hu, tagged_eq P S hT, hn]

/-! ## The invariant -/

theorem prodC_inv (c : Fin N) (jm : Fin N × Msg) (z : CSt p R Obj Acc Kp N) (hz : InvC S c z)
    (w : Option Obj × CSt p R Obj Acc Kp N) (hw : w ∈ support (prodC P S c jm z)) :
    InvC S c w.2 := by
  obtain ⟨⟨s, l⟩, o⟩ := z
  unfold prodC at hw
  split_ifs at hw with h
  · rw [mem_support_bind_iff] at hw
    obtain ⟨K₀, -, hw⟩ := hw
    rw [mem_support_pure_iff] at hw
    subst hw
    refine ⟨fun j => ?_, fun hc => absurd ?_ hc⟩
    · simpa [Gc, setC] using hz.1 j
    · simp [Gc, setC, h.1]
  · rw [mem_support_pure_iff] at hw
    subst hw
    refine ⟨fun j => ?_, fun hc => hz.2 fun hc' => hc (produceT_used_mono P jm (s, l) c hc')⟩
    simp only [produceT_pool]
    exact hz.1 j

theorem gameC_inv (c : Fin N) : QueryImpl.PreservesInv (gameC P S c) (InvC S c) := by
  refine QueryImpl.PreservesInv.add (coins_preservesInv _ _) (QueryImpl.PreservesInv.add ?_ ?_)
  · intro jm z hz w hw
    exact prodC_inv P S c jm z hz w hw
  · refine det_preservesInv _ _ fun x z hz => ?_
    obtain ⟨hp, hu⟩ := deliverT_pool_used P x z.1
    refine ⟨fun j => ?_, fun hc => hz.2 ?_⟩
    · change S.num ((deliverT P x z.1).2.1.pool j).1 = j
      rw [hp]
      exact hz.1 j
    · change c ∉ (deliverT P x z.1).2.1.used at hc
      rwa [hu] at hc

/-! ## The lazy game has the law of `gameT` -/

/-- VCVio's `bind_uniform_fiber_observe` as an equality in distribution. -/
theorem fiber_observe_eqd {B T C : Type} [DecidableEq T] [Fintype B] [SampleableType B]
    (ψ : B → T) (k : T → B → ProbComp C) :
    (($ᵗ B) >>= fun b => sampleUniformPreimage ψ (ψ b) (preimage_apply_nonempty ψ b) >>= k (ψ b)) =ᵈ
      (($ᵗ B) >>= fun b => k (ψ b) b) := by
  let _ : MeasurableSpace C := ⊤
  exact evalDistEq_iff_evalDist_eq.mpr (bind_uniform_fiber_observe ψ k)


/-- **One chunk's key, drawn from the tags it gave.** From a state satisfying the invariant,
running the lazy game and then drawing the key of chunk `c` from what it kept gives the same law
as drawing the key first and running `gameT`. -/
theorem chunk_lazy (hT : Tagged P S) (c : Fin N) {α : Type}
    (A : OracleComp (Spec N Msg Obj Out) α) (z : CSt p R Obj Acc Kp N) (hz : InvC S c z) :
    ((simulateQ (gameC P S c) A).run z >>= fun y => fillC c y.2 >>= fun u => pure (y.1, u)) =ᵈ
      (fillC c z >>= fun u => (simulateQ (gameT P) A).run u) := by
  have step : ∀ (q : (Spec N Msg Obj Out).Domain) (z : CSt p R Obj Acc Kp N), InvC S c z →
      ((gameC P S c q).run z >>= fun y => fillC c y.2 >>= fun u => pure (y.1, u)) =ᵈ
        (fillC c z >>= fun u => (gameT P q).run u) := by
    intro q z hz
    obtain ⟨⟨s, l⟩, o⟩ := z
    rcases q with q | q | q
    · simp only [QueryImpl.add_apply_inl, QueryImpl.liftTarget_apply_run, map_eq_bind_pure_comp,
        bind_assoc, pure_bind, Function.comp_def, fillC]
      exact OracleComp.EvalDistEq.bind_bind_swap _ _ _
    · by_cases h : q.1 = c ∧ q.1 ∉ s.used
      · have ho : o = none := hz.2 (h.1 ▸ h.2)
        subst ho
        have hn : S.num (s.pool q.1).1 = c := (hz.1 q.1).trans h.1
        have hL : ((gameC P S c (Sum.inr (Sum.inl q) : (Spec N Msg Obj Out).Domain)).run
              ((s, l), none) >>= fun y => fillC c y.2 >>= fun u => pure (y.1, u)) =
            (($ᵗ (RawChunk p)) >>= fun b =>
              sampleUniformPreimage (psi (Apoly S s q)) (psi (Apoly S s q) b)
                (preimage_apply_nonempty _ b) >>=
              (fun τ K => (pure (Gc S c q s l τ K) :
                ProbComp (Option Obj × TSt R Obj Acc (KeyC p Kp N) N))) (psi (Apoly S s q) b)) := by
          simp only [QueryImpl.add_apply_inr, QueryImpl.add_apply_inl, rnd_run, prodC,
            ite_eq_left h, fillC, drawC, bind_assoc, pure_bind]
          congr 1
          funext x
          congr 1
          funext K
          rw [Gc_setC]
        have hR : (fillC c ((s, l), none) >>= fun u =>
              (gameT P (Sum.inr (Sum.inl q) : (Spec N Msg Obj Out).Domain)).run u) =
            (($ᵗ (RawChunk p)) >>= fun b =>
              (fun τ K => (pure (Gc S c q s l τ K) :
                ProbComp (Option Obj × TSt R Obj Acc (KeyC p Kp N) N)))
                (psi (Apoly S s q) b) b) := by
          simp only [fillC, drawC, bind_assoc, pure_bind, QueryImpl.add_apply_inr,
            QueryImpl.add_apply_inl, det_run, produceT_setC_c P S hT c q s l _ h.2 hn]
        rw [hL, hR]
        exact fiber_observe_eqd (psi (Apoly S s q))
          fun τ K => (pure (Gc S c q s l τ K) : ProbComp _)
      · have hor : q.1 ∈ s.used ∨ S.num (s.pool q.1).1 ≠ c := by
          by_cases hu : q.1 ∈ s.used
          · exact Or.inl hu
          · exact Or.inr fun hc => h ⟨(hz.1 q.1).symm.trans hc, hu⟩
        simp only [QueryImpl.add_apply_inr, QueryImpl.add_apply_inl, rnd_run, det_run, fillC,
          prodC, ite_eq_right h, bind_assoc, pure_bind]
        refine EvalDistEq.bind_right _ fun K => ?_
        rw [produceT_setC P S hT c q s l K hor]
    · simp only [QueryImpl.add_apply_inr, det_run, fillC, deliverC, bind_assoc, pure_bind]
      refine EvalDistEq.bind_right _ fun K => ?_
      rw [deliverT_setC]
  refine evalDistEq_iff_evalDist_eq.mpr ?_
  exact OracleComp.simulateQ_intertwine_of_invariant (gameC P S c) (gameT P) (fillC c)
    (InvC S c) (gameC_inv P S c) step A z hz

end MaxwellsDemon.Hops
