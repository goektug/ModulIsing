# Laptop runs, Friday to Monday

Four jobs for the Mac (Intel, 8 physical cores). Use at most 6 at once, and check `pmset -g therm` an hour in: `CPU_Speed_Limit` above about 50 is fine, below that use fewer workers.

**First, a scratch copy.** Three of the jobs write test key files. Never run them in a folder that holds real profiles, `psk*.bin` or journals, and never commit what they write.

```bash
git clone https://github.com/goektug/ModulIsing.git ~/md-runs && cd ~/md-runs
python3 -m pip install numpy numba python-sat
```

| Order | Job | Cores | Command | Time | Result |
|---|---|---|---|---|---|
| 1 | Entropy, idle then under load (do this first, on a quiet machine) | 1, then 5 busy | `python3 tools/laptop/entropy_run.py --load 5` | about 10 to 20 min | `entropy_results/*.json` |
| 2 | Test 11 (pre-registered, fixed 10 Dec 13:06) | 3 | `python3 experiments/ea_test11.py draw` then `T11_WORKERS=3 python3 experiments/ea_test11.py run` | up to about 60 h | `experiments/ea_test11/` |
| 3 | Fuzzing, 24 h | 1 | `python3 tools/laptop/fuzz.py --hours 24 > fuzz.log` | 24 h | `fuzz.log`, `fuzz_findings/` |
| 4 | Kill-point tests, 10,000 kills | 1 | `python3 tools/laptop/crash_test.py --kills 10000 > crash.log` | about 3 to 5 h | `crash.log` |

Start 2, 3 and 4 in separate Terminal windows after 1 has finished. Each can be stopped with Ctrl-C; test 11 resumes where it stopped when started again.

**Bring back on Monday:** `entropy_results/*.json`, `experiments/ea_test11/results.csv` and `instances.json`, the last 20 lines of `fuzz.log` and anything in `fuzz_findings/`, and the last 20 lines of `crash.log`. Do not send `psk*.bin`, journals or `crash_test_files/`.

**What each one is for:**
- **Entropy** (gap 13, Mistral's point 1): the jitter source's entropy per raw sample on this machine, quiet and busy. A raw dump for NIST's `ea_non_iid` tool is saved too.
- **Test 11:** how the solvers' cost grows with size in 3D. Verdict rules are fixed in the script's header.
- **Fuzzing** (Phase 1 gate): every single-bit flip of an envelope must be rejected, then 24 h of random mutations through the parsers, `seal` and `open`. Any crash or accepted forgery is saved.
- **Kill-point tests** (tenet 6): the process is killed at random moments while reserving, using and retiring conversation numbers; after every kill, no number and no key material may have been used twice. This tests the program's ordering, not power loss.

## Strix, local model only (Sunday 13 Dec, beside test 11, after fuzzing ends)

The laptop is not available Tue 15 and Wed 16 Dec, so Strix moves forward: start it once the 24-hour fuzz run has finished, in the fuzzer's place. Limit Ollama to two threads so the total stays at five busy cores (test 11's three workers plus Strix): `OLLAMA_NUM_THREAD=2 ollama serve`. Test 11's verdict counts conflicts, not seconds, so the extra load slows it but does not change its result. Check `pmset -g therm` before starting; if the Mac is throttling, wait.

No API keys of any kind. Model: Liquid AI's LFM3-1.7B through Ollama (`lfm3`, about 1.1 GB, needs Ollama 0.40.13 or later).

```bash
ollama pull lfm3
git clone https://github.com/goektug/ModulIsing /tmp/md-strix      # a fresh clone, never the working folder
# put the honeytoken decoys (fake keys with unique random strings) beside /tmp/md-strix, never real files
export STRIX_LLM="ollama/lfm3"
export LLM_API_BASE="http://localhost:11434"
strix --target /tmp/md-strix
```

Strix also needs Docker for its sandbox. A 1.7B model is a smoke test, not a penetration test: count its findings as leads to check by hand. If its tool calls come back as plain text, update Ollama first. Bring back Strix's report and any line where a decoy string appears.
