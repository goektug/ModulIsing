# Threat model used for the automated security review

This is the threat model that the Strix agent (Strix 1.8.0 with Qwen4-35B-A3B; see "What we tested" in the README) wrote for this repository in its third run, after reading the code. We gave it to the agent's focused run as the shared baseline. It is reproduced here as the agent wrote it; only this note and the heading levels are ours.

It is the agent's view, not a statement by the project. Where it differs from [SPEC.md](SPEC.md) or [PROOF_SKETCH.md](PROOF_SKETCH.md), those documents count. It describes the code as it was before the fixes in the [CHANGELOG](CHANGELOG.md). The instructions given to the focused run follow at the end.

## Threat model: Maxwell's Demon (md-strix-target)

### Overview

Maxwell's Demon is a from-scratch post-quantum public-key encryption scheme written in Python with NumPy and no
external cryptography library. It is research software, explicitly warned against use for real secrets, with
security proofs written but not yet checked by an outside cryptographer. There is no live service and no release:
the whole target is a local checkout that an assessor runs on their own machine. The assessment is therefore
white-box static review plus dynamic execution of the code as written.

The scheme's design goal is a "harvest now, decrypt later" channel between two parties who exchanged a pre-shared
key once, in person. It uses plain LWE (n=768, q=3329, centred binomial noise eta=2), one-time public keys,
one-time three-lane Wegman-Carter tags over GF(2^61 - 1), message-key material carried one bit per coefficient in
the lattice ciphertext, and randomness taken from CPU timing jitter and assessed per machine against NIST
SP 800-90B.

Components, product versus tooling:

| Component | Role | Status |
| :--- | :--- | :--- |
| `maxwells_demon.py` | The whole scheme: keys, envelopes, tags, opening, sealing, `PreShared` journal | Product. The primary target. |
| `mdemon.py` | CLI: `assess`, `setup`, `receive`, `send`, `status`; profile file handling | Product. The entrypoint and the file/trust seams. |
| `jitter.py` | Physical RNG: timing-difference samples, health tests, XOR-fold extraction | Product. Backs every secret. |
| `entropy.py` | Per-machine SP 800-90B min-entropy assessment, seven estimators, fold selection | Product. Backs the RNG claim. |
| `securemem.py` | `SecureBuffer`: mlocked, non-dumpable, memset-wiped and verified | Product. Backs the "secrets are wiped" claim. |
| `example.py` | End-to-end demo conversation | Product surface, runnable. |
| `tests/` | `test_attacks.py`, `test_tags.py`, `test_assess.py`, `memscan.py` | Product's own evidence; also the normative tag reference `ref_tag`. |
| `tools/`, `tools/laptop/` | Security estimates, lattice attacks, crash test, fuzz harness | Developer tooling. |
| `experiments/`, `physics/`, `lean/` | Equation Automata / Ising puzzle, escalation runner, Lean lemma | Tooling. **No security claim** — out of scope for findings. |
| `docs/`, `index.html` | SPEC, PROOF_SKETCH, PARAMETERS, website | Documentation. Mismatch with code is itself in scope per `SECURITY.md`. |

The repository is small enough that the product surface is the whole of the assessment: six top-level Python files
and their tests. The `experiments/` tree is 37 files of research code that the README states never touches keys or
messages, and `SECURITY.md` says the automaton puzzle makes no security claim yet.

### Trust Boundaries and Assumptions

The scheme is designed against an attacker who never holds the pre-shared key. Every boundary below is between
that attacker and something the receiver or sender trusts.

