/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.Stage1
import MaxwellsDemon.Stage2

/-!
# Maxwell's Demon: the encryption game and its bound

This file joins the two stages into one statement about an attacker against the lattice layer of
the scheme, the view that docs/PROOF.md reaches after its authentication and correctness hops
(sections 4 and 5): the attacker sees the shared matrix `A`, the `C` public keys, and `K`
ciphertext blocks, and never sees a decryption.

The game (`game β`). The receiver's keys are real: key `c` has rows `sᵀA + eᵀ` with fresh `s, e`.
After seeing `A` and all keys, the attacker picks, for every block, two encodings `m₀ j` and `m₁ j`
(the value added to `v` in that block, as `Enc` does). Each block is encrypted with its own fresh
`r, e₁, e₂` under its key `κ j`, carrying `m_β`. The attacker sees the blocks and outputs a bit.
Its advantage is the distance between its output in the world `β = false` and in `β = true`.

What is covered. Any attacker that chooses its messages after seeing the keys, and any number of
keys and blocks. Every block's message is chosen at once (no choice after seeing earlier blocks).
The pre-shared-key tags, the one-time pad on the payload and the inner tag are outside this file:
docs/PROOF.md sections 4, 5 and 7.2 cover them on paper.

* `game_eq_hyb`: the game is stage 1's first hybrid followed by the attacker.
* `hyb_end_eq`, `keys_bind`, `hyb2_start_eq`: stage 1's last hybrid is stage 2's first.
* `last_hybrid`: once every block is uniform, the attacker's view does not depend on `β`.
* `main_bound`: the advantage is at most the summed LWE advantages of both stages' reductions, in
  both worlds.
-/

open OracleComp Matrix MeasureTheory

namespace MaxwellsDemon

variable (q : ℕ) [NeZero q] (n ℓ η C K : ℕ) (κ : Fin K → Fin C)

/-- An attacker: a choice of two encodings per block after seeing `A` and the keys, and a guess. -/
structure Attacker (σ : Type) where
  choose : Matrix (Fin n) (Fin n) (ZMod q) × (Fin C → Matrix (Fin ℓ) (Fin n) (ZMod q)) →
    ProbComp (σ × (Fin K → Fin ℓ → ZMod q) × (Fin K → Fin ℓ → ZMod q))
  guess : σ → (Fin K → Blk q n ℓ) → ProbComp Bool

/-- The keys as matrices: key `c` has the rows `R c`. -/
def keysOf (R : Rows q n C ℓ) : Fin C → Matrix (Fin ℓ) (Fin n) (ZMod q) :=
  fun c => Matrix.of (R c)

/-- Add the encodings to the `v` part of every block. -/
def addMsg (bl : Fin K → Blk q n ℓ) (m : Fin K → Fin ℓ → ZMod q) : Fin K → Blk q n ℓ :=
  fun j => ((bl j).1, (bl j).2 + m j)

/-- The encodings of world `β`. -/
def pick {σ : Type} (β : Bool) (x : σ × (Fin K → Fin ℓ → ZMod q) × (Fin K → Fin ℓ → ZMod q)) :
    Fin K → Fin ℓ → ZMod q :=
  if β then x.2.2 else x.2.1

variable {σ : Type} (att : Attacker q n ℓ C K σ)

/-- **The game**, in world `β`: real keys, real blocks carrying `m_β`, the attacker's output. -/
def game (β : Bool) : ProbComp Bool := do
  let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
  let R ← table C ℓ (realRow q n η A)
  let w ← Fin.mOfFn K (fun _ => noise q n ℓ η)
  let x ← att.choose (A, keysOf q n ℓ C R)
  att.guess x.1 (addMsg q n ℓ K (blocks q n ℓ C K κ A (keysOf q n ℓ C R) w) (pick q ℓ K β x))

/-- Everything after the keys, for given `A` and keys. -/
def contK (β : Bool) (A : Matrix (Fin n) (Fin n) (ZMod q))
    (Bs : Fin C → Matrix (Fin ℓ) (Fin n) (ZMod q)) : ProbComp Bool := do
  let w ← Fin.mOfFn K (fun _ => noise q n ℓ η)
  let x ← att.choose (A, Bs)
  att.guess x.1 (addMsg q n ℓ K (blocks q n ℓ C K κ A Bs w) (pick q ℓ K β x))

/-- The attacker as stage 1's `adv`. -/
def cont1 (β : Bool) (v : RowsView q n C ℓ) : ProbComp Bool :=
  contK q n ℓ η C K κ att β v.1 (keysOf q n ℓ C v.2)

/-- The attacker as stage 2's `adv`. -/
def cont2 (β : Bool) (v : BlocksView q n ℓ C K) : ProbComp Bool := do
  let x ← att.choose (v.1, v.2.1)
  att.guess x.1 (addMsg q n ℓ K v.2.2 (pick q ℓ K β x))

omit [NeZero q] in
theorem select_zero (R U : Rows q n C ℓ) : select q n C ℓ 0 R U = R := by
  funext c i; simp [select]

