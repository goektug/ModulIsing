/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.Slots
import MaxwellsDemon.Pad

/-!
# Maxwell's Demon: whole envelopes, the key `K` and the payload pad

The lattice-and-payload game of docs/G2_TO_LATTICE.md section 4, with envelopes as in the code.
The attacker sees `A` and the public keys, then asks for envelopes adaptively: each call names a
key `j` (each key once, A3) and two messages `m₀, m₁`. The game draws a fresh key
`K = (kp, kr)`, puts `enc kp kr` into the `NB` blocks of the envelope, block `b` in slot
`slot j b` under key `j`, and sends the payload `m_β + kp`: the message padded with the first part
of `K`. `enc` is any encoding of `K` into blocks; `kr` stands for the rest of `K` (in the code the
inner tag key and the unused bytes). All envelopes have `NB` blocks and messages of one length,
because `|m₀| = |m₁|` is required.

The proof needs no separate step for `K`: stages 1 and 2 apply unchanged (the whole run is one
`adv`), and in the last hybrid every block is uniform, so `K` reaches the attacker only through the
pad. One round of the last hybrid (`runE_uniform`):

* the slots of the new key were never read and are never read again (`runE_update`), so its `NB`
  blocks are fresh uniform blocks (`mOfFn_read`);
* uniform blocks shifted by `enc kp kr` are uniform (`vec_shift`), so the blocks no longer depend
  on `K`;
* `kp` is then used only for the pad, so `m_β + kp` is uniform (`pad_bind`, from `Pad.lean`).

* `main_bound_env`: the attacker's advantage over whole envelopes is at most the summed LWE
  advantages of the reductions of both stages, in both worlds; the hybrids are ordered by slot,
  that is by (key, position).
-/

open OracleComp Matrix MeasureTheory

namespace MaxwellsDemon

/-- Any two families indexed by `Fin 0` are equal, so anything made from them is the same. -/
theorem fin0_eq {β γ : Type} (Φ : (Fin 0 → β) → ProbComp γ) (X Y : Fin 0 → β) : Φ X =ᵈ Φ Y := by
  obtain rfl : X = Y := funext fun i => i.elim0
  exact EvalDistEq.refl _

/-- **Reading a table of independent draws along distinct slots.** The values read along `s`
are fresh draws, independent of the table, when what follows ignores those slots. -/
theorem mOfFn_read {K : ℕ} {α γ : Type} (g : ProbComp α) :
    ∀ {m : ℕ} (s : Fin m → Fin K), Function.Injective s →
      ∀ (Φ : (Fin m → α) → (Fin K → α) → ProbComp γ),
        (∀ ys v i y, (∃ b, s b = i) → Φ ys (Function.update v i y) = Φ ys v) →
        (Fin.mOfFn K (fun _ => g) >>= fun u => Φ (fun b => u (s b)) u) =ᵈ
          (Fin.mOfFn m (fun _ => g) >>= fun ys => Fin.mOfFn K (fun _ => g) >>= fun u => Φ ys u)
  | 0, s, _, Φ, _ => by
      simp only [Fin.mOfFn, pure_bind]
      refine EvalDistEq.bind_right _ fun u => ?_
      exact fin0_eq (fun Z => Φ Z u) _ _
  | m + 1, s, hs, Φ, hΦ => by
      have hcons : ∀ (u : Fin K → α) (y : α),
          (fun b => Function.update u (s 0) y (s b)) =
            Fin.cons y (fun b : Fin m => u (s b.succ)) := by
        intro u y
        funext b
        cases b using Fin.cases with
        | zero => simp
        | succ b => simp [Function.update_of_ne (hs.ne (Fin.succ_ne_zero b))]
      have step : (Fin.mOfFn K (fun _ => g) >>= fun u => g >>= fun y =>
            Φ (fun b => Function.update u (s 0) y (s b)) (Function.update u (s 0) y)) =ᵈ
          (Fin.mOfFn K (fun _ => g) >>= fun u => g >>= fun y =>
            Φ (Fin.cons y fun b : Fin m => u (s b.succ)) u) :=
        EvalDistEq.bind_right _ fun u => EvalDistEq.bind_right _ fun y => by
          rw [hcons u y, hΦ _ u (s 0) y ⟨0, rfl⟩]
      -- draw slot `s 0` afresh
      refine (EvalDistEq.bind_left (Fin.mOfFn_resample (fun _ : Fin K => g) (s 0)).symm _).trans ?_
      simp only [bind_assoc, pure_bind]
      refine step.trans ?_
      -- u; y  →  y; u
      refine (OracleComp.EvalDistEq.bind_bind_swap _ _ _).trans ?_
      -- the other slots, by induction
      refine (EvalDistEq.bind_right _ fun y => mOfFn_read g (fun b : Fin m => s b.succ)
        (hs.comp (Fin.succ_injective _)) (fun ys u => Φ (Fin.cons y ys) u)
        (fun ys v i z ⟨b, hb⟩ => hΦ _ v i z ⟨b.succ, hb⟩)).trans ?_
      simp only [Fin.mOfFn, bind_assoc, pure_bind]
      exact EvalDistEq.refl _

