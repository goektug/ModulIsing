# From the proof to the code

The Lean files check the model in docs/PROOF.md. They do not show that maxwells_demon.py behaves like that model. This
file traces each property the proof relies on to the code path that provides it and the test that checks it, including
what happens across crashes and restarts. A change to any path below needs this table, and its test, checked again.

## Properties the proof relies on

| Proof | Property | Code | Across crashes and restarts | Test (tests/test_attacks.py) |
| --- | --- | --- | --- | --- |
| A2 | Secrets, noise and pads are sampled from their stated distributions, independently | `random_bits_into` → `jitter.fill_bits` (physical noise); `small_into` (S, E, r, e1, e2: centred binomial from 4 bits); `random_bytes_into` (K, the pre-shared key) | Nothing is carried over: no seed, no saved state | Min-entropy estimates in RANDOMNESS.md (NIST tool and our estimators); **open:** SP 800-90B health and restart tests |
| A3 | Each key j encrypts at most one envelope | Sender: `PreShared.reserve(j)` (journal line, fsync) inside `seal`, before chunk (j, 1) or any encryption. Receiver: `open` erases key j after the first envelope that passes the outer tag (`finally: self._erase(j)`); `retire` zeroes both chunks on disk | A number in the journal is refused forever. A cut-off or non-numeric journal line stops the program until a person has checked it | "replay a delivered envelope"; "a conversation number used once is never reused"; "after a restart, used conversation numbers stay used; their chunks are zero on disk"; the three journal tests |
| A3 | Each pre-shared chunk tags at most one genuine object | Chunk (j, 0): the receiver tags Bt_j in `new_key`, after `reserve(j)`. Chunk (j, 1): the sender tags one envelope, after `reserve(j)` | As above | As above |
| A3 | One process writes each journal | `PreShared.acquire_lock`: exclusive `flock` on `<journal>.lock`, taken before the journal is read, held until `close()` | The operating system releases the lock when a process ends, crash included, so a restart is not blocked | "one process per journal: a second process is refused while the first runs" (a real second process) |
| A3 | Journal never restored from an older backup | **Not enforceable in code**: operating rule (USAGE.md) | — | none |
| A4 | Chunks are uniform and secret | `make_preshared` (from `random_bytes_into`, file mode 0600); `PreShared` keeps it in locked memory; `retire` zeroes used chunks | Used chunks are zero on disk | memory checks; "after a restart … chunks are zero on disk" |
| Lemma 4.1 | A rejection is decided before any lattice work and never reads S_j or E_j | `MaxwellsDemon.open`, in this order: `parse_envelope` (public bytes) → key lookup → rate gate → outer tag with chunk (j, 1) → only then `St · u` | — | tamper tests; "junk no longer burns the key"; "tampered envelopes are rejected without reading the secret key" (S replaced by a guard that raises if touched) |
| Section 4 | Receiver: each rejected envelope is counted (rate token, MAX_FAIL) exactly as in the game | `open`: on a bad outer tag, `tokens -= 1`, `fails += 1`, erase at MAX_FAIL | Counts live in memory with the key itself (S_j is never on disk), so a crash ends both together; j stays in the journal and cannot get a new key | "rate limit", "lifetime cap", "junk no longer burns the key" |
| Section 4 | Sender: at most MAX_FAIL tag checks per number | `Sender._check_key`: j appended to `<journal>.keyfail` (fsync) **before** the tag is computed (17 Dec) | A try cut off by a crash is still counted. A cut-off count line belongs to a try whose tag was never computed, so dropping it is correct. The rate bucket is in memory: a restart refills FAIL_BURST tries, which affects availability only; the bound uses MAX_FAIL alone | "failed key tags are counted on disk and survive a restart"; "a try cut off by a crash is still counted" |
| Section 5 | A genuine envelope that fails to decrypt is rejected and its key is gone | `open`: inner tag over the message under a key from K; failure returns (False, None); the key is erased in `finally` | — | "decryption failure is caught by the inner check" |

## Found while tracing (17 Dec)

The sender used to write a failed try to disk only after the tag check. A crash between the check and the write would
not count the try, so each crash could add one uncounted try beyond MAX_FAIL. The count is now written first, and a test
simulates the crash.

## Conformance test (18 Dec)

`tests/test_conformance.py` runs the real code and checks, envelope by envelope, that it builds what the Lean model
(Final.lean, Hops.lean, Encoding.lean) describes. It records the randomness the code draws (test keys only) and
recomputes every byte with plain-Python code written from the model's definitions, not from maxwells_demon.py:

| Check | Model | Code |
| --- | --- | --- |
| C1 public key: number j, rows B = A s + e with s, e in -2..2, tag under chunk (j, 0) | `kpkr`, `secRow`, `realRow_eq` | `new_key` |
| C2 envelope header: j, nb = ceil((\|m\| + 72) / 16), \|m\| | `Env` | `seal`, `parse_envelope` |
| C3 block b: u = Aᵀr + e1, v = Bᵀr + e2 + enc(K[16b : 16b + 16]), fresh r per block | `encF`, `Envelope.lean` | `seal`, `bytes_to_centers` |
| C4 payload = (m ‖ inner tag) XOR K[0 : \|m\| + 24], inner key K[\|m\| + 24 : \|m\| + 72] | `pack m kr + kp` | `seal`, `open` |
| C5 outer tag under chunk (j, 1) over everything before it; every tag is Encoding.lean's `poly`, evaluated term by term | `tag`, `poly` | `Authenticator.tag_into` |
| C6 the receiver recovers K exactly and returns m | correctness (δ) | `open` |
| C7 an object that passes the outer tag retires its number (also when the inner tag fails); replay refused; a bad outer tag keeps it; unknown numbers refused | `retire`, `gate` | `open`, `_erase`, `PreShared.retire` |
| C8 the sender journals j before use, zeroes both chunks after sealing, refuses j again | each number once | `Sender.seal`, `reserve` |

Messages of 0, 1, 6, 7, 8, 23, 24, 25, 40, 41, 100, 500 and 952 bytes (edge cases of the tag encoding), and one length
for each other envelope block count, so every count from 5 to 64 blocks is checked: 66 lengths in all. C9 shows that the checks can fail: swapped blocks, a flipped payload bit (each re-tagged so the outer tag
passes), a tag under the wrong chunk, a changed bit of K and a planted sender bug (bits written least significant
first) are all caught. This is a test, not a proof: it covers the inputs it runs, and Lean still does not read Python.

## Open

- Lemma 4.1 order: now tested (17 Dec): S is replaced by a guard that raises if anything reads it.
- Randomness: SP 800-90B health and restart tests.
- Version 6b reuses keys, so A3's first row no longer holds by design; its proof (V6B_ARGUMENT.md, V6B_FO.md) must be
  traced the same way before any 6b code is merged.
