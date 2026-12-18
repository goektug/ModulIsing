"""Cross-check of the Wegman-Carter tags against an independent plain-Python implementation.

The tag code in maxwells_demon.py does 61-bit modular arithmetic with numpy uint64 limbs, so that no secret
ever becomes a Python integer. That limb arithmetic is the one part of the authentication that the lemma in
the textbook (Section 7.2) does not cover. This test re-implements the tag with plain Python integers
(test keys only, never real secrets) and checks:

  1. agreement on random keys and messages of every length class, including long ones;
  2. agreement on edge cases for the arithmetic: keys and masks at 0, 1, p - 1, p and 2^61 - 2, all-0xFF
     data (the largest blocks), all-zero data, lengths at block boundaries;
  3. near-miss forgeries: every single-bit flip of message or tag is rejected;
  4. the lemma itself, exactly: on a small prime, the best possible forger never beats (L + 1)/p;
  5. the test can fail: two planted arithmetic bugs are caught (random inputs alone miss the first).

Run: python3 tests/test_tags.py   (about a minute)
"""
import os, sys, random
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import maxwells_demon as md

P = (1 << 61) - 1
rng = random.Random(20261204)            # deterministic test inputs; the scheme itself never uses this
failures = []

def check(name, cond):
    print(f"  {'PASS' if cond else 'FAIL'}  {name}")
    if not cond:
        failures.append(name)

# ---------------------------------------------------------------- the reference, written from the textbook
def ref_lane(k, s, data, p=P):
    """s + sum_i m_i k^(L+2-i) + n k  (mod p), with m_i = 7-byte little-endian block + 2^56."""
    k %= p; h = 0
    blocks = [int.from_bytes(data[i:i + 7], "little") + (1 << 56) for i in range(0, len(data), 7)]
    for m in blocks + [len(data)]:
        h = (h + m) % p
        h = (h * k) % p
    return (h + s) % p

def ref_tag(key, data):
    mask = (1 << 61) - 1
    ks = [int.from_bytes(key[8 * i:8 * i + 8], "little") & mask for i in range(3)]
    ss = [int.from_bytes(key[24 + 8 * i:32 + 8 * i], "little") & mask for i in range(3)]
    return b"".join(ref_lane(k, s, data).to_bytes(8, "little") for k, s in zip(ks, ss))

def impl_tag(key, data):
    out = np.zeros(md.TAG, dtype=np.uint8)
    md.authenticate(np.frombuffer(key, np.uint8).copy(), np.frombuffer(data, np.uint8).copy(), out)
    return out.tobytes()

def key_from(ks, ss):
    return b"".join(int(x).to_bytes(8, "little") for x in list(ks) + list(ss))

def rand_bytes(n):
    return bytes(rng.getrandbits(8) for _ in range(n))

# ---------------------------------------------------------------- 1. random agreement
print("1. Random keys and messages")
lengths = [rng.randrange(0, 64) for _ in range(1500)] + [rng.randrange(64, 2000) for _ in range(500)] \
        + [rng.randrange(2000, 20000) for _ in range(30)]
bad = 0
for n in lengths:
    key, data = rand_bytes(48), rand_bytes(n)
    if impl_tag(key, data) != ref_tag(key, data):
        bad += 1
check(f"{len(lengths)} random inputs (0 to 20,000 bytes) agree", bad == 0)
for n in (147_469, 87_100):                 # a public key body and just above the largest envelope body (version 5)
    key, data = rand_bytes(48), rand_bytes(n)
    check(f"{n:,}-byte message agrees", impl_tag(key, data) == ref_tag(key, data))

# ---------------------------------------------------------------- 2. edge cases for the limb arithmetic
print("2. Edge cases")
special = [0, 1, 2, P - 2, P - 1, P, (1 << 61) - 2, 1 << 60, (1 << 32) - 1, 1 << 32, (1 << 29) - 1, 1 << 29]
datas = [b"", b"\x00", b"\xff" * 7, b"\xff" * 8, b"\xff" * 6, b"\x00" * 7, b"\x00" * 14, b"\xff" * 7000,
         b"\x00" * 7000, rand_bytes(13), rand_bytes(700)]
