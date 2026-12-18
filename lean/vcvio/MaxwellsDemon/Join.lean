/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.Hops
import VCVio.OracleComp.SimSemantics.StateT.Measure
import VCVio.OracleComp.EvalDist.PiSampling

/-!
# Maxwell's Demon: joining the hops to the lattice game, part 1

G2 (`game (statusOnly P) false true`) keeps more state than the attacker can ever see: the two
ghost flags, the failure flags of the pool, and the randomness of conversation numbers already
used. This file shows that the attacker's view of G2 is that of a slimmer game, `gameP`, whose
state is only the key, the unused randomness (`none` once used), the honest objects made so far
and the rejection count.

* `g2_proj`: for every attacker and every start, the run of G2, with its state projected by
  `proj`, has the law of the run of `gameP` from the projected start.
* `slim_lazy`: the slim game with the randomness drawn in advance gives the attacker's output the
  law of the lazy game `gameL`, which draws the randomness of a number when the number is used.
* `lazy_hide`: if every honest object, made from fresh randomness, has one law whichever message
  it carries, the lazy game gives one law for both messages.

The proof checks one query at a time (`produce_proj`, `deliver_proj`) and lifts this to whole runs
with VCVio's `simulateQ_intertwine_of_invariant`.
-/

open OracleSpec OracleComp

noncomputable section

namespace MaxwellsDemon.Hops

variable {R Msg Obj Acc Key Out : Type} {N : ℕ} (P : Params R Msg Obj Acc Key Out)

/-- The state of G2 as far as the attacker's view depends on it. -/
structure PSt (R Obj Acc Key : Type) (N : ℕ) where
  key : Key
  /-- The randomness of each conversation number, `none` once the number is used. -/
  pool : Fin N → Option R
  /-- The honest objects made so far. -/
  objs : List Obj
  acc : Acc

/-- Forget the ghost flags and the failure flags, and erase used randomness. -/
def proj (s : St R Obj Acc Key N) : PSt R Obj Acc Key N :=
  { key := s.key, pool := fun j => if j ∈ s.used then none else some (s.pool j).1,
    objs := s.made.map Prod.fst, acc := s.acc }

/-- `produce` on the slim state. -/
def produceP (jm : Fin N × Msg) (t : PSt R Obj Acc Key N) : Option Obj × PSt R Obj Acc Key N :=
  match t.pool jm.1 with
  | none => (none, t)
  | some r => (some (P.enc t.key r jm.2),
      { t with pool := Function.update t.pool jm.1 none, objs := P.enc t.key r jm.2 :: t.objs })

open Classical in
/-- `deliver` of G2, showing the status only, on the slim state. -/
def deliverP (x : Obj) (t : PSt R Obj Acc Key N) : Outcome Unit × PSt R Obj Acc Key N :=
  if P.gate t.acc x then (.refused, t)
  else if x ∈ t.objs then (.delivered (), { t with acc := P.retire t.acc x })
  else (.rejected, { t with acc := P.count t.acc x })

/-- The slim game. -/
abbrev gameP : QueryImpl (Spec N Msg Obj Unit) (StateT (PSt R Obj Acc Key N) ProbComp) :=
  coins (PSt R Obj Acc Key N) +
    (det (spec := ((Fin N × Msg) →ₒ Option Obj)) (σ := PSt R Obj Acc Key N)
        (fun m (t : PSt R Obj Acc Key N) => produceP P m t) +
      det (spec := (Obj →ₒ Outcome Unit)) (σ := PSt R Obj Acc Key N)
        (fun x (t : PSt R Obj Acc Key N) => deliverP P x t))

theorem mem_objs (x : Obj) (l : List (Obj × Bool)) :
    x ∈ l.map Prod.fst ↔ (x, true) ∈ l ∨ (x, false) ∈ l := by
  simp only [List.mem_map]
  constructor
  · rintro ⟨⟨y, b⟩, hy, rfl⟩
    cases b
    · exact Or.inr hy
    · exact Or.inl hy
  · rintro (h | h)
    · exact ⟨_, h, rfl⟩
    · exact ⟨_, h, rfl⟩

/-- One `produce`, seen through `proj`. -/
theorem produce_proj (jm : Fin N × Msg) (s : St R Obj Acc Key N) :
    ((produce (statusOnly P) jm s).1, proj (produce (statusOnly P) jm s).2) =
      produceP P jm (proj s) := by
  by_cases h : jm.1 ∈ s.used
  · have hp : (proj s).pool jm.1 = none := by simp [proj, h]
    simp [produceP, hp, produce, h]
  · have hp : (proj s).pool jm.1 = some (s.pool jm.1).1 := by simp [proj, h]
    simp only [produceP, hp, produce, h, ↓reduceIte]
    refine Prod.ext rfl ?_
    simp only [proj, List.map_cons, statusOnly]
    congr 1
    funext j
    by_cases hj : j = jm.1
    · subst hj
      simp
    · simp [hj]

