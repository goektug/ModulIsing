/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.Guess
import VCVio.OracleComp.EvalDist.Sum

/-!
# Maxwell's Demon: the forgery term of the hops

Step 4 of the forgery link (PROOF.md section 10), first part. `Hops.hops_dep` leaves the
probability that G0 raises the ghost flag `forged`. This file bounds it for any protocol whose
pre-shared key is a raw chunk key per conversation number, drawn uniformly and independently of
everything the attacker is given (`hres`):

* `forged_g0_tries`: a forgery in G0 is a listed try that passes in the game with listed tries
  (`Hops.forged_eq`, `Tries.forged_tries`);
* `forged_le`: `Pr_G0[forged] ≤ N · (M · (2 (d + 1))³ / p³ + 8 M / (p + 1)³)`. A passing try has
  a number; for each number `c`, the key of chunk `c` is drawn last (`hres`), which is the start of
  the lazy game, and `Guess.forged_chunk_bound` bounds it.
-/

open OracleSpec OracleComp
open Polynomial
open scoped ENNReal

noncomputable section

namespace MaxwellsDemon.Hops

open MaxwellsDemon.Forge

/-- The bound for the tries on one chunk with other polynomials than the honest object's. -/
abbrev epsF (p M d : ℕ) : ℝ≥0∞ := ((M * (2 * (d + 1)) ^ 3 : ℕ) : ℝ≥0∞) / ((p ^ 3 : ℕ) : ℝ≥0∞)

section General

variable {R Msg Obj Acc Key Out : Type} {N : ℕ} (P : Params R Msg Obj Acc Key Out)

/-- **A forgery in G0 is a listed try that passes**, in the game with listed tries. -/
theorem forged_g0_tries {α : Type} (A : OracleComp (Spec N Msg Obj Out) α) (acc0 : Acc)
    (kp : Key × (Fin N → R × Bool)) :
    Pr{let y ← runG P true false A acc0 kp}[y.2.forged = true] =
      Pr{let y ← (simulateQ (gameT P) A).run (init acc0 kp, [])}[
        ∃ x ∈ y.2.2, P.verify y.2.1.key x = true] := by
  rw [runG, forged_eq, forged_tries P A (init acc0 kp) rfl]
  simp only [List.any_eq_true]

end General

section Keys

variable {p : ℕ} {R Obj Acc Kp : Type} {N : ℕ}

/-- Overwrite the key of chunk `c` in a draw of the key and the pool. -/
def setKeyC (c : Fin N) (kp : KeyC p Kp N × (Fin N → R × Bool)) (Kc : RawChunk p) :
    KeyC p Kp N × (Fin N → R × Bool) :=
  ((kp.1.1, Function.update kp.1.2 c Kc), kp.2)

theorem init_setKeyC (acc0 : Acc) (c : Fin N) (kp : KeyC p Kp N × (Fin N → R × Bool))
    (Kc : RawChunk p) :
    (init acc0 (setKeyC c kp Kc) : St R Obj Acc (KeyC p Kp N) N) = setC c (init acc0 kp) Kc :=
  rfl

end Keys

variable {p : ℕ} [Fact p.Prime] [NeZero p]
variable {R Msg Obj Acc Kp Body Out : Type} {N : ℕ}
variable (P : Params R Msg Obj Acc (KeyC p Kp N) Out) (S : Shape p R Msg Obj Kp Body N)
  (V : Check p Obj N)

