"""Receiver cost of junk envelopes (tenet 7): how much work does a well-formed envelope with a bad tag cost the
receiver, compared with a genuine one? Informs whether MAX_FAIL can be raised far above 8.

Run from a scratch copy of the repository, never from a working folder that holds real profiles:
    python3 tools/junk_cost.py [tries]
It writes psk_*.bin and journal_*.txt test files into the current folder and removes them at the end.
For timing only, the public matrix is a fixture drawn with numpy (its contents do not change the cost);
every key, pad and noise value still comes from the jitter source as in normal use.
"""
import os, sys, time, platform
import numpy as np
sys.path.insert(0, os.getcwd())
import modulising as d
from securemem import secure_array

TRIES = int(sys.argv[1]) if len(sys.argv) > 1 else 200
FILES = ("psk_m.bin", "psk_s.bin", "journal_m.txt", "journal_s.txt", "public_A.npy")
for f in FILES:
    if os.path.exists(f): os.remove(f)
np.save("public_A.npy", np.random.default_rng().integers(0, d.Q, (d.N, d.N)).astype("<u2"))   # timing fixture
A = d.public_matrix()
d.make_preshared("psk_m.bin", 8)
import shutil; shutil.copy("psk_m.bin", "psk_s.bin")
receiver = d.ModulIsing(A, d.PreShared("psk_m.bin", "journal_m.txt"))
sender = d.Sender(A, d.PreShared("psk_s.bin", "journal_s.txt"))
d.MAX_FAIL = d.FAIL_BURST = 10 ** 9                                   # keep the key alive while junk is timed (the proposed change)


def envelope(j, size):
    kw = receiver.new_key(j)
    m, b = secure_array(np.uint8, (size,)); m[:] = 7
    t0 = time.perf_counter(); env = sender.seal(kw, m); t_seal = time.perf_counter() - t0
    b.wipe()
    return env, t_seal


def junk_from(env):
    x = bytearray(env); x[-1] ^= 1                     # well-formed, only the outer tag is wrong
    return bytes(x)


rows = []
for j, size, label in ((1, 8, "smallest envelope (8-byte message)"), (2, d.MAX_BLOCKS * d.BLOCK_BYTES - 24 - 48, "64 blocks (largest envelope)")):
    env, t_seal = envelope(j, size)
    junk = junk_from(env)
    t0 = time.perf_counter()
    for _ in range(TRIES):
        ok, _buf = receiver.open(junk)
        assert not ok
    t_junk = (time.perf_counter() - t0) / TRIES
    fails = receiver.keys[j]["fails"]
    t0 = time.perf_counter(); ok, buf = receiver.open(env); t_open = time.perf_counter() - t0
    assert ok; buf.wipe()
    rows.append((label, len(env), t_junk, t_open, t_seal, fails))

print(f"machine: {platform.machine()}, {platform.processor() or platform.platform()}, Python {platform.python_version()}")
print(f"{TRIES} junk envelopes per size; MAX_FAIL raised for the measurement")
for label, nbytes, tj, to, ts, fails in rows:
    print(f"{label}: {nbytes:,} bytes; junk rejected in {tj*1e3:.3f} ms each "
          f"({1/tj:,.0f} per second per core); genuine open {to*1e3:.1f} ms; seal {ts*1e3:.0f} ms; "
          f"counted failures {fails}")
for f in FILES:
    if os.path.exists(f): os.remove(f)
