# Using Maxwell's Demon

The full guide: how the scheme works, how two people use it, what travels, the rules that keep it safe, the library, how to verify the security estimates, and the limits.

## How it works

1. **Meet once.** Sender and Maxwell's Demon share a block of physical randomness in person. It is only used to prove who is talking.
2. **Fix the public matrix A.** Maxwell's Demon generates it once from physical noise and tags it with the pre-shared secret, so no one can later swap in a matrix with a hidden trapdoor.
3. **Maxwell's Demon makes a one-time key:** a small secret S and noise E, publishes B = A·S + E, and tags B with the pre-shared secret.
4. **The sender checks both tags.** A wrong tag means something was swapped in transit: stop.
5. **The sender draws fresh key material K** from timing noise.
6. **Each bit of K is encoded:** 0 at q/8, 1 at 5q/8 (45° and 225° on a circle), the standard 1-bit encoding. One bit per coefficient keeps decryption failure below 2^-296 per envelope.
7. **The sender seals and tags:** bits hidden in noisy lattice blocks, message padded with K plus an inner tag, the whole envelope tagged with the pre-shared secret.
8. **Maxwell's Demon checks the outer tag first.** Anything that fails is never decrypted.
9. **Maxwell's Demon sorts the noise away** with S, reads which quarter of the circle each value is in, recovers K, removes the pad and checks the inner tag.
10. **Maxwell's Demon forgets:** it delivers the message and wipes S, K and the used pieces of the pre-shared secret. That key never answers again.

## Requirements

Linux and Python 3.10 or newer with numpy (`pip install numpy`). The code locks secrets in RAM, which needs root or a raised limit (`ulimit -l unlimited`); without it the code still runs, but secrets could be swapped to disk.

The scheme, the command-line tool and the tests need only numpy. The research code needs more: `tools/params.py` needs mpmath; the experiments need numba, python-sat and scipy (`pip install mpmath numba python-sat scipy`); `tools/validate_lattice.py` needs fpylll.

## Try it in one minute

```bash
python3 mdemon.py assess --profile demo   # once per machine: measure its randomness (a few minutes)
python3 example.py            # one complete conversation on one machine
python3 tests/test_attacks.py # attack, robustness and memory checks (a few minutes)
python3 tests/test_tags.py    # tags against an independent implementation (about 20 seconds)
python3 tests/test_assess.py  # the randomness assessment and its gate (about 30 seconds)
python3 tests/memscan.py      # search the process memory for leftover secrets
```

The first run generates the public matrix from physical noise, which takes about a minute. The library uses the test machine's default calibration; the command-line tool below insists on one made on your machine.

## How to use it between two people

The command-line tool `mdemon.py` does everything. Keys and envelopes are ordinary files that you move over any channel: e-mail, chat, a USB stick. Each person keeps a **profile**: a folder holding `psk.bin` (the pre-shared secret), `journal.txt` (which conversations are used up), `public_A.npy`, `public_A.tag` and `calibration.json` (this machine's randomness assessment).

### 0. Assess each machine, once

```bash
python3 mdemon.py assess --profile ~/maxwell
```

This measures the machine's timing noise for about 40 seconds. It then prints the min-entropy, the health-test cutoffs, and the bound δ with its margin for each XOR fold, and saves the calibration. A machine that cannot reach δ ≤ 2^-64 per conversation is refused. If you ran NIST's `ea_non_iid` tool on this machine, add `--nist <its result>` and the lower value is used. Before every key, the tool re-measures the source and refuses if it has degraded. Run it on hardware you control: no statistical test can detect a source that is deterministic but looks random, such as a hypervisor that synthesizes timings.

How the measured entropy sets the fold, with a table: [RANDOMNESS.md](RANDOMNESS.md).

### 1. Meet once, in person

On the receiver's machine (the receiver is Maxwell's Demon), after `assess`:

```bash
python3 mdemon.py setup --receiver ~/maxwell --sender /media/usb/sender --conversations 1000
```

This takes a few minutes. The receiver keeps `~/maxwell`; the sender takes the `sender` folder home on the USB stick and copies it to their machine, then runs `python3 mdemon.py assess --profile ~/sender` there. 1,000 conversations need 96 kB of pre-shared secret.

### 2. Send a message

The receiver starts waiting:

```bash
python3 mdemon.py receive --profile ~/maxwell --key-out key.bin --envelope-in envelope.bin --out message.txt
```

It writes a one-time public key to `key.bin` (147 kB) and waits up to an hour. Send `key.bin` to the sender over any channel.

The sender seals the message:

```bash
python3 mdemon.py send --profile ~/sender --key key.bin --message-file note.txt --envelope-out envelope.bin
```

Send `envelope.bin` back and place it where the receiver is waiting. The receiver's terminal prints `Delivered`, the message is in `message.txt`, and the one-time key is wiped. A message can be up to 952 bytes; `--message "text"` also works for short notes.

### 3. Check what is left

```bash
python3 mdemon.py status --profile ~/maxwell
```

When the conversations run out, meet again and run `setup` with fresh folders.

## What travels, and what never does

