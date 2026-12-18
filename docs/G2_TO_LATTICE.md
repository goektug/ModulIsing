# From G2 to the lattice-and-payload game

`hops` (Hops.lean) ends at G2, a game about abstract objects. `main_bound_adaptive` (Adaptive.lean) and `pad_hides`
(Pad.lean) are about lattice blocks and a padded payload. This file gives the simulation that joins them, step by
step, with each choice made explicit. It is written on paper; section 5 lists what the Lean files would need to state
it.

## 1. G2 as the protocol sees it

G2 is `game P false true` with the protocol's parameters (MODEL.md):

- **Objects** are public keys and envelopes, made by the honest parties from pre-drawn randomness: one pool entry
  per conversation number j, holding S_j, E_j and the randomness of the one envelope under key j (A3).
- **Delivery shows its status only** (PROOF.md section 3: "the message is not shown"): `Out := Unit` and
  `read := fun _ => ()`. Showing the decrypted message would reveal the challenge envelope's message, so this choice
  is part of the security property, not a simplification.
- **The attacker chooses the key.** Encrypt(j, m0, m1) names the conversation number, each at most once. In Hops.lean
  `produce` takes the next pool entry instead; section 5 says what changes.

## 2. In G2, Deliver and SendKey tell the attacker nothing it does not know

In G2 every outcome of Deliver is a function of public information:

- an object the honest party made (the attacker received it from Encrypt or NewKey) is delivered, or, for a replay,
  rejected because its key was erased after the first delivery, as the code does;
- every other object is rejected (G1's change), or refused earlier by the gate;
- the gate and the accounting (rate limits, failure caps, retired numbers) depend only on the attacker's own earlier
  calls and the clock.

SendKey in G2 accepts exactly the keys NewKey made. So the attacker can compute every answer of Deliver and SendKey
itself from its own transcript. Any G2 attacker therefore has an equally successful attacker that never calls them:
the oracle list reduces to NewKey and Encrypt. Replays need no special treatment: whatever rule the code applies,
it applies to public information only.

## 3. The tags and the pre-shared key

Every tag in G2 is computed with a pre-shared chunk that is independent of all lattice secrets (A2, ATTACKER_VIEW.md),
over bytes the attacker sees. A reduction draws the pre-shared key itself and computes every tag; the tags then carry
no information about β beyond what the tagged bytes carry.

## 4. The lattice-and-payload game

What remains is this game: the attacker sees A and the C public keys Bt_j (it may ask for them in any order; giving
all of them at the start only helps it), then calls Encrypt(j, m0, m1) adaptively, each j at most once. Each call
draws a fresh key K, returns the blocks (Aᵀr_b + e1_b, Bt_j r_b + e2_b + Enc(K_b)) for b < nb, and the payload
(m_β ‖ inner tag under K_in) XOR K[0 : n], with its tags (section 3).

1. **K is hidden** (PROOF.md section 7). A lattice-layer attacker in the sense of `AdaptiveAttacker` runs the
   protocol attacker, draws K and an independent K' for each envelope, and submits Enc(K) and Enc(K') block by block
   as its two messages. If its hidden bit selects Enc(K), the protocol attacker sees the real game; otherwise it sees
   blocks that carry K', independent of the K used for the pad and the inner tag key. The difference is bounded by
   `main_bound_adaptive`.
2. **Adaptive keys.** The hybrid of stage 2 is ordered by key and position, block k = position k mod 64 under key
   ⌊k/64⌋ (PROOF.md section 7, amended 18 Dec). The order does not depend on when the attacker calls Encrypt, so the
   reduction knows the challenge key in advance whichever keys the attacker chooses. The loss stays 64C hybrids.
3. **The payload.** Once the blocks carry K', the pad K[0 : n] is uniform and independent of everything else the
   attacker sees; it covers the message and the inner tag together (n = |m| + 24). The inner tag key K_in is the 48
   bytes after the pad and appears nowhere else. By `pad_hides`, the payload has the same distribution for m0 and m1.
4. **Lengths.** |m0| = |m1| is required, so the number of blocks and the payload length do not depend on β.

So the attacker's view in G2 differs between β = 0 and β = 1 by at most twice the lattice-layer bound, once for each
value of β in step 1.

## 5. What the Lean files would need

| Gap | Now | Needed |
| --- | --- | --- |
| Key choice in G2 | `produce` takes the next pool entry | `produce` takes the attacker's j and uses pool entry j at most once; the invariants of `clean_preserved` do not depend on the order |
| Delivery status | `read` is arbitrary | the instance `Out := Unit`; no change to the theorems |
| Removing Deliver and SendKey | on paper (section 2) | a simulation lemma: in G2 the deliver handler's answer is a function of the transcript |
| Key choice in the lattice layer | `AdaptiveAttacker` fixes κ, the key of each block | the attacker names the key with each block; the hybrid indexed by (key, position) |
| K versus K' | on paper (section 4, step 1) | instantiate the lattice-layer messages with Enc(K), Enc(K') and compose with `pad_hides` |

None of these changes the bound; they make the joins machine-checked rather than written.
