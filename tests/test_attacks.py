"""Attacks, robustness tests and a memory scan for the ModulIsing box."""
import os, gc, re, shutil, sys, time, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT); os.chdir(ROOT)
import modulising as d
from securemem import secure_array, SecureBuffer
sys.path.insert(0, os.path.join(ROOT, "tests")); import calibrate_here; calibrate_here.ensure()

for f in ("psk_receiver.bin", "psk_sender.bin", "journal_receiver.txt", "journal_sender.txt", "journal_sender.txt.keyfail", "journal_receiver.txt.lock", "journal_sender.txt.lock"):
    if os.path.exists(f): os.remove(f)
d.make_preshared("psk_receiver.bin", 200); shutil.copy("psk_receiver.bin", "psk_sender.bin")
A = d.public_matrix(reuse=True)
receiver = d.ModulIsing(A, d.PreShared("psk_receiver.bin", "journal_receiver.txt"))
sender = d.Sender(A, d.PreShared("psk_sender.bin", "journal_sender.txt"))
results = []

def report(name, passed, note=""):
    results.append(passed)
    print(f"  {'pass' if passed else 'FAIL':5s} {name}{'  - ' + note if note else ''}", flush=True)

def secret_message(text):
    m, b = secure_array(np.uint8, (len(text),)); m[:] = np.frombuffer(text, dtype=np.uint8); return m, b

def opened_ok(res, text):
    ok, buf = res
    if not ok: return False
    good = bytes(buf.view(np.uint8, (buf.length,))) == text; buf.wipe(); return good

text = b"meet at the critical circle, radius sqrt(2)-1"
j = 0
def conv():
    global j; j += 1; return j, receiver.new_key(j)

print("honest use")
oks = 0
for _ in range(3):
    jj, kw = conv(); m, b = secret_message(text); oks += opened_ok(receiver.open(sender.seal(kw, m)), text); b.wipe()
report("3 conversations delivered", oks == 3)

