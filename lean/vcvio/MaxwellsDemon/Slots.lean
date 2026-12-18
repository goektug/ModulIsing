/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.Adaptive

/-!
# Maxwell's Demon: keys chosen adaptively

`Adaptive.lean` lets the attacker choose each block's messages as it goes, but the key of each
block is fixed in advance by `κ`. Here the attacker also chooses, before each block, which block it
gets: it names a slot `k : Fin K`, and slot `k` belongs to key `κ k`. In the protocol a slot is a
pair (key `j`, position `b` in that key's envelope), numbered `k = 64 j + b`, so `κ k = k / 64`
(docs/G2_TO_LATTICE.md section 4). Naming a slot names the key. Each slot can be used once (A3); a
slot named again gets no block (`none`).

The hybrids keep their fixed order by slot, so stages 1 and 2 apply unchanged: the attacker run
over the slots it chooses is one `adv` of the whole table of blocks. Only the last step needs a new
argument (`runS_uniform`): when every block is uniform, the block in a slot not used before is
independent of everything the attacker has seen, because the run never reads a used slot again
(`runS_update`). So each block it sees is a uniform block shifted by a message chosen before it was
drawn, whatever `β` is.

* `runS_uniform`: with uniform blocks the run has the law of `runSU`, which does not mention `β`.
* `main_bound_slots`: the same bound as `main_bound_adaptive`, for an attacker that chooses keys,
  positions and messages as it goes.
-/

open OracleComp Matrix MeasureTheory

namespace MaxwellsDemon

variable (q : ℕ) [NeZero q] (n ℓ η C K : ℕ) (κ : Fin K → Fin C)

/-- An attacker that names, before each block, the slot it wants and two messages, after seeing
the earlier blocks. -/
structure SlotAttacker (σ : Type) where
  start : Matrix (Fin n) (Fin n) (ZMod q) × (Fin C → Matrix (Fin ℓ) (Fin n) (ZMod q)) →
    ProbComp σ
  msgs : σ → ProbComp (σ × Fin K × (Fin ℓ → ZMod q) × (Fin ℓ → ZMod q))
  see : σ → Option (Blk q n ℓ) → ProbComp σ
  finish : σ → ProbComp Bool

/-- The message of world `β`. -/
def pickS {σ : Type} (β : Bool) (x : σ × Fin K × (Fin ℓ → ZMod q) × (Fin ℓ → ZMod q)) :
    Fin ℓ → ZMod q :=
  if β then x.2.2.2 else x.2.2.1

variable {σ : Type} (att : SlotAttacker q n ℓ C K σ) (T : ℕ)

/-- Run the attacker for `t` rounds over the table `u` of blocks, in world `β`; `used` lists the
slots already used. -/
def runS (β : Bool) (u : Fin K → Blk q n ℓ) : σ → List (Fin K) → ℕ → ProbComp σ
  | st, _, 0 => pure st
  | st, used, t + 1 => do
      let x ← att.msgs st
      if x.2.1 ∈ used then do
        let st' ← att.see x.1 none
        runS β u st' used t
      else do
        let st' ← att.see x.1 (some (add1 q n ℓ (u x.2.1) (pickS q ℓ K β x)))
        runS β u st' (x.2.1 :: used) t

/-- Run the attacker for `t` rounds, each new slot giving a fresh uniform block, no message
involved. -/
def runSU : σ → List (Fin K) → ℕ → ProbComp σ
  | st, _, 0 => pure st
  | st, used, t + 1 => do
      let x ← att.msgs st
      if x.2.1 ∈ used then do
        let st' ← att.see x.1 none
        runSU st' used t
      else do
        let b ← ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ))
        let st' ← att.see x.1 (some b)
        runSU st' (x.2.1 :: used) t

omit [NeZero q] in
/-- **The run never reads a used slot.** Changing the block of a used slot changes nothing. -/
theorem runS_update (β : Bool) (u : Fin K → Blk q n ℓ) (i : Fin K) (y : Blk q n ℓ) :
    ∀ (t : ℕ) (st : σ) (used : List (Fin K)), i ∈ used →
      runS q n ℓ C K att β (Function.update u i y) st used t = runS q n ℓ C K att β u st used t
  | 0, _, _, _ => rfl
  | t + 1, st, used, hi => by
      simp only [runS]
      refine congrArg (fun f => att.msgs st >>= f) (funext fun x => ?_)
      split_ifs with h
      · exact congrArg (fun g => att.see x.1 none >>= g)
          (funext fun st' => runS_update β u i y t st' used hi)
      · have hne : x.2.1 ≠ i := fun he => h (he ▸ hi)
        rw [Function.update_of_ne hne]
        exact congrArg
          (fun g => att.see x.1 (some (add1 q n ℓ (u x.2.1) (pickS q ℓ K β x))) >>= g)
          (funext fun st' => runS_update β u i y t st' (x.2.1 :: used) (List.mem_cons_of_mem _ hi))

