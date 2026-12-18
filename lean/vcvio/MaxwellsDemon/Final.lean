/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.Join
import MaxwellsDemon.Envelope

/-!
# Maxwell's Demon: the whole argument, from the real game to LWE

This file plugs the protocol's envelopes into the game-hop model of `Hops.lean` and chains every
step into one theorem about the real game G0 (`final`).

The instance. A conversation number is a key `j` of the receiver (one envelope per key, A3). Its
randomness is `(j, ys, kp, kr)`: the envelope's `NB` lattice blocks `ys` (block `b` sits in slot
`slot j b` of the table of all blocks), and the key `K = (kp, kr)` of the envelope. The honest
envelope for messages `(m₀, m₁)` in world `β` is `(j, ys + enc kp kr, pack(m_β, kr) + kp, tag)`:
the message packed with its inner tag (keyed by part of `kr`) and padded with `kp`, the tag computed
from the pre-shared key over the blocks and the payload. An envelope that passes the tag check
retires its key number. The real game draws `A`, every
key's secret and error, the noise of every block, the pre-shared key and every `K`; the failure
flag of each number is any function `fl` of these, set with probability at most `δ`. The attacker
gets `A` and the public keys and then talks to the honest parties as in `Hops.lean`.

The chain, for world `false` against world `true`:

1. `Hops.hops_dep`: G0 → G2, at most the probability of a forgery plus `C · δ`;
2. `g2_out`: G2's output is a run of stage 1's `adv`, with no failure flags and no secrets left;
3. `main_bound_F`: stages 1 and 2 (LWE) and the last hybrid, where `lazy_hide` shows that both
   worlds agree: uniform blocks hide `K` (`vec_shift`), with `kr` fixed the pad hides the packed
   message and inner tag (`pad_bind`), and the tag is a function of what the attacker already sees;
4. `Hops.hops_dep_rev`: G2 → G0 in world `true`, again at most a forgery plus `C · δ`.

What stays outside: `δ` (the decryption-failure bound, PROOF.md section 5), the tag bound (A4, the
forgery terms are left as they are), and the correspondence between this model and the code
(docs/PROOF_TO_CODE.md).
-/

open OracleSpec OracleComp Matrix MeasureTheory

noncomputable section

/-! ## Hops with an attacker that sees public data drawn with the key -/

namespace MaxwellsDemon.Hops

variable {R Msg Obj Acc Key Out : Type} {N : ℕ} (P : Params R Msg Obj Acc Key Out)

/-- Pre-sampling, for any of the games and an attacker that may depend on the draw. -/
theorem failed_le_dep (g0 g2 : Bool) {α : Type}
    (A : Key × (Fin N → R × Bool) → OracleComp (Spec N Msg Obj Out) α) (acc0 : Acc)
    (sample : ProbComp (Key × (Fin N → R × Bool))) :
    Pr{let y ← sample >>= fun kp => runG P g0 g2 (A kp) acc0 kp}[y.2.failed = true] ≤
      Pr{let kp ← sample}[∃ i, (kp.2 i).2 = true] := by
  refine (prEvent_bind_le_prEvent_mul_of_forall_le sample (fun kp => runG P g0 g2 (A kp) acc0 kp)
    (fun kp => ∃ i, (kp.2 i).2 = true) (fun y => y.2.failed = true) (ε := 1)
    (fun _ _ => prEvent_le_one _) fun kp hkp => ?_).trans (le_of_eq (mul_one _))
  refine prEvent_eq_zero_of_forall_mem_support _ _ fun z hz => ?_
  have hp : ∀ i, (kp.2 i).2 = false := by simpa using hkp
  have hinv := OracleComp.simulateQ_run_preservesInv (game P g0 g2) _
    (clean_preserved P g0 g2 kp.2 hp) (A kp) (init acc0 kp)
    ⟨rfl, rfl, by simp [init]⟩ z hz
  simp [hinv.2.1]

/-- `hops` for an attacker that may depend on the draw (it is given the public part). -/
theorem hops_dep {α : Type} (A : Key × (Fin N → R × Bool) → OracleComp (Spec N Msg Obj Out) α)
    (acc0 : Acc) (sample : ProbComp (Key × (Fin N → R × Bool))) (E : α → Prop) {δ : ENNReal}
    (hδ : ∀ i, Pr{let kp ← sample}[(kp.2 i).2 = true] ≤ δ) :
    Pr{let y ← sample >>= fun kp => runG P true false (A kp) acc0 kp}[E y.1] ≤
      Pr{let y ← sample >>= fun kp => runG P false true (A kp) acc0 kp}[E y.1] +
        Pr{let y ← sample >>= fun kp => runG P true false (A kp) acc0 kp}[y.2.forged = true] +
          N * δ := by
  have h4 := prEvent_bind_le_add_of_forall_le sample (fun kp => runG P true false (A kp) acc0 kp)
    (fun kp => runG P false false (A kp) acc0 kp) (fun kp => runG P true false (A kp) acc0 kp)
    (fun y => E y.1) (fun y => E y.1) (fun y => y.2.forged = true)
    fun kp => hop4 P (A kp) (init acc0 kp) E
  have h5 := prEvent_bind_le_add_of_forall_le sample (fun kp => runG P false false (A kp) acc0 kp)
    (fun kp => runG P false true (A kp) acc0 kp) (fun kp => runG P false false (A kp) acc0 kp)
    (fun y => E y.1) (fun y => E y.1) (fun y => y.2.failed = true)
    fun kp => hop5 P (A kp) (init acc0 kp) E
  exact arith h4 h5 ((failed_le_dep P false false A acc0 sample).trans (some_fail_le sample hδ))