print("active attacks")
jj, kw = conv(); answered = 0; t_start = time.monotonic()
for i in range(1024):                                      # the version-1 attack, now with well-formed junk
    u = np.zeros(d.N, dtype=np.int64); u[i % d.N] = d.Q // 5
    nbj = -(-(1 + d.TAG + d.LANE_KEY) // d.BLOCK_BYTES)       # smallest well-formed block count for a 1-byte payload
    body = d._env_header(jj, nbj, 1) + d.pack12(np.concatenate([np.tile(u, (nbj, 1)), np.zeros((nbj, d.ELL), int)], 1)) + bytes(1 + d.TAG)
    answered += receiver.open(body + os.urandom(d.TAG))[0]
checked = receiver.keys[jj]["fails"] if jj in receiver.keys else -1
allowed = d.FAIL_BURST + int((time.monotonic() - t_start) * d.FAIL_RATE) + 1   # the bucket refills while the loop runs
report("chosen-ciphertext key recovery (1,024 crafted envelopes)", answered == 0 and 0 < checked <= allowed,
       f"{answered} decrypted; {checked} tag checks (at most {allowed} for this run's duration), the rest dropped by the per-key rate limit")
time.sleep(1.2 / d.FAIL_RATE)                              # one token refills: the genuine envelope gets through
m, b = secret_message(text); env = sender.seal(kw, m); b.wipe()
report("rate limit does not lock out the genuine envelope (after the flood)", opened_ok(receiver.open(env), text))
old = (d.MAX_FAIL, d.FAIL_BURST); d.MAX_FAIL, d.FAIL_BURST = 3, 100
jj, kw = conv(); m, b = secret_message(text); env = sender.seal(kw, m); b.wipe()
for x in (1, 2, 4): receiver.open(env[:-1] + bytes([env[-1] ^ x]))
report("lifetime cap: the key is erased after MAX_FAIL failed tags", jj not in receiver.keys)
d.MAX_FAIL, d.FAIL_BURST = old

jj, kw = conv(); m, b = secret_message(text); env = sender.seal(kw, m); b.wipe()
for _ in range(3): receiver.open(env[:-1] + bytes([env[-1] ^ 1]))
report("junk no longer burns the key (3 bad envelopes, then the genuine one)", opened_ok(receiver.open(env), text))

hl = len(d._env_header(0, 0, 0))
def edit_number(e, idx, delta):
    """Change one packed lattice number of an envelope (12 bits each), keeping it in 0..q-1."""
    nb = int.from_bytes(e[13:15], "little"); count = nb * (d.N + d.ELL)
    arr = d.unpack12(e, count, hl).copy(); arr[idx] = (arr[idx] + delta) % d.Q
    return e[:hl] + d.pack12(arr) + e[hl + 3 * count // 2:]
mutations = {
    "flip a message bit (v + q/2)": lambda e: edit_number(e, d.N, d.Q // 2),      # first v of block 0
    "change u": lambda e: edit_number(e, 0, 1),
    "flip a payload bit": lambda e: e[:-2 * d.TAG - 1] + bytes([e[-2 * d.TAG - 1] ^ 1]) + e[-2 * d.TAG:],
    "flip a bit of the hidden inner tag": lambda e: e[:-d.TAG - 1] + bytes([e[-d.TAG - 1] ^ 1]) + e[-d.TAG:],
    "alter the outer tag": lambda e: e[:-1] + bytes([e[-1] ^ 1]),
}
for name, f in mutations.items():
    jj, kw = conv(); m, b = secret_message(text); env = sender.seal(kw, m); b.wipe()
    rejected = not receiver.open(f(env))[0]
    report(f"tamper: {name}", rejected and opened_ok(receiver.open(env), text), "rejected; genuine envelope still delivered")

# Lemma 4.1 (PROOF.md): a rejection is decided before any lattice work and never reads the secret key.
# The key's S is replaced by a guard that raises if anything touches it; every tampered envelope must
# still be rejected, and the genuine one must open once S is back.
class _Guard:
    def __array__(self, *a, **k): raise RuntimeError("secret key read")
    def __getattr__(self, name): raise RuntimeError("secret key read")
untouched = 0
for name, f in mutations.items():
    jj, kw = conv(); m, b = secret_message(text); env = sender.seal(kw, m); b.wipe()
    real = receiver.keys[jj]["St"]; receiver.keys[jj]["St"] = _Guard()
    try:
        ok = not receiver.open(f(env))[0]
    except RuntimeError:
        ok = False
    receiver.keys[jj]["St"] = real
    untouched += ok and opened_ok(receiver.open(env), text)
report("tampered envelopes are rejected without reading the secret key (Lemma 4.1)",
       untouched == len(mutations), f"{untouched} of {len(mutations)}")

jj, kw = conv(); m, b = secret_message(text); env = sender.seal(kw, m); b.wipe(); receiver.open(env)[1].wipe()
report("replay a delivered envelope", not receiver.open(env)[0])

jj, kw = conv(); kw_mitm = kw
St_att, bs = secure_array(np.int64, (d.ELL, d.N)); d.small_into(St_att)
fake = kw[:13] + d.pack12((St_att @ A.T) % d.Q) + kw[-d.TAG:]; bs.wipe()
m, b = secret_message(text)
try: sender.seal(fake, m); swapped = True
except d.Rejected: swapped = False
b.wipe(); report("man in the middle swaps the public key", not swapped)

sender.psk.release_lock()                                  # the first sender process pauses: it lets go of the journal
sender2 = d.Sender(A, d.PreShared("psk_sender.bin", "journal_sender.txt"))          # fresh sender process
m, b = secret_message(text)
try: env = sender2.seal(kw_mitm, m); still = opened_ok(receiver.open(env), text)
except d.Rejected: still = False
b.wipe(); report("a forged key does not use up the number: the genuine key still works after restart", still)
try:
    m, b = secret_message(text); b.wipe(); sender2.seal(kw_mitm, m)
    report("conversation number reuse", False)
except d.Rejected as e:
    report("a conversation number used once is never reused", True, str(e))
sender2.psk.close()                                        # that simulated process ends: wipe its copy
sender.psk.acquire_lock()
jj, kw = conv(); m, b = secret_message(text); tag_fails, limited = 0, False
fake_key = kw[:13] + d.pack12((St_att @ A.T) % d.Q) + kw[-d.TAG:]    # built once: the loop measures the sender only
# On a slow machine one forged-key check can take longer than the refill interval (1 s), so the bucket
# never empties; for this check the refill is slowed to 1 per 1,000 s, then restored.
rate_saved, d.FAIL_RATE = d.FAIL_RATE, 1e-3
t_start = time.monotonic()
for i in range(4 * d.FAIL_BURST):
    try: sender.seal(fake_key, m)
    except d.Rejected as e:
        if "try again later" in str(e): limited = True; break
        tag_fails += 1
allowed = d.FAIL_BURST + int((time.monotonic() - t_start) * d.FAIL_RATE) + 1   # the bucket refills while the loop runs
d.FAIL_RATE = rate_saved
b.wipe()
report("forged keys are rate-limited per number (then refused before the tag check)",
       limited and d.FAIL_BURST <= tag_fails <= allowed, f"{tag_fails} tag checks, at most {allowed} for this run's duration")
sender.psk.release_lock()
sender3 = d.Sender(A, d.PreShared("psk_sender.bin", "journal_sender.txt"))
report("failed key tags are counted on disk and survive a restart", sender3.fails.get(jj, 0) == tag_fails,
       f"{sender3.fails.get(jj, 0)} counted, {tag_fails} failed")
# A crash during the tag check must not hide the try: the count is on disk before the tag is computed.
before = sender3.fails.get(jj, 0)
auth_saved = d.authenticate
def crash(*a, **k): raise RuntimeError("simulated crash during the tag check")
d.authenticate = crash
sender3.bucket.clear(); m2, b2 = secret_message(text)
try: sender3.seal(fake_key, m2)
except RuntimeError: pass
d.authenticate = auth_saved; b2.wipe()
sender3.psk.close()
sender4 = d.Sender(A, d.PreShared("psk_sender.bin", "journal_sender.txt"))
report("a try cut off by a crash is still counted (written before the tag check)", sender4.fails.get(jj, 0) == before + 1,
       f"{before} before, {sender4.fails.get(jj, 0)} after restart")
sender4.psk.close(); sender.psk.acquire_lock()

jj, kw = conv()                                             # impersonation: right key, no pre-shared secret
fake_psk = "psk_fake.bin"; d.make_preshared(fake_psk, 200)
if os.path.exists("journal_fake.txt"): os.remove("journal_fake.txt")
imp = d.Sender(A, d.PreShared(fake_psk, "journal_fake.txt"))
try:
    m, b = secret_message(b"I am the sender"); env = imp.seal(kw, m); b.wipe(); forged = receiver.open(env)[0]
except d.Rejected:
    forged = False
report("impersonate the sender without the pre-shared secret", not forged)
imp.psk.close()

print("robustness")
jj, kw = conv(); m, b = secret_message(text); env = sender.seal(kw, m); b.wipe()
# a genuine-looking envelope whose lattice part decrypts wrongly (as in a rare decryption failure):
# re-tag it with the real pre-shared chunk, so only the inner check stands between it and the inbox
bad = bytearray(mutations["flip a message bit (v + q/2)"](env))[:-d.TAG]
tag = np.zeros(d.TAG, np.uint8); d.authenticate(receiver.psk.chunk(jj, 1), np.frombuffer(bytes(bad), np.uint8), tag)
report("decryption failure is caught by the inner check", not receiver.open(bytes(bad) + tag.tobytes())[0])

fuzz_ok = True
for k in range(2000):
    junk = os.urandom(np.random.randint(0, 12000)) if k % 2 else bytes(env[:np.random.randint(0, len(env))])
    try:
        if receiver.open(junk)[0]: fuzz_ok = False
    except Exception:
        fuzz_ok = False
report("2,000 random or truncated inputs: rejected, no crash", fuzz_ok)

d.tag_public_matrix(A, receiver.psk, "t_A.tag")
A_bad = A.copy(); A_bad[0, 0] = (A_bad[0, 0] + 1) % d.Q; np.save("t_A_bad.npy", A_bad.astype("<u2")); np.save("t_A.npy", A.astype("<u2"))
good = np.array_equal(d.load_public_matrix("t_A.npy", "t_A.tag", receiver.psk), A)
try: d.load_public_matrix("t_A_bad.npy", "t_A.tag", receiver.psk); swapped_ok = True
except d.Rejected: swapped_ok = False
for f in ("t_A.tag", "t_A.npy", "t_A_bad.npy"): os.remove(f)
report("a swapped public matrix A is refused; the genuine one loads", good and not swapped_ok)

# the matrix file at setup: one validity rule on both paths, no silent rebuild, no overwrite
bad_files = {"negative value": A.astype("<i8"), "float dtype": A.astype("<f8"), "wrong shape": A[:, :-1].astype("<u2"),
             "value >= q": np.full((d.N, d.N), d.Q, "<u2")}
bad_files["negative value"][0, 0] = -5
outcomes = []
for name, arr in bad_files.items():
    np.save("t_A_bad.npy", arr); before = open("t_A_bad.npy", "rb").read()
    try: d.public_matrix("t_A_bad.npy", reuse=True); outcomes.append(False)
    except d.Rejected: outcomes.append(open("t_A_bad.npy", "rb").read() == before)    # refused and left as it was
for raw in (b"", b"\x93NUMPY truncated", open("t_A_bad.npy", "rb").read()[:200]):
    open("t_A_bad.npy", "wb").write(raw)
    for loader in (lambda: d.public_matrix("t_A_bad.npy", reuse=True), lambda: d.load_public_matrix("t_A_bad.npy", "x.tag", receiver.psk)):
        try: loader(); outcomes.append(False)
        except d.Rejected: outcomes.append(True)
        except Exception: outcomes.append(False)
np.save("t_A_bad.npy", A.astype("<u2"))
try: d.public_matrix("t_A_bad.npy"); outcomes.append(False)                           # setup never reuses a file
except d.Rejected: outcomes.append(True)
os.remove("t_A_bad.npy")
report("malformed or existing public matrix files are refused, never rebuilt or overwritten", all(outcomes),
       f"{sum(outcomes)} of {len(outcomes)} cases")

old = d.KEY_TTL; d.KEY_TTL = 0.01; jj, kw = conv(); time.sleep(0.05); receiver.open(b"x"); d.KEY_TTL = old
report("unused key expires after its time-to-live", jj not in receiver.keys)

receiver.psk.release_lock()
receiver2 = d.ModulIsing(A, d.PreShared("psk_receiver.bin", "journal_receiver.txt"))                # receiver restarts
try: receiver2.new_key(1); reused = True
except d.Rejected: reused = False
with open("psk_receiver.bin", "rb", buffering=0) as f: f.seek(d.LANE_KEY + 2 * 1 * d.LANE_KEY); retired = f.read(2 * d.LANE_KEY)   # unbuffered: no stray copy of the file
report("after a restart, used conversation numbers stay used; their chunks are zero on disk", not reused and not any(retired))
receiver2.psk.close()                                         # the simulated restarted process ends
receiver.psk.acquire_lock()

# One process per journal (PROOF.md A3): while the sender runs, a second process on its journal is refused.
import subprocess
probe = ("import modulising as d\ntry:\n    d.PreShared('psk_sender.bin', 'journal_sender.txt'); print('opened')\n"
         "except d.Rejected:\n    print('refused')")
r = subprocess.run([sys.executable, "-c", probe], cwd=ROOT, capture_output=True, text=True)
try:
    extra = d.PreShared("psk_sender.bin", "journal_sender.txt"); extra.close(); same = "opened"
except d.Rejected:
    same = "refused"
report("one process per journal: a second process is refused while the first runs",
       r.stdout.strip() == "refused" and same == "refused", f"other process: {r.stdout.strip() or r.stderr.strip()[-80:]}")

print("memory")
jj, kw = conv()
S_pat = bytes(receiver.keys[jj]["St"][0, :32].tobytes())          # 256-byte fingerprint of the secret key
psk_pat = bytes(receiver.psk.chunk(jj, 1).tobytes())              # this conversation's authenticator key
marker, bmk = secure_array(np.uint8, (64,)); d.random_bytes_into(marker); msg_pat = bytes(marker.tobytes())
env = sender.seal(kw, marker); ok, out = receiver.open(env); out.wipe(); bmk.wipe()
del out; gc.collect()
report("all secret buffers verified zero after wiping", all(receiver.erasures), f"{len(receiver.erasures)} wipes checked")

def scan(patterns):
    own = {id(p) + sys.getsizeof(b"") - 1 for p in patterns.values()}
    hits = {k: 0 for k in patterns}
    with open("/proc/self/maps") as mp, open("/proc/self/mem", "rb", 0) as mem:
        for line in mp:
            a, perms = line.split()[0], line.split()[1]
            if "r" not in perms or "[vvar" in line or "[vsyscall" in line: continue
            lo, hi = (int(x, 16) for x in a.split("-"))
            try:
                mem.seek(lo); data = mem.read(hi - lo)
            except OSError:
                continue
            for k, p in patterns.items():
                i = data.find(p)
                while i != -1:
                    if lo + i not in own:
                        hits[k] += 1
                        if hits[k] <= 3: print("    hit", k, hex(lo + i), line.split()[-1] if len(line.split()) > 5 else "anon", (lo + i - lo) / (hi - lo))
                    i = data.find(p, i + 1)
            del data
    return hits

print("    pattern sanity: nonzero", any(S_pat), any(psk_pat), any(msg_pat))
if os.path.exists("/proc/self/maps"):
    hits = scan({"secret key S": S_pat, "authenticator key chunk": psk_pat, "plaintext": msg_pat})
    for k, v in hits.items():
        report(f"no copy of the {k} left anywhere in process memory", v == 0, f"{v} copies found")
else:
    print("  skip  memory scan: needs /proc (Linux only)")
print("journal read after a crash (PROOF.md, assumption A3)")
d.make_preshared("psk_jt.bin", 4)
def journal_case(content):
    with open("journal_jt.txt", "wb") as f: f.write(content)
    try:
        ps = d.PreShared("psk_jt.bin", "journal_jt.txt"); used = ps.used; ps.close(); return used
    except d.Rejected:
        return "refused"
report("a cut-off last line is refused, not merged with the next entry", journal_case(b"1\n12") == "refused")
report("a line that is not a number is refused", journal_case(b"1\nx\n") == "refused")
report("a complete journal loads every number", journal_case(b"1\n123\n") == {1, 123})
for f in ("psk_jt.bin", "journal_jt.txt"):
    if os.path.exists(f): os.remove(f)
print(f"\n{sum(results)} of {len(results)} checks passed")
for f in ("psk_receiver.bin", "psk_sender.bin", "journal_receiver.txt", "journal_sender.txt", "psk_fake.bin", "journal_fake.txt", "journal_sender.txt.keyfail", "journal_fake.txt.keyfail", "journal_receiver.txt.lock", "journal_sender.txt.lock", "journal_fake.txt.lock", "journal_jt.txt.lock"):
    if os.path.exists(f): os.remove(f)
