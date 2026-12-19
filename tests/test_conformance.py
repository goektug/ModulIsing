"""Conformance of maxwells_demon.py to the Lean model (lean/vcvio/MaxwellsDemon/Final.lean, Hops.lean, Encoding.lean).

Lean cannot read Python, so this test checks the other way round: it runs the real code, records the randomness the
code draws (test keys only, through a hook that copies them; the scheme never exposes them), and recomputes every
part of the wire with plain-Python code written from the model's definitions, not from maxwells_demon.py:

  C1  public key: header with number j; key rows B = A s + e with s, e in -2..2; tag under chunk (j, 0)
  C2  envelope header: the same j, nb = ceil((|m| + 24 + 48) / 16) blocks, |m|
  C3  blocks: block b is u = A^T r + e1, v = B^T r + e2 + enc(K[16b : 16b + 16]) with fresh r, e1, e2 in -2..2,
      enc putting bit 0 at round(Q/8) and bit 1 at round(5Q/8), most significant bit first: K is written into the blocks
  C4  payload = (m || inner tag) XOR K[0 : |m| + 24], inner tag under K[|m| + 24 : |m| + 72]: the model's
      pack(m, kr) + kp with pad kp and inner key kr disjoint parts of K
  C5  outer tag under chunk (j, 1) over the whole envelope before it; every tag is Encoding.lean's poly, evaluated
      coefficient by coefficient (not by Horner's rule), at k per lane, plus s, mod 2^61 - 1
  C6  the receiver recovers K exactly and returns m
  C7  retire: an object that passes the outer tag retires its number (genuine, or with a bad inner tag); a replay is
      refused; a bad outer tag does not retire it; an unknown number is refused
  C8  the sender journals j before use, zeroes both chunks after sealing and refuses j again
  C9  the checks can fail: altered envelopes and a planted sender bug (bit order) are caught

Run: python3 tests/test_conformance.py   (needs this machine's test calibration, as the other tests)
"""
import os, sys, shutil, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import calibrate_here; calibrate_here.ensure()
import maxwells_demon as md
from securemem import secure_array

P = (1 << 61) - 1
Q, N, ELL = 3329, 768, 128
failures = []

def check(name, cond):
    print(f"  {'PASS' if cond else 'FAIL'}  {name}")
    if not cond:
        failures.append(name)
    return cond

# ---------------------------------------------------------------- reference, from the Lean definitions
def poly_coeffs(data):
    """Encoding.lean: poly m = sum_{j < nblocks} C(blockVal m j + 2^56) X^(nblocks + 1 - j) + C(len) X.
    Returns {exponent: coefficient}; blockVal reads 7 bytes little-endian (finFunctionFinEquiv), missing bytes 0."""
    n = len(data); nb = (n + 6) // 7
    c = {1: n}
    for j in range(nb):
        c[nb + 1 - j] = int.from_bytes(data[7 * j:7 * j + 7].ljust(7, b"\0"), "little") + (1 << 56)
    return c

def ref_tag(key, data):
    """Three lanes; lane i evaluates poly at k_i and adds s_i, k_i and s_i the 8-byte little-endian words masked to
    61 bits (a masked value equal to p acts as 0). Each lane's value is written as 8 bytes little-endian."""
    mask = (1 << 61) - 1
    coeffs = poly_coeffs(data); out = b""
    for i in range(3):
        k = (int.from_bytes(key[8 * i:8 * i + 8], "little") & mask) % P
        s = (int.from_bytes(key[24 + 8 * i:32 + 8 * i], "little") & mask) % P
        out += ((sum(a * pow(k, e, P) for e, a in coeffs.items()) + s) % P).to_bytes(8, "little")
    return out

def ref_centers(k16):
    """bit (7 - c) of byte i -> coefficient 8 i + c: round(Q/8) = 416 for 0, round(5Q/8) = 2081 for 1."""
    return [2081 if (k16[i] >> (7 - c)) & 1 else 416 for i in range(16) for c in range(8)]