theorem arith2 {a b c d e g : ENNReal} (h₁ : a ≤ b + c) (h₂ : b ≤ d + e) (h₃ : c ≤ g) :
    a ≤ d + e + g :=
  calc a ≤ b + c := h₁
    _ ≤ d + e + c := by gcongr
    _ ≤ d + e + g := by gcongr

/-- **The hops backwards**: G2 exceeds G0 by at most a forgery in G0 plus `N · δ`. -/
theorem hops_dep_rev {α : Type}
    (A : Key × (Fin N → R × Bool) → OracleComp (Spec N Msg Obj Out) α)
    (acc0 : Acc) (sample : ProbComp (Key × (Fin N → R × Bool))) (E : α → Prop) {δ : ENNReal}
    (hδ : ∀ i, Pr{let kp ← sample}[(kp.2 i).2 = true] ≤ δ) :
    Pr{let y ← sample >>= fun kp => runG P false true (A kp) acc0 kp}[E y.1] ≤
      Pr{let y ← sample >>= fun kp => runG P true false (A kp) acc0 kp}[E y.1] +
        Pr{let y ← sample >>= fun kp => runG P true false (A kp) acc0 kp}[y.2.forged = true] +
          N * δ := by
  have h5 := prEvent_bind_le_add_of_forall_le sample (fun kp => runG P false true (A kp) acc0 kp)
    (fun kp => runG P false false (A kp) acc0 kp) (fun kp => runG P false true (A kp) acc0 kp)
    (fun y => E y.1) (fun y => E y.1) (fun y => y.2.failed = true)
    fun kp => (agree_failed P).symm.prEvent_simulateQ_run_le_add_bad_left
      (failed_preserved P false true) (A kp) (init acc0 kp) fun z => E z.1
  have h4 := prEvent_bind_le_add_of_forall_le sample (fun kp => runG P false false (A kp) acc0 kp)
    (fun kp => runG P true false (A kp) acc0 kp) (fun kp => runG P true false (A kp) acc0 kp)
    (fun y => E y.1) (fun y => E y.1) (fun y => y.2.forged = true)
    fun kp => ((agree_forged P).symm.prEvent_simulateQ_run_le_add_bad_left
      (forged_preserved P false false) (A kp) (init acc0 kp) fun z => E z.1).trans_eq
        (by rw [← forged_eq P (A kp) (init acc0 kp)]; rfl)
  exact arith2 h5 h4 ((failed_le_dep P false true A acc0 sample).trans (some_fail_le sample hδ))

/-- The lazy start, filled. -/
theorem mk_nil (k : Key) (a : Acc) (p : Fin N → R) :
    mk ({ key := k, used := [], objs := [], acc := a } : LSt Obj Acc Key N) p =
      { key := k, pool := fun j => some (p j), objs := [], acc := a } := by
  simp [mk]

/-- The slim start of a run. -/
theorem proj_init (acc0 : Acc) (kp : Key × (Fin N → R × Bool)) :
    proj (init acc0 kp : St R Obj Acc Key N) =
      { key := kp.1, pool := fun j => some (kp.2 j).1, objs := [], acc := acc0 } := by
  simp [proj, init]

end MaxwellsDemon.Hops

namespace MaxwellsDemon

/-! ## Tables of independent draws -/

/-- **Slices of a table of independent draws, along disjoint slots, are independent tables.** -/
theorem slices {K NB : ℕ} {α γ : Type} (g : ProbComp α) :
    ∀ {C : ℕ} (s : Fin C → Fin NB → Fin K), (∀ j b j' b', s j b = s j' b' → j = j' ∧ b = b') →
      ∀ (Ψ : (Fin C → Fin NB → α) → ProbComp γ),
        (Fin.mOfFn K (fun _ => g) >>= fun u => Ψ (fun j b => u (s j b))) =ᵈ
          (Fin.mOfFn C (fun _ => Fin.mOfFn NB (fun _ => g)) >>= Ψ)
  | 0, s, _, Ψ => by
      simp only [Fin.mOfFn, pure_bind]
      refine (EvalDistEq.bind_right _ fun (u : Fin K → α) =>
        fin0_eq Ψ (fun j b => u (s j b)) (fun j => j.elim0)).trans ?_
      exact (EvalDistEq.bind_const _ _).trans (fin0_eq Ψ _ _)
  | C + 1, s, hs, Ψ => by
      have hcons : ∀ u : Fin K → α, (fun j b => u (s j b)) =
          Fin.cons (fun b => u (s 0 b)) (fun (j : Fin C) b => u (s j.succ b)) := by
        intro u
        funext j
        cases j using Fin.cases with
        | zero => rfl
        | succ j => rfl
      have step : (Fin.mOfFn K (fun _ => g) >>= fun u => Ψ (fun j b => u (s j b))) =ᵈ
          (Fin.mOfFn K (fun _ => g) >>= fun u =>
            Ψ (Fin.cons (fun b => u (s 0 b)) (fun (j : Fin C) b => u (s j.succ b)))) :=
        EvalDistEq.bind_right _ fun u => by rw [hcons u]
      refine step.trans ?_
      refine (mOfFn_read g (s 0) (fun b b' h => (hs 0 b 0 b' h).2)
        (fun ys u => Ψ (Fin.cons ys (fun (j : Fin C) b => u (s j.succ b))))
        (fun ys v i y ⟨b0, hb0⟩ => ?_)).trans ?_
      · have hne : (fun (j : Fin C) b => Function.update v i y (s j.succ b)) =
            fun j b => v (s j.succ b) := by
          funext j b
          refine Function.update_of_ne (fun he => ?_) _ _
          rw [← hb0] at he
          exact Fin.succ_ne_zero j (hs _ _ _ _ he).1
        change Ψ (Fin.cons ys _) = Ψ (Fin.cons ys _)
        rw [hne]
      · refine (EvalDistEq.bind_right _ fun ys => slices g (fun (j : Fin C) b => s j.succ b)
          (fun j b j' b' h => ?_) (fun Y => Ψ (Fin.cons ys Y))).trans ?_
        · obtain ⟨h1, h2⟩ := hs _ _ _ _ h
          exact ⟨Fin.succ_injective _ h1, h2⟩
        · simp only [Fin.mOfFn, bind_assoc, pure_bind]
          exact EvalDistEq.refl _