/-- **With uniform blocks, the run does not depend on `β`.** A slot not used before holds a block
independent of what the attacker has seen, so the block it sees there is uniform. -/
theorem runS_uniform (β : Bool) :
    ∀ (t : ℕ) (st : σ) (used : List (Fin K)) (F : σ → ProbComp Bool),
      (Fin.mOfFn K (fun _ => ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ))) >>= fun u =>
          runS q n ℓ C K att β u st used t >>= F) =ᵈ
        (runSU q n ℓ C K att st used t >>= F)
  | 0, st, used, F => by
      simp only [runS, runSU, pure_bind]
      exact EvalDistEq.bind_const _ _
  | t + 1, st, used, F => by
      simp only [runS, runSU, bind_assoc]
      -- the attacker's choice does not read the table: u; x  →  x; u
      refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
      refine EvalDistEq.bind_right _ fun x => ?_
      by_cases h : x.2.1 ∈ used
      · -- a used slot: no block; u; st'  →  st'; u, then induction
        simp only [h, ↓reduceIte, bind_assoc]
        refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
        exact EvalDistEq.bind_right _ fun st' => runS_uniform β t st' used F
      · -- a new slot: draw its block afresh; the run after it never reads it again
        simp only [h, ↓reduceIte, bind_assoc]
        have hrw : ∀ (v : Fin K → Blk q n ℓ) (y : Blk q n ℓ) (st' : σ),
            runS q n ℓ C K att β (Function.update v x.2.1 y) st' (x.2.1 :: used) t =
              runS q n ℓ C K att β v st' (x.2.1 :: used) t :=
          fun v y st' => runS_update q n ℓ C K att β v x.2.1 y t st' _ (by simp)
        refine (EvalDistEq.bind_left (Fin.mOfFn_resample
          (fun _ : Fin K => ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ))) x.2.1).symm _).trans ?_
        simp only [bind_assoc, pure_bind, Function.update_self, hrw]
        -- v; y  →  y; v
        refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
        -- v; st'  →  st'; v
        refine (EvalDistEq.bind_right _ fun y =>
          EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
        -- the later rounds, by induction
        refine (EvalDistEq.bind_right _ fun y => EvalDistEq.bind_right _ fun st' =>
          runS_uniform β t st' (x.2.1 :: used) F).trans ?_
        -- the new block is a uniform block shifted by the message chosen before it
        exact add1_uniform q n ℓ (pickS q ℓ K β x) (fun b => att.see x.1 (some b) >>= fun st' =>
          runSU q n ℓ C K att st' (x.2.1 :: used) t >>= F)

/-- **The game with keys chosen adaptively**, in world `β`, for `T` rounds. -/
def gameS (β : Bool) : ProbComp Bool := do
  let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
  let R ← table C ℓ (realRow q n η A)
  let w ← Fin.mOfFn K (fun _ => noise q n ℓ η)
  let st ← att.start (A, keysOf q n ℓ C R)
  let st' ← runS q n ℓ C K att β (blocks q n ℓ C K κ A (keysOf q n ℓ C R) w) st [] T
  att.finish st'

/-- Everything after the keys, for given `A` and keys. -/
def contKS (β : Bool) (A : Matrix (Fin n) (Fin n) (ZMod q))
    (Bs : Fin C → Matrix (Fin ℓ) (Fin n) (ZMod q)) : ProbComp Bool := do
  let w ← Fin.mOfFn K (fun _ => noise q n ℓ η)
  let st ← att.start (A, Bs)
  let st' ← runS q n ℓ C K att β (blocks q n ℓ C K κ A Bs w) st [] T
  att.finish st'

/-- The attacker as stage 1's `adv`. -/
def cont1S (β : Bool) (v : RowsView q n C ℓ) : ProbComp Bool :=
  contKS q n ℓ η C K κ att T β v.1 (keysOf q n ℓ C v.2)

/-- The attacker as stage 2's `adv`. -/
def cont2S (β : Bool) (v : BlocksView q n ℓ C K) : ProbComp Bool := do
  let st ← att.start (v.1, v.2.1)
  let st' ← runS q n ℓ C K att β v.2.2 st [] T
  att.finish st'

/-- The game is stage 1's first hybrid followed by the attacker. -/
theorem gameS_eq_hyb (β : Bool) :
    gameS q n ℓ η C K κ att T β =ᵈ (hyb q n η C ℓ 0 >>= cont1S q n ℓ η C K κ att T β) := by
  simp only [gameS, hyb, cont1S, contKS, bind_assoc, pure_bind, select_zero]
  refine EvalDistEq.bind_right _ fun A => EvalDistEq.bind_right _ fun R => ?_
  exact (EvalDistEq.bind_const _ _).symm

/-- Stage 1 ends where stage 2 starts. -/
theorem midS_eq (β : Bool) :
    (hyb q n η C ℓ (C * ℓ) >>= cont1S q n ℓ η C K κ att T β) =ᵈ
      (hyb2 q n ℓ η C K κ 0 >>= cont2S q n ℓ C K att T β) := by
  have h1 : (hyb q n η C ℓ (C * ℓ) >>= cont1S q n ℓ η C K κ att T β) =ᵈ
      (do
        let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
        let U ← table C ℓ ($ᵗ (Fin n → ZMod q) : ProbComp (Fin n → ZMod q))
        contKS q n ℓ η C K κ att T β A (keysOf q n ℓ C U)) := by
    simp only [hyb, cont1S, bind_assoc, pure_bind, select_all]
    refine EvalDistEq.bind_right _ fun A => ?_
    exact EvalDistEq.bind_const _ _
  have h2 : (hyb2 q n ℓ η C K κ 0 >>= cont2S q n ℓ C K att T β) =ᵈ
      (do
        let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
        let Bs ← Fin.mOfFn C (fun _ => keySamp q n ℓ)
        contKS q n ℓ η C K κ att T β A Bs) := by
    simp only [hyb2, cont2S, contKS, bind_assoc, pure_bind, selectB_zero]
    refine EvalDistEq.bind_right _ fun A => EvalDistEq.bind_right _ fun Bs =>
      EvalDistEq.bind_right _ fun w => ?_
    exact EvalDistEq.bind_const _ _
  refine h1.trans ?_
  refine EvalDistEq.trans ?_ h2.symm
  refine EvalDistEq.bind_right _ fun A => ?_
  exact keys_bind q n ℓ C (contKS q n ℓ η C K κ att T β A)

/-- **The last hybrid.** With every block uniform, the run does not depend on `β`. -/
theorem lastS_hybrid (β : Bool) :
    (hyb2 q n ℓ η C K κ K >>= cont2S q n ℓ C K att T β) =ᵈ
      (hyb2 q n ℓ η C K κ K >>= fun v => do
        let st ← att.start (v.1, v.2.1)
        let st' ← runSU q n ℓ C K att st [] T
        att.finish st') := by
  simp only [hyb2, cont2S, bind_assoc, pure_bind, selectB_all]
  refine EvalDistEq.bind_right _ fun A => EvalDistEq.bind_right _ fun Bs =>
    EvalDistEq.bind_right _ fun w => ?_
  refine EvalDistEq.trans ?_ (EvalDistEq.bind_const _ _).symm
  refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
  refine EvalDistEq.bind_right _ fun st => ?_
  exact runS_uniform q n ℓ C K att β T st [] att.finish

/-- **Main bound, keys chosen adaptively.** An attacker that chooses, block by block, which key
and position it gets and the two messages, after seeing the earlier blocks, gains at most the
summed LWE advantages of the reductions of both stages, in both worlds. The hybrids are ordered by
slot, that is by (key, position). -/
theorem main_bound_slots :
    (𝒟[gameS q n ℓ η C K κ att T false]).boolDist 𝒟[gameS q n ℓ η C K κ att T true] ≤
      ((∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1S q n ℓ η C K κ att T false))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2S q n ℓ C K att T false))) +
      ((∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1S q n ℓ η C K κ att T true))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2S q n ℓ C K att T true))) := by
  have side : ∀ β : Bool,
      (𝒟[gameS q n ℓ η C K κ att T β]).boolDist
          𝒟[hyb2 q n ℓ η C K κ K >>= cont2S q n ℓ C K att T β] ≤
        (∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1S q n ℓ η C K κ att T β))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2S q n ℓ C K att T β)) := by
    intro β
    rw [(gameS_eq_hyb q n ℓ η C K κ att T β).evalDist_eq]
    refine (Measure.boolDist_triangle _
      𝒟[hyb q n η C ℓ (C * ℓ) >>= cont1S q n ℓ η C K κ att T β] _).trans ?_
    refine add_le_add (stage1 q n η C ℓ _) ?_
    rw [(midS_eq q n ℓ η C K κ att T β).evalDist_eq]
    exact stage2 q n ℓ η C K κ _
  have last : 𝒟[hyb2 q n ℓ η C K κ K >>= cont2S q n ℓ C K att T false] =
      𝒟[hyb2 q n ℓ η C K κ K >>= cont2S q n ℓ C K att T true] := by
    rw [(lastS_hybrid q n ℓ η C K κ att T false).evalDist_eq,
      (lastS_hybrid q n ℓ η C K κ att T true).evalDist_eq]
  refine (Measure.boolDist_triangle _
    𝒟[hyb2 q n ℓ η C K κ K >>= cont2S q n ℓ C K att T false] _).trans ?_
  refine add_le_add (side false) ?_
  rw [last, Measure.boolDist_comm]
  exact side true

end MaxwellsDemon