variable (q : ℕ) [NeZero q] (n ℓ η C K : ℕ) (κ : Fin K → Fin C) (NB : ℕ)

/-- An attacker that asks for whole envelopes: before each envelope it names a key and two
messages, after seeing the earlier envelopes. -/
structure EnvAttacker (G σ : Type) where
  start : Matrix (Fin n) (Fin n) (ZMod q) × (Fin C → Matrix (Fin ℓ) (Fin n) (ZMod q)) →
    ProbComp σ
  msgs : σ → ProbComp (σ × Fin C × G × G)
  see : σ → Option ((Fin NB → Blk q n ℓ) × G) → ProbComp σ
  finish : σ → ProbComp Bool

/-- Uniform blocks shifted by fixed messages are uniform. -/
theorem vec_shift {γ : Type} :
    ∀ {m : ℕ} (c : Fin m → Fin ℓ → ZMod q) (Φ : (Fin m → Blk q n ℓ) → ProbComp γ),
      (Fin.mOfFn m (fun _ => ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ))) >>= fun ys =>
          Φ (fun b => add1 q n ℓ (ys b) (c b))) =ᵈ
        (Fin.mOfFn m (fun _ => ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ))) >>= Φ)
  | 0, c, Φ => by
      simp only [Fin.mOfFn, pure_bind]
      exact fin0_eq Φ _ _
  | m + 1, c, Φ => by
      simp only [Fin.mOfFn, bind_assoc, pure_bind]
      have hc : ∀ (y0 : Blk q n ℓ) (rest : Fin m → Blk q n ℓ),
          Φ (fun b => add1 q n ℓ ((Fin.cons y0 rest : Fin (m + 1) → Blk q n ℓ) b) (c b)) =
            Φ (Fin.cons (add1 q n ℓ y0 (c 0)) fun b => add1 q n ℓ (rest b) (c b.succ)) := by
        intro y0 rest
        refine congrArg Φ (funext fun b => ?_)
        cases b using Fin.cases with
        | zero => simp
        | succ b => simp
      simp only [hc]
      -- the later blocks, by induction
      refine (EvalDistEq.bind_right _ fun y0 => vec_shift (fun b => c b.succ)
        (fun r => Φ (Fin.cons (add1 q n ℓ y0 (c 0)) r))).trans ?_
      -- the first block
      exact add1_uniform q n ℓ (c 0) (fun y0 =>
        Fin.mOfFn m (fun _ => ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ))) >>= fun r =>
          Φ (Fin.cons y0 r))

variable {G H : Type} [AddGroup G] [SampleableType G] [SampleableType H]
  (enc : G → H → Fin NB → Fin ℓ → ZMod q) (slot : Fin C → Fin NB → Fin K)