| Boundary | Attacker-controlled side | Invariant that must hold | Enforcement |
| :--- | :--- | :--- | :--- |
| Envelope delivery to the receiver | Any party that can produce a file at the receiver's `--envelope-in` path | Only an envelope with a valid outer tag reaches any lattice work or yields plaintext | `maxwells_demon.py` `MaxwellsDemon.open`: parse, then per-key token bucket, then outer tag before decode |
| One-time public key delivery to the sender | Anyone who can hand a `key.bin` to the sender | A `Bt` that is not authenticated by the setup key is refused, else a trapdoored key leaks the message | `Sender.seal`: `authenticate(chunk(j,0), ...)` then `tags_equal` before any sealing |
| Public matrix `A` on disk | Anyone who can replace `public_A.npy` | A matrix whose tag fails is refused, so no hidden trapdoor | `load_public_matrix`: shape/dtype/range check then tag check |
| Pre-shared key material | Both parties at setup; then the OS and filesystem | Each 48-byte chunk authenticates exactly one genuine tag, ever, including across crash and restart | `PreShared.reserve` writes the journal with `fsync` before use; `retire` zeroes memory and file |
| Machine randomness | Anyone who can influence or synthesise the receiver's CPU timings | Every bit of `S`, `E`, `r`, `e1`, `e2`, `K` and tag keys is unpredictable | `jitter.fill_bits` health tests plus `entropy` calibration and the `gate()` re-check in `mdemon.py` |
| Process memory | Anyone who can read a core dump, swap, or the Python heap after use | No secret survives in readable form after use | `securemem.SecureBuffer` mlock, `MADV_DONTDUMP`, `memset`, zero-verify |
| Conversation numbering | The receiver and sender independently, plus crash timing | A number is never handed out twice and never used before its journal entry | Journal write-ahead, `next_free` skips used numbers, `retire` zeroes the chunk |

Attacker-controlled inputs, explicitly:

- The complete envelope byte string, including `j`, `nb`, `paylen`, all packed lattice values, the payload and the
  outer tag. This is the highest-value surface: it is the one input the receiver must handle from a party that
  holds no key.
- The public key byte string handed to the sender, and the profile directory the sender loads.
- The public matrix file and its tag file.
- The message file the sender is asked to encrypt (`--message-file`), and the calibration file.
- Anything that influences timing on the receiver's machine (documented blind spot, not a new finding).

Operator-controlled: profile paths and permissions, `--conversation`, `--runs`/`--samples`/`--target`,
`--conversations` at setup, which machine performs `assess`.

Developer-controlled and out of scope for findings: the Ising automaton and escalation experiment code, the physics
fitting scripts, the Lean lemma, and the website.

```mermaid
flowchart TB
    subgraph ATK["Untrusted attacker (never holds psk)"]
      A1[Forged envelope]
      A2[Swapped public key Bt]
      A3[Swapped public matrix A]
      A4[Influenced CPU timing]
    end

    subgraph RCV["Receiver: Maxwell's Demon box"]
      R1[mdemon.py receive]
      R2[MaxwellsDemon.open]
      R3[PreShared journal + chunks]
      R4[SecureBuffer]
      R5[jitter / entropy gate]
    end

    subgraph SND["Sender box"]
      S1[mdemon.py send]
      S2[Sender.seal]
      S3[PreShared journal + chunks]
    end

    A1 -->|crafted bytes at envelope-in path| R2
    A2 -->|key.bin over any channel| S2
    A3 -->|public_A.npy + .tag| R1
    A4 -->|noise seen by assess and fill_bits| R5
    R1 --> R2
    R2 --> R3
    R2 --> R4
    R3 --> R4
    R1 --> S1
    S1 --> S2
    S2 --> S3
    S2 -->|sealed envelope| A1
    R5 -->|S, E, K, tag keys| R4
```

Assumptions that the scheme itself rests on, and that a finding may attack:

- Decision-LWE at n=768, q=3329, eta=2, m=896 is hard. A finding that shows an attack cheaper than the estimates in
  `docs/PARAMETERS.md` is a finding; a finding that only disputes the estimate is not.
- The timing source is unpredictable. `docs/` and `entropy.py` both state a deterministic-but-random-looking source
  defeats the assessment; that specific blind spot is documented and is not a new finding.
- One-time use of every key, chunk and `K`. This is enforced by code, not by convention, and is the invariant most
  worth attacking.
- The three-lane tag family's forgery bound `((L+2)/(2^61-1))^3`. An implementation that departs from the family
  in `SPEC.md` section 8 or from the normative `ref_tag` breaks this.

### Attack Surface and Attacker Stories

