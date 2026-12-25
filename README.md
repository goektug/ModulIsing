# ModulIsing: In Theory

> [!WARNING]
> **Research software.** A post-quantum encryption scheme built from scratch, with written proofs, the whole chain from the real game to LWE machine-checked in Lean, that **no outside cryptographer has checked yet**. Do not use it to protect real secrets. Attacks, reviews and questions are welcome as issues.

Public-key encryption written from scratch in Python: plain **LWE** with n = 768 and q = 3329 (our own lattice-estimator run: about 2^182 classical and 2^165 quantum in the conservative core-SVP model, cheapest estimated attack about 2^196; [docs/PARAMETERS.md](docs/PARAMETERS.md)), one-time keys, one-time Wegman–Carter tags, and randomness measured from the machine's own timing noise. Each bit of the message key is placed at q/8 or 5q/8, the plain 1-bit encoding that lattice schemes use. Alongside it, an experiment: can the author's cellular automaton make attacks harder still?

> [!IMPORTANT]
> **Scope today: a post-quantum channel for parties who share a key once.** Two sides exchange a pre-shared key over a channel no attacker can read or tamper with (in person, by QR code or USB stick, when an app is installed, or generated on the server like an API key, as long as it reaches the device without crossing the network, for example as a QR code on the server's own screen), and afterwards communicate with one-time keys authenticated by it. That fits internal systems, your own devices, and an app talking to its own server. It is meant against **harvest now, decrypt later**: traffic recorded today should stay confidential against a later quantum attacker who never held the pre-shared key, as long as LWE is hard at these parameters. Only the contents are protected: when messages are sent and roughly how large they are stays visible to anyone recording. The proofs for this are written but not yet checked by anyone outside the project. The key exchange itself is outside the scheme: done in person, or by QR code from the server's own screen, it leaves nothing to record. It is **not** yet a protocol for strangers, such as browsers visiting a website: that needs public-key authentication and chosen-ciphertext security without a pre-shared key. **Next, in this order:** the Fujisaki–Okamoto transform for chosen-ciphertext security, hash-based signatures for authenticating public keys, then a handshake. Each comes with its own proof before it is claimed.
>
> **Where it is going.** In the future we aim to make this a small, open, self-hosted toolkit for people who run their own servers: a private post-quantum channel plus a gate against denial of service, with its limits stated plainly. The gate joins only if tests against distributed attackers show it helps. If the channel cannot be used, it should refuse, never fall back silently to traffic that can be recorded and read later.

> [!NOTE]
> **Open questions.** Answers, pointers to papers and attacks are welcome as issues.
> 1. **Size.** The public key is 147 kB and an envelope 6.8 to 87 kB. In network terms the key is 102 packets of 1,460 bytes: four rounds of a new connection's opening window, where an ML-KEM-768 public key fits in one packet. The key is 128 rows of 768 numbers: one row per bit of each block, because every coefficient carries a single bit, chosen for decryption-failure margin. Keys could be fetched ahead of time, which takes their size out of the moment of sending but does not remove it. Planned ([docs/V6_DESIGN.md](docs/V6_DESIGN.md)), after the proof's open point is closed and one change at a time: first, envelopes rounded to fewer bits, about 24% smaller (5.3 to 67.6 kB) with decryption failure at most 2^-182 per envelope on average over keys; later, only with a security argument for how the changes interact, one public key serving up to 1,000 envelopes or one day. The price of reuse is that messages sent under a key depend on that key staying secret until it is replaced, which one-time keys avoid. How would you shrink them within plain LWE and without outside primitives: fewer rows with more bits per coefficient (and less margin), compressing ciphertexts, other parameters, or only by moving to structured lattices?
> 2. **Key reuse.** A key reused for many envelopes will get the Fujisaki–Okamoto transform with SHA-3/SHAKE, so that crafted ciphertexts reveal nothing even if the pre-shared key leaks ([docs/V6B_ARGUMENT.md](docs/V6B_ARGUMENT.md)). Which variant fits plain LWE with one bit per coefficient best: implicit or explicit rejection, and which inputs to hash?
> 3. **The proof.** Many conversations share one public matrix, and the proven loss is 192 times the number of conversations. Can that bound be tightened?

![How a message travels in ModulIsing version 5: setup once in person, the receiver's tagged one-time public key, the sender sealing and tagging, the receiver checking the outer tag before any lattice work, then decrypting, checking and erasing; below, why it holds and the puzzle experiment kept apart.](docs/system-model.png)

*The whole scheme on one page: who does what, the rule that the outer tag is checked first, and why it holds.*

**[Website](https://goektug.github.io/ModulIsing/)** · **[Textbook with the proofs](docs/textbook.pdf)** · **[Full usage guide](docs/USAGE.md)**

---

## Why "ModulIsing"

*Modul* for what the project is built from. Its arithmetic is modular: lattice values mod q = 3329, tags mod 2^61 − 1. And its parts are modules, judged separately: the encryption rests on LWE and the one-time tags alone; the escalation puzzle is an experiment on availability and adds nothing to it; a handshake for strangers comes later, with its own proof.

*Ising* for the puzzle: a frustrated Ising automaton, after the physics model of interacting spins, which a visitor must run backwards. The capital I keeps it visible; in writing, the full name is used.

The subtitle says where the project stands. *In Theory*: its security rests on written proofs, machine-checked in Lean, that no outside cryptographer has checked yet. It becomes *In Practice* once it has been assessed and tested in an app.

The project was not called ModulIsing initially. The code keeps the new name while version 5 stays frozen: the files `modulising.py` and `mising.py`, the class `ModulIsing`, the Lean namespace `ModulIsing` and the repository address, so that links and the revisions others have read stay valid.

## Two parts, one repository

| | **The encryption** | **Escalation** (the experiment) |
| :--- | :--- | :--- |
| **What it is** | A finished tool: encrypt a message to someone you met once | A research lab: can the author's cellular automaton make attacks exhaust themselves? |
| **Security** | Rests on LWE and the one-time tags alone, with written proofs; the whole chain from the real game to LWE is machine-checked in Lean | **None yet.** It is a measured hypothesis, not part of the encryption |
| **Physics** | None: plain 1-bit encoding (q/8 or 5q/8); the physics lives in the puzzle | A frustrated Ising automaton whose coupling comes from K_d |
| **Run it** | `mising.py` (assess, setup, receive, send) | `experiments/escalation/escalation.py` |

You can use the encryption without ever running the experiment, and the experiment never touches your keys or messages. They meet at one point, so far only on paper: the encryption rate-limits failed tags per key (8 at once, then 1 per second) and erases a key after 2^17 of them. That limit is itself a denial-of-service lever, so any puzzle in front of it has to be judged against that threat, not assumed to solve it. How that could work, and what it would take: **[docs/ESCALATION.md](docs/ESCALATION.md)**.

## The frustrated Ising model

The **Ising model** is a grid of cells, each either up or down. Every cell prefers to agree with its neighbours, and a *coupling* sets how strongly. Below a critical coupling the grid is disordered; above it, order appears.

A model is **frustrated** when not every preference can be satisfied at once, so no arrangement makes every cell happy. In the author's [Equation Automata](https://arxiv.org/abs/2607.23167), the frustration comes from competing neighbourhoods: in a single step, one neighbour can push a cell to up while another pushes it to down, and the order of the writes decides. That conflict is what makes the automaton hard to run backwards.

## K_d: the coupling in any dimension

The exact critical coupling is known only in 2D. The author's approximation gives it for every dimension d:

**K_d = 4 / (9 (d − 1))**

In 3D this gives 2/9 ≈ 0.2222, within 0.3% of the simulated value (≈ 0.2217). It drifts slowly in higher dimensions (5D: 0.111 against ≈ 0.114). The coupling sets the share of live cells p through **p (1 − p) = K_d**, taking the dense root: p = 2/3 in 3D, 0.82 in 4D, 0.87 in 5D. (2D uses p(1 − p) = 1/8, so p = cos²(π/8).) The 2D model converges to the Ising critical inverse temperature, β_c = ½ ln(1 + √2) ≈ 0.4407.

## Escalation

The defender runs the automaton forwards, which is cheap. An attacker has to run it **backwards**: find a lattice that leads to the one they see. The plan: when an attack is detected, the defender rebuilds the automaton in one more dimension, with K_d setting the new coupling. (Detection is designed, not yet built.)

### The puzzle: the other side of the Garden of Eden

A **Garden of Eden** is a lattice with no predecessor: no lattice leads to it, so it can only ever be a starting state (Moore and Myhill, 1962–63). Running the automaton backwards is the constructive side of that question, the **predecessor problem**: given a lattice, find one that leads to it.

- **Every puzzle has an answer.** Many lattices lead to the same one here, and by the Garden of Eden theorem such a rule also has lattices with no predecessor. So a random lattice may be unsolvable. Puzzles are therefore made forwards, from a starting lattice drawn from physical noise and then discarded.
- **Why dimension matters.** In one dimension a predecessor can be found quickly by sweeping along the line (de Bruijn graphs; Sutner, 1991). For some cellular-automaton rules, deciding whether a predecessor exists is NP-complete (Sutner, 1995). Whether this rule's puzzles are hard in practice is the open question that escalation tests.

### Attack cost by dimension (one solver)

![The automaton escalating from 2D to 5D: a SAT solver cracks 2D and 3D, while 4D and 5D stay unsolved after 80 million conflicts](docs/escalation.png)

In one solver's runs, each added dimension raised the attack cost steeply, while the defender's step stays fast (0.5 ms at 4⁵). A SAT solver against one instance per dimension, side 4:

| Dimension | Cells | Attacker |
| :--- | :--- | :--- |
| 2D | 16 | cracked in 37 conflicts, instantly |
| 3D | 64 | cracked in 138,105 conflicts, 8 seconds |
| 4D | 256 | **unsolved** after 80 M conflicts (run stopped there) |
| 5D | 1,024 | **unsolved** after 80 M conflicts (run stopped there) |

This decides nothing yet about how the cost grows: one solver, one instance per size, and unsolved runs give only lower bounds. Pre-registered test 11 then asked that question within 3D (64 to 216 cells, nine instances per size, two solvers): CaDiCaL's verdict is EXPONENTIAL, with its median cost fitting exponential growth across all seven sizes; Glucose's verdict is UNDECIDED, because its medians exceeded the 50-million-conflict budget from 150 cells on, leaving too few sizes to decide. Pre-registered test 13 asked the same within 4D (81 to 192 cells): UNDECIDED for both solvers. This is solver evidence, not a proof. The automaton carries no security in the encryption itself. Details and limits: [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md).

## How to use it

### Encrypt a message with ModulIsing

Try it on one machine first:

```bash
git clone https://github.com/goektug/ModulIsing && cd ModulIsing
pip install numpy
python3 mising.py assess --profile demo   # once per machine: measure its randomness (a few minutes)
python3 example.py                        # one complete encrypted conversation
python3 tests/test_attacks.py             # 30 attack, robustness and memory checks (33 on Linux)
python3 tests/test_conformance.py         # the code against the Lean model, byte by byte (80 checks)
```

Between two people, the receiver and the sender:

```bash
# 0. once on each machine: measure its randomness
python3 mising.py assess --profile ~/receiver

# 1. once, together in person: create the shared secret (the sender takes their folder home)
python3 mising.py setup --receiver ~/receiver --sender /media/usb/sender --conversations 1000

# 2. per message: the receiver makes a one-time key and sends key.bin
python3 mising.py receive --profile ~/receiver --key-out key.bin --envelope-in envelope.bin --out message.txt

#    the sender seals the message and sends envelope.bin back; the receiver's command opens it
python3 mising.py send --profile ~/sender --key key.bin --message-file note.txt --envelope-out envelope.bin
```

Key and envelope files can travel over any channel. The profile folders never do. Every step, with the safety rules: **[docs/USAGE.md](docs/USAGE.md)**.

### Run the escalation experiment

Needs `pip install python-sat`. It saves every checkpoint and resumes if interrupted:

```bash
python3 experiments/escalation/escalation.py run results
python3 experiments/escalation/escalation.py report results
```

Or use the [Colab notebook](experiments/escalation/ModulIsing_escalation.ipynb).

## What we tested

| Check | Result | How to repeat it |
| --- | --- | --- |
| Attacks, robustness and memory | 30 of 30 checks pass (33 on Linux) | `python3 tests/test_attacks.py` |
| Tags against an independent implementation, with two planted bugs | 12 of 12; both bugs caught | `python3 tests/test_tags.py` |
| Code against the Lean model: every byte of keys and envelopes recomputed from the model, with planted deviations | 80 of 80; every deviation caught | `python3 tests/test_conformance.py` |
| Randomness assessment and its gate | 24 of 24 checks pass | `python3 tests/test_assess.py` |
| Process memory after a conversation | 0 copies of secrets found | `python3 tests/memscan.py` |
| Machine-checked proof (Lean 4 on VCVio) | Builds with no `sorry` and no warnings. One theorem, `final`, covers the real game: an attacker that sees the public keys, asks adaptively for whole envelopes under keys of its choice and hands any object to the receiver tells the two messages apart at most by the forgery probability in each world, twice `C · δ` for decryption failures, and the summed LWE advantages of the row and block reductions. Every step is checked: the authentication and correctness hops, both hybrid stages with exact reductions, the key `K` and the payload pad, and the joins between the protocol game and the lattice layer. The tag bound by counting keys is checked separately. The encoding of bytes as tag polynomials is checked too. Tested, not proved: that the code builds what the model describes (`tests/test_conformance.py`, [trace](docs/PROOF_TO_CODE.md)). The forgery term is bounded in Lean too, for the envelope tags (`final_tag`). On paper: the tags on public keys and on A ([scope](lean/vcvio/README.md)) | `lake build ModulIsing` in a VCVio clone ([steps](lean/vcvio/README.md#build)) |
| Hybrid-argument arithmetic (Lean 4 with Mathlib) | `lean/Hybrid.lean` builds with no `sorry` | `lake env lean lean/Hybrid.lean` in a Mathlib project |
| Crash test: the key lifecycle killed at random points | 10,000 kill points, 0 invariant failures (no conversation number or chunk used twice, none used before its journal entry). The guarantee assumes that fsync reaches stable storage, one process writes the journal, entries are only appended, and the journal is never restored from an older backup ([PROOF.md, A3](docs/PROOF.md#2-assumptions)) | `python3 tools/laptop/crash_test.py --kills 10000` |
| Fuzzing for 24 hours on an Intel Mac | all 54,360 single-bit flips of an envelope rejected; then 454,428,497 mutated keys and envelopes: 0 crashes, 0 accepted forgeries | `python3 tools/laptop/fuzz.py` |
| Min-entropy of the timing source on the development Mac | NIST's ea_non_iid tool: 0.859 bits per raw sample; our estimators 0.833 idle, 0.817 under load | `python3 tools/laptop/entropy_run.py` |
| Pre-registered test 11 (puzzle cost within 3D, 64 to 216 cells) | Complete, 126 runs. CaDiCaL: EXPONENTIAL. Glucose: UNDECIDED (medians above the 50-million-conflict budget from 150 cells on) ([results](experiments/ea_test11/results.csv)). | `python3 experiments/ea_test11.py report` |
| Pre-registered test 12 (3D to 4D escalation against 2D to 3D) | Stopped after the 2D and 3D phases, no verdict: 2D was solved at almost no cost (CaDiCaL median 0 conflicts), so the 4D bars became unreachable ([report](experiments/ea_test12_stopped.md), [results](experiments/ea_test12/results.csv)). | `python3 experiments/ea_test12.py report` |
| Pre-registered test 13 (puzzle cost within 4D, 81 to 192 cells) | Complete, 108 runs. CaDiCaL: UNDECIDED (every run solved; the exponential fit is better, but by less than the registered factor of 2). Glucose: UNDECIDED (7 of 9 runs at 192 cells reached the 100-million-conflict budget, which rules out the polynomial fit but does not establish the exponential one). The 144-cell shape 3×3×4×4 cost more than the larger 3×3×3×6 for both solvers, which led to test 14 ([results](experiments/ea_test13/results.csv)). | `python3 experiments/ea_test13.py report` |
| Pre-registered test 14 (shape at a fixed number of cells in 4D) | Complete, 48 runs, all solved and verified; no verdict was registered. 144 cells, 9 pairs (3×3×4×4 against 3×4×3×4): no effect shown (sign test p = 1.00 for CaDiCaL, 0.508 for Glucose). 216 cells, a 3-pair pilot (3×3×3×8 against 3×3×4×6): 3×3×3×8 was cheaper in every pair for both solvers (median paired ratio 0.238 for CaDiCaL, 0.128 for Glucose), but with three pairs the smallest possible p is 0.25 ([protocol](experiments/ea_test14_protocol.md), [results](experiments/ea_test14/results.csv)) | `python3 experiments/ea_test14.py report` |
| External field, exploratory F1 to F4 (2D and 3D, small sizes) | No verdict, by design. A strong negative field made one step backwards cheaper, clearly in 3D (in F4, cheaper on 86 of 89 field targets), and a weak field could make it dearer (f = −1/6: dearer in 44 of 60 matched pairs), so zero field is not the hardest case in general. All 200 UNSAT results are DRAT proofs checked by drat-trim ([README](experiments/field/README.md)) | the scripts in `experiments/field/` |
| Pre-registered test 15 (open axes at a fixed number of cells in 4D) | Frozen, not yet run: does a shape with more axes longer than 3 cost more at the same number of cells? Stage 1: 3×3×3×8 against 3×3×4×6 at 216 cells, CaDiCaL and Glucose; Stage 2: 3×3×4×8 against 3×4×4×6 at 288 cells, CaDiCaL; nine pairs each, verdict by a two-sided sign test at p < 0.05. Script, protocol and smoke test frozen at commit d195a066, recorded in the [manifest](experiments/ea_test15_manifest.json); instances not yet drawn ([protocol](experiments/ea_test15_protocol.md)) | `python3 experiments/ea_test15.py report` |

The first four rows are from the current code; the crash test, fuzzing and entropy rows come from the development Mac, before the fixes described below, which do not touch the code they exercised. SP 800-90B's restart tests are still to run. Partway through test 11, a helper process began taking the remaining runs from the largest end, with the same instances, solvers, budget and verdict rules (`experiments/ea_test11_helper.py`); the verdict counts conflicts, not seconds.

**Automated security review.** We ran an automated security agent, Strix 1.8.0, entirely on the development Mac (Intel, 32 GB, CPU only), with local models and no API keys. It worked on a separate copy of the repository with planted decoy key files, inside its Docker sandbox. A first run with LFM3-1.7B through Ollama was too small to review anything. The main model was Qwen4-35B-A3B, a mixture-of-experts model with about 3 billion active parameters, in Unsloth's UD-Q3_K_XL quantization, served by llama.cpp built from source with a 131,072-token context. Two broad runs with it produced an accurate threat model but were stopped, for time and then for memory, before any finding. A focused single-agent run, given that threat model and two surfaces (the public matrix and the randomness gate), read about 12 million input tokens over some 16 hours. It examined seven areas and ruled out five with its own test scripts. It confirmed two problems in our randomness checks: a lowered `--target` was silently accepted, and code that called the library directly made keys without the calibrated safety margin. It also found, independently, a weakness we had noted ourselves: the public matrix was checked less strictly at setup than when loaded. It filed one formal report and was preparing a second when its history outgrew the model's context window and the run stopped. We reproduced all three by hand and fixed them ([CHANGELOG](docs/CHANGELOG.md)). Decoy key files planted in its copy were never read. The threat model it worked from, with the instructions for the focused run, is in [docs/STRIX_THREAT_MODEL.md](docs/STRIX_THREAT_MODEL.md). An automated review is no substitute for an outside one.

## Next steps and the rules we hold ourselves to

**Limits we state plainly.** Confidentiality rests on one assumption, plain LWE. If a fundamentally faster attack on LWE appears, larger parameters will not save recorded messages; only future conversations can move to a new version. Metadata (when messages are sent, roughly how large they are) stays visible.

**Encryption, next version (after outside feedback).**
- A second, independent layer: mask each message also with one-time pad bytes from the pre-shared material, so that recorded contents survive an LWE break as long as the pre-shared material stays secret, and survive a later leak of that material as long as LWE holds. An attacker must break both. It adds no new assumption, but uses more pre-shared material (up to 952 bytes per message).
- First the proof: the joint distribution of the secret rows across keys that share A, step by step, and the assumptions the journal relies on. Done and machine-checked in Lean, from the real game to LWE ([lean/vcvio](lean/vcvio/README.md)). The forgery term and the tag encoding are machine-checked too.
- Size, one change at a time ([docs/V6_DESIGN.md](docs/V6_DESIGN.md)): rounded envelopes first; key reuse later, only with an argument that covers adaptive queries, compromise of the tag key, observable rejections, repeated use of one key and a failure bound for a fixed key.

**A handshake for parties who share no key (stage B).** In order, each step with its own proof before any claim: the Fujisaki–Okamoto transform, hash-based signatures built from scratch, the handshake itself, the puzzle as a gate in front of it, then app integration and outside review. Design rules we have set:
- Take the shape of the handshake from a Noise Protocol Framework pattern, with our own LWE key exchange where Noise uses elliptic-curve Diffie–Hellman. No elliptic curves and no RSA.
- Mix the pre-shared key in so that an attacker must break every part, never just one; refuse rather than fall back.
- Sign only the handshake; keep messages under one-time tags, which stay deniable between the two parties.
- Hash: SHA-3/SHAKE, no new design. The production path uses a well-maintained, independently audited implementation (the one exception to building every part ourselves). Our own implementation from the specification stays a research track, off the production path, checked against published test vectors, by differential testing and against independent implementations. Never build a keyed check as hash(secret ‖ message) with SHA-2 (length extension); include the public key in every hash, and encode every input unambiguously, with lengths and a label per purpose; domain separation, unambiguous encoding and transcript binding are protocol requirements, not implementation details.
- Signatures: weigh stateful schemes (LMS/XMSS-style, whose one-time keys fit our write-ahead journal) against stateless ones (SLH-DSA-style). State plain versus strong unforgeability explicitly, and never treat a signature as a unique fingerprint of a transcript.
- Anchor trust in a short fingerprint compared in person, such as a hash of the public matrix.
- Every device gets its own pre-shared key, never one key copied to many; the server that holds them all is the place to protect most.
- Every security bound names the counts it assumes; "no attack known" is never reported as "proven".

**The gate (only if it earns its place).** Statelessness needs either server state per puzzle or a reusable keyed hash, which waits on the hash decision. Each puzzle is bound to the client's first handshake message, and spent solutions are kept until they expire. The puzzle must beat a hash puzzle of matched honest cost in tests against distributed attackers, including attackers who pass puzzles to unwitting clients. Puzzles are versioned, cost every client the same, and are never a behaviour test. The handshake's own server cost is measured first, to see how strong a gate needs to be.

## Repository

```text
ModulIsing/
├── modulising.py   mising.py   jitter.py   entropy.py   securemem.py   example.py
├── tests/          attack suite, tag cross-check, assessment tests, memory scan
├── tools/          security estimates, lattice attacks on small instances
├── experiments/    Equation Automata: escalation runner, inversion attacks, pre-registered tests
├── physics/        the Equation Automata port and the physics experiments
├── lean/           machine-checked proofs: Hybrid.lean (arithmetic), vcvio/ (the whole proof on VCVio)
└── docs/           textbook, usage, escalation, experiments, randomness, changelog, acknowledgements
```

## References

This is a research project, so every source it relies on is listed here. Entries with a DOI were checked against Crossref (title, authors, year; none is marked retracted); arXiv entries against arXiv. Entries marked *no DOI* are conference papers or reports without one.

<!-- People who gave feedback are named here only once they have agreed. -->

### Lattices and LWE

- Regev, O. (2009). On lattices, learning with errors, random linear codes, and cryptography. *J. ACM*. https://doi.org/10.1145/1568318.1568324
- Regev, O. (2010). The Learning with Errors Problem (invited survey). *CCC 2010*. https://doi.org/10.1109/CCC.2010.26
- Applebaum, B., Cash, D., Peikert, C., Sahai, A. (2009). Fast cryptographic primitives and circular-secure encryption based on hard learning problems (LWE with the secret drawn from the noise distribution). *CRYPTO 2009*. https://doi.org/10.1007/978-3-642-03356-8_35
- Lindner, R., Peikert, C. (2011). Better key sizes (and attacks) for LWE-based encryption. *CT-RSA 2011*. https://doi.org/10.1007/978-3-642-19074-2_21
- Peikert, C. (2016). A decade of lattice cryptography. *Foundations and Trends in TCS*. https://doi.org/10.1561/0400000074
- Albrecht, M., Player, R., Scott, S. (2015). On the concrete hardness of Learning with Errors. *J. Math. Cryptol.* https://doi.org/10.1515/jmc-2015-0016
- Lattice estimator, commit 67e4e7d. https://github.com/malb/lattice-estimator (our run: [docs/PARAMETERS.md](docs/PARAMETERS.md))
- Bos, J. et al. (2016). Frodo: take off the ring! *CCS 2016*. https://doi.org/10.1145/2976749.2978425
- NIST (2024). FIPS 203, Module-lattice-based key-encapsulation mechanism standard. https://doi.org/10.6028/NIST.FIPS.203

### Authentication and composition

- Wegman, M., Carter, J. L. (1981). New hash functions and their use in authentication and set equality. *JCSS*. https://doi.org/10.1016/0022-0000(81)90033-7
- Bellare, M., Namprempre, C. (2000). Authenticated encryption: relations among notions and analysis of the generic composition paradigm. *ASIACRYPT 2000*. https://doi.org/10.1007/3-540-44448-3_41
- Reparaz, O., Balasch, J., Verbauwhede, I. (2017). Dude, is my code constant time? *DATE 2017*. https://doi.org/10.23919/DATE.2017.7927267

### Signatures and hashes (gap 1)

- NIST (2024). FIPS 205, Stateless hash-based digital signature standard (SLH-DSA). https://doi.org/10.6028/NIST.FIPS.205
- NIST (2026). SP 800-230, initial public draft: additional SLH-DSA parameter sets for limited-signature use cases. https://csrc.nist.gov/pubs/sp/800/230/ipd
- Kelsey, J., Kohno, T. (2006). Herding hash functions and the Nostradamus attack. *EUROCRYPT 2006*. https://doi.org/10.1007/11761679_12

### Randomness

- NIST (2018). SP 800-90B, Recommendation for the entropy sources used for random bit generation. https://doi.org/10.6028/NIST.SP.800-90B
- Trippel, T. et al. (2017). WALNUT: waging doubt on the integrity of MEMS accelerometers with acoustic injection attacks. *EuroS&P 2017*. https://doi.org/10.1109/EuroSP.2017.42
- Zhang, J. et al. (2019). SensorID: sensor calibration fingerprinting for smartphones. *IEEE S&P 2019*. https://doi.org/10.1109/SP.2019.00072
- Heninger, N. et al. (2012). Mining your Ps and Qs: detection of widespread weak keys in network devices. *USENIX Security 2012*. *No DOI.*

### Policy and context

- NIST (2026). IR 8547, Transition to post-quantum cryptography standards. https://doi.org/10.6028/NIST.IR.8547
- Anthropic and OpenAI (2026). Joint statement on cryptography. https://www.anthropic.com/news/joint-statement-cryptography
- Bitcoin developers (2026). Joint statement on post-quantum signature prioritization. https://delvingbitcoin.org/t/joint-statement-on-post-quantum-signature-prioritization/3166
- Ng Chong (2026). CAPTCHAs losing ground to AI. UNU Campus Computing Centre. https://c3.unu.edu/blog/captchas-losing-ground-to-ai

### Client puzzles and abuse mitigation

- Dwork, C., Naor, M. (1992). Pricing via processing or combatting junk mail. *CRYPTO '92*. https://doi.org/10.1007/3-540-48071-4_10
- Juels, A., Brainard, J. (1999). Client puzzles: a cryptographic countermeasure against connection depletion attacks. *NDSS 1999*. *No DOI.*
- Aura, T., Nikander, P., Leiwo, J. (2000, published 2001). DOS-resistant authentication with client puzzles. *Security Protocols 2000*. https://doi.org/10.1007/3-540-44810-1_22
- Wang, X., Reiter, M. (2003). Defending against denial-of-service attacks with puzzle auctions. *IEEE S&P 2003*. https://doi.org/10.1109/SECPRI.2003.1199329
- Laurie, B., Clayton, R. (2004). "Proof-of-work" proves not to work. *WEIS 2004*. *No DOI.*
- Abadi, M., Burrows, M., Manasse, M., Wobber, T. (2005). Moderately hard, memory-bound functions. *ACM TOIT*. https://doi.org/10.1145/1064340.1064341
- Rivest, R., Shamir, A., Wagner, D. (1996). Time-lock puzzles and timed-release crypto. MIT technical report. *No DOI.*
- Nir, Y., Smyslov, V. (2016). Protecting Internet Key Exchange Protocol Version 2 (IKEv2) Implementations from Distributed Denial-of-Service Attacks. RFC 8019. https://doi.org/10.17487/RFC8019
- Chen, L., Morrissey, P., Smart, N., Warinschi, B. (2009). Security notions and generic constructions for client puzzles. *ASIACRYPT 2009*. https://doi.org/10.1007/978-3-642-10366-7_30
- Stebila, D. et al. (2011). Stronger difficulty notions for client puzzles and denial-of-service-resistant protocols. *CT-RSA 2011*. https://doi.org/10.1007/978-3-642-19074-2_19
- Canetti, R., Halevi, S., Steiner, M. (2005). Hardness amplification of weakly verifiable puzzles. *TCC 2005*. https://doi.org/10.1007/978-3-540-30576-7_2
- Groza, B., Warinschi, B. (2012). Revisiting difficulty notions for client puzzles and DoS resilience. *ISC 2012*. https://doi.org/10.1007/978-3-642-33383-5_3
- Biryukov, A., Khovratovich, D. (2016). Equihash: asymmetric proof-of-work based on the generalized birthday problem. *NDSS 2016*; journal version *Ledger* (2017). https://doi.org/10.5195/ledger.2017.48
- Manivannan, A., Sethuraman, S. C., Vimala Sudhakaran, D. P. (2024). mCaptcha: replacing captchas with rate limiters to improve security and accessibility. *CACM*. https://doi.org/10.1145/3660628
- Tor Project. Onion service proof-of-work. https://onionservices.torproject.org/technology/security/pow/ and proposal 327, https://spec.torproject.org/proposals/327-pow-over-intro.txt
- Anthropic Frontier Red Team (2026). Containing agents with honeytokens. https://www.anthropic.com/research/honeytokens

### Cellular automata, Ising models and hardness

- Myhill, J. (1963). The converse of Moore's Garden-of-Eden theorem. *Proc. AMS*. https://doi.org/10.1090/S0002-9939-1963-0155764-9
- Moore, E. F. (1962). Machine models of self-reproduction. *Proc. Symp. Appl. Math.* 14. *No DOI.*
- Sutner, K. (1991). De Bruijn graphs and linear cellular automata. *Complex Systems* 5. *No DOI.*
- Sutner, K. (1995). On the computational complexity of finite cellular automata. *JCSS*. https://doi.org/10.1006/jcss.1995.1009
- Wolfram, S. (1986). Cryptography with cellular automata. *CRYPTO '85*. https://doi.org/10.1007/3-540-39799-X_32
- Meier, W., Staffelbach, O. (1991). Analysis of pseudo random sequences generated by cellular automata. *EUROCRYPT '91*. https://doi.org/10.1007/3-540-46416-6_17
- Domany, E., Kinzel, W. (1984). Equivalence of cellular automata to Ising models and directed percolation. *PRL*. https://doi.org/10.1103/PhysRevLett.53.311
- Barahona, F. (1982). On the computational complexity of Ising spin glass models. *J. Phys. A*. https://doi.org/10.1088/0305-4470/15/10/028
- Monasson, R. et al. (1999). Determining computational complexity from characteristic "phase transitions". *Nature*. https://doi.org/10.1038/22055
- Onsager, L. (1944). Crystal statistics. I. A two-dimensional model with an order-disorder transition. *Phys. Rev.* https://doi.org/10.1103/PhysRev.65.117
- Kramers, H. A., Wannier, G. H. (1941). Statistics of the two-dimensional ferromagnet. Part I. *Phys. Rev.* https://doi.org/10.1103/PhysRev.60.252
- Gaudreault, M. (2025). Approximate thermodynamics of the two-dimensional Ising model in an external magnetic field. *J. Phys. A*. https://doi.org/10.1088/1751-8121/adcd32
- Islamoglu, G. (2026). Kramers-Wannier duality at the heart of traffic. arXiv:2607.23167. https://arxiv.org/abs/2607.23167
- Ramsauer, H. et al. (2020). Hopfield networks is all you need. arXiv:2008.02217. https://arxiv.org/abs/2008.02217
- Yee, B. et al. (2026). From classical to quantum: extending Prometheus for unsupervised discovery of phase transitions (3D Ising and quantum systems). arXiv:2602.14928 (v4). https://arxiv.org/abs/2602.14928
- Özönder, Ş. (2025). Attention to order: transformers discover phase transitions via learnability. arXiv:2510.07401. https://arxiv.org/abs/2510.07401
- McGreevy, J. Physics 239a lecture notes, "Where do quantum field theories come from?" (sections 2.1, 2.2, 5.1). https://mcgreevy.physics.ucsd.edu/s14/239a-lectures.pdf
- Kalinin, K. P., Berloff, N. G. (2018). Blockchain platform with proof-of-work based on analog Hamiltonian optimisers. arXiv:1802.10091. https://arxiv.org/abs/1802.10091
- Amin, M. H. et al. (2025). Blockchain with proof of quantum work. arXiv:2503.14462. https://arxiv.org/abs/2503.14462
- Chou, J., Bramhavar, S., Ghosh, S., Herzog, W. (2019). Analog coupled oscillator based weighted Ising machine. *Sci. Rep.* https://doi.org/10.1038/s41598-019-49699-5
- Bybee, C. et al. (2023). Efficient optimization with higher-order Ising machines. *Nat. Commun.* https://doi.org/10.1038/s41467-023-41214-9
- Graber, M., Hofmann, K. (2024). An integrated coupled oscillator network to solve optimization problems. *Commun. Eng.* https://doi.org/10.1038/s44172-024-00261-w
- Belateche, Z. DIMPLE: Digital Ising Machines with Programmable Logic, Easily (FPGA design), as described by T. Pluck, "DIMPLE's energy landscape". https://thomaspluck.github.io/dimple_kuramoto.html

### Software, specifications and web sources

Notes on each in [docs/study/](docs/study/README.md).

- Tor Project. Onion service proof-of-work specification (common protocol, v1 Equi-X). https://spec.torproject.org/hspow-spec/
- tevador. Equi-X. https://github.com/tevador/equix
- TecharoHQ. Anubis. https://github.com/TecharoHQ/anubis
- mCaptcha. https://github.com/mCaptcha/mcaptcha and https://github.com/mCaptcha/pow_sha256
- CrowdSec. https://github.com/crowdsecurity/crowdsec
- OWASP Core Rule Set. https://coreruleset.org
- ThreatDefence. Agentic attack detections (MIT). https://github.com/ThreatDefence/agentic-attack-detections
- morluto. REA. https://github.com/morluto/rea
- usestrix. Strix. https://github.com/usestrix/strix
- Liquid AI. LFM3-1.7B. https://huggingface.co/LiquidAI/LFM3-1.7B
- Qwen team (Alibaba). Qwen4-35B-A3B, Apache 2.0; run locally in Unsloth's UD-Q3_K_XL quantization as the model behind Strix. https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF and https://unsloth.ai/docs/models/qwen4
- ggml-org. llama.cpp (llama-server, built from source). https://github.com/ggml-org/llama.cpp
- Ollama. https://ollama.com

## Feedbacks

- Raymond Chang, Codebat Technologies: technical feedback on an earlier version and on the current version of this project, on the NIST PQC Forum. Named with his permission.
- Mayckon Giovani: independent technical feedback and review comments on an earlier version and on the current version of this project, on the NIST PQC Forum. Named with his permission.

Feedback is not an endorsement or a formal security validation of the construction.

---

**Equation Automata:** [2D](https://github.com/goektug/Equation-Automata) · [3D](https://github.com/goektug/Equation-Automata-3D) · [paper](https://arxiv.org/abs/2607.23167)

Göktuğ İslamoğlu. Built with Claude Opus 5.5 and Opus 5.6 (Anthropic), with feedback from Mistral AI's Le Chat ([acknowledgements](docs/ACKNOWLEDGEMENTS.md), [changelog](docs/CHANGELOG.md)).
