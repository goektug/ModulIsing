# Test 13 pilot (descriptive only, not a test)

Run on the author's Mac on 17–18 Dec 2026, before test 13 was fixed, to choose its sizes, solver and budget
(`ea_test13_pilot.py`). Setting: the 4D escalation setting of test 13. One instance per box, drawn from the jitter
source and not reused in the test. All runs at once at lowest priority, with the Mac also doing other work, so the
times are rough.

| Cells | Box | CaDiCaL 1.5.3 | MapleChrono | Glucose 4 |
| --- | --- | --- | --- | --- |
| 81 | 3x3x3x3 | 70,744 (35 s) | 72,793 (73 s) | 242,857 (282 s) |
| 108 | 3x3x3x4 | 190,170 (123 s) | 295,002 (796 s) | 370,055 (438 s) |
| 144 | 3x3x4x4 | 821,198 (715 s) | 1,786,408 (4,779 s) | 4,151,731 (8,028 s) |
| 192 | 3x4x4x4 | not solved at 20,000,000 (23,576 s) | not solved at 5,000,000 (11,227 s) | not solved at 20,000,000 (35,889 s) |

Numbers are conflicts until a solution was found (every solution checked with the reference rule), or the budget at
which the run was stopped. Raw rows: `ea_test13_pilot.csv` (CaDiCaL, MapleChrono) and `ea_test13_pilot_glucose4.csv`.

**What this is not.** One instance per size says nothing about how the cost grows: single instances vary widely (for
example, Glucose needed 3.4 times CaDiCaL's conflicts at 81 cells but 1.9 times at 108). The pilot is excluded from
every verdict. The growth question is test 13's (`ea_test13.py`).

**What it decided.** 4x4x4x4 (256 cells) is out of reach; the test uses 81 to 192 cells. Glucose and MapleChrono are
left out of test 13, because one 192-cell run did not finish in over 10 and 3 hours. CaDiCaL's budget in the test is
100,000,000 conflicts, five times the pilot's.