/-- Two tables drawn one after the other are one table of pairs. -/
theorem mOfFn_zip {α β δ γ : Type} {C : ℕ} (f : Fin C → ProbComp α) (g : Fin C → ProbComp β)
    (h : Fin C → α → β → δ) (F : (Fin C → δ) → ProbComp γ) :
    (Fin.mOfFn C f >>= fun Y => Fin.mOfFn C g >>= fun kk => F (fun j => h j (Y j) (kk j))) =ᵈ
      (Fin.mOfFn C (fun j => f j >>= fun y => g j >>= fun k => pure (h j y k)) >>= F) := by
  have h1 := Fin.mOfFn_bind_evalDistEq f (fun j y => g j >>= fun k => pure (h j y k))
  refine EvalDistEq.trans ?_ (EvalDistEq.bind_left h1 F).symm
  simp only [bind_assoc]
  refine EvalDistEq.bind_right _ fun Y => ?_
  have h2 := Fin.mOfFn_bind_evalDistEq g (fun j k => (pure (h j (Y j) k) : ProbComp δ))
  refine EvalDistEq.trans ?_ (EvalDistEq.bind_left h2 F).symm
  simp only [bind_assoc, Fin.mOfFn_pure, pure_bind]
  exact EvalDistEq.refl _

variable (q : ℕ) [NeZero q] (n ℓ η C K : ℕ) (κ : Fin K → Fin C) (NB : ℕ)

/-- A table of mapped draws is the map of a table of draws. -/
theorem table_map {α β γ : Type} (g : ProbComp α) (f : α → β)
    (F : (Fin C → Fin ℓ → β) → ProbComp γ) :
    (table C ℓ (g >>= fun x => pure (f x)) >>= F) =ᵈ
      (table C ℓ g >>= fun T => F (fun c l => f (T c l))) := by
  have hin : ∀ _c : Fin C, Fin.mOfFn ℓ (fun _ => g >>= fun x => pure (f x)) =ᵈ
      (Fin.mOfFn ℓ (fun _ => g) >>= fun xs => pure (fun l => f (xs l))) := fun _ => by
    refine (Fin.mOfFn_bind_evalDistEq (fun _ => g) (fun _ x => (pure (f x) : ProbComp β))).trans ?_
    simp only [Fin.mOfFn_pure]
    exact EvalDistEq.refl _
  have hout := Fin.mOfFn_evalDistEq hin
  have h2 := Fin.mOfFn_bind_evalDistEq (fun _ : Fin C => Fin.mOfFn ℓ (fun _ => g))
    (fun _ xs => (pure (fun l => f (xs l)) : ProbComp (Fin ℓ → β)))
  simp only [table]
  refine (EvalDistEq.bind_left (hout.trans h2) F).trans ?_
  simp only [bind_assoc, Fin.mOfFn_pure, pure_bind]
  exact EvalDistEq.refl _

/-! ## The protocol's instance -/

/-- What the attacker is given: `A` and the public keys. -/
abbrev Pub := Matrix (Fin n) (Fin n) (ZMod q) × (Fin C → Matrix (Fin ℓ) (Fin n) (ZMod q))

/-- An envelope: its key number, its blocks, its payload and its tag. -/
abbrev Env (G T : Type) := Fin C × (Fin NB → Blk q n ℓ) × G × T

/-- The randomness of one envelope: its key number, its blocks and its key `K = (kp, kr)`. -/
abbrev Rnd (G H : Type) := Fin C × (Fin NB → Blk q n ℓ) × G × H