omit [NeZero q] in
theorem select_all (R U : Rows q n C ℓ) : select q n C ℓ (C * ℓ) R U = U := by
  funext c i
  have h : pos C ℓ (c, i) < C * ℓ := (finProdFinEquiv (c, i) : Fin (C * ℓ)).isLt
  simp [select, h]

omit [NeZero q] in
theorem selectB_zero (r u : Fin K → Blk q n ℓ) : selectB q n ℓ K 0 r u = r := by
  funext i; simp [selectB]

omit [NeZero q] in
theorem selectB_all (r u : Fin K → Blk q n ℓ) : selectB q n ℓ K K r u = u := by
  funext i; simp [selectB, i.isLt]

/-- Independent draws of fixed values. -/
theorem mOfFn_pure {α : Type} : ∀ (k : ℕ) (h : Fin k → α),
    Fin.mOfFn k (fun i => (pure (h i) : ProbComp α)) = pure h
  | 0, h => by
      simp only [Fin.mOfFn]
      congr 1
      funext i
      exact i.elim0
  | k + 1, h => by
      simp only [Fin.mOfFn, pure_bind, mOfFn_pure k]
      congr 1
      funext i
      refine Fin.cases ?_ (fun j => ?_) i <;> simp

/-- **The game is stage 1's first hybrid followed by the attacker.** -/
theorem game_eq_hyb (β : Bool) :
    game q n ℓ η C K κ att β =ᵈ (hyb q n η C ℓ 0 >>= cont1 q n ℓ η C K κ att β) := by
  simp only [game, hyb, cont1, contK, bind_assoc, pure_bind, select_zero]
  refine EvalDistEq.bind_right _ fun A => EvalDistEq.bind_right _ fun R => ?_
  exact (EvalDistEq.bind_const _ _).symm

/-- Stage 1's last hybrid: uniform rows, then the attacker. -/
theorem hyb_end_eq (β : Bool) :
    (hyb q n η C ℓ (C * ℓ) >>= cont1 q n ℓ η C K κ att β) =ᵈ
      (do
        let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
        let U ← table C ℓ ($ᵗ (Fin n → ZMod q) : ProbComp (Fin n → ZMod q))
        contK q n ℓ η C K κ att β A (keysOf q n ℓ C U)) := by
  simp only [hyb, cont1, bind_assoc, pure_bind, select_all]
  refine EvalDistEq.bind_right _ fun A => ?_
  exact EvalDistEq.bind_const _ _

/-- Uniform rows, read as keys, are independent uniform keys (`keySamp`). -/
theorem keys_bind {β : Type} (F : (Fin C → Matrix (Fin ℓ) (Fin n) (ZMod q)) → ProbComp β) :
    (table C ℓ ($ᵗ (Fin n → ZMod q) : ProbComp (Fin n → ZMod q)) >>=
        fun U => F (keysOf q n ℓ C U)) =ᵈ
      (Fin.mOfFn C (fun _ => keySamp q n ℓ) >>= F) := by
  have h : Fin.mOfFn C (fun _ => keySamp q n ℓ) =ᵈ
      (table C ℓ ($ᵗ (Fin n → ZMod q) : ProbComp (Fin n → ZMod q)) >>=
        fun U => pure (keysOf q n ℓ C U)) := by
    unfold keySamp table
    refine (Fin.mOfFn_bind_evalDistEq _ _).trans ?_
    refine EvalDistEq.bind_right _ fun xs => ?_
    simp only [mOfFn_pure]
    exact EvalDistEq.refl _
  refine EvalDistEq.trans ?_ (EvalDistEq.bind_left h.symm F)
  simp only [bind_assoc, pure_bind]
  exact EvalDistEq.refl _

/-- Stage 2's first hybrid: uniform keys, real blocks, then the attacker. -/
theorem hyb2_start_eq (β : Bool) :
    (hyb2 q n ℓ η C K κ 0 >>= cont2 q n ℓ C K att β) =ᵈ
      (do
        let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
        let Bs ← Fin.mOfFn C (fun _ => keySamp q n ℓ)
        contK q n ℓ η C K κ att β A Bs) := by
  simp only [hyb2, cont2, contK, bind_assoc, pure_bind, selectB_zero]
  refine EvalDistEq.bind_right _ fun A => EvalDistEq.bind_right _ fun Bs =>
    EvalDistEq.bind_right _ fun w => ?_
  exact EvalDistEq.bind_const _ _

/-- **Stage 1 ends where stage 2 starts.** -/
theorem mid_eq (β : Bool) :
    (hyb q n η C ℓ (C * ℓ) >>= cont1 q n ℓ η C K κ att β) =ᵈ
      (hyb2 q n ℓ η C K κ 0 >>= cont2 q n ℓ C K att β) := by
  refine (hyb_end_eq q n ℓ η C K κ att β).trans ?_
  refine EvalDistEq.trans ?_ (hyb2_start_eq q n ℓ η C K κ att β).symm
  refine EvalDistEq.bind_right _ fun A => ?_
  exact keys_bind q n ℓ C (contK q n ℓ η C K κ att β A)

