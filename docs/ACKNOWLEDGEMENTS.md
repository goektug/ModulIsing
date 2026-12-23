# Acknowledgements

## Feedbacks

Raymond Chang (Codebat Technologies) gave technical feedback on an earlier version on the NIST PQC Forum, and further feedback on the current one. I have tried to improve on it. The design and any remaining errors are mine.

Mayckon Giovani gave independent technical feedback and review comments on an earlier version on the NIST PQC Forum, and on the current one. I have tried to improve on it. His comments are not an endorsement or a formal security validation of the construction.

## Tools and earlier work

Code, experiments and documentation were developed with Claude Opus 5.5 and Opus 5.6 (Anthropic), working with the author.

The Ising automaton behind the planned puzzle gate is human work: the author designed the escalating frustrated Ising automaton and its Garden of Eden puzzle himself, before this project, and published it as [arXiv:2607.23167](https://arxiv.org/abs/2607.23167). The experiment scripts in this repository that test it were written with Claude.

Mistral AI's assistant Le Chat gave feedback on this project twice. Both rounds of feedback shaped what is in this repository. This is feedback from an AI assistant, not a review:

> Mistral AI, Le Chat. *Analysis of Maxwell's Demon* (github.com/goektug/ModulIsing), 4 December 2026. First round: physics framing, randomness, tags, pre-shared secrets. Second round: per-machine randomness guarantees, tag cross-check, lattice-estimator check. Unpublished correspondence with the author.


**Mistral (Le Chat), feedback of 2026-12-04.** Mistral read the repository and wrote a critique that shaped this release. Its points, and what was done with each:

| Mistral's point | Response |
| --- | --- |
| The physics framing is branding, not security; placing symbols at 45°/135°/225°/315° is 2-bit quantization plus noise | Agreed for the encryption: the symbol placement adds no security, and ModulIsing rests on LWE and the one-time tags. The physics was then tested separately as a possible source of hardness (see [EXPERIMENTS.md](EXPERIMENTS.md)): the Frustrated Ising automaton is 10 to 50 times harder to run backwards than the original, and in 2D there is a significant jump at 100 × 100, which the author attributes to neighbourhood interactions and frustration. Growth stays polynomial so far, so whether the physics can carry security is an open problem, not a dismissed one |
| Jitter randomness is hard to justify; an attacker who models it better breaks everything downstream | Agreed; this is the main open risk. New textbook Section 5.5 bounds it under an explicit model and lists what remains |
| Hand-rolled tags have "the same proof problem" | Not quite: the tags are a Wegman–Carter polynomial MAC with one-time keys, which is unconditionally secure. The bound is now written out as a lemma. Its one dependency is good randomness, which leads back to the point above |
| One-time pre-shared secrets are operationally restrictive | Agreed; listed under Limits. A from-scratch lattice signature would remove it |
| Suggested: rigorous entropy analysis; reduction to a stated assumption with concrete parameters; review by cryptographers | The first two are done in this release, as far as a model allows. The third is open, and reviews are welcome |

**Mistral (Le Chat), second feedback of 2026-12-04.** It re-read the repository and set three priorities, which shaped v3.1:

| Mistral's point | Response |
| --- | --- |
| Per-machine randomness guarantees; a one-shot assessment certifies the benchmark machine, not the user's | `mising.py assess` stores a per-machine calibration; every key re-checks the source and refuses below the bar |
| Report the δ bound and the margin against a target, not just pass/fail | The assessment prints δ and the margin for every fold, and warns when the margin is under 3 bits |
| Wire the repetition-count and adaptive-proportion tests to the calibrated cutoffs; say what they cannot catch | Done; `tests/test_assess.py` shows a deterministic fake source passing everything |
| Cross-check the tag arithmetic against an independent implementation, with edge cases and near-miss forgeries | `tests/test_tags.py`, including the exact best forger on a small prime and two planted bugs |
| Put the lattice-estimator command in the README so an outside check is one command away | *How to verify* in the [README](../README.md#how-to-verify) |
| Its first reading of the tags as "self-built MACs" | It agreed that one-time Wegman–Carter tags have a complete information-theoretic bound, so the remaining risk was the arithmetic, now cross-checked |