/-- The protocol's parts that the proof does not look inside. Messages have type `Msg`: all the
messages of one game have one length, as `|m₀| = |m₁|` requires, and the pad `kp` has the length
of a packed message. -/
structure Proto (G H T PSK Acc Msg : Type) where
  /-- How `K = (kp, kr)` is written into the blocks. -/
  encK : G → H → Fin NB → Fin ℓ → ZMod q
  /-- The message packed with its inner tag, whose key is part of `kr` (the bytes of `K` after the
  pad), as bytes of the pad's length: `m ‖ inner tag`. -/
  pack : Msg → H → G
  /-- Block `b` of key `j`'s envelope sits in slot `slot j b`. -/
  slot : Fin C → Fin NB → Fin K
  /-- The tag of an envelope, from the pre-shared key. -/
  tag : PSK → Fin C → (Fin NB → Blk q n ℓ) × G → T
  verify : Pub q n ℓ C × PSK → Env q n ℓ C NB G T → Bool
  gate : Acc → Env q n ℓ C NB G T → Bool
  count : Acc → Env q n ℓ C NB G T → Acc
  retire : Acc → Env q n ℓ C NB G T → Acc

/-- A fresh key `K = (kp, kr)`. -/
def kpkr (G H : Type) [SampleableType G] [SampleableType H] : ProbComp (G × H) := do
  let kp ← ($ᵗ G : ProbComp G)
  let kr ← ($ᵗ H : ProbComp H)
  pure (kp, kr)

/-- One key's secret and error. -/
def secRow : ProbComp ((Fin n → ZMod q) × (Fin n → ZMod q)) := do
  let s ← ProbComp.sampleIID n (cbd q η)
  let e ← ProbComp.sampleIID n (cbd q η)
  pure (s, e)

/-- The public row of a secret and error. -/
def rowOf (A : Matrix (Fin n) (Fin n) (ZMod q)) (se : (Fin n → ZMod q) × (Fin n → ZMod q)) :
    Fin n → ZMod q :=
  Matrix.mulVec A se.1 + se.2

omit [NeZero q] in
theorem realRow_eq (A : Matrix (Fin n) (Fin n) (ZMod q)) :
    realRow q n η A = secRow q n η >>= fun se => pure (rowOf q n A se) := by
  simp only [realRow, secRow, rowOf, bind_assoc, pure_bind]

variable {G H T PSK Acc Msg : Type} [AddGroup G] [SampleableType G] [SampleableType H]
  (pr : Proto q n ℓ C K NB G H T PSK Acc Msg)

/-- The message of world `β`. -/
def pickM (β : Bool) (m : Msg × Msg) : Msg := if β then m.2 else m.1

/-- The honest envelope: the message packed with its inner tag, then padded with `kp`. -/
def encF (β : Bool) (k : Pub q n ℓ C × PSK) (r : Rnd q n ℓ C NB G H) (m : Msg × Msg) :
    Env q n ℓ C NB G T :=
  (r.1, fun b => add1 q n ℓ (r.2.1 b) (pr.encK r.2.2.1 r.2.2.2 b),
    pr.pack (pickM β m) r.2.2.2 + r.2.2.1,
    pr.tag k.2 r.1 (fun b => add1 q n ℓ (r.2.1 b) (pr.encK r.2.2.1 r.2.2.2 b),
      pr.pack (pickM β m) r.2.2.2 + r.2.2.1))

/-- The protocol as a parameter set of `Hops.lean`; delivery shows its status only. -/
def paramsF (β : Bool) :
    Hops.Params (Rnd q n ℓ C NB G H) (Msg × Msg) (Env q n ℓ C NB G T) Acc (Pub q n ℓ C × PSK)
      Unit where
  enc := encF q n ℓ C K NB pr β
  verify := pr.verify
  gate := pr.gate
  count := pr.count
  retire := pr.retire
  read := fun _ => ()

/-- The randomness of key `j`'s envelope when its blocks are uniform. -/
def Dr (j : Fin C) : ProbComp (Rnd q n ℓ C NB G H) := do
  let ys ← Fin.mOfFn NB (fun _ => ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ)))
  let k ← kpkr G H
  pure (j, ys, k)

/-- **Each honest envelope hides its message once its blocks are uniform**: its law is that of
uniform blocks, a uniform payload and their tag. -/
theorem env_canon (β : Bool) (k : Pub q n ℓ C × PSK) (j : Fin C) (m : Msg × Msg) :
    (Dr q n ℓ C NB j >>= fun r => pure (encF q n ℓ C K NB pr β k r m)) =ᵈ
      (Fin.mOfFn NB (fun _ => ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ))) >>= fun ys =>
        ($ᵗ G : ProbComp G) >>= fun g =>
          (pure (j, ys, g, pr.tag k.2 j (ys, g)) : ProbComp (Env q n ℓ C NB G T))) := by
  simp only [Dr, kpkr, encF, bind_assoc, pure_bind]
  -- ys; kp; kr  →  kp; kr; ys
  refine (OracleComp.EvalDistEq.bind_bind_swap _ _ _).trans ?_
  refine (EvalDistEq.bind_right _ fun kp => OracleComp.EvalDistEq.bind_bind_swap _ _ _).trans ?_
  -- uniform blocks shifted by the encoding of `K` are uniform
  refine (EvalDistEq.bind_right _ fun kp => EvalDistEq.bind_right _ fun kr =>
    vec_shift q n ℓ (pr.encK kp kr) (fun ys =>
      (pure (j, ys, pr.pack (pickM β m) kr + kp,
        pr.tag k.2 j (ys, pr.pack (pickM β m) kr + kp)) :
        ProbComp (Env q n ℓ C NB G T)))).trans ?_
  -- kp; kr  →  kr; kp, then kp; ys  →  ys; kp
  refine (OracleComp.EvalDistEq.bind_bind_swap _ _ _).trans ?_
  refine (EvalDistEq.bind_right _ fun kr => OracleComp.EvalDistEq.bind_bind_swap _ _ _).trans ?_
  -- with `kr` fixed, the pad hides the packed message and its inner tag
  refine (EvalDistEq.bind_right _ fun kr => EvalDistEq.bind_right _ fun ys =>
    pad_bind (pr.pack (pickM β m) kr) (fun g =>
      (pure (j, ys, g, pr.tag k.2 j (ys, g)) : ProbComp (Env q n ℓ C NB G T)))).trans ?_
  -- then `kr` is not used
  exact EvalDistEq.bind_const _ _