def unpack12(b):
    out = []
    for t in range(0, len(b), 3):
        out += [b[t] | ((b[t + 1] & 0xF) << 8), (b[t + 1] >> 4) | (b[t + 2] << 4)]
    return out

def chunk(psk_bytes, j, which):
    o = 48 + (2 * j + which) * 48
    return psk_bytes[o:o + 48]

def matvec(M, x):
    return [sum(int(a) * int(b) for a, b in zip(row, x)) % Q for row in M]

# ---------------------------------------------------------------- recording hooks (test keys only)
class Recorder:
    def __init__(self):
        self.bytes, self.small = [], []
        self._rb, self._sm = md.random_bytes_into, md.small_into
    def __enter__(self):
        def rb(out):
            self._rb(out); self.bytes.append(bytes(out))
        def sm(out):
            self._sm(out); self.small.append(np.array(out, dtype=np.int64).copy())
        md.random_bytes_into, md.small_into = rb, sm
        return self
    def __exit__(self, *a):
        md.random_bytes_into, md.small_into = self._rb, self._sm

def secret(msg):
    m, b = secure_array(np.uint8, (max(len(msg), 1),))
    if msg:
        m[:] = np.frombuffer(msg, dtype=np.uint8)
    return m[:len(msg)], b

# ---------------------------------------------------------------- set-up in a fresh folder
work = tempfile.mkdtemp(prefix="md_conf_"); os.chdir(work)
rng = np.random.default_rng(20261218)              # public test inputs only (A, messages); secrets come from the code
A = rng.integers(0, Q, size=(N, N), dtype=np.int64) # any valid public matrix: the checks do not depend on how A was made
md.make_preshared("psk_r.bin", 128); shutil.copy("psk_r.bin", "psk_s.bin")
PSK = open("psk_r.bin", "rb").read()                # the test's own copy, read before any chunk is zeroed
recv = md.MaxwellsDemon(A, md.PreShared("psk_r.bin", "journal_r.txt"))
send = md.Sender(A, md.PreShared("psk_s.bin", "journal_s.txt"))