| Entrypoint | Attacker-reachable input | Closest control | Why it matters |
| :--- | :--- | :--- | :--- |
| `MaxwellsDemon.open` | Entire envelope bytes | `parse_envelope` bounds, token bucket, outer tag, inner tag | The only unauthenticated path into the receiver. Any break here is a confidentiality or integrity break. |
| `parse_envelope` / `parse_key` | `nb`, `paylen`, `j`, packed values | Magic, version, exact-length, `nb` minimality, value `< Q` | Off-by-one or range gaps here decide whether bounds checks run before the tag. |
| `Sender.seal` | `key_wire` bytes | `authenticate(chunk(j,0))` then `tags_equal` | A bypass lets a trapdoored public key recover plaintext at send time. |
| `load_public_matrix` | `public_A.npy`, `public_A.tag` | Shape/dtype/range check then tag check | A trapdoored `A` breaks LWE for every conversation under it. |
| `PreShared.reserve` / `retire` / journal parsing | Journal file contents, crash timing, `--conversation` | Write-ahead `fsync`, used-set, zeroing on disk | Chunk reuse reuses a one-time tag key, which collapses the information-theoretic bound. |
| `Authenticator` (`_reduce`, `_mul_k`, `tag_into`) | Any data length, any key bytes | Horner over 7-byte blocks, 61-bit mask, three lanes | Arithmetic error or a length/key edge case is a forgery path, and `SPEC.md` says the code is normative. |
| `tags_equal` | Two tag byte strings | XOR then `bitwise_or.reduce` | Non-constant-time or short-circuit comparison leaks tag bytes across tries. |
| `bytes_to_centers` / `halves_to_bytes` | 16 bytes of `K`, decoded values | Bit order, `round((4b+1)Q/8)`, half-circle boundaries at `3Q/8` and `7Q/8` | Encoding asymmetry or a boundary error is a decryption-failure or key-recovery path. |
| `jitter.fill_bits` / `_raw_into` | Machine timing, `FOLD`, health cutoffs | RCT and APT tests, resample-then-fail-closed, spread XOR fold | Weak extraction or a fail-open health test yields predictable keys. |
| `entropy.assess` / `check` | Sample data, stored `calibration.json` | Seven estimators, min over all, `H_FLOOR`, recompute cutoffs from stored `h` | An over-estimate or a fail-open gate lets a broken source make keys. |
| `SecureBuffer` | Buffer size, `wipe`, `view` offsets | mlock, `MADV_DONTDUMP`, `memset`, zero-verify | A missed wipe or a stray Python copy contradicts an explicit claim in the scheme docstring. |
| `mdemon.py` file handling | Profile paths, `--out`, `--key-out`, `.rejected` rename | `os.chmod 0o600` on some paths, `write_file` default `0o644` | Secrets written world-readable, or a plaintext message left where a stranger can read it. |

Realistic attacker stories:

| Who | Starting access | Path | Impact |
| :--- | :--- | :--- | :--- |
| Active network attacker | Can deliver an envelope to the receiver (the receiver polls a file; in deployment this is the network) | Craft an envelope that passes format checks and the rate limit, then attack the tag or the decode | Plaintext recovery without the pre-shared key, or an accepted forged message |
| Man in the middle of the key channel | Can swap `key.bin` or `public_A.npy` before the sender uses it | Present a trapdoored public key or matrix that the sender accepts | Message recovered by the attacker while the sender believes it is confidential |
| Passive recorder | Sees public keys, envelopes and ciphertext forever | Attack LWE, or a reuse that lets several messages be attacked together | Breaks the harvest-now-decrypt-later claim |
| Crash-and-restart timing attacker | Can kill the receiver mid-conversation | Exploit journal ordering so a chunk is used twice | One-time tag key reused: forgery becomes possible beyond the per-try bound |
| Resource attacker | Can flood the receiver | Spend the per-key token bucket, or exhaust `MAX_FAIL`, or make the receiver do heavy work per malformed envelope | Receiver denial of service; the README already concedes the rate limit is a lever |
| Local attacker with read access | Can read files the tool writes | Read a key, message or profile secret left with weak permissions or in a dump | Secret exposure the wipe was supposed to prevent |

Not realistic, and not worth reporting as findings:

- Breaking LWE itself at these parameters. That is the accepted assumption; disputing the estimate is research, not
  a code finding.
- Attacking the Ising automaton or the escalation experiment. `SECURITY.md` states it makes no security claim.
- The documented blind spot that a deterministic-but-random-looking timing source passes every statistical test.
- Conceded limits already listed in the README scope box and `SECURITY.md`: no signatures, no handshake, no
  CCA security, large keys and envelopes, proofs unchecked.
- An attacker who already holds the pre-shared key or the profile directory. The scheme does not claim anything
  against that party.

### Severity Calibration

Severity here measures the distance between what the project claims and what the code actually does, because that
is the only claim the project makes. A bug that silently breaks confidentiality is critical even though the software
is labelled research; a bug that only contradicts a hygiene claim is not.

