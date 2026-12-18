/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.Final
import MaxwellsDemon.Forged

/-!
# Maxwell's Demon: the whole argument with the tag bound

Step 4 of the forgery link (PROOF.md section 10), second part. `final` leaves the probability of a
forgery in each world. Here the protocol's tag is the three-lane polynomial tag: the pre-shared
key is a raw chunk key per key number, drawn uniformly (`DKu`), an envelope's blocks and payload
are encoded as three lane polynomials by `enc`, the tag is `ψ_enc(body)(psk j)` and the check
recomputes it. With the accounting capping the failed tags per key at `M` (in the code
`MAX_FAIL`), `final_tag` replaces both forgery terms of `final` by
`2 · C · (M · (2 (d + 1))³ / p³ + 8 M / (p + 1)³)`.

The hypotheses on `enc` (no constant term, degree at most `d`, the same on the three lanes,
nonzero, injective) are what `Encoding.lean` proves for the code's byte encoding.
-/

open OracleSpec OracleComp
open scoped Polynomial ENNReal

noncomputable section

namespace MaxwellsDemon

variable (q : ℕ) [NeZero q] (n ℓ η C K : ℕ) (κ : Fin K → Fin C) (NB : ℕ)
variable {p : ℕ} [Fact p.Prime] [NeZero p]
variable {G H Acc Msg : Type} [AddGroup G] [SampleableType G] [SampleableType H]
variable (pr : Proto q n ℓ C K NB G H (Fin 3 → ZMod p) (Fin C → Forge.RawChunk p) Acc Msg)
  (enc : (Fin NB → Blk q n ℓ) × G → Fin 3 → (ZMod p)[X])

/-- The uniform pre-shared key: a raw chunk key per key number. -/
def DKu (p C : ℕ) : ProbComp (Fin C → Forge.RawChunk p) :=
  Fin.mOfFn C fun _ => $ᵗ (Forge.RawChunk p)

/-- How honest envelopes are made, for `Guess.lean`: the body is the key number, the blocks and
the payload; its polynomials are the encoding of the blocks and the payload. -/
def shapeF (β : Bool) :
    Hops.Shape p (Rnd q n ℓ C NB G H) (Msg × Msg) (Env q n ℓ C NB G (Fin 3 → ZMod p))
      (Pub q n ℓ C) (Fin C × ((Fin NB → Blk q n ℓ) × G)) C where
  num r := r.1
  body _ r m := (r.1, fun b => add1 q n ℓ (r.2.1 b) (pr.encK r.2.2.1 r.2.2.2 b),
    pr.pack (pickM β m) r.2.2.2 + r.2.2.1)
  poly b := enc b.2
  obj b τ := (b.1, b.2.1, b.2.2, τ)

/-- How an envelope is checked: its key number, the encoding of its blocks and payload, its
tag. -/
def checkF : Hops.Check p (Env q n ℓ C NB G (Fin 3 → ZMod p)) C where
  numOf x := x.1
  polyOf x := enc (x.2.1, x.2.2.1)
  tagOf x := x.2.2.2

