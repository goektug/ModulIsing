# Maxwell's Demon: specification, wire format version 5

Version of 10 December 2026, 17:00 (draft finished). It describes what `maxwells_demon.py` does. Where the two disagree, the code is what runs, and the disagreement is a bug in one of them. Security arguments live in [PROOF_SKETCH.md](PROOF_SKETCH.md); parameter estimates in [PARAMETERS.md](PARAMETERS.md).

## 1. Parameters

| Name | Value | Meaning |
| --- | --- | --- |
| N | 768 | LWE dimension |
| Q | 3329 | modulus |
| ELL | 128 | rows of a public key; bits of K per block |
| χ | centred binomial, η = 2 | noise and secrets: b0 + b1 − b2 − b3 for four random bits, values −2..2 |
| BLOCK_BYTES | 16 | bytes of K carried by one block (1 bit per coefficient) |
| MAX_BLOCKS | 64 | blocks per envelope |
| LANE_KEY | 48 | bytes of key per authenticator |
| TAG | 24 | bytes per tag |
| MAX_FAIL | 2^17 | failed outer tags over a key's life before it is erased |
| FAIL_BURST, FAIL_RATE | 8, 1 per second | per-key rate limit on failed outer tags (token bucket) |
| KEY_TTL | 3600 s | an unused key expires after this time |

All randomness comes from the timing-jitter source (`jitter.py`, assessed by `entropy.py`). There is no deterministic generator.

## 2. Pre-shared key

Exchanged once, in person. Bytes 0–47 are the setup key. For conversation j, chunk (j, w) is the 48 bytes at offset 48 + (2j + w) × 48: chunk (j, 0) authenticates j's public key, chunk (j, 1) authenticates j's envelope. Each chunk is used for one genuine tag and is zeroed on disk after use. A write-ahead journal (fsync) records a conversation number before its chunks are first used, so a number is never used twice, even after a crash.

## 3. Public matrix A

N × N, uniform mod Q, drawn once per installation from the jitter source by rejection sampling (draws ≥ Q are discarded). It is stored with a tag under the setup key; a matrix whose tag fails is refused.

## 4. Packing

Every public number is below Q < 4096 and takes 12 bits. A pair (a, b) becomes 3 bytes: `a & 0xFF`, `(a >> 8) | ((b & 0xF) << 4)`, `b >> 4`. Counts are always even. On parsing, any value ≥ Q makes the message malformed.

## 5. Public key (receiver, conversation j)