bad = total = 0
for k in special:
    for s in (0, P - 1, P, 1):
        for d in datas:
            total += 1
            key = key_from([k] * 3, [s] * 3)
            if impl_tag(key, d) != ref_tag(key, d):
                bad += 1
check(f"{total} combinations of extreme keys, masks and data agree", bad == 0)
bad = 0                                       # the top three bits of each key word must be ignored
for _ in range(200):
    ks = [rng.getrandbits(64) for _ in range(3)]; ss = [rng.getrandbits(64) for _ in range(3)]
    d = rand_bytes(rng.randrange(0, 300)); key = key_from(ks, ss)
    if impl_tag(key, d) != ref_tag(key, d):
        bad += 1
check("200 keys with the top 3 bits set (masked off) agree", bad == 0)
bad = 0                                       # every length around the 7-byte block boundary
for n in range(0, 72):
    key, d = rand_bytes(48), rand_bytes(n)
    if impl_tag(key, d) != ref_tag(key, d):
        bad += 1
check("every length from 0 to 71 bytes agrees", bad == 0)
key = rand_bytes(48)
check("messages differing only by a trailing zero byte get different tags",
      impl_tag(key, b"abc") != impl_tag(key, b"abc\x00") and impl_tag(key, b"") != impl_tag(key, b"\x00"))

