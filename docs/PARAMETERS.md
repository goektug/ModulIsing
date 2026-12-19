# Concrete security of the LWE layer

Lattice estimator (github.com/malb/lattice-estimator, commit 67e4e7d of 27 Nov 2026), SageMath 10.10, run 10 Dec 2026.

Instance: n = 768, q = 3329, secret and error both centred binomial with eta = 2 (variance 1), m = 896 samples per secret (the ciphertext hybrid of the proof sketch; the key hybrid has 768).

```python
from estimator import *
params = LWE.Parameters(n=768, q=3329, Xs=ND.CenteredBinomial(2), Xe=ND.CenteredBinomial(2), m=896)
LWE.estimate(params)                                                    # all attacks, default cost model (MATZOV)
LWE.primal_usvp(params, red_cost_model=RC.ADPS16())                     # core-SVP, classical (0.292 beta)
LWE.primal_usvp(params, red_cost_model=ADPS16('quantum'))               # core-SVP, quantum (0.265 beta)
```

## All attacks, default cost model, m = 896

| Attack | Cost (log2 of ring operations) | Block size beta |
| --- | --- | --- |
| dual_hybrid | 196.4 | 589 |
| bdd | 201.0 | 606 |
| bdd_hybrid | 201.0 | 606 |
| usvp | 204.9 | 624 |
| dual | 214.3 | 654 |
| bkw | 238.2 |  |
| bdd_mitm_hybrid | 358.2 | 625 |

Cheapest attack: **dual_hybrid, about 2^196.4**. Arora-GB does not apply (cost infinite).

## Core-SVP (conservative model), with references

| Instance | n | q | m | beta | Classical | Quantum |
| --- | --- | --- | --- | --- | --- | --- |
| ModulIsing m=768 | 768 | 3329 | 768 | 624 | 2^182.2 | 2^165.4 |
| ModulIsing m=896 | 768 | 3329 | 896 | 624 | 2^182.2 | 2^165.4 |
| Kyber 768 | 768 | 3329 | 768 | 624 | 2^182.2 | 2^165.4 |
| Frodo976 | 976 | 65536 | 992 | 707 | 2^206.4 | 2^187.4 |

Findings:

- 896 samples give the same cost as 768: the best primal attack uses fewer samples than are available.
- Under known attacks the instance costs the same as Kyber-768 treated as plain LWE, because those attacks do not use module structure. This is a computed result for this instance, not a transfer of Kyber's published estimate.
- FrodoKEM-976 is about 24 bits stronger in core-SVP.
- Estimates are not proofs: they cover the attacks and cost models the estimator implements.

Machine: x86_64, Python 3.14.10 (Claude's cloud workspace).