/-- Adding fixed encodings to uniform blocks leaves them uniform. -/
theorem uniform_add {γ : Type} (m : Fin K → Fin ℓ → ZMod q)
    (G : (Fin K → Blk q n ℓ) → ProbComp γ) :
    (Fin.mOfFn K (fun _ => ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ))) >>=
        fun u => G (addMsg q n ℓ K u m)) =ᵈ
      (Fin.mOfFn K (fun _ => ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ))) >>= G) := by
  have hbij : ∀ j, Function.Bijective (fun b : Blk q n ℓ => (b.1, b.2 + m j)) := fun j => by
    refine ⟨fun x y hxy => ?_, fun y => ⟨(y.1, y.2 - m j), by simp⟩⟩
    simp only [Prod.mk.injEq] at hxy
    exact Prod.ext hxy.1 (add_right_cancel hxy.2)
  have hj : ∀ j, (($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ)) >>= fun b => pure (b.1, b.2 + m j)) =ᵈ
      ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ)) := fun j => by
    simpa only [map_eq_bind_pure_comp, Function.comp_def] using
      SampleableType.map_uniformSample_evalDistEq_of_bijective (hbij j)
  have h : (Fin.mOfFn K (fun _ => ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ))) >>=
      fun u => pure (addMsg q n ℓ K u m)) =ᵈ
      Fin.mOfFn K (fun _ => ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ))) := by
    refine EvalDistEq.trans ?_ (Fin.mOfFn_evalDistEq hj)
    refine EvalDistEq.trans ?_ (Fin.mOfFn_bind_evalDistEq _ _).symm
    refine EvalDistEq.bind_right _ fun u => ?_
    simp only [mOfFn_pure]
    exact EvalDistEq.refl _
  refine EvalDistEq.trans ?_ (EvalDistEq.bind_left h G)
  simp only [bind_assoc, pure_bind]
  exact EvalDistEq.refl _

/-- **The last hybrid.** With every block uniform, the attacker's view does not depend on `β`. -/
theorem last_hybrid (β : Bool) :
    (hyb2 q n ℓ η C K κ K >>= cont2 q n ℓ C K att β) =ᵈ
      (hyb2 q n ℓ η C K κ K >>= fun v => do
        let x ← att.choose (v.1, v.2.1)
        att.guess x.1 v.2.2) := by
  simp only [hyb2, cont2, bind_assoc, pure_bind, selectB_all]
  refine EvalDistEq.bind_right _ fun A => EvalDistEq.bind_right _ fun Bs =>
    EvalDistEq.bind_right _ fun w => ?_
  refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
  refine EvalDistEq.trans ?_
    (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).symm
  refine EvalDistEq.bind_right _ fun x => ?_
  exact uniform_add q n ℓ K (pick q ℓ K β x) (att.guess x.1)

/-- **Main bound.** The attacker's advantage, the distance between its output in the two worlds,
is at most the summed LWE advantages of the reductions of both stages, in both worlds. -/
theorem main_bound :
    (𝒟[game q n ℓ η C K κ att false]).boolDist 𝒟[game q n ℓ η C K κ att true] ≤
      ((∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1 q n ℓ η C K κ att false))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2 q n ℓ C K att false))) +
      ((∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1 q n ℓ η C K κ att true))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2 q n ℓ C K att true))) := by
  have side : ∀ β : Bool,
      (𝒟[game q n ℓ η C K κ att β]).boolDist 𝒟[hyb2 q n ℓ η C K κ K >>= cont2 q n ℓ C K att β] ≤
        (∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1 q n ℓ η C K κ att β))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2 q n ℓ C K att β)) := by
    intro β
    rw [(game_eq_hyb q n ℓ η C K κ att β).evalDist_eq]
    refine (Measure.boolDist_triangle _
      𝒟[hyb q n η C ℓ (C * ℓ) >>= cont1 q n ℓ η C K κ att β] _).trans ?_
    refine add_le_add (stage1 q n η C ℓ _) ?_
    rw [(mid_eq q n ℓ η C K κ att β).evalDist_eq]
    exact stage2 q n ℓ η C K κ _
  have last : 𝒟[hyb2 q n ℓ η C K κ K >>= cont2 q n ℓ C K att false] =
      𝒟[hyb2 q n ℓ η C K κ K >>= cont2 q n ℓ C K att true] := by
    rw [(last_hybrid q n ℓ η C K κ att false).evalDist_eq,
      (last_hybrid q n ℓ η C K κ att true).evalDist_eq]
  refine (Measure.boolDist_triangle _
    𝒟[hyb2 q n ℓ η C K κ K >>= cont2 q n ℓ C K att false] _).trans ?_
  refine add_le_add (side false) ?_
  rw [last, Measure.boolDist_comm]
  exact side true

end MaxwellsDemon