/-- One `deliver` of G2, seen through `proj`. -/
theorem deliver_proj (x : Obj) (s : St R Obj Acc Key N) :
    ((deliver (statusOnly P) false true x s).1, proj (deliver (statusOnly P) false true x s).2) =
      deliverP P x (proj s) := by
  have ho : x ∈ (proj s).objs ↔ (x, true) ∈ s.made ∨ (x, false) ∈ s.made := mem_objs x s.made
  simp only [deliver, deliverP]
  split_ifs <;> simp_all [proj, statusOnly]

/-- **The attacker's view of G2 is that of the slim game.** -/
theorem g2_proj {α : Type} (A : OracleComp (Spec N Msg Obj Unit) α)
    (s : St R Obj Acc Key N) :
    ((fun z => (z.1, proj z.2)) <$> (simulateQ (game (statusOnly P) false true) A).run s) =ᵈ
      (simulateQ (gameP P) A).run (proj s) := by
  have step : ∀ (q : (Spec N Msg Obj Unit).Domain) (s : St R Obj Acc Key N), True →
      ((game (statusOnly P) false true q).run s >>=
          fun z => (pure (proj z.2) : ProbComp (PSt R Obj Acc Key N)) >>=
            fun t => pure (z.1, t)) =ᵈ
        ((pure (proj s) : ProbComp (PSt R Obj Acc Key N)) >>= fun t => (gameP P q).run t) := by
    intro q s _
    simp only [pure_bind]
    rcases q with q | q | q
    · simp only [QueryImpl.add_apply_inl, QueryImpl.liftTarget_apply_run, map_eq_bind_pure_comp,
        bind_assoc, pure_bind, Function.comp_def]
      exact EvalDistEq.refl _
    · simp only [QueryImpl.add_apply_inr, QueryImpl.add_apply_inl, det_run, pure_bind]
      exact (produce_proj P q s) ▸ EvalDistEq.refl _
    · simp only [QueryImpl.add_apply_inr, det_run, pure_bind]
      exact (deliver_proj P q s) ▸ EvalDistEq.refl _
  have h := OracleComp.simulateQ_intertwine_of_invariant (game (statusOnly P) false true)
    (gameP P) (fun s => (pure (proj s) : ProbComp (PSt R Obj Acc Key N))) (fun _ => True)
    (fun _ _ _ _ _ => trivial) step A s trivial
  refine evalDistEq_iff_evalDist_eq.mpr ?_
  simpa only [pure_bind, map_eq_bind_pure_comp, Function.comp_def] using h

/-! ## Randomness drawn when it is used -/

/-- The state of the lazy game: no pool; the used conversation numbers are listed. -/
structure LSt (Obj Acc Key : Type) (N : ℕ) where
  key : Key
  used : List (Fin N)
  objs : List Obj
  acc : Acc

/-- The handler that answers query `t` in state `s` by running `g t s`. -/
def rnd {ι σ : Type} {spec : OracleSpec ι}
    (g : (t : spec.Domain) → σ → ProbComp (spec.Range t × σ)) :
    QueryImpl spec (StateT σ ProbComp) where
  toFun t := StateT.mk (g t)

theorem rnd_run {ι σ : Type} {spec : OracleSpec ι}
    (g : (t : spec.Domain) → σ → ProbComp (spec.Range t × σ)) (t : spec.Domain) (s : σ) :
    (rnd g t).run s = g t s := rfl

/-- `produce` drawing the randomness of a conversation number when the number is first used. -/
def prodL (D : Fin N → ProbComp R) (jm : Fin N × Msg) (t : LSt Obj Acc Key N) :
    ProbComp (Option Obj × LSt Obj Acc Key N) :=
  if jm.1 ∈ t.used then pure (none, t)
  else D jm.1 >>= fun r => pure (some (P.enc t.key r jm.2),
    { t with used := jm.1 :: t.used, objs := P.enc t.key r jm.2 :: t.objs })

open Classical in
/-- `deliver` of G2, showing the status only, on the lazy state. -/
def deliverL (x : Obj) (t : LSt Obj Acc Key N) : Outcome Unit × LSt Obj Acc Key N :=
  if P.gate t.acc x then (.refused, t)
  else if x ∈ t.objs then (.delivered (), { t with acc := P.retire t.acc x })
  else (.rejected, { t with acc := P.count t.acc x })

