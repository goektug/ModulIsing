# Security policy

ModulIsing (formerly Maxwell's Demon) is research software. It has had no outside audit, and it must not protect real secrets. There are no releases and no supported versions: only the current `main` branch exists, and fixes go there.

## What to report

Anything that breaks a claim the project makes, measured against [docs/SPEC.md](docs/SPEC.md) and [docs/PROOF_SKETCH.md](docs/PROOF_SKETCH.md). For example:

- an attack on the encryption cheaper than the costs in [docs/PARAMETERS.md](docs/PARAMETERS.md);
- an error in a reduction, or a step the proof sketch skips;
- a tag forgery, or a way to make the receiver accept a changed envelope;
- reuse of a one-time key, a conversation number or a chunk of the pre-shared key, including after a crash or restart;
- a way to get decryptions or timing information out of the receiver;
- a weakness in the randomness from timing jitter, or in how it is assessed;
- the code doing something other than what SPEC.md says;
- a parser crash or hang on crafted input.

The Ising automaton puzzle makes no security claim yet. Results that make it much easier to solve than our tests suggest are very welcome, as research.

The limits already listed in the README's scope box and on the website, under "What it is not, yet", are known. Please don't report them as new, but do tell us if one is worse than we say.

## How to report

- **A flaw that could hurt someone who used the code despite the warning:** use GitHub's private vulnerability reporting (the "Report a vulnerability" button on this repository's Security tab).
- **Everything else, including errors in the mathematics:** open a public issue. Public discussion helps here.

Please test only against your own copy of the code. There is no live service to attack.

## What happens next

One person maintains this project. I aim to reply within 14 days. Confirmed problems are fixed on `main`, recorded in [docs/CHANGELOG.md](docs/CHANGELOG.md), and, where they change a claim, corrected in the README, the website and the proof sketch.

If you agree, you will be credited by name in the changelog and in [docs/ACKNOWLEDGEMENTS.md](docs/ACKNOWLEDGEMENTS.md). Nobody is named without consent. There is no bug bounty.

## Dependencies

The cryptography is written from scratch and uses no outside cryptography library. The code relies on Python and NumPy. Report problems in those upstream; tell us if one affects this project.
