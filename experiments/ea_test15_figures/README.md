# Test 15: figures from the review of commit 0b12935f

Figures by **Raymond Chang, Codebat Technologies**, from his review of the Test 15 implementation at commit
`0b12935f724514064adb349fc67c1054d16c4b2f073e88d176c38249a49913ca`. Shared here with his permission.

They document the review process, not formal experimental approval. They show the implementation as it stood at
`0b12935f`; line numbers in them refer to that commit's `ea_test15.py`. Test 15 has not been frozen, drawn or run.

| File | What it shows | Where it was taken up |
| --- | --- | --- |
| `T15_Fig1_Stage2_Release_Gate.png` | Point T15-R01. At `0b12935f`, the mere existence of `investigation_216.md`, even an empty one, released Stage 2 after a Stage 1 fault. The proposed gate releases Stage 2 only after a documented disposition tied to the fault slots and evidence hashes, and holds it if the encoding, the verifier or the shared script is implicated. | `d55a8d9d`: dispositions in `investigation_<stage>.json`, with the conclusions `confined_to_run` and `shared_fault`. Later bound to the CSV rows as well as the evidence of every fault (T15-R3-A). |
| `T15_Fig2_Crash_Fault_Reconciliation.png` | Point T15-R02. A worker writes its fault evidence, the parent dies before recording the row, and the resume records the run as interrupted while the evidence stays on disk, so a check that reads only results.csv could miss the fault. The proposed reconciliation checks the evidence, the CSV and the start markers together and withholds until the fault is resolved. | `d55a8d9d`: the resume records such a run with its fault status, and every fault file counts as a fault whatever results.csv says. Later, one exclusion set for every count and statistic (T15-R3-B). |
| `T15_Fig3_Smoke_Log_Verification.png` | His independent checks of the Mac smoke log at `0b12935f`: 40 of 40 checks passed and none failed, 12 unique slots in the resource check, the maximum resident set size of the measured process at 216 and 288 cells, and the kill-and-resume check (2 earlier rows kept, 2 runs interrupted, 4 newly recorded). It refers to that earlier 40-check smoke log, not to the later, longer versions. | Parsed from the log only, with no independent execution. The memory values are not the combined memory of all workers and do not carry over to the full budget. |

The protocol, `experiments/ea_test15_protocol.md`, lists every point taken up from the review.
