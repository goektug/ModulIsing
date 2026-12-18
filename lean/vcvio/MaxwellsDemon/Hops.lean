/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/

import VCVio.OracleComp.SimSemantics.StateT.UntilBad
import VCVio.OracleComp.ProbComp.Basic

/-!
# Maxwell's Demon: the authentication and correctness hops (PROOF.md sections 4 and 5)

The attacker is any oracle computation `A`, adaptive, with its own coin flips. It can ask an
honest party to make an object for a message of its choice under a conversation number of its
choice, each number once (`produce`), and hand the honest party any object (`deliver`). It sees
what happens: delivered (with what the object yields), a decryption failure, rejected, or refused
before the tag check.

**Pre-sampling (section 5).** The randomness of every honest object is drawn before the attacker
runs, together with a flag that says whether that object would fail to decrypt (`pool`). The
attacker chooses messages, and which objects to deliver, after seeing everything so far; it never
chooses the randomness or the flag.

**The three games.** Every game first asks the rejection accounting whether to refuse the object
before the tag check (`gate`: rate limits, failure caps, retired numbers). Then:

* `G0 = game P true false`, the real protocol: honest objects are delivered, or fail if their
  flag says so; any other object goes through the tag check, and is delivered if its tag passes.
* `G1 = game P false false`: any other object is rejected, without its tag deciding anything,
  and **counted exactly as a failed tag is counted in G0** (`count`). The tag is still computed,
  only to set the ghost flag `forged`, which nothing the attacker sees depends on.
* `G2 = game P false true`: also an honest object that would fail is delivered as if it had
  decrypted; the ghost flag `failed` records that this happened.

**Results.**

