/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.Hops
import VCVio.OracleComp.SimSemantics.StateT.Measure

/-!
# Maxwell's Demon: in G1 the tag check of a try is never seen

In `G1 = game P false false` every object that is not genuine is rejected, whether or not its
tag is right: the answer and the accounting are the same in both branches, and only the ghost
flag `forged` records the tag check. So G1 can be run without the check: the game `gameT` lists
the tries instead, and checks them all at the end.

* `deliverT_proj`, `produceT_proj`: one query of `gameT`, seen through `projT`, is one query of G1.
* `g1_tries`: the run of `gameT`, its state projected by `projT`, has the law of the run of G1.
* `forged_tries`: `Pr_G1[forged] = Pr[some listed try passes the tag check]`.

This is step 2 of the forgery link (PROOF.md section 10). Because the tries are listed without
consulting the key, the attacker's view in `gameT` uses the key only through the honest objects;
step 3 bounds the chance that a listed try passes, chunk by chunk, with `Forge.lean`.
-/

open OracleSpec OracleComp

noncomputable section

namespace MaxwellsDemon.Hops

variable {R Msg Obj Acc Key Out : Type} {N : ℕ} (P : Params R Msg Obj Acc Key Out)

/-- The state of `gameT`: the state of the hops, and the tries so far. -/
abbrev TSt (R Obj Acc Key : Type) (N : ℕ) := St R Obj Acc Key N × List Obj

/-- The ghost flag `forged` of G1 is "some listed try passes the tag check". -/
def projT (s : TSt R Obj Acc Key N) : St R Obj Acc Key N :=
  { s.1 with forged := s.2.any (P.verify s.1.key) }

/-- `produce`, carrying the list of tries along. -/
def produceT (jm : Fin N × Msg) (s : TSt R Obj Acc Key N) : Option Obj × TSt R Obj Acc Key N :=
  ((produce P jm s.1).1, ((produce P jm s.1).2, s.2))

open Classical in
/-- `deliver` of G1 without the tag check: an object that is not genuine is rejected and listed. -/
def deliverT (x : Obj) (s : TSt R Obj Acc Key N) : Outcome Out × TSt R Obj Acc Key N :=
  if P.gate s.1.acc x then (.refused, s)
  else if (x, true) ∈ s.1.made then
    (.failure, ({ s.1 with acc := P.retire s.1.acc x, failed := true }, s.2))
  else if (x, false) ∈ s.1.made then
    (.delivered (P.read x), ({ s.1 with acc := P.retire s.1.acc x }, s.2))
  else (.rejected, ({ s.1 with acc := P.count s.1.acc x }, x :: s.2))

/-- The game with listed tries. -/
abbrev gameT : QueryImpl (Spec N Msg Obj Out) (StateT (TSt R Obj Acc Key N) ProbComp) :=
  coins (TSt R Obj Acc Key N) +
    (det (spec := ((Fin N × Msg) →ₒ Option Obj)) (σ := TSt R Obj Acc Key N)
        (fun m (s : TSt R Obj Acc Key N) => produceT P m s) +
      det (spec := (Obj →ₒ Outcome Out)) (σ := TSt R Obj Acc Key N)
        (fun x (s : TSt R Obj Acc Key N) => deliverT P x s))

/-- One `produce`, seen through `projT`. -/
theorem produceT_proj (jm : Fin N × Msg) (s : TSt R Obj Acc Key N) :
    ((produceT P jm s).1, projT P (produceT P jm s).2) = produce P jm (projT P s) := by
  obtain ⟨s, l⟩ := s
  by_cases h : jm.1 ∈ s.used <;> simp [produceT, produce, projT, h]

/-- One `deliver`, seen through `projT`: the listed try `x` passes the check exactly when G1
raises `forged`. -/
theorem deliverT_proj (x : Obj) (s : TSt R Obj Acc Key N) :
    ((deliverT P x s).1, projT P (deliverT P x s).2) = deliver P false false x (projT P s) := by
  obtain ⟨s, l⟩ := s
  simp only [deliverT, deliver, projT]
  by_cases hv : P.verify s.key x = true <;> split_ifs <;> simp_all

/-- **G1 is `gameT` seen through `projT`.** -/
theorem g1_tries {α : Type} (A : OracleComp (Spec N Msg Obj Out) α) (s : TSt R Obj Acc Key N) :
    ((fun z => (z.1, projT P z.2)) <$> (simulateQ (gameT P) A).run s) =ᵈ
      (simulateQ (game P false false) A).run (projT P s) := by
  have step : ∀ (q : (Spec N Msg Obj Out).Domain) (s : TSt R Obj Acc Key N), True →
      ((gameT P q).run s >>=
          fun z => (pure (projT P z.2) : ProbComp (St R Obj Acc Key N)) >>=
            fun t => pure (z.1, t)) =ᵈ
        ((pure (projT P s) : ProbComp (St R Obj Acc Key N)) >>=
          fun t => (game P false false q).run t) := by
    intro q s _
    simp only [pure_bind]
    rcases q with q | q | q
    · simp only [QueryImpl.add_apply_inl, QueryImpl.liftTarget_apply_run, map_eq_bind_pure_comp,
        bind_assoc, pure_bind, Function.comp_def]
      exact EvalDistEq.refl _
    · simp only [QueryImpl.add_apply_inr, QueryImpl.add_apply_inl, det_run, pure_bind]
      exact (produceT_proj P q s) ▸ EvalDistEq.refl _
    · simp only [QueryImpl.add_apply_inr, det_run, pure_bind]
      exact (deliverT_proj P q s) ▸ EvalDistEq.refl _
  have h := OracleComp.simulateQ_intertwine_of_invariant (gameT P) (game P false false)
    (fun s => (pure (projT P s) : ProbComp (St R Obj Acc Key N))) (fun _ => True)
    (fun _ _ _ _ _ => trivial) step A s trivial
  refine evalDistEq_iff_evalDist_eq.mpr ?_
  simpa only [pure_bind, map_eq_bind_pure_comp, Function.comp_def] using h

/-- **A forgery in G1 is a listed try that passes the tag check.** From a start with the flag
down, `Pr_G1[forged]` is the probability that some try of `gameT` passes. -/
theorem forged_tries {α : Type} (A : OracleComp (Spec N Msg Obj Out) α)
    (s : St R Obj Acc Key N) (hs : s.forged = false) :
    Pr{let y ← (simulateQ (game P false false) A).run s}[y.2.forged = true] =
      Pr{let y ← (simulateQ (gameT P) A).run (s, [])}[y.2.2.any (P.verify y.2.1.key) = true] := by
  have hp : projT P (s, []) = s := by
    cases s
    simp_all [projT]
  have h := g1_tries P A (s, [])
  rw [hp] at h
  rw [← h.prEvent_eq, prEvent_map]
  rfl

end MaxwellsDemon.Hops
