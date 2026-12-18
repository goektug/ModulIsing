# What the attacker sees of each tag key

The tag bound (`Tag.lean`, `card_adaptive3_le`, with the factor 8 of TAG_ENCODING.md) holds when the attacker's view
of a chunk is one genuine tag plus accept or reject answers to its own tries. This file checks, against the code,
that nothing else about a chunk reaches the attacker, and says what is left out of the model.

## 1. The keys

The pre-shared file is uniform random bytes (A2, `make_preshared`). It is cut into 48-byte keys: one setup key that
tags the public matrix A, then two per conversation number j, chunk (j, 0) for the public key and chunk (j, 1) for the
envelope (`PreShared.setup_key`, `PreShared.chunk`). Each key holds three lanes, each lane a k and an s from its own 8
bytes. Different keys, lanes and values come from disjoint bytes, so they are independent.

## 2. Where each key is used, and what the attacker sees

| Key | Genuine tag made by | Tries checked by | The attacker sees |
| --- | --- | --- | --- |
| setup key | `tag_public_matrix`, once at setup: the tag of A, kept on disk beside A | `load_public_matrix`, at each start | the tag (it may be read from disk); whether a swapped A is refused |
| chunk (j, 0) | the receiver, once: `new_key(j)` tags the public key | the sender, `_check_key` | the tag (on the wire); whether an offered key is refused |
| chunk (j, 1) | the sender, once: `seal` tags the envelope | the receiver, `open` | the tag (on the wire); whether an envelope is delivered |

No key is used for anything else: not for the pad, not for the inner tag (both come from K, inside the lattice part),
not for any other number. The journal makes each chunk tag one genuine object only (A3, PROOF_TO_CODE.md), and a used
conversation's chunks are zeroed in memory and on disk (`retire`).

**What the genuine object depends on.** The object being tagged (a public key, an envelope, A) is built from other
randomness and from the attacker's choices (the message), never from its own tag key. So it carries no information
about the key; only its tag does.

**What a try reveals.** Every refusal before the tag check (format, unknown number, rate limit, failure cap,
retired number) depends on public data and counts only, never on the key. A try that reaches the check reveals one
bit: accepted or not. The receiver returns the same answer for every rejection, and the sender refuses with the
same message for every failed tag. While no try has been accepted, the attacker has seen the genuine tag and a run
of rejections, so its next try is a function of the genuine tag alone: the condition of `card_adaptive3_le`.

**The bias.** Given the genuine tag t = A(k) + s on one lane, the key is not uniform among the p pairs that fit: the
values 0 for k and for s are twice as likely (TAG_ENCODING.md, section 3). The bound there already conditions on t
with this bias, so the per-try figure 8·ε(L) holds for the view described here.

**Across keys.** Keys are independent, and each key's tries are checked against that key only, so the attacker's view
of one key says nothing about another. A union bound over keys and tries gives ε_forge (PROOF.md, section 4).

## 3. Left out of the model

- **Timing.** The tag arithmetic runs a fixed sequence of numpy operations whose count depends on the data length,
  not the key, and tags are compared in constant time (`tags_equal`). Whether the processor's multiply and the
  numpy loops take key-independent time is assumed, not shown. A rejection before the tag check is faster than one
  after it; that difference depends on public data only.
- **Memory and disk.** Keys live in locked memory that is wiped after use (checked by the memory tests), and used
  chunks are zeroed on disk. An attacker who reads memory or the disk while a key is live is outside the model.
- **The application's output.** `mdemon.py` prints its own messages around these results; they are built from the
  same refusals and add no key-dependent information. A future change that reports why a tag failed would break
  this file's argument.

## 4. Status

The argument above is on paper. The pieces it relies on are tested: one genuine object per chunk (journal tests),
rejection before secret-key work (Lemma 4.1 test), counted tries (rate and cap tests, crash test), wiping (memory
tests), and the key's arithmetic (tests/test_tags.py).
