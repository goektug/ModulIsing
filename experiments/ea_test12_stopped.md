# Test 12: stopped, no verdict

Pre-registered test 12 (`ea_test12.py`) asked whether the escalation step from 3D to 4D keeps up with the step from
2D to 3D, on boxes of side 4. It was stopped by the author after the 2D and 3D phases, before any 4D run, and has no
verdict.

| Dimension | Cells | CaDiCaL median conflicts | Glucose median conflicts |
| --- | --- | --- | --- |
| 2D | 16 | 0 | 58 |
| 3D | 64 | 190,332 | 520,426 |

**Why it was stopped.** The 4D budget was fixed as each solver's bar b = C_3² / C_2. With the 2D instances solved
at almost no cost, the bars became 36.2 billion conflicts for CaDiCaL (C_2 taken as 1) and 4.67 billion for Glucose:
hundreds of days of solving at this machine's rate, against the test's 13-day limit. No 4D median could have
reached its bar, so the test could not decide anything.

**The cause** was a design flaw: 16 cells in 2D sit at the solvers' floor, so the ratio the test relied on measured
nothing. Test 13 avoids it: its pilot checked that the smallest size costs a solver tens of thousands of conflicts
before the sizes were fixed.

Raw results: `ea_test12/` (instances and every run).