/-- The lazy game. -/
abbrev gameL (D : Fin N → ProbComp R) :
    QueryImpl (Spec N Msg Obj Unit) (StateT (LSt Obj Acc Key N) ProbComp) :=
  coins (LSt Obj Acc Key N) +
    (rnd (spec := ((Fin N × Msg) →ₒ Option Obj)) (σ := LSt Obj Acc Key N)
        (fun m (t : LSt Obj Acc Key N) => prodL P D m t) +
      det (spec := (Obj →ₒ Outcome Unit)) (σ := LSt Obj Acc Key N)
        (fun x (t : LSt Obj Acc Key N) => deliverL P x t))

/-- The slim state with the randomness `p` for the numbers not yet used. -/
def mk (t : LSt Obj Acc Key N) (p : Fin N → R) : PSt R Obj Acc Key N :=
  { key := t.key, pool := fun j => if j ∈ t.used then none else some (p j), objs := t.objs,
    acc := t.acc }

/-- Draw the randomness of every number not yet used. -/
def fill (D : Fin N → ProbComp R) (t : LSt Obj Acc Key N) : ProbComp (PSt R Obj Acc Key N) :=
  Fin.mOfFn N D >>= fun p => pure (mk t p)

theorem mk_update (t : LSt Obj Acc Key N) (p : Fin N → R) (j : Fin N) (r : R)
    (h : j ∈ t.used) : mk t (Function.update p j r) = mk t p := by
  simp only [mk]
  congr 1
  funext i
  by_cases hi : i = j
  · subst hi
    simp [h]
  · simp [hi]

theorem produce_mk (jm : Fin N × Msg) (t : LSt Obj Acc Key N) (h : jm.1 ∉ t.used)
    (p : Fin N → R) :
    produceP P jm (mk t p) = (some (P.enc t.key (p jm.1) jm.2),
      mk { t with used := jm.1 :: t.used, objs := P.enc t.key (p jm.1) jm.2 :: t.objs } p) := by
  have hp : (mk t p).pool jm.1 = some (p jm.1) := by simp [mk, h]
  simp only [produceP, hp]
  refine Prod.ext rfl ?_
  simp only [mk]
  congr 1
  funext i
  by_cases hi : i = jm.1
  · subst hi
    simp
  · simp [hi]

theorem produce_mk_used (jm : Fin N × Msg) (t : LSt Obj Acc Key N) (h : jm.1 ∈ t.used)
    (p : Fin N → R) : produceP P jm (mk t p) = (none, mk t p) := by
  have hp : (mk t p).pool jm.1 = none := by simp [mk, h]
  simp [produceP, hp]

theorem deliver_mk (x : Obj) (t : LSt Obj Acc Key N) (p : Fin N → R) :
    deliverP P x (mk t p) = ((deliverL P x t).1, mk (deliverL P x t).2 p) := by
  unfold deliverP deliverL
  by_cases h1 : P.gate t.acc x <;> by_cases h2 : x ∈ t.objs <;> simp [h1, h2, mk]

