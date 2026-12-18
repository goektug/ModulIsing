/-
Copyright (c) 2026 Göktuğ İslamoğlu. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Göktuğ İslamoğlu
-/
import MaxwellsDemon.LWE

/-!
# Maxwell's Demon: the payload pad

The payload is the message and its inner tag, XORed with the first bytes of `K`, the key that
travels inside the lattice encryption. After the lattice hybrids (`main_bound`) the attacker's view
no longer depends on `K`, so the pad is uniform and independent of everything else the attacker
sees. Bytes under XOR form a finite additive group (`(ZMod 2)⁸` per byte), so the statement is made
for any finite additive group `G`:

* `pad_uniform`: a message plus a uniform pad is uniform.
* `pad_hides`: two messages padded this way have the same distribution, so the payload tells the
  attacker nothing about which message was sent.

The inner tag is not needed for this bound: in the proof, a genuine envelope that fails to decrypt
is already counted in the correctness hop (`Hops.lean`), whatever the receiver then does. The inner
tag makes the receiver notice such a failure; that is a property of the code, not a step of the
security argument.

Build (inside the VCVio clone): `lake env lean MaxwellsDemon/Pad.lean`.
-/

open OracleComp

namespace MaxwellsDemon.Pad

variable {G : Type} [AddGroup G] [SampleableType G]

/-- A message plus a uniform pad is uniform. -/
theorem pad_uniform (m : G) :
    (fun k => m + k) <$> ($ᵗ G : ProbComp G) =ᵈ ($ᵗ G : ProbComp G) :=
  SampleableType.map_uniformSample_evalDistEq_of_bijective
    ⟨fun _ _ h => add_left_cancel h, fun y => ⟨-m + y, by simp⟩⟩

/-- Two messages under a uniform pad have the same distribution. -/
theorem pad_hides (m₀ m₁ : G) :
    (fun k => m₀ + k) <$> ($ᵗ G : ProbComp G) =ᵈ (fun k => m₁ + k) <$> ($ᵗ G : ProbComp G) :=
  EvalDistEq.trans (pad_uniform m₀) (pad_uniform m₁).symm

end MaxwellsDemon.Pad