/-- A message plus a uniform pad, then anything: the same as a uniform value, then the same. -/
theorem pad_bind {γ : Type} (m : G) (Φ : G → ProbComp γ) :
    (($ᵗ G : ProbComp G) >>= fun k => Φ (m + k)) =ᵈ (($ᵗ G : ProbComp G) >>= Φ) := by
  refine EvalDistEq.trans ?_ (EvalDistEq.bind_left (Pad.pad_uniform m) Φ)
  simp only [map_eq_bind_pure_comp, bind_assoc, pure_bind, Function.comp_def]
  exact EvalDistEq.refl _

/-- The message of world `β`. -/
def pickE {σ : Type} (β : Bool) (x : σ × Fin C × G × G) : G :=
  if β then x.2.2.2 else x.2.2.1

variable {σ : Type} (att : EnvAttacker q n ℓ C NB G σ) (T : ℕ)

/-- Run the attacker for `t` envelopes over the table `u` of blocks, in world `β`; `used` lists
the keys already used. -/
def runE (β : Bool) (u : Fin K → Blk q n ℓ) : σ → List (Fin C) → ℕ → ProbComp σ
  | st, _, 0 => pure st
  | st, used, t + 1 => do
      let x ← att.msgs st
      if x.2.1 ∈ used then do
        let st' ← att.see x.1 none
        runE β u st' used t
      else do
        let kp ← ($ᵗ G : ProbComp G)
        let kr ← ($ᵗ H : ProbComp H)
        let st' ← att.see x.1
          (some (fun b => add1 q n ℓ (u (slot x.2.1 b)) (enc kp kr b), pickE C β x + kp))
        runE β u st' (x.2.1 :: used) t

/-- Run the attacker for `t` envelopes, each new one giving fresh uniform blocks and a uniform
payload, no message involved. -/
def runEU : σ → List (Fin C) → ℕ → ProbComp σ
  | st, _, 0 => pure st
  | st, used, t + 1 => do
      let x ← att.msgs st
      if x.2.1 ∈ used then do
        let st' ← att.see x.1 none
        runEU st' used t
      else do
        let ys ← Fin.mOfFn NB (fun _ => ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ)))
        let g ← ($ᵗ G : ProbComp G)
        let st' ← att.see x.1 (some (ys, g))
        runEU st' (x.2.1 :: used) t

omit [NeZero q] in
/-- **The run never reads the slots of a used key.** -/
theorem runE_update (hκ : ∀ j b, κ (slot j b) = j) (β : Bool) (u : Fin K → Blk q n ℓ) (i : Fin K)
    (y : Blk q n ℓ) :
    ∀ (t : ℕ) (st : σ) (used : List (Fin C)), κ i ∈ used →
      runE q n ℓ C K NB enc slot att β (Function.update u i y) st used t =
        runE q n ℓ C K NB enc slot att β u st used t
  | 0, _, _, _ => rfl
  | t + 1, st, used, hi => by
      simp only [runE]
      refine congrArg (fun f => att.msgs st >>= f) (funext fun x => ?_)
      split_ifs with h
      · have ih : ∀ st', runE q n ℓ C K NB enc slot att β (Function.update u i y) st' used t =
            runE q n ℓ C K NB enc slot att β u st' used t :=
          fun st' => runE_update hκ β u i y t st' used hi
        simp only [ih]
      · have hne : ∀ b, ¬ slot x.2.1 b = i := fun b he => h (by
          have hb := hκ x.2.1 b
          rw [he] at hb
          exact hb ▸ hi)
        have ih : ∀ st', runE q n ℓ C K NB enc slot att β (Function.update u i y) st'
              (x.2.1 :: used) t = runE q n ℓ C K NB enc slot att β u st' (x.2.1 :: used) t :=
          fun st' => runE_update hκ β u i y t st' _ (List.mem_cons_of_mem _ hi)
        simp only [Function.update_apply, hne, ↓reduceIte, ih]

