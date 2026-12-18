# The formal model, for a reviewer

This file lists every definition the machine-checked proof is about, what each stands for in the protocol, and what
each leaves out. The Lean files are in `lean/vcvio/MaxwellsDemon/` and build on VCVio at a pinned commit
(lean/vcvio/README.md). The written proof is docs/PROOF.md; the link to the code is docs/PROOF_TO_CODE.md,
docs/TAG_ENCODING.md and docs/ATTACKER_VIEW.md.

## 1. The protocol-level games (`Hops.lean`, PROOF.md sections 4 and 5)

| Definition | Stands for | Abstracted or left out |
| --- | --- | --- |
| `Params` | `enc` (honest object from randomness and a message), `verify` (tag check under the pre-shared key), `gate` (refusal before the tag check), `count` (accounting of a rejection), `read` (what a delivered object yields) | All five are arbitrary functions: the results hold for every choice, so any rate limit or failure cap works as long as both games use it |
| `St` | The honest party's state: tag key, the pool of pre-drawn honest randomness with failure flags, objects made so far, accounting, ghost flags `forged` and `failed` | One honest party per run; the sender's check of offered keys has the same shape with keys as objects |
| `Spec` | The attacker's oracles: its coins (`unifSpec`), `produce` (an honest object for a message it chooses), `deliver` (hand any object to the honest party) | No oracle for timing, memory or disk (ATTACKER_VIEW.md, section 3) |
| `deliver g0 g2` | Gate first; honest objects delivered, or a failure if their flag says so; any other object goes to the tag check | An honest object can be delivered more than once (the code erases the key after the first); both games treat replays alike |
| `game P g0 g2` | G0 = `game P true false` (real), G1 = `game P false false` (non-genuine objects rejected and counted as failed tags), G2 = `game P false true` (failing honest objects delivered) | |
| `init`, `runG` | A run from a pre-drawn tag key and pool | The pool is drawn before the attacker runs: the pre-sampling of section 5 |

Results: `hop4`, `forged_eq`, `hop5`, `failed_le`, `some_fail_le`, and together
`hops`: Pr_G0[E] ≤ Pr_G2[E] + Pr_G0[forged] + N·δ for every attacker and every event E of its output, where δ bounds
each pre-drawn failure flag.

## 2. The tag (`Tag.lean`, assumption A4)

Objects are polynomials over `ZMod p`; a lane key is a pair (k, s), uniform. `card_view3` counts the keys that agree
with one genuine object and its three tags (p³); `card_tries3_le` and `card_adaptive3_le` bound the keys that accept
one of Q tries (Q·d³ of them, and p³·Q·d³ of all p⁶ keys when the tries depend on the tags seen). Left out: the
encoding of bytes as polynomials (TAG_ENCODING.md, tested); the code's keys are 61-bit values, not uniform mod p,
which costs a factor of at most 8 (TAG_ENCODING.md, section 3); that the attacker sees of a key only its genuine tag
and accept or reject answers (ATTACKER_VIEW.md); the primality of 2^61 − 1.

## 3. The lattice layer (`LWE.lean`, `Stage1.lean`, `Stage2.lean`, `Games.lean`, `Adaptive.lean`; sections 6 and 7)

| Definition | Stands for | Abstracted or left out |
| --- | --- | --- |
| `cbd η` | The centred binomial noise, η = 2 | |
| `rowProblem`, `blockProblem` | The two LWE problems: rows of a public key, and ciphertext blocks | Their hardness is assumed (A1) |
| `Attacker` | Sees the shared matrix A and C public keys, chooses two message lists, then sees the blocks of one and guesses which | Messages enter as their encodings in the `v` part of each block |
| `AdaptiveAttacker` | The same, choosing each block's messages after seeing the earlier blocks | |
| `game β` | The lattice-layer game for message list β | Starts where G2 ends: no tags, no failures |

Results: `main_bound` and `main_bound_adaptive`: the two games differ by at most the summed advantages of the 128·C
row reductions and the block reductions, each against one LWE problem.

## 4. The pad (`Pad.lean`)

`pad_uniform`, `pad_hides`: a message plus a uniform pad is uniform, and two padded messages look alike. Left out:
that the pad bytes are uniform and independent of the view, which holds once the lattice layer has made K's blocks
uniform (section 3); that the pad and the inner tag key are disjoint bytes of K (`seal`: pad K[0 : n], inner key the
48 bytes after it). The inner tag is not needed by the bound.

## 5. How the pieces join, and what is only on paper

1. `hops` takes the real game G0 to G2 at the cost of Pr[forged] + N·δ.
2. Pr[forged] is bounded by the tag argument (section 2, with ATTACKER_VIEW.md): 8·ε(L) per try, at most 2^17
   counted tries per key, a union bound over keys (PROOF.md, section 4).
3. N·δ: δ = 2^-296.46 per envelope, computed by tools/failure_bound.py, not in Lean.
4. G2 is the lattice-layer game of section 3 followed by the pad of section 4: `main_bound_adaptive`, then
   `pad_hides`.

Two details of the join must be made explicit (Raymond Chang, 18 Dec):

- **What delivery shows.** `Hops.lean` returns `P.read x` on delivery; the written game shows only whether an
  envelope was delivered. The theorems hold for every `read`, so the protocol is the instance with `Out := Unit` and
  `read := fun _ => ()`. With the decrypted message shown instead, the challenge envelope would reveal its message.
- **Which key a block uses.** `Adaptive.lean` fixes `κ`, the key of each block, before the game; in the protocol the
  attacker chooses the key as the interaction proceeds. The simulation must allow `κ` to be chosen adaptively, for
  example by letting the reduction guess the key (a factor of C) or by giving the block problem all C public keys.

The matrix convention was also inconsistent until 18 Dec: PROOF.md and the Lean files wrote a key's rows as sᵀA,
while the code computes `St @ A.T`, that is A s. Only the code's form cancels against u = Aᵀr in decryption. The
proof and the Lean files now use A s (Raymond Chang found it).

The join from G2 to the lattice-and-payload game is written out in docs/G2_TO_LATTICE.md: delivery shows its status
only, Deliver and SendKey are then simulatable from the transcript and drop out, the stage-2 hybrid is ordered by key
and position so adaptive key choice costs nothing, and K is hidden by submitting Enc(K) against Enc(K') to the
lattice layer. Its section 5 lists the Lean changes that would check it.

The joins in steps 1 to 4 are on paper: `Hops.lean` keeps `enc`, `verify` and `read` abstract, and `Games.lean`
models the lattice layer concretely; no Lean theorem states that the concrete lattice encryption is an instance of
`enc` inside `game`. A reviewer should check that join, the treatment of replays in `deliver`, and the assumption
that the attacker's only inputs are those of `Spec`.