/-- **The forgery term.** If the attacker sees only the public part of the key, the key of each
chunk can be drawn last (`hres`), the randomness of number `j` belongs to `j`, and the hypotheses
of `Guess.forged_chunk_bound` hold, G0 raises `forged` with probability at most
`N · (M · (2 (d + 1))³ / p³ + 8 M / (p + 1)³)`. -/
theorem forged_le {fails : Acc → Fin N → ℕ} {M d : ℕ} (hd1 : 1 ≤ d) (hT : Tagged P S)
    (hcap : Capped P V fails M)
    (hbody : ∀ b j, (S.poly b j).coeff 0 = 0 ∧ (S.poly b j).natDegree ≤ d ∧
      S.poly b j = S.poly b 0)
    (hobj : ∀ x j, (V.polyOf x j).coeff 0 = 0 ∧ (V.polyOf x j).natDegree ≤ d ∧
      V.polyOf x j = V.polyOf x 0 ∧ V.polyOf x j ≠ 0)
    (hver : ∀ kp psk x, P.verify (kp, psk) x =
      decide (V.tagOf x = psi (V.polyOf x) (psk (V.numOf x))))
    (hinj : ∀ x y, V.numOf x = V.numOf y → V.polyOf x = V.polyOf y → V.tagOf x = V.tagOf y →
      x = y)
    (hpoly : ∀ b τ, V.polyOf (S.obj b τ) = S.poly b) (htag : ∀ b τ, V.tagOf (S.obj b τ) = τ)
    (hnum : ∀ kp r m τ, V.numOf (S.obj (S.body kp r m) τ) = S.num r)
    {α : Type} (A : Kp → OracleComp (Spec N Msg Obj Out) α) (acc0 : Acc)
    (hacc0 : ∀ j, fails acc0 j ≤ M) (sample : ProbComp (KeyC p Kp N × (Fin N → R × Bool)))
    (hpool : ∀ kp ∈ support sample, ∀ j, S.num (kp.2 j).1 = j)
    (hres : ∀ c, (sample >>= fun kp => ($ᵗ (RawChunk p)) >>= fun Kc =>
      (pure (setKeyC c kp Kc) : ProbComp (KeyC p Kp N × (Fin N → R × Bool)))) =ᵈ sample) :
    Pr{let y ← sample >>= fun kp => runG P true false (A kp.1.1) acc0 kp}[y.2.forged = true] ≤
      N * (epsF p M d + epsG p M) := by
  have h1 : Pr{let y ← sample >>= fun kp => runG P true false (A kp.1.1) acc0 kp}[
        y.2.forged = true] =
      Pr{let y ← sample >>= fun kp => (simulateQ (gameT P) (A kp.1.1)).run (init acc0 kp, [])}[
        ∃ x ∈ y.2.2, P.verify y.2.1.key x = true] := by
    rw [prEvent_bind_eq_tsum, prEvent_bind_eq_tsum]
    exact tsum_congr fun kp => by rw [forged_g0_tries]
  rw [h1]
  refine le_trans (prEvent_mono _ _ _ fun y hy => ?_)
    ((prEvent_exists_le_card_mul (ε := epsF p M d + epsG p M) _
      (fun (c : Fin N) y => ∃ x ∈ y.2.2, V.numOf x = c ∧ P.verify y.2.1.key x = true)
      fun c => ?_).trans (le_of_eq (by rw [Fintype.card_fin])))
  · obtain ⟨x, hx, hv⟩ := hy
    exact ⟨V.numOf x, x, hx, rfl, hv⟩
  · have hsplit : (sample >>= fun kp =>
          (simulateQ (gameT P) (A kp.1.1)).run (init acc0 kp, [])) =ᵈ
        (sample >>= fun kp => ($ᵗ (RawChunk p)) >>= fun Kc =>
          (simulateQ (gameT P) (A kp.1.1)).run (init acc0 (setKeyC c kp Kc), [])) := by
      refine (EvalDistEq.bind_left (hres c).symm _).trans ?_
      simp only [bind_assoc, pure_bind]
      exact EvalDistEq.refl _
    rw [hsplit.prEvent_eq]
    refine prEvent_bind_le_of_forall_le_of_support _ _ _ fun kp hkp => ?_
    have hfill : (($ᵗ (RawChunk p)) >>= fun Kc =>
          (simulateQ (gameT P) (A kp.1.1)).run (init acc0 (setKeyC c kp Kc), [])) =
        (fillC c ((init acc0 kp, []), none) >>= fun u =>
          (simulateQ (gameT P) (A kp.1.1)).run u) := by
      simp only [fillC, drawC, bind_assoc, pure_bind, init_setKeyC]
    have hb := forged_chunk_bound P S V hd1 hT hcap hbody hobj hver hinj hpoly htag hnum c
      (A kp.1.1) ((init acc0 kp, []), none) ⟨fun j => hpool kp hkp j, fun _ => rfl⟩
      ⟨by simp, hacc0 c, fun _ _ h => by simp at h⟩ rfl
    rw [← hfill] at hb
    exact hb

end MaxwellsDemon.Hops