/-- The failure flag of each key's envelope, from everything the real game draws. -/
abbrev Fl (G H : Type) :=
  Matrix (Fin n) (Fin n) (ZMod q) → (Fin C → Fin ℓ → (Fin n → ZMod q) × (Fin n → ZMod q)) →
    (Fin K → Noise q n ℓ) → (Fin C → G × H) → Fin C → Bool

/-- **The real draw**: `A`, every key's secret and error, the noise of every block, the
pre-shared key, every envelope's `K`, and the failure flags. -/
def sampleF (DK : ProbComp PSK) (fl : Fl q n ℓ C K G H) :
    ProbComp ((Pub q n ℓ C × PSK) × (Fin C → Rnd q n ℓ C NB G H × Bool)) := do
  let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
  let SE ← table C ℓ (secRow q n η)
  let w ← Fin.mOfFn K (fun _ => noise q n ℓ η)
  let psk ← DK
  let kk ← Fin.mOfFn C (fun _ => kpkr G H)
  pure (((A, keysOf q n ℓ C (fun c l => rowOf q n A (SE c l))), psk), fun j =>
    ((j, fun b => blocks q n ℓ C K κ A (keysOf q n ℓ C (fun c l => rowOf q n A (SE c l))) w
      (pr.slot j b), kk j), fl A SE w kk j))

/-- **The real game** G0 (`g0 = true, g2 = false`) and its variants, in world `β`. -/
def exptF (atk : Pub q n ℓ C → OracleComp (Hops.Spec C (Msg × Msg) (Env q n ℓ C NB G T) Unit) Bool)
    (acc0 : Acc) (DK : ProbComp PSK) (fl : Fl q n ℓ C K G H) (g0 g2 β : Bool) :
    ProbComp (Bool × Hops.St (Rnd q n ℓ C NB G H) (Env q n ℓ C NB G T) Acc
      (Pub q n ℓ C × PSK) C) :=
  sampleF q n ℓ η C K κ NB pr DK fl >>= fun kp =>
    Hops.runG (paramsF q n ℓ C K NB pr β) g0 g2 (atk kp.1.1) acc0 kp

/-! ## G2 as a run of the lattice stages -/

/-- Everything after the blocks: the pre-shared key, every `K`, and the slim game. -/
def cont0F (atk : Pub q n ℓ C → OracleComp (Hops.Spec C (Msg × Msg) (Env q n ℓ C NB G T) Unit) Bool)
    (acc0 : Acc) (DK : ProbComp PSK) (β : Bool) (A : Matrix (Fin n) (Fin n) (ZMod q))
    (Bs : Fin C → Matrix (Fin ℓ) (Fin n) (ZMod q)) (tbl : Fin K → Blk q n ℓ) : ProbComp Bool := do
  let psk ← DK
  let kk ← Fin.mOfFn C (fun _ => kpkr G H)
  Prod.fst <$> (simulateQ (Hops.gameP (paramsF q n ℓ C K NB pr β)) (atk (A, Bs))).run
    { key := ((A, Bs), psk), pool := fun j => some (j, fun b => tbl (pr.slot j b), kk j),
      objs := [], acc := acc0 }

/-- Everything after the keys. -/
def contKF (atk : Pub q n ℓ C → OracleComp (Hops.Spec C (Msg × Msg) (Env q n ℓ C NB G T) Unit) Bool)
    (acc0 : Acc) (DK : ProbComp PSK) (β : Bool) (A : Matrix (Fin n) (Fin n) (ZMod q))
    (Bs : Fin C → Matrix (Fin ℓ) (Fin n) (ZMod q)) : ProbComp Bool := do
  let w ← Fin.mOfFn K (fun _ => noise q n ℓ η)
  cont0F q n ℓ C K NB pr atk acc0 DK β A Bs (blocks q n ℓ C K κ A Bs w)

/-- G2 as stage 1's `adv`. -/
def cont1F (atk : Pub q n ℓ C → OracleComp (Hops.Spec C (Msg × Msg) (Env q n ℓ C NB G T) Unit) Bool)
    (acc0 : Acc) (DK : ProbComp PSK) (β : Bool) (v : RowsView q n C ℓ) : ProbComp Bool :=
  contKF q n ℓ η C K κ NB pr atk acc0 DK β v.1 (keysOf q n ℓ C v.2)

/-- G2 as stage 2's `adv`. -/
def cont2F (atk : Pub q n ℓ C → OracleComp (Hops.Spec C (Msg × Msg) (Env q n ℓ C NB G T) Unit) Bool)
    (acc0 : Acc) (DK : ProbComp PSK) (β : Bool) (v : BlocksView q n ℓ C K) : ProbComp Bool :=
  cont0F q n ℓ C K NB pr atk acc0 DK β v.1 v.2.1 v.2.2