* `hop4`: what the attacker outputs in G0 and in G1 differs by at most the probability of
  `forged` (identical until bad, VCVio's `QueryImpl.AgreeUntilBad`); `forged_eq`: that
  probability is the same in both games, so it can be bounded in G1, where the attacker's view
  does not depend on the tag check.
* `hop5`: G1 and G2 differ by at most the probability of `failed`.
* `failed_le`, `some_fail_le`: `failed` needs some pre-drawn flag to be set, whatever the attacker
  chooses, so its probability is at most `N · δ` when each flag is set with probability at most
  `δ` (union bound). This is the pre-sampling argument: adaptive choice of which keys to use
  cannot beat the union bound over all keys made.
* `hops`: G0 and G2 differ by at most `Pr[forged] + N · δ`; `hops_status` for the protocol's
  instance, where delivery shows its status only.

**What is not checked here.** That `maxwells_demon.py` implements this model (docs/PROOF_TO_CODE.md
traces it). The abstract `enc`, `verify`, `gate`, `count`, `read` and `retire` stand for the code's
functions: the results hold for every choice of them, so any accounting rule works as long as both
games use it. The bound on `Pr[forged]` (`Tag.lean` counts it for one chunk; that the attacker's
view leaves the tag key uniform is argued on paper) and the per-object failure probability `δ =
2^-296.46` (tools/failure_bound.py). An object that passes the tag check retires its conversation
number (`retire`), as the code erases the key after the first envelope that passes, whether it then
decrypts or not; `gate` refuses a retired number, so a replay is refused. The sender's check of
offered public keys has the same shape, with keys as the objects.

Build (inside the VCVio clone): `lake env lean MaxwellsDemon/Hops.lean`.
-/

open OracleSpec OracleComp

noncomputable section

namespace MaxwellsDemon.Hops

/-! ## Handlers that draw nothing themselves -/

section det

variable {ι : Type} {spec : OracleSpec ι} {σ : Type}

/-- The handler that answers query `t` in state `s` with `g t s`, drawing nothing. -/
def det (g : (t : spec.Domain) → σ → spec.Range t × σ) : QueryImpl spec (StateT σ ProbComp) where
  toFun t := StateT.mk fun s => pure (g t s)

theorem det_run (g : (t : spec.Domain) → σ → spec.Range t × σ) (t : spec.Domain) (s : σ) :
    (det g t).run s = pure (g t s) := rfl

theorem det_preservesInv (g : (t : spec.Domain) → σ → spec.Range t × σ) (Inv : σ → Prop)
    (h : ∀ t s, Inv s → Inv (g t s).2) : QueryImpl.PreservesInv (det g) Inv := by
  intro t s hs z hz
  rw [det_run, mem_support_pure_iff] at hz
  rw [hz]
  exact h t s hs

theorem det_agree (g₁ g₂ : (t : spec.Domain) → σ → spec.Range t × σ) (bad : σ → Prop)
    (h : ∀ t s, ¬bad s → g₁ t s = g₂ t s ∨ (bad (g₁ t s).2 ∧ bad (g₂ t s).2)) :
    QueryImpl.AgreeUntilBad (det g₁) (det g₂) bad := by
  refine QueryImpl.AgreeUntilBad.of_run_eq_or_bad fun t s hs => ?_
  rw [det_run, det_run]
  rcases h t s hs with he | ⟨h₁, h₂⟩
  · exact Or.inl (by rw [he])
  · refine Or.inr ⟨fun z hz => ?_, fun z hz => ?_⟩
    · rw [mem_support_pure_iff] at hz
      rw [hz]
      exact h₁
    · rw [mem_support_pure_iff] at hz
      rw [hz]
      exact h₂

end det

/-- The attacker's own coin flips: answered by the uniform oracle, the state untouched. -/
abbrev coins (σ : Type) : QueryImpl unifSpec (StateT σ ProbComp) :=
  (QueryImpl.id' unifSpec).liftTarget (StateT σ ProbComp)

theorem coins_preservesInv (σ : Type) (Inv : σ → Prop) : QueryImpl.PreservesInv (coins σ) Inv := by
  intro t s hs z hz
  exact StateT.preservesInv_monadLift _ Inv s hs z hz

/-! ## The model -/

/-- What the attacker sees when it hands an object to the honest party. -/
inductive Outcome (Out : Type) where
  | delivered (o : Out)
  | failure
  | rejected
  | refused

/-- The parts of the protocol that the hops do not look inside. -/
structure Params (R Msg Obj Acc Key Out : Type) where
  /-- The honest object made from the pre-shared key, pre-drawn randomness and a message (the key
  gives the tags). -/
  enc : Key → R → Msg → Obj
  /-- The tag check under the pre-shared key. -/
  verify : Key → Obj → Bool
  /-- Refuse before the tag check: rate limits, failure caps, retired numbers. -/
  gate : Acc → Obj → Bool
  /-- The accounting of one rejected object. -/
  count : Acc → Obj → Acc
  /-- The accounting of an object that passed the tag check: its conversation number is retired,
  as the code erases the key after the first envelope that passes (`gate` then refuses it). -/
  retire : Acc → Obj → Acc
  /-- What a delivered object yields. -/
  read : Obj → Out

/-- The honest party's state, with the two ghost flags of the hops. -/
structure St (R Obj Acc Key : Type) (N : ℕ) where
  key : Key
  /-- The randomness of the `N` honest objects, drawn in advance, each with its failure flag:
  entry `j` belongs to conversation number `j` (one envelope per key, A3). -/
  pool : Fin N → R × Bool
  /-- The conversation numbers already used. -/
  used : List (Fin N)
  /-- The honest objects made so far, with their failure flags. -/
  made : List (Obj × Bool)
  acc : Acc
  forged : Bool
  failed : Bool

variable {R Msg Obj Acc Key Out : Type} {N : ℕ} (P : Params R Msg Obj Acc Key Out)

/-- Make an honest object for the message `jm.2` under the conversation number `jm.1`, which the
attacker chooses; each number is used at most once. -/
def produce (jm : Fin N × Msg) (s : St R Obj Acc Key N) : Option Obj × St R Obj Acc Key N :=
  if jm.1 ∈ s.used then (none, s)
  else
    (some (P.enc s.key (s.pool jm.1).1 jm.2),
      { s with used := jm.1 :: s.used,
               made := (P.enc s.key (s.pool jm.1).1 jm.2, (s.pool jm.1).2) :: s.made })

open Classical in
/-- Hand the object `x` to the honest party. `g0`: forged objects are delivered (the real game);
`g2`: failing honest objects are delivered. -/
def deliver (g0 g2 : Bool) (x : Obj) (s : St R Obj Acc Key N) :
    Outcome Out × St R Obj Acc Key N :=
  if P.gate s.acc x then (.refused, s)
  else if (x, true) ∈ s.made then
    ((if g2 then .delivered (P.read x) else .failure),
      { s with acc := P.retire s.acc x, failed := true })
  else if (x, false) ∈ s.made then (.delivered (P.read x), { s with acc := P.retire s.acc x })
  else if P.verify s.key x then
    (if g0 then (.delivered (P.read x), { s with acc := P.retire s.acc x, forged := true })
      else (.rejected, { s with acc := P.count s.acc x, forged := true }))
  else (.rejected, { s with acc := P.count s.acc x })

/-- The attacker's oracles: its coins, `produce` (it names the conversation number) and
`deliver`. -/
abbrev Spec (N : ℕ) (Msg Obj Out : Type) :=
  unifSpec + (((Fin N × Msg) →ₒ Option Obj) + (Obj →ₒ Outcome Out))

/-- The game: `G0 = game P true false`, `G1 = game P false false`, `G2 = game P false true`. -/
abbrev game (g0 g2 : Bool) :
    QueryImpl (Spec N Msg Obj Out) (StateT (St R Obj Acc Key N) ProbComp) :=
  coins (St R Obj Acc Key N) +
    (det (spec := ((Fin N × Msg) →ₒ Option Obj)) (σ := St R Obj Acc Key N)
        (fun m (s : St R Obj Acc Key N) => produce P m s) +
      det (spec := (Obj →ₒ Outcome Out)) (σ := St R Obj Acc Key N)
        (fun x (s : St R Obj Acc Key N) => deliver P g0 g2 x s))

/-- The start: the pre-drawn key and pool, nothing made, both ghost flags down. -/
def init (acc0 : Acc) (kp : Key × (Fin N → R × Bool)) : St R Obj Acc Key N :=
  { key := kp.1, pool := kp.2, used := [], made := [], acc := acc0, forged := false,
    failed := false }

/-- One run of a game from a pre-drawn key and pool. -/
def runG {α : Type} (g0 g2 : Bool) (A : OracleComp (Spec N Msg Obj Out) α) (acc0 : Acc)
    (kp : Key × (Fin N → R × Bool)) : ProbComp (α × St R Obj Acc Key N) :=
  (simulateQ (game P g0 g2) A).run (init acc0 kp)

/-! ## The ghost flags stay up -/

theorem forged_preserved (g0 g2 : Bool) :
    QueryImpl.PreservesInv (game P g0 g2 (N := N))
      (fun s : St R Obj Acc Key N => s.forged = true) := by
  refine QueryImpl.PreservesInv.add (coins_preservesInv _ _) (QueryImpl.PreservesInv.add ?_ ?_)
  · exact det_preservesInv _ _ fun m s hs => by
      simp only [produce]
      split_ifs <;> simp_all
  · exact det_preservesInv _ _ fun x s hs => by
      simp only [deliver]
      split_ifs <;> simp_all

theorem failed_preserved (g0 g2 : Bool) :
    QueryImpl.PreservesInv (game P g0 g2 (N := N))
      (fun s : St R Obj Acc Key N => s.failed = true) := by
  refine QueryImpl.PreservesInv.add (coins_preservesInv _ _) (QueryImpl.PreservesInv.add ?_ ?_)
  · exact det_preservesInv _ _ fun m s hs => by
      simp only [produce]
      split_ifs <;> simp_all
  · exact det_preservesInv _ _ fun x s hs => by
      simp only [deliver]
      split_ifs <;> simp_all

/-- With no failure flag in the pool, `failed` never goes up. -/
theorem clean_preserved (g0 g2 : Bool) (p : Fin N → R × Bool) (hp : ∀ i, (p i).2 = false) :
    QueryImpl.PreservesInv (game P g0 g2 (N := N))
      (fun s : St R Obj Acc Key N =>
        s.pool = p ∧ s.failed = false ∧ ∀ y ∈ s.made, y.2 = false) := by
  refine QueryImpl.PreservesInv.add (coins_preservesInv _ _) (QueryImpl.PreservesInv.add ?_ ?_)
  · refine det_preservesInv _ _ fun m s hs => ?_
    obtain ⟨h1, h2, h3⟩ := hs
    simp only [produce]
    split_ifs with h
    · exact ⟨h1, h2, h3⟩
    · refine ⟨h1, h2, ?_⟩
      intro y hy
      rcases List.mem_cons.1 hy with rfl | hy
      · change (s.pool m.1).2 = false
        rw [h1]
        exact hp _
      · exact h3 y hy
  · refine det_preservesInv _ _ fun x s hs => ?_
    obtain ⟨h1, h2, h3⟩ := hs
    have hx : (x, true) ∉ s.made := fun hm => by simpa using h3 _ hm
    simp only [deliver]
    split_ifs <;> simp_all

/-! ## Agreement until the ghost flags go up -/

theorem agree_forged :
    QueryImpl.AgreeUntilBad (game P true false (N := N)) (game P false false)
      (fun s : St R Obj Acc Key N => s.forged = true) := by
  refine QueryImpl.AgreeUntilBad.add (QueryImpl.AgreeUntilBad.of_run_eq fun _ _ _ => rfl)
    (QueryImpl.AgreeUntilBad.add (QueryImpl.AgreeUntilBad.of_run_eq fun _ _ _ => rfl) ?_)
  refine det_agree _ _ _ fun x s hs => ?_
  simp only [deliver]
  split_ifs <;> simp_all

theorem agree_failed :
    QueryImpl.AgreeUntilBad (game P false false (N := N)) (game P false true)
      (fun s : St R Obj Acc Key N => s.failed = true) := by
  refine QueryImpl.AgreeUntilBad.add (QueryImpl.AgreeUntilBad.of_run_eq fun _ _ _ => rfl)
    (QueryImpl.AgreeUntilBad.add (QueryImpl.AgreeUntilBad.of_run_eq fun _ _ _ => rfl) ?_)
  refine det_agree _ _ _ fun x s hs => ?_
  simp only [deliver]
  split_ifs <;> simp_all

/-! ## The hops -/

/-- **Section 4.** From any start, G0 and G1 give every event of the attacker's output
probabilities that differ by at most the probability of a forgery. -/
theorem hop4 {α : Type} (A : OracleComp (Spec N Msg Obj Out) α) (s₀ : St R Obj Acc Key N)
    (E : α → Prop) :
    Pr{let z ← (simulateQ (game P true false) A).run s₀}[E z.1] ≤
      Pr{let z ← (simulateQ (game P false false) A).run s₀}[E z.1] +
        Pr{let z ← (simulateQ (game P true false) A).run s₀}[z.2.forged = true] :=
  (agree_forged P).prEvent_simulateQ_run_le_add_bad_left (forged_preserved P true false) A s₀
    fun z => E z.1

/-- A forgery is equally likely in G0 and in G1. -/
theorem forged_eq {α : Type} (A : OracleComp (Spec N Msg Obj Out) α) (s₀ : St R Obj Acc Key N) :
    Pr{let z ← (simulateQ (game P true false) A).run s₀}[z.2.forged = true] =
      Pr{let z ← (simulateQ (game P false false) A).run s₀}[z.2.forged = true] :=
  (agree_forged P).prEvent_simulateQ_run_bad_eq (forged_preserved P true false)
    (forged_preserved P false false) A s₀

/-- **Section 5.** From any start, G1 and G2 differ by at most the probability that a failing
honest object is delivered. -/
theorem hop5 {α : Type} (A : OracleComp (Spec N Msg Obj Out) α) (s₀ : St R Obj Acc Key N)
    (E : α → Prop) :
    Pr{let z ← (simulateQ (game P false false) A).run s₀}[E z.1] ≤
      Pr{let z ← (simulateQ (game P false true) A).run s₀}[E z.1] +
        Pr{let z ← (simulateQ (game P false false) A).run s₀}[z.2.failed = true] :=
  (agree_failed P).prEvent_simulateQ_run_le_add_bad_left (failed_preserved P false false) A s₀
    fun z => E z.1

/-- **Pre-sampling.** Whatever the attacker does, a failing honest object can be delivered only
if some pre-drawn flag is set. -/
theorem failed_le {α : Type} (A : OracleComp (Spec N Msg Obj Out) α) (acc0 : Acc)
    (sample : ProbComp (Key × (Fin N → R × Bool))) :
    Pr{let y ← sample >>= runG P false false A acc0}[y.2.failed = true] ≤
      Pr{let kp ← sample}[∃ i, (kp.2 i).2 = true] := by
  refine (prEvent_bind_le_prEvent_mul_of_forall_le sample (runG P false false A acc0)
    (fun kp => ∃ i, (kp.2 i).2 = true) (fun y => y.2.failed = true) (ε := 1)
    (fun _ _ => prEvent_le_one _) fun kp hkp => ?_).trans (le_of_eq (mul_one _))
  refine prEvent_eq_zero_of_forall_mem_support _ _ fun z hz => ?_
  have hp : ∀ i, (kp.2 i).2 = false := by simpa using hkp
  have hinv := OracleComp.simulateQ_run_preservesInv (game P false false) _
    (clean_preserved P false false kp.2 hp) A (init acc0 kp)
    ⟨rfl, rfl, by simp [init]⟩ z hz
  simp [hinv.2.1]

/-- The union bound over the `N` pre-drawn flags. -/
theorem some_fail_le (sample : ProbComp (Key × (Fin N → R × Bool))) {δ : ENNReal}
    (hδ : ∀ i, Pr{let kp ← sample}[(kp.2 i).2 = true] ≤ δ) :
    Pr{let kp ← sample}[∃ i, (kp.2 i).2 = true] ≤ N * δ := by
  refine (prEvent_mono _ _ _ fun kp h => ?_).trans
    ((prEvent_exists_finset_le Finset.univ sample fun i kp => (kp.2 i).2 = true).trans ?_)
  · obtain ⟨i, hi⟩ := h
    exact ⟨i, Finset.mem_univ _, hi⟩
  · calc ∑ i ∈ (Finset.univ : Finset (Fin N)), Pr{let kp ← sample}[(kp.2 i).2 = true]
        ≤ ∑ _i ∈ (Finset.univ : Finset (Fin N)), δ := Finset.sum_le_sum fun i _ => hδ i
      _ = N * δ := by simp

theorem arith {a b c d e g : ENNReal} (h₁ : a ≤ b + c) (h₂ : b ≤ d + e) (h₃ : e ≤ g) :
    a ≤ d + c + g :=
  calc a ≤ b + c := h₁
    _ ≤ d + e + c := by gcongr
    _ ≤ d + g + c := by gcongr
    _ = d + c + g := add_right_comm _ _ _

/-- **Sections 4 and 5 together.** For every attacker and every event of its output, with the
key and the pool drawn by `sample` and each failure flag set with probability at most `δ`:
`Pr_G0[E] ≤ Pr_G2[E] + Pr_G0[forged] + N · δ`. -/
theorem hops {α : Type} (A : OracleComp (Spec N Msg Obj Out) α) (acc0 : Acc)
    (sample : ProbComp (Key × (Fin N → R × Bool))) (E : α → Prop) {δ : ENNReal}
    (hδ : ∀ i, Pr{let kp ← sample}[(kp.2 i).2 = true] ≤ δ) :
    Pr{let y ← sample >>= runG P true false A acc0}[E y.1] ≤
      Pr{let y ← sample >>= runG P false true A acc0}[E y.1] +
        Pr{let y ← sample >>= runG P true false A acc0}[y.2.forged = true] + N * δ := by
  have h4 := prEvent_bind_le_add_of_forall_le sample (runG P true false A acc0)
    (runG P false false A acc0) (runG P true false A acc0) (fun y => E y.1) (fun y => E y.1)
    (fun y => y.2.forged = true) fun kp => hop4 P A (init acc0 kp) E
  have h5 := prEvent_bind_le_add_of_forall_le sample (runG P false false A acc0)
    (runG P false true A acc0) (runG P false false A acc0) (fun y => E y.1) (fun y => E y.1)
    (fun y => y.2.failed = true) fun kp => hop5 P A (init acc0 kp) E
  exact arith h4 h5 ((failed_le P A acc0 sample).trans (some_fail_le sample hδ))

/-! ## The protocol's instance: delivery shows its status only -/

/-- The parameters with delivery showing only its status, as in the protocol (PROOF.md section 3):
showing the decrypted message would reveal the challenge envelope's message. -/
def statusOnly : Params R Msg Obj Acc Key Unit := { P with read := fun _ => () }

/-- `hops` for the protocol's instance. -/
theorem hops_status {α : Type} (A : OracleComp (Spec N Msg Obj Unit) α) (acc0 : Acc)
    (sample : ProbComp (Key × (Fin N → R × Bool))) (E : α → Prop) {δ : ENNReal}
    (hδ : ∀ i, Pr{let kp ← sample}[(kp.2 i).2 = true] ≤ δ) :
    Pr{let y ← sample >>= runG (statusOnly P) true false A acc0}[E y.1] ≤
      Pr{let y ← sample >>= runG (statusOnly P) false true A acc0}[E y.1] +
        Pr{let y ← sample >>= runG (statusOnly P) true false A acc0}[y.2.forged = true] +
          N * δ :=
  hops (statusOnly P) A acc0 sample E hδ

end MaxwellsDemon.Hops

end