/-- **Drawing the randomness in advance or when it is used gives the same view.** From any lazy
state, filling the unused randomness with independent draws and running the slim game gives the
attacker's output the law of the lazy game. -/
theorem slim_lazy (D : Fin N → ProbComp R) {α : Type} (A : OracleComp (Spec N Msg Obj Unit) α)
    (t : LSt Obj Acc Key N) :
    (Prod.fst <$> (fill D t >>= fun u => (simulateQ (gameP P) A).run u)) =ᵈ
      (Prod.fst <$> (simulateQ (gameL P D) A).run t) := by
  have step : ∀ (q : (Spec N Msg Obj Unit).Domain) (t : LSt Obj Acc Key N), True →
      ((gameL P D q).run t >>= fun z => fill D z.2 >>= fun u => pure (z.1, u)) =ᵈ
        (fill D t >>= fun u => (gameP P q).run u) := by
    intro q t _
    rcases q with q | q | q
    · simp only [QueryImpl.add_apply_inl, QueryImpl.liftTarget_apply_run, map_eq_bind_pure_comp,
        bind_assoc, pure_bind, Function.comp_def, fill]
      exact OracleComp.EvalDistEq.bind_bind_swap _ _ _
    · simp only [QueryImpl.add_apply_inr, QueryImpl.add_apply_inl, rnd_run, prodL, det_run, fill,
        bind_assoc, pure_bind]
      by_cases h : q.1 ∈ t.used
      · simp only [h, ↓reduceIte, pure_bind]
        refine EvalDistEq.bind_right _ fun p => ?_
        exact (produce_mk_used P q t h p) ▸ EvalDistEq.refl _
      · simp only [h, ↓reduceIte, bind_assoc, pure_bind, produce_mk P q t h]
        have hmk : ∀ (o : Obj) (p : Fin N → R) (r : R),
            mk { t with used := q.1 :: t.used, objs := o :: t.objs } (Function.update p q.1 r) =
              mk { t with used := q.1 :: t.used, objs := o :: t.objs } p :=
          fun o p r => mk_update _ _ _ _ (by simp)
        -- draw number `q.1` afresh; the state no longer holds it
        refine EvalDistEq.trans ?_ (EvalDistEq.bind_left (Fin.mOfFn_resample D q.1) _)
        simp only [bind_assoc, pure_bind, Function.update_self, hmk]
        exact OracleComp.EvalDistEq.bind_bind_swap _ _ _
    · simp only [QueryImpl.add_apply_inr, det_run, fill, bind_assoc, pure_bind]
      refine EvalDistEq.bind_right _ fun p => ?_
      exact (deliver_mk P q t p) ▸ EvalDistEq.refl _
  have h := OracleComp.simulateQ_intertwine_of_invariant (gameL P D) (gameP P) (fill D)
    (fun _ => True) (fun _ _ _ _ _ => trivial) step A t trivial
  have hE := EvalDistEq.map_congr Prod.fst (evalDistEq_iff_evalDist_eq.mpr h)
  refine hE.symm.trans ?_
  simp only [map_eq_bind_pure_comp, bind_assoc, pure_bind, Function.comp_def]
  exact EvalDistEq.bind_right _ fun z => EvalDistEq.bind_const _ _

/-! ## Messages that each honest object hides -/

/-- **If each honest object hides its message, the lazy game hides it.** Two parameter sets that
differ only in how honest objects are made, where for every key, number and message the object
has one law under both, give the attacker's output one law. -/
theorem lazy_hide {Out' : Type} (P' : Params R Msg Obj Acc Key Out') (D : Fin N → ProbComp R)
    (hg : P.gate = P'.gate) (hc : P.count = P'.count) (hr : P.retire = P'.retire)
    (hide : ∀ (k : Key) (j : Fin N) (m : Msg),
      (D j >>= fun r => pure (P.enc k r m)) =ᵈ (D j >>= fun r => pure (P'.enc k r m)))
    {α : Type} (A : OracleComp (Spec N Msg Obj Unit) α) (t : LSt Obj Acc Key N) :
    (simulateQ (gameL P D) A).run t =ᵈ (simulateQ (gameL P' D) A).run t := by
  have hd : ∀ x (t : LSt Obj Acc Key N), deliverL P x t = deliverL P' x t := by
    intro x t
    simp only [deliverL, hg, hc, hr]
  have step : ∀ (q : (Spec N Msg Obj Unit).Domain) (t : LSt Obj Acc Key N), True →
      ((gameL P D q).run t >>= fun z =>
          (pure z.2 : ProbComp (LSt Obj Acc Key N)) >>= fun u => pure (z.1, u)) =ᵈ
        ((pure t : ProbComp (LSt Obj Acc Key N)) >>= fun u => (gameL P' D q).run u) := by
    intro q t _
    simp only [pure_bind, Prod.mk.eta, bind_pure]
    rcases q with q | q | q
    · simp only [QueryImpl.add_apply_inl]
      exact EvalDistEq.refl _
    · simp only [QueryImpl.add_apply_inr, QueryImpl.add_apply_inl, rnd_run, prodL]
      by_cases h : q.1 ∈ t.used
      · simp only [h, ↓reduceIte]
        exact EvalDistEq.refl _
      · simp only [h, ↓reduceIte]
        have hh := EvalDistEq.map_congr
          (fun o => (some o, { t with used := q.1 :: t.used, objs := o :: t.objs }))
          (hide t.key q.1 q.2)
        simpa only [map_bind, map_pure] using hh
    · simp only [QueryImpl.add_apply_inr, det_run, hd]
      exact EvalDistEq.refl _
  have h := OracleComp.simulateQ_intertwine_of_invariant (gameL P D) (gameL P' D)
    (fun t => (pure t : ProbComp (LSt Obj Acc Key N))) (fun _ => True)
    (fun _ _ _ _ _ => trivial) step A t trivial
  refine evalDistEq_iff_evalDist_eq.mpr ?_
  simpa only [pure_bind, Prod.mk.eta, bind_pure] using h

end MaxwellsDemon.Hops