| Level | What it looks like here | Concrete example |
| :--- | :--- | :--- |
| **Critical** | A demonstrated break of the confidentiality or forgery claim against the scheme's own model: an attacker with no pre-shared key recovers a message, or gets an envelope accepted. | A tag-forging path in `Authenticator` that accepts a chosen envelope, or a chunk-reuse bug that lets two messages share a one-time tag key. |
| **High** | A real break of a stated invariant that is one step from the above, or secret exposure contradicting an explicit wipe claim, reachable without the pre-shared key. | A trapdoored public matrix accepted because the tag check fails open; a plaintext message or `psk.bin` written world-readable; a health test that fails open so a biased source makes keys. |
| **Medium** | Denial of service on the receiver beyond the conceded rate-limit lever, a crash or hang on crafted input, an over-estimated entropy result that is still bounded, or a spec/code mismatch that weakens a bound without breaking it. | Unbounded work per malformed envelope before the tag check; a parse that accepts a size the spec says is impossible; the journal losing a number on a specific crash path. |
| **Low** | Documentation and hygiene: a claim in `docs/` or the docstring the code does not implement without security effect, missing hardening on a non-secret path, weak permissions on a file that holds no secret. | `write_file` defaulting to `0o644` for the plaintext `--out`; a changelog number that no longer matches the code. |

Calibration notes specific to this target:

- Reachability is genuinely high here. The envelope is the scheme's whole unauthenticated input, so anything that
  breaks the tag or the decode is remotely reachable in the deployment the project describes. Do not downgrade on
  "there is no live service" — the project ships this as a tool people will run.
- Conversely, do not upgrade for the absence of a live service, and do not score the research warning as a control.
  The warning is a statement about the audience, not a defence.
- A finding needs a demonstrated consequence: a working envelope that is wrongly accepted, a chunk that is provably
  used twice, a secret provably left readable, or a source that provably produces predictable keys. A code smell in
  the tag arithmetic with no reachable forgery is a Medium at best.
- Findings in `experiments/`, `physics/` or `lean/` are not findings at all, because the project claims nothing
  there. A crash in the escalation runner is a bug, not a vulnerability.

## Appendix: instructions given to the focused run

### Focused review: Maxwell's Demon, setup-time trust and the randomness gate

You are the only agent on this scan. Do NOT start sub-agents. Do NOT run broad scanners (opengrep, gitleaks, trufflehog, trivy): a baseline already exists and found nothing relevant. Work by reading the code and by writing small scripts that you run yourself.

Work in a scratch copy (cp -a /workspace/md-strix-target /workspace/.audit-focus) and run everything there. Do not modify any file in /workspace/md-strix-target.

The threat model below was written by an earlier scan of this repository and is the shared baseline: save it with save_threat_model at the start, then use it. Its scope rules apply: nothing in experiments/, physics/ or lean/ is a finding, and the conceded limits it lists are not findings.

#### Your two surfaces (in this order)

1. **The public matrix A across its whole life.** Read public_matrix(), tag_public_matrix() and load_public_matrix() in maxwells_demon.py, and every call site in mdemon.py, example.py and tests/. Questions to settle, each with evidence:
   - Do the two loaders check the same things (shape, dtype, sign, range)? Where they differ, which paths are reachable, by whom, and with what consequence?
   - Is the A that gets tagged always byte-identical to the A that is later used for keys and envelopes?
   - What happens with a crafted public_A.npy (wrong dtype, negative values, values >= Q, wrong shape, a pickled object, a truncated file) on each path?
   - Can an attacker under the threat model's assumptions end up with an A they chose being accepted as genuine?
2. **The randomness gate.** Read jitter.py (fill_bits, health tests, folding), entropy.py (assess, check, load) and gate() in mdemon.py. Settle: can any path make secrets while the health tests or the calibration check have failed (fail open)? What does a tampered or missing calibration.json do? Does every secret-making command pass through gate()?

#### Closure

For every candidate, reach one state: confirmed (a script that shows it, with its output), ruled_out (name the control at file:line that stops it on every path), or open (what would settle it). Do not drop candidates silently.

#### Output

- record_coverage for each surface and sub-question you assessed, including clean ones.
- create_note (category "findings") with your ranked candidates: file:line, input, observed behaviour, severity per the threat model's calibration.
- File a vulnerability report only for something confirmed by a script you ran.
- Then finish the scan.