variable (atk : Pub q n ℓ C → OracleComp (Hops.Spec C (Msg × Msg) (Env q n ℓ C NB G T) Unit) Bool)
  (acc0 : Acc) (DK : ProbComp PSK) (fl : Fl q n ℓ C K G H)

/-- **G2's output is a run of stage 1's `adv`**: no failure flags and no secrets are left. -/
theorem g2_out (β : Bool) :
    (Prod.fst <$> exptF q n ℓ η C K κ NB pr atk acc0 DK fl false true β) =ᵈ
      (hyb q n η C ℓ 0 >>= cont1F q n ℓ η C K κ NB pr atk acc0 DK β) := by
  have hs : Hops.statusOnly (paramsF q n ℓ C K NB pr β) = paramsF q n ℓ C K NB pr β := rfl
  have key : ∀ kp : (Pub q n ℓ C × PSK) × (Fin C → Rnd q n ℓ C NB G H × Bool),
      (Prod.fst <$> Hops.runG (paramsF q n ℓ C K NB pr β) false true (atk kp.1.1) acc0 kp) =ᵈ
        (Prod.fst <$> (simulateQ (Hops.gameP (paramsF q n ℓ C K NB pr β)) (atk kp.1.1)).run
          (Hops.proj (Hops.init acc0 kp))) := fun kp => by
    have h := EvalDistEq.map_congr Prod.fst
      (Hops.g2_proj (paramsF q n ℓ C K NB pr β) (atk kp.1.1) (Hops.init acc0 kp))
    refine EvalDistEq.trans ?_ h
    simp only [Functor.map_map, hs, Hops.runG]
    exact EvalDistEq.refl _
  simp only [exptF, map_bind]
  refine (EvalDistEq.bind_right _ key).trans ?_
  simp only [sampleF, Hops.proj_init, hyb, cont1F, contKF, cont0F, bind_assoc, pure_bind,
    select_zero]
  refine EvalDistEq.bind_right _ fun A => ?_
  rw [realRow_eq]
  refine EvalDistEq.trans ?_ (table_map ℓ C (secRow q n η) (rowOf q n A) _).symm
  refine EvalDistEq.bind_right _ fun SE => ?_
  exact (EvalDistEq.bind_const _ _).symm

/-- Stage 1 ends where stage 2 starts. -/
theorem midF_eq (β : Bool) :
    (hyb q n η C ℓ (C * ℓ) >>= cont1F q n ℓ η C K κ NB pr atk acc0 DK β) =ᵈ
      (hyb2 q n ℓ η C K κ 0 >>= cont2F q n ℓ C K NB pr atk acc0 DK β) := by
  have h1 : (hyb q n η C ℓ (C * ℓ) >>= cont1F q n ℓ η C K κ NB pr atk acc0 DK β) =ᵈ
      (do
        let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
        let U ← table C ℓ ($ᵗ (Fin n → ZMod q) : ProbComp (Fin n → ZMod q))
        contKF q n ℓ η C K κ NB pr atk acc0 DK β A (keysOf q n ℓ C U)) := by
    simp only [hyb, cont1F, bind_assoc, pure_bind, select_all]
    refine EvalDistEq.bind_right _ fun A => ?_
    exact EvalDistEq.bind_const _ _
  have h2 : (hyb2 q n ℓ η C K κ 0 >>= cont2F q n ℓ C K NB pr atk acc0 DK β) =ᵈ
      (do
        let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
        let Bs ← Fin.mOfFn C (fun _ => keySamp q n ℓ)
        contKF q n ℓ η C K κ NB pr atk acc0 DK β A Bs) := by
    simp only [hyb2, cont2F, contKF, bind_assoc, pure_bind, selectB_zero]
    refine EvalDistEq.bind_right _ fun A => EvalDistEq.bind_right _ fun Bs =>
      EvalDistEq.bind_right _ fun w => ?_
    exact EvalDistEq.bind_const _ _
  refine h1.trans ?_
  refine EvalDistEq.trans ?_ h2.symm
  refine EvalDistEq.bind_right _ fun A => ?_
  exact keys_bind q n ℓ C (contKF q n ℓ η C K κ NB pr atk acc0 DK β A)