/-- **The whole argument, with the tag bound.** In the real game G0 with the polynomial tag, the
attacker outputs `true` in world `false` at most as often as in world `true`, plus
`2 · C · (M · (2 (d + 1))³ / p³ + 8 M / (p + 1)³)` (forgeries), plus twice `C · δ` (decryption
failures), plus the summed LWE advantages of the reductions of stages 1 and 2 in both worlds. -/
theorem final_tag (hκ : ∀ j b, κ (pr.slot j b) = j) (hinj : ∀ j, Function.Injective (pr.slot j))
    (atk : Pub q n ℓ C →
      OracleComp (Hops.Spec C (Msg × Msg) (Env q n ℓ C NB G (Fin 3 → ZMod p)) Unit) Bool)
    (acc0 : Acc) (fl : Fl q n ℓ C K G H) {fails : Acc → Fin C → ℕ} {M d : ℕ} (hd1 : 1 ≤ d)
    (htagdef : ∀ psk j bg, pr.tag psk j bg = Hops.psi (enc bg) (psk j))
    (hverdef : ∀ k x, pr.verify k x =
      decide (x.2.2.2 = Hops.psi (enc (x.2.1, x.2.2.1)) (k.2 x.1)))
    (henc : ∀ bg j, (enc bg j).coeff 0 = 0 ∧ (enc bg j).natDegree ≤ d ∧ enc bg j = enc bg 0 ∧
      enc bg j ≠ 0)
    (hencinj : Function.Injective enc)
    (hgate : ∀ acc x, M ≤ fails acc x.1 → pr.gate acc x = true)
    (hcount : ∀ acc x j, fails (pr.count acc x) j = fails acc j + if x.1 = j then 1 else 0)
    (hretire : ∀ acc x j, fails (pr.retire acc x) j = fails acc j)
    (hacc0 : ∀ j, fails acc0 j ≤ M) {δ : ENNReal}
    (hδ : ∀ i, Pr{let kp ← sampleF q n ℓ η C K κ NB pr (DKu p C) fl}[(kp.2 i).2 = true] ≤ δ) :
    Pr{let y ← exptF q n ℓ η C K κ NB pr atk acc0 (DKu p C) fl true false false}[y.1 = true] ≤
      Pr{let y ← exptF q n ℓ η C K κ NB pr atk acc0 (DKu p C) fl true false true}[y.1 = true] +
        2 * (C * (Hops.epsF p M d + Hops.epsG p M)) + 2 * (C * δ) +
      (((∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1F q n ℓ η C K κ NB pr atk acc0 (DKu p C) false))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2F q n ℓ C K NB pr atk acc0 (DKu p C) false))) +
      ((∑ k : Fin (C * ℓ), NoisyLearning.advantage (rowProblem q n η)
          (red q n η C ℓ k (cont1F q n ℓ η C K κ NB pr atk acc0 (DKu p C) true))) +
        ∑ k : Fin K, NoisyLearning.advantage (blockProblem q n ℓ η)
          (red2 q n ℓ η C K κ k (cont2F q n ℓ C K NB pr atk acc0 (DKu p C) true)))) := by
  -- the randomness of key `j`'s envelope belongs to `j`
  have hpool : ∀ kp ∈ support (sampleF q n ℓ η C K κ NB pr (DKu p C) fl), ∀ j,
      (kp.2 j).1.1 = j := by
    intro kp hkp j
    simp only [sampleF, mem_support_bind_iff, mem_support_pure_iff] at hkp
    obtain ⟨_, -, _, -, _, -, _, -, _, -, rfl⟩ := hkp
    rfl
  -- the key of chunk `c` can be drawn last
  have hres : ∀ c, (sampleF q n ℓ η C K κ NB pr (DKu p C) fl >>= fun kp =>
      ($ᵗ (Forge.RawChunk p)) >>= fun Kc =>
        (pure (Hops.setKeyC c kp Kc) : ProbComp _)) =ᵈ
      sampleF q n ℓ η C K κ NB pr (DKu p C) fl := by
    intro c
    simp only [sampleF, DKu, bind_assoc, pure_bind]
    refine EvalDistEq.bind_right _ fun A => EvalDistEq.bind_right _ fun SE =>
      EvalDistEq.bind_right _ fun w => ?_
    refine (EvalDistEq.bind_right _ fun psk =>
      OracleComp.EvalDistEq.bind_bind_swap _ _ _).trans ?_
    refine EvalDistEq.trans ?_ (EvalDistEq.bind_left (Fin.mOfFn_resample
      (fun _ : Fin C => ($ᵗ (Forge.RawChunk p) : ProbComp (Forge.RawChunk p))) c) _)
    simp only [bind_assoc, pure_bind]
    exact EvalDistEq.refl _
  -- an envelope is determined by its key number, its encoding and its tag
  have hinjE : ∀ x y : Env q n ℓ C NB G (Fin 3 → ZMod p),
      (checkF q n ℓ C NB enc).numOf x = (checkF q n ℓ C NB enc).numOf y →
      (checkF q n ℓ C NB enc).polyOf x = (checkF q n ℓ C NB enc).polyOf y →
      (checkF q n ℓ C NB enc).tagOf x = (checkF q n ℓ C NB enc).tagOf y → x = y := by
    rintro ⟨j, bs, g, t⟩ ⟨j', bs', g', t'⟩ h1 h2 h3
    have h2' : enc (bs, g) = enc (bs', g') := h2
    obtain ⟨rfl, rfl⟩ := Prod.mk.inj (hencinj h2')
    have h1' : j = j' := h1
    have h3' : t = t' := h3
    subst h1' h3'
    rfl
  -- honest envelopes carry the polynomial tag of their body
  have hT : ∀ β, Hops.Tagged (paramsF q n ℓ C K NB pr β) (shapeF q n ℓ C K NB pr enc β) := by
    intro β kp psk r m
    simp only [paramsF, encF, shapeF, htagdef]
  have hf : ∀ β, Pr{let y ← exptF q n ℓ η C K κ NB pr atk acc0 (DKu p C) fl true false β}[
      y.2.forged = true] ≤ C * (Hops.epsF p M d + Hops.epsG p M) := fun β =>
    Hops.forged_le (paramsF q n ℓ C K NB pr β) (shapeF q n ℓ C K NB pr enc β)
      (checkF q n ℓ C NB enc) hd1 (hT β) ⟨hgate, hcount, hretire⟩
      (fun b j => ⟨(henc b.2 j).1, (henc b.2 j).2.1, (henc b.2 j).2.2.1⟩)
      (fun x j => henc (x.2.1, x.2.2.1) j) (fun kp psk x => hverdef (kp, psk) x) hinjE
      (fun _ _ => rfl) (fun _ _ => rfl) (fun _ _ _ _ => rfl) atk acc0 hacc0
      (sampleF q n ℓ η C K κ NB pr (DKu p C) fl) hpool hres
  have h2 : Pr{let y ← exptF q n ℓ η C K κ NB pr atk acc0 (DKu p C) fl true false false}[
        y.2.forged = true] +
      Pr{let y ← exptF q n ℓ η C K κ NB pr atk acc0 (DKu p C) fl true false true}[
        y.2.forged = true] ≤ 2 * (C * (Hops.epsF p M d + Hops.epsG p M)) := by
    rw [two_mul]
    exact add_le_add (hf false) (hf true)
  refine (final q n ℓ η C K κ NB pr atk acc0 (DKu p C) fl hκ hinj hδ).trans ?_
  exact add_le_add (add_le_add (add_le_add le_rfl h2) le_rfl) le_rfl

end MaxwellsDemon