| File | Travels? | Notes |
| --- | --- | --- |
| `key.bin` | yes, over any channel | tagged: a swapped or altered key is detected by the sender |
| `envelope.bin` | yes, over any channel | tagged: a swapped, altered or replayed envelope is rejected |
| `public_A.npy`, `public_A.tag` | once, at the meeting (or later, openly) | tagged: a swapped matrix is refused on every load |
| `psk.bin` | **only in person, once** | whoever has it can impersonate either side |
| `journal.txt` | **never** | it is what stops a conversation number from being reused |
| `calibration.json` | **never** | describes one machine; it is refused anywhere else, so each machine runs `assess` |

## Rules that keep it safe

- **One profile, one machine.** Never run the same profile on two machines, and never restore an old copy of `journal.txt` from a backup: two journals could hand out the same conversation number twice.
- **Never commit or share `psk.bin` or `journal.txt`.** The `.gitignore` already excludes them.
- **If the sender sees "possible man in the middle", stop.** That conversation number is now used up; the receiver simply runs `receive` again for a new one.
- **Keep the profile folder on encrypted storage.** Overwriting files on SSDs does not guarantee the old data is gone.
- **`--message` puts the text in Python strings**, which cannot be wiped. Prefer `--message-file` for anything sensitive.

## Using it as a library

```python
import entropy, maxwells_demon as md
entropy.use_profile("profile")              # this machine's calibration (mdemon.py assess); without it, no secrets are made
psk = md.PreShared("psk.bin", "journal.txt")
A = md.load_public_matrix("public_A.npy", "public_A.tag", psk)
maxwell = md.MaxwellsDemon(A, psk)          # receiver: new_key(j), open(envelope)
sender = md.Sender(A, psk)                  # sender:   seal(key, message)
```

Messages go in and come out as numpy views on locked memory (`securemem.SecureBuffer`); call `.wipe()` when done. See `example.py`.

## Results

| | |
| --- | --- |
| Lattice | n = 768, q = 3329, noise in −2…2 |
| Estimated attack cost | about 2^182 classical and 2^165 quantum in the conservative core-SVP model; cheapest estimated attack (dual hybrid) about 2^196 ([PARAMETERS.md](PARAMETERS.md)) |
| Security proofs | IND-CPA from decision-LWE with an explicit bound; active attacker reduced to it via one-time tags (textbook, Section 7) |
| Forging a tag | at most 2^-127.9 per attempt (public matrix), 2^-136.9 (public key), 2^-139.2 (largest envelope), any computer; at most 2^-122.2 over a key's life |
| Decryption failure | at most 2^-296.46 per envelope, computed exactly, and detected |
| Randomness | measured per machine by `mdemon.py assess`; test machine 0.82–0.85 bits per raw bit, about what a perfect coin scores on these estimators; fold 32 gives δ ≤ 2^-73 per conversation; 188/188 NIST SP 800-22 sub-tests |
| Test suites | 24/24 attack checks, 12/12 tag cross-checks, 24/24 assessment checks; 0 copies of secrets found in memory |
| Sizes | public key 147,493 bytes; envelope 6.8–87 kB (messages up to 952 bytes); public matrix 1.2 MB |

## How to verify

**Lattice attacks, with the community estimator** ([lattice-estimator](https://github.com/malb/lattice-estimator), needs SageMath). Our parameters are exactly its built-in `schemes.Kyber768`, viewed as plain LWE:

```python
# sage -python
from estimator import *
params = LWE.Parameters(n=768, q=3329, Xs=ND.CenteredBinomial(2), Xe=ND.CenteredBinomial(2), m=768)
LWE.estimate.rough(params)   # minutes: primal and dual-hybrid, core-SVP style; compare with tools/params.py
LWE.estimate(params)         # longer: every supported attack
```

Our own script (`python3 tools/params.py`) gives 2^180 classical for the dual attack and 2^182 for the primal. For Kyber-512 parameters it gives a primal estimate of 2^112, where the estimator's rough mode reports 2^118.6, so our model looks conservative. Run it to confirm n = 768.

**Randomness, with NIST's tool** ([SP800-90B_EntropyAssessment](https://github.com/usnistgov/SP800-90B_EntropyAssessment)). Dump raw bits and compare its `H_original` with `entropy.py`:

```bash
python3 -c "import entropy; entropy.raw_lsbs(1_000_000).tofile('lsb.bin')"
ea_non_iid lsb.bin 1
```


## Limits

Proofs cover C conversations under one public matrix against an outsider in a game-based model, not an insider or a composable model, and nobody outside has checked them; attack costs come from our own run of the community lattice estimator (docs/PARAMETERS.md), not from an outside review; the randomness bound (δ ≤ 2^-73 per conversation at the calibrated fold) assumes independent raw bits, and no test can detect a deterministic source that looks random; authentication needs an in-person meeting; every message needs the receiver online to make a fresh key; an attacker can delay a key's genuine envelope by flooding it with junk, which the per-key rate limit drops cheaply but which also holds back the genuine envelope while the flood lasts (the key survives; the puzzle gate is meant to close this); every machine must run `assess` (textbook, Section 5.5); Python cannot guarantee constant time or wipe every transient value; keys are large (module lattices would shrink them more than 100-fold).