/-- **The last hybrid hides the message.** With every block uniform, G2 has the law of the lazy
game of world `false`, whichever world it is in. -/
theorem lastF (hκ : ∀ j b, κ (pr.slot j b) = j) (hinj : ∀ j, Function.Injective (pr.slot j))
    (β : Bool) :
    (hyb2 q n ℓ η C K κ K >>= cont2F q n ℓ C K NB pr atk acc0 DK β) =ᵈ
      (do
        let A ← $ᵗ Matrix (Fin n) (Fin n) (ZMod q)
        let Bs ← Fin.mOfFn C (fun _ => keySamp q n ℓ)
        let _w ← Fin.mOfFn K (fun _ => noise q n ℓ η)
        let psk ← DK
        Prod.fst <$> (simulateQ (Hops.gameL (paramsF q n ℓ C K NB pr false) (Dr q n ℓ C NB))
          (atk (A, Bs))).run
          ({ key := ((A, Bs), psk), used := [], objs := [], acc := acc0 } :
            Hops.LSt (Env q n ℓ C NB G T) Acc (Pub q n ℓ C × PSK) C)) := by
  have hjoint : ∀ j b j' b', pr.slot j b = pr.slot j' b' → j = j' ∧ b = b' := by
    intro j b j' b' h
    have hjj : j = j' := by
      have := congrArg κ h
      rwa [hκ, hκ] at this
    subst hjj
    exact ⟨rfl, hinj j h⟩
  have hide : ∀ (k : Pub q n ℓ C × PSK) (j : Fin C) (m : Msg × Msg),
      (Dr q n ℓ C NB j >>= fun r => pure ((paramsF q n ℓ C K NB pr β).enc k r m)) =ᵈ
        (Dr q n ℓ C NB j >>= fun r => pure ((paramsF q n ℓ C K NB pr false).enc k r m)) :=
    fun k j m => (env_canon q n ℓ C K NB pr β k j m).trans
      (env_canon q n ℓ C K NB pr false k j m).symm
  simp only [hyb2, cont2F, cont0F, bind_assoc, pure_bind, selectB_all]
  refine EvalDistEq.bind_right _ fun A => EvalDistEq.bind_right _ fun Bs =>
    EvalDistEq.bind_right _ fun w => ?_
  -- u; psk  →  psk; u
  refine (OracleComp.EvalDistEq.bind_bind_swap _ _ _).trans ?_
  refine EvalDistEq.bind_right _ fun psk => ?_
  -- the slices of the uniform table are independent uniform blocks, one set per key
  refine (slices ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ)) pr.slot hjoint (fun Y =>
    Fin.mOfFn C (fun _ => kpkr G H) >>= fun kk =>
      Prod.fst <$> (simulateQ (Hops.gameP (paramsF q n ℓ C K NB pr β)) (atk (A, Bs))).run
        { key := ((A, Bs), psk), pool := fun j => some (j, Y j, kk j), objs := [],
          acc := acc0 })).trans ?_
  refine (mOfFn_zip (fun _ => Fin.mOfFn NB (fun _ => ($ᵗ Blk q n ℓ : ProbComp (Blk q n ℓ))))
    (fun _ => kpkr G H) (fun j y k => (j, y, k)) (fun p =>
      Prod.fst <$> (simulateQ (Hops.gameP (paramsF q n ℓ C K NB pr β)) (atk (A, Bs))).run
        { key := ((A, Bs), psk), pool := fun j => some (p j), objs := [], acc := acc0 })).trans ?_
  -- draw each key's randomness when it is used, then let each envelope hide its message
  have hsl := Hops.slim_lazy (paramsF q n ℓ C K NB pr β) (Dr q n ℓ C NB) (atk (A, Bs))
    ({ key := ((A, Bs), psk), used := [], objs := [], acc := acc0 } :
      Hops.LSt (Env q n ℓ C NB G T) Acc (Pub q n ℓ C × PSK) C)
  have hh := EvalDistEq.map_congr Prod.fst (Hops.lazy_hide (paramsF q n ℓ C K NB pr β)
    (paramsF q n ℓ C K NB pr false) (Dr q n ℓ C NB) rfl rfl rfl hide (atk (A, Bs))
    ({ key := ((A, Bs), psk), used := [], objs := [], acc := acc0 } :
      Hops.LSt (Env q n ℓ C NB G T) Acc (Pub q n ℓ C × PSK) C))
  refine EvalDistEq.trans ?_ (hsl.trans hh)
  simp only [Hops.fill, Hops.mk_nil, bind_assoc, pure_bind, map_bind]
  exact EvalDistEq.refl _

/-- **Stages 1 and 2 and the last hybrid**: G2's outputs in the two worlds are within the summed
LWE advantages of the reductions of both stages, in both worlds. -/
theorem main_bound_F (hκ : ∀ j b, κ (pr.slot j b) = j)
    (hinj : ∀ j, Function.Injective (pr.slot j)) :
    (𝒟[hyb q n η C ℓ 0 >>= cont1F q n ℓ η C K κ NB pr atk acc0 DK false]).boolDist
        𝒟[hyb q n η C ℓ 0 >>= cont1F q n ℓ η C K κ NB pr atk acc0 DK true] ≤
      ((∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1F q n ℓ η C K κ NB pr atk acc0 DK false))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2F q n ℓ C K NB pr atk acc0 DK false))) +
      ((∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1F q n ℓ η C K κ NB pr atk acc0 DK true))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2F q n ℓ C K NB pr atk acc0 DK true))) := by
  have side : ∀ β : Bool,
      (𝒟[hyb q n η C ℓ 0 >>= cont1F q n ℓ η C K κ NB pr atk acc0 DK β]).boolDist
          𝒟[hyb2 q n ℓ η C K κ K >>= cont2F q n ℓ C K NB pr atk acc0 DK β] ≤
        (∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1F q n ℓ η C K κ NB pr atk acc0 DK β))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2F q n ℓ C K NB pr atk acc0 DK β)) := by
    intro β
    refine (Measure.boolDist_triangle _
      𝒟[hyb q n η C ℓ (C * ℓ) >>= cont1F q n ℓ η C K κ NB pr atk acc0 DK β] _).trans ?_
    refine add_le_add (stage1 q n η C ℓ _) ?_
    rw [(midF_eq q n ℓ η C K κ NB pr atk acc0 DK β).evalDist_eq]
    exact stage2 q n ℓ η C K κ _
  have last : 𝒟[hyb2 q n ℓ η C K κ K >>= cont2F q n ℓ C K NB pr atk acc0 DK false] =
      𝒟[hyb2 q n ℓ η C K κ K >>= cont2F q n ℓ C K NB pr atk acc0 DK true] :=
    ((lastF q n ℓ η C K κ NB pr atk acc0 DK hκ hinj false).trans
      (lastF q n ℓ η C K κ NB pr atk acc0 DK hκ hinj true).symm).evalDist_eq
  refine (Measure.boolDist_triangle _
    𝒟[hyb2 q n ℓ η C K κ K >>= cont2F q n ℓ C K NB pr atk acc0 DK false] _).trans ?_
  refine add_le_add (side false) ?_
  rw [last, Measure.boolDist_comm]
  exact side true

