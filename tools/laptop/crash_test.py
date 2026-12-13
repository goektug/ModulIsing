"""Kill-point tests of the one-time key lifecycle (tenet 6: a reused key or tag mask is a catastrophic forgery).

A child process loops over conversation numbers exactly as the sender does: reserve(j) (write-ahead journal,
fsync), use chunk j (recorded in sent.log with a fingerprint of its bytes, fsync), retire(j) (zero the chunk on
disk, fsync). The parent kills it with SIGKILL at a random moment, restarts it on the same files, and after every
kill checks the invariants:
  1. every conversation in sent.log is in the journal (it was reserved before use);
  2. no conversation number appears twice in sent.log;
  3. no chunk fingerprint appears twice (no key material used twice), and no used chunk was all zeros
     (a retired chunk was never used again);
  4. every journal line parses (no torn writes that hide a reservation).
Limits: SIGKILL kills the process, not the machine. Data already handed to the OS survives, so this tests the
program's ordering, not power loss or a disk that lies about fsync.
Run from a scratch copy of the repository:  python3 tools/laptop/crash_test.py --kills 10000
"""
import argparse, os, random, signal, subprocess, sys, time
sys.path.insert(0, os.getcwd())
DIR = "crash_test_files"; PSK, JOURNAL, SENT = (os.path.join(DIR, f) for f in ("psk.bin", "journal.txt", "sent.log"))
CONV = 2000


def child():
    import maxwells_demon as d
    psk = d.PreShared(PSK, JOURNAL)
    order = list(range(psk.capacity)); random.shuffle(order)
    for j in order:
        try:
            psk.reserve(j)
        except d.Rejected:
            continue
        chunk = bytes(psk.chunk(j, 0)) + bytes(psk.chunk(j, 1))
        fp = chunk.hex() if any(chunk) else "ZERO"            # test key material only; files are deleted
        with open(SENT, "a") as f:
            f.write(f"{j},{fp}\n"); f.flush(); os.fsync(f.fileno())
        psk.retire(j)
    os._exit(3)                                            # every conversation used up


def check():
    bad = []
    journal = []
    for line in open(JOURNAL) if os.path.exists(JOURNAL) else []:
        try: journal.append(int(line))
        except ValueError: bad.append(f"torn journal line {line!r}")
    sent = [l.strip().split(",") for l in open(SENT)] if os.path.exists(SENT) else []
    sent = [s for s in sent if len(s) == 2 and s[1]]                  # a torn last line of sent.log is not a use
    js = [int(s[0]) for s in sent]; fps = [s[1] for s in sent]
    if set(js) - set(journal): bad.append(f"used but never reserved: {sorted(set(js) - set(journal))[:5]}")
    if len(js) != len(set(js)): bad.append("a conversation number was used twice")
    real = [f for f in fps if f != "ZERO"]
    if len(real) != len(set(real)): bad.append("the same key material was used twice")
    if "ZERO" in fps: bad.append("a retired (zeroed) chunk was used")
    return bad, len(js)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--kills", type=int, default=10000)
    ap.add_argument("child", nargs="?"); a = ap.parse_args()
    if a.child == "child":
        return child()
    import maxwells_demon as d
    sys.path.insert(0, os.path.join(os.getcwd(), "tests")); import calibrate_here; calibrate_here.ensure()
    kills = 0; failures = 0; t0 = time.time(); rounds = 0
    template = "crash_test_template_psk.bin"                # made once from the jitter source, copied per round
    if not os.path.exists(template):
        print("making the test pre-shared key (one time, takes a few minutes)", flush=True)
        d.make_preshared(template, CONV)
    import shutil
    while kills < a.kills:
        if os.path.isdir(DIR):
            for f in os.listdir(DIR): os.remove(os.path.join(DIR, f))
        os.makedirs(DIR, exist_ok=True)
        shutil.copy(template, PSK); rounds += 1
        while kills < a.kills:
            p = subprocess.Popen([sys.executable, __file__, "child"])
            time.sleep(random.uniform(0.2, 1.5))              # child start-up (imports) takes a few hundred ms
            if p.poll() is not None:
                if p.returncode == 3: break                   # all conversations used: start a new round
                failures += 1; print(f"child exited early with {p.returncode}", flush=True); continue
            p.send_signal(signal.SIGKILL); p.wait(); kills += 1
            bad, used = check()
            if bad:
                failures += 1; print(f"kill {kills}: INVARIANT BROKEN: {bad}", flush=True)
            if kills % 500 == 0:
                print(f"{time.strftime('%H:%M:%S')}  kills {kills:,}  rounds {rounds}  used {used:,}  "
                      f"failures {failures}  ({(time.time()-t0)/kills:.2f} s per kill)", flush=True)
    print(f"done: {kills:,} kill points, {failures} invariant failures", flush=True)
    for f in (template,): os.remove(f)
    shutil.rmtree(DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
