"""Memory scan for receiver box v3: after one conversation and all wipes, search the whole process memory
for copies of the secret key, the authenticator keys, the pad and the plaintext."""
import os, gc, sys, shutil, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT); os.chdir(ROOT)
import modulising as d
from securemem import secure_array
sys.path.insert(0, os.path.join(ROOT, "tests")); import calibrate_here; calibrate_here.ensure()

for f in ("psk_scan1.bin", "psk_scan2.bin", "journal_scan1.txt", "journal_scan2.txt"):
    if os.path.exists(f): os.remove(f)
d.make_preshared("psk_scan1.bin", 4); shutil.copy("psk_scan1.bin", "psk_scan2.bin")
A = d.public_matrix(reuse=True)
receiver = d.ModulIsing(A, d.PreShared("psk_scan1.bin", "journal_scan1.txt")); sender = d.Sender(A, d.PreShared("psk_scan2.bin", "journal_scan2.txt"))
kw = receiver.new_key(1)
pats = {"secret key S (first 32 entries)": bytes(receiver.keys[1]["St"][0, :32].tobytes()),
        "authenticator key, public-key tag": bytes(receiver.psk.chunk(1, 0).tobytes()),
        "authenticator key, envelope tag": bytes(receiver.psk.chunk(1, 1).tobytes())}
marker, bm = secure_array(np.uint8, (64,)); d.random_bytes_into(marker)
pats["plaintext (64 random bytes)"] = bytes(marker.tobytes())
env = sender.seal(kw, marker); ok, out = receiver.open(env)
assert ok and np.array_equal(out.view(np.uint8, (out.length,)), marker)   # compared in place, no copy
out.wipe(); bm.wipe(); receiver.psk.close(); sender.psk.close(); del out; gc.collect()
for k, p in pats.items():
    assert any(p), k                                        # a pattern of zeros would match wiped memory

own = {id(p) + sys.getsizeof(b"") - 1 for p in pats.values()}
hits = {k: [] for k in pats}
with open("/proc/self/maps") as mp, open("/proc/self/mem", "rb", 0) as mem:
    for line in mp:
        parts = line.split(); a, perms = parts[0], parts[1]
        if "r" not in perms or "[vvar" in line or "[vsyscall" in line: continue
        lo, hi = (int(x, 16) for x in a.split("-"))
        try: mem.seek(lo); data = mem.read(hi - lo)
        except OSError: continue
        for k, p in pats.items():
            i = data.find(p)
            while i != -1:
                if lo + i not in own: hits[k].append((hex(lo + i), parts[-1] if len(parts) > 5 else "anon"))
                i = data.find(p, i + 1)
        del data
for k, v in hits.items():
    print(f"{'pass' if not v else 'FAIL'}  {k}: {len(v)} copies {v[:4]}")
for f in ("psk_scan1.bin", "psk_scan2.bin", "journal_scan1.txt", "journal_scan2.txt"):
    if os.path.exists(f): os.remove(f)
