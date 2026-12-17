/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.Games

/-!
# Maxwell's Demon: messages chosen adaptively

`Games.lean` lets the attacker choose every message at once after seeing the keys. Here it chooses
the two messages for each block after seeing every earlier block, as an attacker who watches the
traffic and decides as it goes.

The attacker (`AdaptiveAttacker`) starts from `A` and the keys, then for each block in turn picks
two messages, sees the block carrying `m_β`, and updates its state; at the end it outputs a bit.

The two stages are unchanged: they hold for any `adv`, and the adaptive attacker run over all the
blocks is one such `adv`. Only the last step needs a new argument (`run_uniform`): when every block
is uniform, each block the attacker sees is a uniform block shifted by a message chosen before it
was drawn, so it is again uniform, whatever `β` is. This is proved by induction over the blocks.

* `run_uniform`: with uniform blocks the run has the law of `runU`, which does not mention `β`.
* `main_bound_adaptive`: the same bound as `main_bound`, for the adaptive attacker.
-/

open OracleComp Matrix MeasureTheory

namespace MaxwellsDemon

variable (q : ℕ) [NeZero q] (n ℓ η C K : ℕ) (κ : Fin K → Fin C)

/-- An attacker that picks each block's two messages after seeing the earlier blocks. -/
structure AdaptiveAttacker (σ : Type) where
  start : Matrix (Fin n) (Fin n) (ZMod q) × (Fin C → Matrix (Fin ℓ) (Fin n) (ZMod q)) →
    ProbComp σ
  msgs : σ → ProbComp (σ × (Fin ℓ → ZMod q) × (Fin ℓ → ZMod q))
  see : σ → Blk q n ℓ → ProbComp σ
  finish : σ → ProbComp Bool

/-- Add a message to the `v` part of one block. -/
def add1 (b : Blk q n ℓ) (m : Fin ℓ → ZMod q) : Blk q n ℓ := (b.1, b.2 + m)

/-- The message of world `β`. -/
def pick1 {σ : Type} (β : Bool) (x : σ × (Fin ℓ → ZMod q) × (Fin ℓ → ZMod q)) : Fin ℓ → ZMod q :=
  if β then x.2.2 else x.2.1

variable {σ : Type} (att : AdaptiveAttacker q n ℓ C σ)

/-- Run the attacker over the blocks, in world `β`. -/
def runL (β : Bool) : σ → List (Blk q n ℓ) → ProbComp σ
  | st, [] => pure st
  | st, b :: bs => do
      let x ← att.msgs st
      let st' ← att.see x.1 (add1 q n ℓ b (pick1 q ℓ β x))
      runL β st' bs

/-- Run the attacker over `k` fresh uniform blocks, no message involved. -/
def runU : σ → ℕ → ProbComp σ
  | st, 0 => pure st
  | st, k + 1 => do
      let x ← att.msgs st
      let b ← ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ))
      let st' ← att.see x.1 b
      runU st' k

/-- **The adaptive game**, in world `β`. -/
def gameA (β : Bool) : ProbComp Bool := do
  let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
  let R ← table C ℓ (realRow q n η A)
  let w ← Fin.mOfFn K (fun _ => noise q n ℓ η)
  let st ← att.start (A, keysOf q n ℓ C R)
  let st' ← runL q n ℓ C att β st (List.ofFn (blocks q n ℓ C K κ A (keysOf q n ℓ C R) w))
  att.finish st'

/-- Everything after the keys, for given `A` and keys. -/
def contKA (β : Bool) (A : Matrix (Fin n) (Fin n) (ZMod q))
    (Bs : Fin C → Matrix (Fin ℓ) (Fin n) (ZMod q)) : ProbComp Bool := do
  let w ← Fin.mOfFn K (fun _ => noise q n ℓ η)
  let st ← att.start (A, Bs)
  let st' ← runL q n ℓ C att β st (List.ofFn (blocks q n ℓ C K κ A Bs w))
  att.finish st'

/-- The adaptive attacker as stage 1's `adv`. -/
def cont1A (β : Bool) (v : RowsView q n C ℓ) : ProbComp Bool :=
  contKA q n ℓ η C K κ att β v.1 (keysOf q n ℓ C v.2)