# ---------------------------------------------------------------- 3. near-miss forgeries
print("3. Near-miss forgeries")
accepted = tries = 0
for _ in range(20):
    key, data = rand_bytes(48), rand_bytes(rng.randrange(1, 200))
    tag = np.frombuffer(impl_tag(key, data), np.uint8).copy()
    for bit in range(len(data) * 8):          # flip each message bit, keep the tag
        d2 = bytearray(data); d2[bit // 8] ^= 1 << (bit % 8)
        tries += 1
        accepted += md.tags_equal(np.frombuffer(impl_tag(key, bytes(d2)), np.uint8).copy(), tag)
    for bit in range(md.TAG * 8):             # flip each tag bit, keep the message
        t2 = tag.copy(); t2[bit // 8] ^= 1 << (bit % 8)
        tries += 1
        accepted += md.tags_equal(np.frombuffer(impl_tag(key, data), np.uint8).copy(), t2)
check(f"{tries:,} single-bit flips of message or tag, all rejected", accepted == 0)

# ---------------------------------------------------------------- 4. the lemma, computed exactly on a small prime
print("4. The forgery bound, computed exactly")
# Same construction, one lane, over p = 8191 (small enough to try every key). After seeing (m, tag), the best
# possible forger for m' submits tag + d, where d is the most common value of D(k) = f_m'(k) - f_m(k) over all
# keys k; the mask s cancels. Its exact success probability is (that count)/p, and the lemma says it is at
# most (L + 1)/p, L = blocks of the longer message.
p_small = 8191
pairs = [(b"attack at dawn!", b"attack at dusk!"), (b"", b"\x00"), (b"abc", b"abc\x00"),
         (b"x" * 40, b"y" * 40), (b"short", b"a much longer message than that"), (rand_bytes(50), rand_bytes(50))]
ok = True
for m, m2 in pairs:
    L = -(-max(len(m), len(m2)) // 7)
    counts = {}
    for k in range(p_small):
        dk = (ref_lane(k, 0, m2, p_small) - ref_lane(k, 0, m, p_small)) % p_small
        counts[dk] = counts.get(dk, 0) + 1
    best = max(counts.values())
    print(f"     L = {L:2d}: best forger wins {best}/{p_small}, bound (L+1)/p = {L + 1}/{p_small}")
    ok = ok and best <= L + 1
check("the best possible forger never beats (L + 1)/p", ok)

# ---------------------------------------------------------------- 5. the test can fail
print("5. Planted bugs are caught")
import inspect, textwrap
def disagrees():
    for k in special:
        for sv in (0, P - 1, P):
            for d in datas:
                key = key_from([k] * 3, [sv] * 3)
                if impl_tag(key, d) != ref_tag(key, d):
                    return True
    return False
def planted(method, old, new):
    orig = getattr(md.Authenticator, method)
    src = textwrap.dedent(inspect.getsource(orig)); assert old in src
    ns = dict(vars(md)); exec(src.replace(old, new), ns)
    setattr(md.Authenticator, method, ns[method])
    try:
        return disagrees()
    finally:
        setattr(md.Authenticator, method, orig)
check("dropping the final conditional subtraction (wrong only when a value lands on p) is caught",
      planted("_reduce", "np.multiply(t0, P61, out=t0); np.subtract(x, t0, out=x)", "pass"))
check("a wrong carry from the high limbs is caught",
      planted("_mul_k", "np.left_shift(t[7], U(3), out=x)", "np.left_shift(t[7], U(2), out=x)"))
check("the implementation agrees again after the bugs are removed", not disagrees())

# ---------------------------------------------------------------- 6. the encoding meets Tag.lean's hypotheses
# Tag.lean bounds forgeries for polynomials over GF(p). The code tags bytes. These checks connect the two
# (docs/TAG_ENCODING.md): the tag is s + P(k) for the polynomial P whose coefficients, highest power first,
# are the marked 7-byte blocks and then the length; P has no constant term; every coefficient is below p; a
# non-empty message's first coefficient is at least 2^56, so P has degree exactly L + 1; and distinct
# messages give distinct coefficient lists, so P_m' - P_m is a nonzero polynomial without constant term.
print("encoding: distinct objects give distinct tag polynomials")

def coeffs(data):
    return [int.from_bytes(data[i:i + 7], "little") + (1 << 56) for i in range(0, len(data), 7)] + [len(data)]

def poly_at(cs, k):
    n = len(cs)
    return sum(c * pow(k, n - i, P) for i, c in enumerate(cs)) % P

msgs = {b"", b"\x00", b"\x00" * 6, b"\x00" * 7, b"\x00" * 8, b"\x00" * 14, b"\xff" * 7, b"\xff" * 14,
        b"a", b"a\x00", b"\x00a", b"ab", b"ba", b"\x01" + b"\x00" * 6, b"\x00" * 6 + b"\x01"}
for n in range(0, 40):
    for _ in range(4):
        m = rand_bytes(n); msgs.add(m)
        if n:
            msgs.add(m[:-1] + bytes([m[-1] ^ 1])); msgs.add(m + b"\x00"); msgs.add(m[:-1])
msgs = sorted(msgs)
lists = [tuple(coeffs(m)) for m in msgs]
ks = [rng.randrange(P) for _ in range(20)]
check("the tag is s + P(k) with these coefficients (P evaluated directly)",
      all(ref_lane(k, 0, m) == poly_at(coeffs(m), k) for m in msgs[:200] for k in ks[:5]))
check("P has no constant term: with k = 0 every tag equals s", all(ref_lane(0, 12345, m) == 12345 for m in msgs))
check("every coefficient is below p", all(c < P for cs in lists for c in cs))
check("a non-empty message's first coefficient is at least 2^56 (degree exactly L + 1)",
      all(cs[0] >= 1 << 56 for m, cs in zip(msgs, lists) if m))
check(f"{len(msgs)} distinct messages give {len(set(lists))} distinct coefficient lists", len(set(lists)) == len(msgs))
# The evaluation point is a 61-bit value, so it can equal p, which acts as 0: k = 0 is twice as likely as any
# other point (and the same for s). The bound in TAG_ENCODING.md accounts for this.
check("a 61-bit key value of p acts exactly as 0",
      all(impl_tag(key_from([P, 5, 6], [7, 8, 9]), m) == impl_tag(key_from([0, 5, 6], [7, 8, 9]), m) for m in msgs[:50]))

print()
print("All tag checks passed." if not failures else f"{len(failures)} FAILED: {failures}")
sys.exit(1 if failures else 0)
