"""Parser and receiver fuzzing for the Phase 1 gate ("fuzzers run 24 hours without a crash").

Phase A, exhaustive: every single-bit flip of a 1-block envelope must be rejected by open().
Phase B, random, for the given hours: mutated keys and envelopes (bit flips, byte overwrites, truncation,
extension, splices, edited header fields) go through parse_key, parse_envelope, Sender.seal and
MaxwellsDemon.open. (unpack12 is not fuzzed directly: it is internal, and its callers check lengths first.) Any exception other than Rejected is a crash; open() accepting a mutated envelope is a
forgery. Both are saved to fuzz_findings/ with a traceback, and the run continues.

Run from a scratch copy of the repository (it writes test psk and journal files there):
    python3 tools/laptop/fuzz.py --hours 24
The public matrix is a numpy fixture (fuzzing does not depend on its contents); keys, pads and noise come from
the jitter source as in normal use. The built-in mutation fuzzer needs no extra packages.
"""
import argparse, os, random, shutil, struct, sys, time, traceback
import numpy as np
sys.path.insert(0, os.getcwd())
import maxwells_demon as d
from securemem import secure_array
sys.path.insert(0, os.path.join(os.getcwd(), "tests")); import calibrate_here; calibrate_here.ensure()

ap = argparse.ArgumentParser(); ap.add_argument("--hours", type=float, default=24.0)
ap.add_argument("--skip-exhaustive", action="store_true"); a = ap.parse_args()
OUT = "fuzz_findings"; os.makedirs(OUT, exist_ok=True)
FILES = ("psk_fm.bin", "psk_fs.bin", "journal_fm.txt", "journal_fs.txt", "public_A.npy")
for f in FILES:
    if os.path.exists(f): os.remove(f)
np.save("public_A.npy", np.random.default_rng().integers(0, d.Q, (d.N, d.N)).astype("<u2"))
A = d.public_matrix(reuse=True)
d.make_preshared("psk_fm.bin", 64); shutil.copy("psk_fm.bin", "psk_fs.bin")
maxwell = d.MaxwellsDemon(A, d.PreShared("psk_fm.bin", "journal_fm.txt"))
sender = d.Sender(A, d.PreShared("psk_fs.bin", "journal_fs.txt"))
d.MAX_FAIL = d.FAIL_BURST = 10 ** 9                                       # keep keys alive so open() reaches the tag check
rng = random.Random(int.from_bytes(os.urandom(8), "little"))
stats = {"cases": 0, "crashes": 0, "forgeries": 0}


def save(kind, data, err=""):
    stats["crashes" if kind == "crash" else "forgeries"] += 1
    name = os.path.join(OUT, f"{kind}_{int(time.time()*1000)}_{stats['cases']}")
    open(name + ".bin", "wb").write(data); open(name + ".txt", "w").write(err)
    print(f"!! {kind} saved to {name}", flush=True)


def message(n):
    m, b = secure_array(np.uint8, (n,)); m[:] = 0x41; return m, b


def make_pair(j, size):
    kw = maxwell.new_key(j); m, b = message(size)
    env = sender.seal(kw, m); b.wipe(); return kw, env


def mutate(x):
    x = bytearray(x)
    for _ in range(rng.choice((1, 1, 1, 2, 3, 8))):
        op = rng.randrange(7)
        if op == 0 and x: i = rng.randrange(len(x)); x[i] ^= 1 << rng.randrange(8)
        elif op == 1 and x: x[rng.randrange(len(x))] = rng.randrange(256)
        elif op == 2 and x: del x[rng.randrange(len(x)):]
        elif op == 3: x += bytes(rng.randrange(256) for _ in range(rng.choice((1, 2, 3, 24, 100))))
        elif op == 4 and len(x) > 8: i, j = sorted(rng.sample(range(len(x)), 2)); x[i:j] = x[i:j][::-1]
        elif op == 5 and len(x) >= 21:                     # header fields: version, j, nb, paylen
            off, fmt = rng.choice(((4, "<B"), (5, "<Q"), (13, "<H"), (15, "<I")))
            val = rng.choice((0, 1, 2, 31, 32, 33, 255, 65535, 2 ** 31, 2 ** 32 - 1))
            try: x[off:off + struct.calcsize(fmt)] = struct.pack(fmt, val % (256 ** struct.calcsize(fmt)))
            except struct.error: pass
        elif op == 6 and x: i = rng.randrange(len(x)); x[i:i] = x[max(0, i - 50):i]
    return bytes(x)


def guarded(fn, data, *args):
    stats["cases"] += 1
    try:
        return fn(data, *args)
    except d.Rejected:
        return None
    except Exception:
        save("crash", data, f"{fn.__name__}\n" + traceback.format_exc()); return None


# Phase A: every single-bit flip of a 1-block envelope is rejected
j = 1
kw, env = make_pair(j, 8)
if not a.skip_exhaustive:
    t0 = time.time(); bad = 0
    for i in range(len(env) * 8):
        x = bytearray(env); x[i // 8] ^= 1 << (i % 8)
        res = guarded(maxwell.open, bytes(x))
        if res and res[0]: bad += 1; save("forgery", bytes(x), f"single-bit flip {i} accepted")
    print(f"phase A: {len(env)*8:,} single-bit flips of a {len(env):,}-byte envelope, accepted {bad}, "
          f"{time.time()-t0:.0f} s", flush=True)

# Phase B: random mutations for the given time
seeds = [(kw, env)]
for jj, size in ((2, 300), (3, d.MAX_BLOCKS * d.BLOCK_BYTES - 72)):
    seeds.append(make_pair(jj, size))
end = time.time() + a.hours * 3600; last = time.time()
while time.time() < end:
    kw_s, env_s = rng.choice(seeds); r = rng.random()
    if r < 0.45: guarded(d.parse_envelope, mutate(env_s))
    elif r < 0.80: guarded(d.parse_key, mutate(kw_s))
    elif r < 0.85:
        m, b = message(rng.randrange(1, 40))
        try:
            stats["cases"] += 1; sender.seal(mutate(kw_s), m)
        except d.Rejected: pass
        except Exception: save("crash", mutate(kw_s), "seal\n" + traceback.format_exc())
        finally: b.wipe()
    else:
        x = mutate(env_s)
        if x == env_s:                                     # an unchanged envelope would be genuine and use the key up
            continue
        res = guarded(maxwell.open, x)
        if res and res[0]: save("forgery", x, "mutated envelope accepted by open()")
    if time.time() - last > 60:
        last = time.time()
        print(f"{time.strftime('%H:%M:%S')}  cases {stats['cases']:,}  crashes {stats['crashes']}  "
              f"forgeries {stats['forgeries']}", flush=True)
print(f"done: cases {stats['cases']:,}, crashes {stats['crashes']}, forgeries {stats['forgeries']}", flush=True)
for f in FILES:
    if os.path.exists(f): os.remove(f)