/-- The adaptive attacker as stage 2's `adv`. -/
def cont2A (β : Bool) (v : BlocksView q n ℓ C K) : ProbComp Bool := do
  let st ← att.start (v.1, v.2.1)
  let st' ← runL q n ℓ C att β st (List.ofFn v.2.2)
  att.finish st'

/-- A uniform block shifted by a fixed message is uniform. -/
theorem add1_uniform {γ : Type} (m : Fin ℓ → ZMod q) (G : Blk q n ℓ → ProbComp γ) :
    (($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ)) >>= fun a => G (add1 q n ℓ a m)) =ᵈ
      (($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ)) >>= G) := by
  have hbij : Function.Bijective (fun b : Blk q n ℓ => add1 q n ℓ b m) := by
    refine ⟨fun x y hxy => ?_, fun y => ⟨(y.1, y.2 - m), by simp [add1]⟩⟩
    simp only [add1, Prod.mk.injEq] at hxy
    exact Prod.ext hxy.1 (add_right_cancel hxy.2)
  refine EvalDistEq.trans ?_
    (EvalDistEq.bind_left (SampleableType.map_uniformSample_evalDistEq_of_bijective hbij) G)
  simp only [map_eq_bind_pure_comp, bind_assoc, pure_bind, Function.comp_def]
  exact EvalDistEq.refl _