/-- **With uniform blocks, the run does not depend on `β`.** -/
theorem runE_uniform (hκ : ∀ j b, κ (slot j b) = j) (hinj : ∀ j, Function.Injective (slot j))
    (β : Bool) :
    ∀ (t : ℕ) (st : σ) (used : List (Fin C)) (F : σ → ProbComp Bool),
      (Fin.mOfFn K (fun _ => ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ))) >>= fun u =>
          runE q n ℓ C K NB enc slot att β u st used t >>= F) =ᵈ
        (runEU q n ℓ C NB att st used t >>= F)
  | 0, st, used, F => by
      simp only [runE, runEU, pure_bind]
      exact EvalDistEq.bind_const _ _
  | t + 1, st, used, F => by
      simp only [runE, runEU, bind_assoc]
      -- the attacker's choice does not read the table: u; x  →  x; u
      refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
      refine EvalDistEq.bind_right _ fun x => ?_
      by_cases h : x.2.1 ∈ used
      · -- a used key: no envelope; u; st'  →  st'; u, then induction
        simp only [h, ↓reduceIte, bind_assoc]
        refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
        exact EvalDistEq.bind_right _ fun st' => runE_uniform hκ hinj β t st' used F
      · simp only [h, ↓reduceIte, bind_assoc]
        -- u; kp; kr  →  kp; kr; u
        refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
        refine (EvalDistEq.bind_right _ fun kp =>
          EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
        -- the new key's slots hold fresh blocks; the later envelopes never read them
        refine (EvalDistEq.bind_right _ fun kp => EvalDistEq.bind_right _ fun kr =>
          mOfFn_read ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ)) (slot x.2.1) (hinj x.2.1)
            (fun ys v => att.see x.1
                (some (fun b => add1 q n ℓ (ys b) (enc kp kr b), pickE C β x + kp)) >>=
              fun st' => runE q n ℓ C K NB enc slot att β v st' (x.2.1 :: used) t >>= F)
            (fun ys v i z ⟨b, hb⟩ => by
              have hm : κ i ∈ x.2.1 :: used := by
                rw [← hb]
                simp [hκ]
              simp only [runE_update q n ℓ C K κ NB enc slot att hκ β v i z t _ _ hm])).trans ?_
        -- u; st'  →  st'; u, then induction
        refine (EvalDistEq.bind_right _ fun kp => EvalDistEq.bind_right _ fun kr =>
          EvalDistEq.bind_right _ fun ys =>
            EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
        refine (EvalDistEq.bind_right _ fun kp => EvalDistEq.bind_right _ fun kr =>
          EvalDistEq.bind_right _ fun ys => EvalDistEq.bind_right _ fun st' =>
            runE_uniform hκ hinj β t st' (x.2.1 :: used) F).trans ?_
        -- the blocks are uniform blocks shifted by the encoding of `K`
        refine (EvalDistEq.bind_right _ fun kp => EvalDistEq.bind_right _ fun kr =>
          vec_shift q n ℓ (enc kp kr) (fun ys => att.see x.1 (some (ys, pickE C β x + kp)) >>=
            fun st' => runEU q n ℓ C NB att st' (x.2.1 :: used) t >>= F)).trans ?_
        -- the rest of `K` is not used
        refine (EvalDistEq.bind_right _ fun kp => EvalDistEq.bind_const _ _).trans ?_
        -- kp; ys  →  ys; kp, and the pad hides the message
        refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
        exact EvalDistEq.bind_right _ fun ys => pad_bind (pickE C β x) (fun g =>
          att.see x.1 (some (ys, g)) >>= fun st' =>
            runEU q n ℓ C NB att st' (x.2.1 :: used) t >>= F)

/-- **The envelope game**, in world `β`, for `T` envelopes. -/
def gameE (β : Bool) : ProbComp Bool := do
  let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
  let R ← table C ℓ (realRow q n η A)
  let w ← Fin.mOfFn K (fun _ => noise q n ℓ η)
  let st ← att.start (A, keysOf q n ℓ C R)
  let st' ← runE q n ℓ C K NB enc slot att β (blocks q n ℓ C K κ A (keysOf q n ℓ C R) w) st [] T
  att.finish st'

/-- Everything after the keys, for given `A` and keys. -/
def contKE (β : Bool) (A : Matrix (Fin n) (Fin n) (ZMod q))
    (Bs : Fin C → Matrix (Fin ℓ) (Fin n) (ZMod q)) : ProbComp Bool := do
  let w ← Fin.mOfFn K (fun _ => noise q n ℓ η)
  let st ← att.start (A, Bs)
  let st' ← runE q n ℓ C K NB enc slot att β (blocks q n ℓ C K κ A Bs w) st [] T
  att.finish st'

/-- The attacker as stage 1's `adv`. -/
def cont1E (β : Bool) (v : RowsView q n C ℓ) : ProbComp Bool :=
  contKE q n ℓ η C K κ NB enc slot att T β v.1 (keysOf q n ℓ C v.2)

/-- The attacker as stage 2's `adv`. -/
def cont2E (β : Bool) (v : BlocksView q n ℓ C K) : ProbComp Bool := do
  let st ← att.start (v.1, v.2.1)
  let st' ← runE q n ℓ C K NB enc slot att β v.2.2 st [] T
  att.finish st'

/-- The game is stage 1's first hybrid followed by the attacker. -/
theorem gameE_eq_hyb (β : Bool) :
    gameE q n ℓ η C K κ NB enc slot att T β =ᵈ
      (hyb q n η C ℓ 0 >>= cont1E q n ℓ η C K κ NB enc slot att T β) := by
  simp only [gameE, hyb, cont1E, contKE, bind_assoc, pure_bind, select_zero]
  refine EvalDistEq.bind_right _ fun A => EvalDistEq.bind_right _ fun R => ?_
  exact (EvalDistEq.bind_const _ _).symm

/-- Stage 1 ends where stage 2 starts. -/
theorem midE_eq (β : Bool) :
    (hyb q n η C ℓ (C * ℓ) >>= cont1E q n ℓ η C K κ NB enc slot att T β) =ᵈ
      (hyb2 q n ℓ η C K κ 0 >>= cont2E q n ℓ C K NB enc slot att T β) := by
  have h1 : (hyb q n η C ℓ (C * ℓ) >>= cont1E q n ℓ η C K κ NB enc slot att T β) =ᵈ
      (do
        let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
        let U ← table C ℓ ($ᵗ (Fin n → ZMod q) : ProbComp (Fin n → ZMod q))
        contKE q n ℓ η C K κ NB enc slot att T β A (keysOf q n ℓ C U)) := by
    simp only [hyb, cont1E, bind_assoc, pure_bind, select_all]
    refine EvalDistEq.bind_right _ fun A => ?_
    exact EvalDistEq.bind_const _ _
  have h2 : (hyb2 q n ℓ η C K κ 0 >>= cont2E q n ℓ C K NB enc slot att T β) =ᵈ
      (do
        let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
        let Bs ← Fin.mOfFn C (fun _ => keySamp q n ℓ)
        contKE q n ℓ η C K κ NB enc slot att T β A Bs) := by
    simp only [hyb2, cont2E, contKE, bind_assoc, pure_bind, selectB_zero]
    refine EvalDistEq.bind_right _ fun A => EvalDistEq.bind_right _ fun Bs =>
      EvalDistEq.bind_right _ fun w => ?_
    exact EvalDistEq.bind_const _ _
  refine h1.trans ?_
  refine EvalDistEq.trans ?_ h2.symm
  refine EvalDistEq.bind_right _ fun A => ?_
  exact keys_bind q n ℓ C (contKE q n ℓ η C K κ NB enc slot att T β A)

/-- **The last hybrid.** With every block uniform, the run does not depend on `β`. -/
theorem lastE_hybrid (hκ : ∀ j b, κ (slot j b) = j) (hinj : ∀ j, Function.Injective (slot j))
    (β : Bool) :
    (hyb2 q n ℓ η C K κ K >>= cont2E q n ℓ C K NB enc slot att T β) =ᵈ
      (hyb2 q n ℓ η C K κ K >>= fun v => do
        let st ← att.start (v.1, v.2.1)
        let st' ← runEU q n ℓ C NB att st [] T
        att.finish st') := by
  simp only [hyb2, cont2E, bind_assoc, pure_bind, selectB_all]
  refine EvalDistEq.bind_right _ fun A => EvalDistEq.bind_right _ fun Bs =>
    EvalDistEq.bind_right _ fun w => ?_
  refine EvalDistEq.trans ?_ (EvalDistEq.bind_const _ _).symm
  refine (EvalDistEq.of_evalDist_eq (OracleComp.evalDist_bind_bind_swap _ _ _)).trans ?_
  refine EvalDistEq.bind_right _ fun st => ?_
  exact runE_uniform q n ℓ C K κ NB enc slot att hκ hinj β T st [] att.finish

/-- **Main bound, whole envelopes.** An attacker that asks for envelopes adaptively, choosing the
key and both messages of each after seeing the earlier ones, gains at most the summed LWE
advantages of the reductions of both stages, in both worlds. The key `K` of each envelope and the
payload pad are covered: in the last hybrid `K` reaches the attacker only through the pad. -/
theorem main_bound_env (hκ : ∀ j b, κ (slot j b) = j) (hinj : ∀ j, Function.Injective (slot j)) :
    (𝒟[gameE q n ℓ η C K κ NB enc slot att T false]).boolDist
        𝒟[gameE q n ℓ η C K κ NB enc slot att T true] ≤
      ((∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1E q n ℓ η C K κ NB enc slot att T false))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2E q n ℓ C K NB enc slot att T false))) +
      ((∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1E q n ℓ η C K κ NB enc slot att T true))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2E q n ℓ C K NB enc slot att T true))) := by
  have side : ∀ β : Bool,
      (𝒟[gameE q n ℓ η C K κ NB enc slot att T β]).boolDist
          𝒟[hyb2 q n ℓ η C K κ K >>= cont2E q n ℓ C K NB enc slot att T β] ≤
        (∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1E q n ℓ η C K κ NB enc slot att T β))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2E q n ℓ C K NB enc slot att T β)) := by
    intro β
    rw [(gameE_eq_hyb q n ℓ η C K κ NB enc slot att T β).evalDist_eq]
    refine (Measure.boolDist_triangle _
      𝒟[hyb q n η C ℓ (C * ℓ) >>= cont1E q n ℓ η C K κ NB enc slot att T β] _).trans ?_
    refine add_le_add (stage1 q n η C ℓ _) ?_
    rw [(midE_eq q n ℓ η C K κ NB enc slot att T β).evalDist_eq]
    exact stage2 q n ℓ η C K κ _
  have last : 𝒟[hyb2 q n ℓ η C K κ K >>= cont2E q n ℓ C K NB enc slot att T false] =
      𝒟[hyb2 q n ℓ η C K κ K >>= cont2E q n ℓ C K NB enc slot att T true] := by
    rw [(lastE_hybrid q n ℓ η C K κ NB enc slot att T hκ hinj false).evalDist_eq,
      (lastE_hybrid q n ℓ η C K κ NB enc slot att T hκ hinj true).evalDist_eq]
  refine (Measure.boolDist_triangle _
    𝒟[hyb2 q n ℓ η C K κ K >>= cont2E q n ℓ C K NB enc slot att T false] _).trans ?_
  refine add_le_add (side false) ?_
  rw [last, Measure.boolDist_comm]
  exact side true

end MaxwellsDemon