theorem arith3 {a b c d e f g x : ENNReal} (h0 : a ≤ b + c + g) (hL : b ≤ d + x)
    (h1 : d ≤ e + f + g) : a ≤ e + (c + f) + 2 * g + x :=
  calc a ≤ b + c + g := h0
    _ ≤ d + x + c + g := by gcongr
    _ ≤ e + f + g + x + c + g := by gcongr
    _ = e + (c + f) + 2 * g + x := by ring

/-- G2's probability of output `true` is the mass of `true` of stage 1's run. -/
theorem g2_prob (β : Bool) :
    Pr{let y ← exptF q n ℓ η C K κ NB pr atk acc0 DK fl false true β}[y.1 = true] =
      𝒟[hyb q n η C ℓ 0 >>= cont1F q n ℓ η C K κ NB pr atk acc0 DK β] {true} := by
  have e1 : Pr{let y ← exptF q n ℓ η C K κ NB pr atk acc0 DK fl false true β}[y.1 = true] =
      prEvent ((fun b => b = true) <$>
        (Prod.fst <$> exptF q n ℓ η C K κ NB pr atk acc0 DK fl false true β)) := by
    rw [Functor.map_map]
  rw [e1, (g2_out q n ℓ η C K κ NB pr atk acc0 DK fl β).prEvent_eq,
    prEvent_eq_evalDist_singleton]

/-- **The whole argument.** In the real game G0, the attacker outputs `true` in world `false` at
most as often as in world `true`, plus the probability of a forgery in each world, plus twice
`C · δ` (decryption failures), plus the summed LWE advantages of the reductions of stages 1 and 2
in both worlds. The same holds with the worlds swapped (swap the roles in `encF` and apply this
theorem again). -/
theorem final (hκ : ∀ j b, κ (pr.slot j b) = j) (hinj : ∀ j, Function.Injective (pr.slot j))
    {δ : ENNReal}
    (hδ : ∀ i, Pr{let kp ← sampleF q n ℓ η C K κ NB pr DK fl}[(kp.2 i).2 = true] ≤ δ) :
    Pr{let y ← exptF q n ℓ η C K κ NB pr atk acc0 DK fl true false false}[y.1 = true] ≤
      Pr{let y ← exptF q n ℓ η C K κ NB pr atk acc0 DK fl true false true}[y.1 = true] +
        (Pr{let y ← exptF q n ℓ η C K κ NB pr atk acc0 DK fl true false false}[y.2.forged = true] +
          Pr{let y ← exptF q n ℓ η C K κ NB pr atk acc0 DK fl true false true}[y.2.forged = true]) +
        2 * (C * δ) +
      (((∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1F q n ℓ η C K κ NB pr atk acc0 DK false))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2F q n ℓ C K NB pr atk acc0 DK false))) +
      ((∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1F q n ℓ η C K κ NB pr atk acc0 DK true))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2F q n ℓ C K NB pr atk acc0 DK true)))) := by
  have h0 := Hops.hops_dep (paramsF q n ℓ C K NB pr false) (fun kp => atk kp.1.1) acc0
    (sampleF q n ℓ η C K κ NB pr DK fl) (fun b => b = true) hδ
  have h1 := Hops.hops_dep_rev (paramsF q n ℓ C K NB pr true) (fun kp => atk kp.1.1) acc0
    (sampleF q n ℓ η C K κ NB pr DK fl) (fun b => b = true) hδ
  have hL : Pr{let y ← exptF q n ℓ η C K κ NB pr atk acc0 DK fl false true false}[y.1 = true] ≤
      Pr{let y ← exptF q n ℓ η C K κ NB pr atk acc0 DK fl false true true}[y.1 = true] +
      (((∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1F q n ℓ η C K κ NB pr atk acc0 DK false))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2F q n ℓ C K NB pr atk acc0 DK false))) +
      ((∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1F q n ℓ η C K κ NB pr atk acc0 DK true))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2F q n ℓ C K NB pr atk acc0 DK true)))) := by
    rw [g2_prob q n ℓ η C K κ NB pr atk acc0 DK fl false,
      g2_prob q n ℓ η C K κ NB pr atk acc0 DK fl true]
    exact (Measure.boolDist_le_iff.1
      (main_bound_F q n ℓ η C K κ NB pr atk acc0 DK hκ hinj)).1
  exact arith3 h0 hL h1

end MaxwellsDemon