/-- **With uniform blocks, the run does not depend on `β`.** Each block is drawn independently of
the message chosen for it, so the block the attacker sees is uniform. -/
theorem run_uniform (β : Bool) :
    ∀ (k : ℕ) (st : σ) (F : σ → ProbComp Bool),
      (Fin.mOfFn k (fun _ => ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ))) >>= fun u =>
          runL q n ℓ C att β st (List.ofFn u) >>= F) =ᵈ
        (runU q n ℓ C att st k >>= F)
  | 0, st, F => by
      simp only [Fin.mOfFn, pure_bind, List.ofFn_zero, runL, runU]
      exact EvalDistEq.refl _
  | k + 1, st, F => by
      simp only [Fin.mOfFn, bind_assoc, pure_bind, List.ofFn_succ, Fin.cons_zero, Fin.cons_succ,
        runL, runU]
      -- bring the message choice in front of the blocks: a; rest; x  →  a; x; rest  →  x; a; rest
      refine (EvalDistEq.bind_right _ fun a =>
        EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
      refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
      refine EvalDistEq.bind_right _ fun x => ?_
      -- the attacker sees block 0 before the later blocks are drawn: a; rest; st₁  →  a; st₁; rest
      refine (EvalDistEq.bind_right _ fun a =>
        EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
      -- the later blocks, by induction
      refine (EvalDistEq.bind_right _ fun a => EvalDistEq.bind_right _ fun st₁ =>
        run_uniform β k st₁ F).trans ?_
      -- block 0 is a uniform block shifted by the message chosen before it
      exact add1_uniform q n ℓ (pick1 q ℓ β x) (fun b => att.see x.1 b >>= fun st₁ =>
        runU q n ℓ C att st₁ k >>= F)

/-- The adaptive game is stage 1's first hybrid followed by the attacker. -/
theorem gameA_eq_hyb (β : Bool) :
    gameA q n ℓ η C K κ att β =ᵈ (hyb q n η C ℓ 0 >>= cont1A q n ℓ η C K κ att β) := by
  simp only [gameA, hyb, cont1A, contKA, bind_assoc, pure_bind, select_zero]
  refine EvalDistEq.bind_right _ fun A => EvalDistEq.bind_right _ fun R => ?_
  exact (EvalDistEq.bind_const _ _).symm

/-- Stage 1 ends where stage 2 starts, for the adaptive attacker. -/
theorem midA_eq (β : Bool) :
    (hyb q n η C ℓ (C * ℓ) >>= cont1A q n ℓ η C K κ att β) =ᵈ
      (hyb2 q n ℓ η C K κ 0 >>= cont2A q n ℓ C K att β) := by
  have h1 : (hyb q n η C ℓ (C * ℓ) >>= cont1A q n ℓ η C K κ att β) =ᵈ
      (do
        let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
        let U ← table C ℓ ($ᵗ (Fin n → ZMod q) : ProbComp (Fin n → ZMod q))
        contKA q n ℓ η C K κ att β A (keysOf q n ℓ C U)) := by
    simp only [hyb, cont1A, bind_assoc, pure_bind, select_all]
    refine EvalDistEq.bind_right _ fun A => ?_
    exact EvalDistEq.bind_const _ _
  have h2 : (hyb2 q n ℓ η C K κ 0 >>= cont2A q n ℓ C K att β) =ᵈ
      (do
        let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
        let Bs ← Fin.mOfFn C (fun _ => keySamp q n ℓ)
        contKA q n ℓ η C K κ att β A Bs) := by
    simp only [hyb2, cont2A, contKA, bind_assoc, pure_bind, selectB_zero]
    refine EvalDistEq.bind_right _ fun A => EvalDistEq.bind_right _ fun Bs =>
      EvalDistEq.bind_right _ fun w => ?_
    exact EvalDistEq.bind_const _ _
  refine h1.trans ?_
  refine EvalDistEq.trans ?_ h2.symm
  refine EvalDistEq.bind_right _ fun A => ?_
  exact keys_bind q n ℓ C (contKA q n ℓ η C K κ att β A)

/-- **The last hybrid, adaptive.** With every block uniform, the run does not depend on `β`. -/
theorem lastA_hybrid (β : Bool) :
    (hyb2 q n ℓ η C K κ K >>= cont2A q n ℓ C K att β) =ᵈ
      (hyb2 q n ℓ η C K κ K >>= fun v => do
        let st ← att.start (v.1, v.2.1)
        let st' ← runU q n ℓ C att st K
        att.finish st') := by
  simp only [hyb2, cont2A, bind_assoc, pure_bind, selectB_all]
  refine EvalDistEq.bind_right _ fun A => EvalDistEq.bind_right _ fun Bs =>
    EvalDistEq.bind_right _ fun w => ?_
  refine EvalDistEq.trans ?_ (EvalDistEq.bind_const _ _).symm
  refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
  refine EvalDistEq.bind_right _ fun st => ?_
  exact run_uniform q n ℓ C att β K st att.finish

/-- **Main bound, adaptive.** An attacker that chooses each block's messages after seeing the
earlier blocks gains at most the summed LWE advantages of the reductions of both stages, in both
worlds. -/
theorem main_bound_adaptive :
    (𝒟[gameA q n ℓ η C K κ att false]).boolDist 𝒟[gameA q n ℓ η C K κ att true] ≤
      ((∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1A q n ℓ η C K κ att false))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2A q n ℓ C K att false))) +
      ((∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1A q n ℓ η C K κ att true))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2A q n ℓ C K att true))) := by
  have side : ∀ β : Bool,
      (𝒟[gameA q n ℓ η C K κ att β]).boolDist
          𝒟[hyb2 q n ℓ η C K κ K >>= cont2A q n ℓ C K att β] ≤
        (∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1A q n ℓ η C K κ att β))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2A q n ℓ C K att β)) := by
    intro β
    rw [(gameA_eq_hyb q n ℓ η C K κ att β).evalDist_eq]
    refine (Measure.boolDist_triangle _
      𝒟[hyb q n η C ℓ (C * ℓ) >>= cont1A q n ℓ η C K κ att β] _).trans ?_
    refine add_le_add (stage1 q n η C ℓ _) ?_
    rw [(midA_eq q n ℓ η C K κ att β).evalDist_eq]
    exact stage2 q n ℓ η C K κ _
  have last : 𝒟[hyb2 q n ℓ η C K κ K >>= cont2A q n ℓ C K att false] =
      𝒟[hyb2 q n ℓ η C K κ K >>= cont2A q n ℓ C K att true] := by
    rw [(lastA_hybrid q n ℓ η C K κ att false).evalDist_eq,
      (lastA_hybrid q n ℓ η C K κ att true).evalDist_eq]
  refine (Measure.boolDist_triangle _
    𝒟[hyb2 q n ℓ η C K κ K >>= cont2A q n ℓ C K att false] _).trans ?_
  refine add_le_add (side false) ?_
  rw [last, Measure.boolDist_comm]
  exact side true

end MaxwellsDemon