St (ELL × N, the code's name for Sᵀ) and E (ELL × N) are drawn from χ. Bt = St·Aᵀ + E mod Q (ELL × N).

Wire: `"DBK5"` ‖ version (1 byte, 5) ‖ j (8 bytes, little-endian) ‖ pack12(Bt, row-major) ‖ tag. The tag is computed with chunk (j, 0) over everything before it. Total 147,493 bytes.

## 6. Envelope (sender)

1. Refuse if j is already in the journal, or if MAX_FAIL tag checks were counted for j. Rate limit per j as at the receiver: FAIL_BURST at once, then FAIL_RATE per second; over the limit, refuse before the tag check. Append j to the count file next to the journal (fsync), then check the public key's tag with chunk (j, 0). On failure, refuse; a forged key does not use up the number. On success, reserve j in the journal before chunk (j, 1) is used. Forgery per number is at most MAX_FAIL × 2^-136.9 = 2^-119.9.
2. paylen = message length. nb = ⌈(paylen + TAG + LANE_KEY) / BLOCK_BYTES⌉; refuse if nb > MAX_BLOCKS (so messages are at most 952 bytes).
3. Draw K: BLOCK_BYTES × nb random bytes.
4. Inner tag: authenticate the message with key K[paylen + TAG : paylen + TAG + 48]. Payload = (message ‖ inner tag) XOR K[0 : paylen + TAG]. The rest of K is unused padding.
5. **Encode.** Block b carries K[16b : 16b + 16] as 128 bits, most significant bit of each byte first. Bit 0 → ⌊Q/8⌉ = 416; bit 1 → ⌊5Q/8⌉ = 2081 (in the code, (8Q·bit + 2Q + 8) div 16).
6. For each block, draw fresh r, e1 (N each) and e2 (ELL) from χ: u = Aᵀr + e1, v = Bt·r + e2 + Encode(bits), all mod Q.
7. Wire: `"DBE5"` ‖ version (1) ‖ j (8) ‖ nb (2) ‖ paylen (4), little-endian ‖ pack12 of each block's u then v (nb × 896 values) ‖ payload (paylen + TAG bytes) ‖ outer tag. The outer tag is computed with chunk (j, 1) over everything before it. Size 19 + 1,344·nb + paylen + 48 bytes: 6,795 to 87,035.

## 7. Opening (receiver)

1. **Format rules, before any key is touched:** magic and version; 1 ≤ nb ≤ MAX_BLOCKS; nb is the smallest block count for paylen (paylen + 72 > 16(nb − 1) and ≤ 16·nb); the exact length; every packed value < Q. A malformed envelope is rejected and does not count as a failure.
2. **Rate limit.** A known, unexpired key j is needed. Key j holds a token bucket of capacity FAIL_BURST that refills at FAIL_RATE per second. With less than one token, the envelope is dropped here, before the tag check: it costs almost nothing, does not count as a failure and does not touch the key. A dropped genuine envelope can be sent again later.
3. **Outer tag first.** Check the outer tag with chunk (j, 1), comparing all 24 bytes in constant time. On failure, spend one token and count one failure for j; at MAX_FAIL failures the key is erased. No lattice work happens before this check passes. With KEY_TTL = 3600 s, at most FAIL_BURST + 3,600 failures fit in a key's life, far below MAX_FAIL; the cap is a second line. Forgery over a key's life is at most MAX_FAIL × ε_WC ≤ 2^17 × 2^-139.2 = 2^-122.2.
4. **Decode.** For each block, w = v − St·u mod Q, which equals Encode(bits) + E·r + e2 − St·e1. Bit = 1 exactly when 3Q/8 ≤ w < 7Q/8 (in the code, ((8w + Q) div 4Q) & 1). Bits are packed back into K, most significant bit first.
5. Recover message ‖ inner tag = payload XOR K[0 : paylen + TAG], and check the inner tag with K[paylen + TAG : paylen + TAG + 48]. A mismatch means a decryption failure (probability at most 2^-296.46 per envelope; PROOF_SKETCH.md, Correctness) and the message is not delivered.
6. After any envelope that passed the outer tag, delivered or not, the key and its chunks are wiped and the journal marks j used.

## 8. Tags (Wegman–Carter, 3 lanes over GF(2^61 − 1))

Key: 48 bytes. Lane i's evaluation point k_i is bytes 8i to 8i + 7 and its pad s_i is bytes 24 + 8i to 24 + 8i + 7, each little-endian and masked to 61 bits. Data of n bytes is cut into L = ⌈n / 7⌉ blocks of 7 bytes (the last may be shorter), each read little-endian and marked by adding 2^56, giving m_1 … m_L. With p = 2^61 − 1, lane i computes

    t_i = s_i + Σ_{j=1..L} m_j · k_i^(L + 2 − j) + n · k_i   (mod p)

by Horner's rule: h = 0; for each m in m_1, …, m_L, n: h = (h + m) · k_i mod p; then t_i = h + s_i mod p. The tag is t_0 ‖ t_1 ‖ t_2, each 8 bytes little-endian. The pure-Python reference `ref_tag` in `tests/test_tags.py` is normative; the implementation is tested against it, planted bugs included.

Forgery bound per try: ε_WC ≤ 8 · ((L + 2) / (2^61 − 1))^3 with L = ⌈bytes / 7⌉: 2^-139.2 for the largest envelope, 2^-136.9 for a public key, 2^-127.9 for A. The factor 8 is there because each k_i and s_i is a 61-bit value and can equal p, which acts as 0, so 0 is twice as likely as any other value (docs/TAG_ENCODING.md).

## 9. Conversation lifecycle

- Reading the journal: if its last line has no newline (a write cut short by a crash), or any line is not a conversation number, the program refuses to start until a person has checked the file. A cut-off line is never merged with the next entry.
- Conversation numbers only move forward. A number is written to the journal (fsync) before its first chunk is used, and is never handed out again.
- After a decryption failure, or when an envelope is lost, the sender does not reuse anything: the receiver issues a new public key under a new conversation number j′, with its own chunks (j′, 0) and (j′, 1). The failed j stays retired.
- An unused key expires after KEY_TTL; its number stays retired.
- When the pre-shared key has no unused chunks left, the two parties must meet again for a new one. Nothing is ever reused to stretch it.

### Why a crash can only fail safe

Every step that uses a chunk is preceded by a durable journal entry, and entries are never removed. After a crash the journal holds every number that may have been used, and possibly some that were reserved but never used. On restart, every journalled number counts as used. So a crash can only waste numbers, never repeat one: the error goes in the safe direction. Used chunks are also zeroed in the pre-shared-key file. The kill-point test (tools/laptop/crash_test.py) checks this by killing the process at chosen points and verifying that no chunk is used twice and none is used before its journal entry.

## 10. Invariants

- Each public key, each chunk and each K is used for one genuine message only.
- Tags are compared in constant time over all 24 bytes.
- Every secret lives in locked memory and is wiped after use; tests check that no copy remains.
- K is split into disjoint parts: bytes [0, paylen + 24) pad the payload, bytes [paylen + 24, paylen + 72) key the inner tag, the rest is unused. No byte of K serves two purposes.
- Version 4 keys and envelopes are refused.

## Open

None in the wire format. The security argument's open points (tightness of 192 × C, randomness, Lean) are listed in PROOF_SKETCH.md.
