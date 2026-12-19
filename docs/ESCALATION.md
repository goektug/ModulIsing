# Attaching escalation to ModulIsing

Today the two parts are separate: the encryption's security rests on LWE and the one-time tags alone, and the escalation experiment never touches keys or messages. This page sets out what it would take to connect them, and what would not work.

## What would not work: encrypting with the automaton alone

Encryption needs a **trapdoor**: the receiver must be able to undo it. The automaton is a candidate **one-way** function: easy forwards, hard backwards for everyone, the receiver included. So it cannot, on its own, hide a message that someone is meant to read. Any attachment has to give it a different job.

## The trigger is already there

The encryption already **detects attacks**. A well-formed envelope whose tag fails is counted against its key, and after 8 such rejections the key is erased (malformed junk is dropped without counting). That counter is the natural signal for escalation: when it rises, the receiver raises the automaton's dimension, 2D → 3D → 4D → …, with K_d = 4/(9(d−1)) setting the coupling at each step.

## Option A: a puzzle that rate-limits attackers (the most natural fit)

The automaton has the shape of a **proof-of-work**: checking an answer is cheap (one forward step, 0.5 ms at 4⁵), while finding one means running it backwards.

1. **The receiver attaches a puzzle to each one-time key:** a lattice T produced from fresh physical noise by one forward step in dimension d.
2. **The sender solves it:** they find any lattice X with step(X) = T, and put X into the envelope, covered by the tags.
3. **The receiver checks X first,** in one forward step, before any lattice or tag work. An envelope without a valid X is dropped and **does not count** toward the 8 rejections.
4. **Escalation:** when rejections rise, the next key's puzzle uses a higher d, or a larger side.

**What it buys:** this addresses a limit listed in the README ("an attacker can make a key expire by sending 8 junk envelopes"). Every junk envelope would now cost the attacker a puzzle.

**What it does not buy:** confidentiality. That still rests on LWE.

**The catch:** the honest sender pays the same puzzle. So the dimension can only rise as far as an honest sender can afford, for example 3D (seconds), not 4D (hours or more). The attack costs are also **heavy-tailed**: some puzzles of the same size are far harder than others, and a puzzle needs predictable difficulty. That would have to be measured and tuned first.

## Option B: an extra secret layer (harder, and against one of this project's rules)

Sender and receiver share a pre-shared secret. A fresh piece of it could seed the automaton, and part of its evolution could serve as a keystream XORed onto the message before the LWE layer.

- **Security can only add, never subtract,** if the automaton's key is independent of the LWE key: breaking the message still needs breaking LWE.
- **But the layer is only worth something if the automaton is a good pseudorandom generator** when only part of its state is seen. That is a different and stronger property than "hard to run backwards". The closest precedent, Wolfram's rule 30 cipher, was broken (Meier and Staffelbach, 1991).
- **It expands a short secret deterministically,** which conflicts with this project's rule of **no deterministic randomness**. It would also use up the pre-shared secret faster.

## What any attachment needs

1. **A role:** Option A or B above, or another job where "hard to run backwards" is exactly the property needed.
2. **An authenticated dimension:** d must be inside the tagged header, so that an attacker cannot force a lower dimension (a **downgrade attack**).
3. **Hardness evidence:** a pre-registered verdict with three runs per size, more than one solver, the local patch attack (the open problem in [EXPERIMENTS.md](EXPERIMENTS.md)) and, for any security claim, a reduction or years of outside cryptanalysis.
4. **Predictable cost for the honest side:** in Option A especially, puzzle difficulty must not have a heavy tail that locks out genuine senders.
5. **Tests:** new attack tests for downgrade, for replaying an old puzzle solution, and for junk envelopes under escalation, added to `tests/test_attacks.py`.
6. **Engineering:** a constant-time forward step, and K_d checked in each dimension used (it drifts slowly as d grows).

Until these are met, escalation stays what it is today: a measured hypothesis that runs beside the encryption, not inside it.