def check_envelope(j, msg, key_wire, env, K, smalls, St, label):
    """C1 to C5 for one envelope from its recorded randomness. Returns True when every check holds."""
    ok = True
    hk = 13
    # C1
    Bt = np.array(unpack12(key_wire[hk:hk + 3 * ELL * N // 2]), dtype=np.int64).reshape(ELL, N)
    ok &= key_wire[:4] == b"DBK5" and key_wire[4] == 5 and int.from_bytes(key_wire[5:13], "little") == j
    ok &= key_wire[-24:] == ref_tag(chunk(PSK, j, 0), key_wire[:-24])
    # C2
    he = 19; paylen = len(msg); nb = -(-(paylen + 24 + 48) // 16)
    ok &= env[:4] == b"DBE5" and env[4] == 5 and int.from_bytes(env[5:13], "little") == j
    ok &= int.from_bytes(env[13:15], "little") == nb and int.from_bytes(env[15:19], "little") == paylen
    ok &= len(K) == 16 * nb
    # C3
    body = 3 * nb * (N + ELL) // 2
    arr = np.array(unpack12(env[he:he + body]), dtype=np.int64).reshape(nb, N + ELL)
    if len(smalls) != 3 * nb:
        return False
    rs = []
    for b in range(nb):
        r, e1, e2 = smalls[3 * b:3 * b + 3]
        ok &= all(-2 <= x <= 2 for x in np.concatenate([r, e1, e2]))
        u = (A.T @ r + e1) % Q
        v = (Bt @ r + e2 + np.array(ref_centers(K[16 * b:16 * b + 16]))) % Q
        ok &= np.array_equal(arr[b, :N], u) and np.array_equal(arr[b, N:], v)
        rs.append(r.tobytes())
    ok &= len(set(rs)) == nb                        # fresh r for every block
    # C4
    payload = env[he + body:he + body + paylen + 24]
    kp, kr = K[:paylen + 24], K[paylen + 24:paylen + 72]
    inner = ref_tag(kr, msg)
    ok &= payload == bytes(a ^ b for a, b in zip(msg + inner, kp))
    # C5
    ok &= len(env) == he + body + paylen + 24 + 24
    ok &= env[-24:] == ref_tag(chunk(PSK, j, 1), env[:-24])
    return bool(ok)

# ---------------------------------------------------------------- C1 to C6 over message lengths
print("C1-C6  honest envelopes, every block count from 5 to 64")
# edge cases of the tag encoding first (7-byte blocks), then one length per envelope block count not yet covered:
# 16 b - 72 bytes fill b blocks exactly (nb = ceil((|m| + 24 + 48) / 16)); together every count from 5 to MAX_BLOCKS
lengths = [0, 1, 6, 7, 8, 23, 24, 25, 40, 41, 100, 500, 16 * md.MAX_BLOCKS - 72]
covered = {-(-(L + 72) // 16) for L in lengths}
lengths += [16 * b - 72 for b in range(5, md.MAX_BLOCKS + 1) if b not in covered]
assert {-(-(L + 72) // 16) for L in lengths} == set(range(5, md.MAX_BLOCKS + 1))
saved = {}
for idx, L in enumerate(lengths):
    j = idx + 1
    msg = bytes(rng.integers(0, 256, size=L, dtype=np.uint8))
    with Recorder() as rk:
        key_wire = recv.new_key(j)
    St = rk.small[0]
    Et = rk.small[1]
    c1_rows = np.array_equal(
        np.array(unpack12(key_wire[13:13 + 3 * ELL * N // 2]), dtype=np.int64).reshape(ELL, N),
        (St @ A.T + Et) % Q) and np.abs(St).max() <= 2 and np.abs(Et).max() <= 2
    m, b = secret(msg)
    with Recorder() as rs:
        env = send.seal(key_wire, m)
    b.wipe()
    K = rs.bytes[0] if len(rs.bytes) == 1 else b""
    good = check_envelope(j, msg, key_wire, env, K, rs.small, St, f"|m| = {L}")
    # C6: decryption recovers K (checked through the returned message and, independently, from St)
    nb = -(-(L + 72) // 16); he = 19; body = 3 * nb * (N + ELL) // 2
    arr = np.array(unpack12(env[he:he + body]), dtype=np.int64).reshape(nb, N + ELL)
    Kd = bytearray()
    for bb in range(nb):
        w = (arr[bb, N:] - St @ arr[bb, :N]) % Q
        bits = ((8 * w + Q) // (4 * Q)) & 1
        Kd += bytes(int("".join(str(x) for x in bits[8 * i:8 * i + 8]), 2) for i in range(16))
    okr, buf = recv.open(env)
    got = bytes(buf.view(np.uint8, (buf.length,))) if okr else None
    if okr:
        buf.wipe()
    check(f"|m| = {L:3d}: key rows A s + e; envelope C1-C5; receiver recovers K and m",
          c1_rows and good and bytes(Kd) == K and got == msg)
    saved[j] = (msg, key_wire, env, K, rs.small, St)

# ---------------------------------------------------------------- C7 retire
print("C7  retire on delivery, as Hops.lean's retire")
j = 1
check("genuine envelope: number retired, chunks zeroed in memory and in the file",
      j not in recv.keys and not any(recv.psk.chunk(j, 0)) and not any(recv.psk.chunk(j, 1))
      and open("psk_r.bin", "rb").read()[48 + 96 * j:48 + 96 * (j + 1)] == bytes(96))
check("replay of a delivered envelope is refused", recv.open(saved[j][2]) == (False, None))

j = 100
kw = recv.new_key(j); msg = b"inner tag will fail"
m, b = secret(msg); env = bytearray(send.seal(kw, m)); b.wipe()
env[19 + 3 * 6 * (N + ELL) // 2] ^= 1                 # flip a payload bit (6 blocks for 19 bytes) ...
env[-24:] = ref_tag(chunk(PSK, j, 1), bytes(env[:-24]))  # ... and re-tag it with the outer key: the tag passes
res = recv.open(bytes(env))
check("outer tag passes, inner tag fails: refused, number retired anyway", res == (False, None) and j not in recv.keys)

j = 101
kw = recv.new_key(j); msg = b"bad outer tag"
m, b = secret(msg); env = send.seal(kw, m); b.wipe()
res = recv.open(env[:-1] + bytes([env[-1] ^ 1]))
check("bad outer tag: refused, number kept (counted as a failure)", res == (False, None) and j in recv.keys
      and recv.keys[j]["fails"] == 1)
ok, buf = recv.open(env)
check("the genuine envelope still opens after it", ok and bytes(buf.view(np.uint8, (buf.length,))) == msg)
if ok:
    buf.wipe()
check("unknown number is refused", recv.open(saved[2][2][:5] + (999).to_bytes(8, "little") + saved[2][2][13:])
      == (False, None))

# ---------------------------------------------------------------- C8 sender bookkeeping
print("C8  sender: journal, retire, no reuse")
journal = [int(x) for x in open("journal_s.txt").read().split()]
check("every sealed number journalled, each once", sorted(journal) == sorted(set(journal)) and 1 in journal)
check("sender zeroes both chunks of a sealed number", open("psk_s.bin", "rb").read()[48 + 96:48 + 192] == bytes(96))
kw = recv.new_key(110); m, b = secret(b"x"); send.seal(kw, m)
try:
    send.seal(kw, m); again = True
except md.Rejected:
    again = False
b.wipe()
check("a second seal under the same number is refused", not again)

# ---------------------------------------------------------------- C9 the checks can fail
print("C9  the checks catch deviations")
msg, key_wire, env, K, smalls, St = saved[5]           # |m| = 23, 6 blocks
j = 5
def retag(e):
    return e[:-24] + ref_tag(chunk(PSK, j, 1), e[:-24])
nb = -(-(len(msg) + 72) // 16); body = 3 * nb * (N + ELL) // 2
blk = 3 * (N + ELL) // 2
swapped = env[:19] + env[19 + blk:19 + 2 * blk] + env[19:19 + blk] + env[19 + 2 * blk:]
check("blocks swapped (outer tag recomputed): caught by C3", not check_envelope(j, msg, key_wire, retag(swapped), K, smalls, St, ""))
p = bytearray(env); p[19 + body] ^= 0x80
check("payload bit flipped (outer tag recomputed): caught by C4", not check_envelope(j, msg, key_wire, retag(bytes(p)), K, smalls, St, ""))
check("outer tag under the wrong chunk: caught by C5",
      not check_envelope(j, msg, key_wire, env[:-24] + ref_tag(chunk(PSK, j, 0), env[:-24]), K, smalls, St, ""))
Kbad = bytearray(K); Kbad[-1] ^= 1
check("one bit of K changed in the record: caught by C3", not check_envelope(j, msg, key_wire, env, bytes(Kbad), smalls, St, ""))

# a planted sender bug: bits written least significant first (the model's enc is most significant first)
real_centers = md.bytes_to_centers
def lsb_first(k_u8, out_i64):
    real_centers(k_u8, out_i64)
    out_i64.reshape(16, 8)[:] = out_i64.reshape(16, 8)[:, ::-1].copy()
j = 120; msg = b"planted bit-order bug"
kw = recv.new_key(j); m, b = secret(msg)
md.bytes_to_centers = lsb_first
try:
    with Recorder() as rs:
        env = send.seal(kw, m)
finally:
    md.bytes_to_centers = real_centers
b.wipe()
check("planted sender bug (bits least significant first): caught by C3",
      not check_envelope(j, msg, kw, env, rs.bytes[0], rs.small, None, ""))

# ---------------------------------------------------------------- done
os.chdir(ROOT); shutil.rmtree(work, ignore_errors=True)
print()
print("all checks passed" if not failures else f"{len(failures)} FAILED: " + "; ".join(failures))
sys.exit(1 if failures else 0)
