# Bucket 4 study notes

Read on 10 December 2026, mostly from specifications, project pages and abstracts. Full papers and source code are the next pass.

| Note | Topic | Main lesson for gate v1 |
| --- | --- | --- |
| tor-pow.md | Tor onion-service proof-of-work, Equi-X | Dormant at 0, effort from load, priority queue, cap; verify before the tag check; version the puzzle |
| client-puzzles.md | Difficulty of one puzzle versus many; Juels–Brainard 1999 (added 13 Dec) | n puzzles must cost about n times one; test solver reuse across instances; a hash puzzle of matched cost is the baseline the automaton puzzle must beat |
| noise.md | Noise Protocol Framework as the template for B's handshake; an app with its own server (and two people who meet) as the use case for model A | pick a pattern first, replace its Diffie–Hellman steps with our LWE exchange, mix the PSK in so both must break, refuse rather than fall back |
| web-pow-gates.md | Anubis, mCaptcha | Wait budget for the slowest device; 30-s single-use challenges; hash puzzles are easy to accelerate |
| crowdsec-crs.md | CrowdSec, OWASP CRS | Classification by IP and scores is not our gate; CRS as a log-only filter for PetRank |
| ising-hardware.md | Spin-glass proof-of-work, Ising machines | Our puzzle fits Ising hardware; fairness and the annealing work matter more |
| honeytokens.md | Anthropic honeytokens | Decoys for Strix on the laptop and for PetRank |
| rea.md | REA | Only for compiled parts, Ghidra only, no API keys |
| rfc8019.md | RFC 8019, client puzzles in IKEv2 (read 11 Dec) | Escalate only under attack; several solutions to cut variance; priority by effort; stop solution reuse; a stateless cookie needs a reusable MAC, which we don't have |

Still open: the Anubis and mCaptcha source (with REA for their built WebAssembly), full texts of the client-puzzle papers, the DIMPLE paper, and ThreatDefence's rules (author's link needed). Fairness rule and wait budget are recorded in HANDOFF under gate v1.
