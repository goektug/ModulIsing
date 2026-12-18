"""Maxwell's Demon box, wire format version 5 (docs/SPEC.md): robust protocol, secrets kept in locked memory and wiped after use.

Changes from version 2:
  * Wire format with strict parsing: magic, version, sizes and value ranges are checked before anything else.
  * Maxwell's Demon checks the sender's authenticator BEFORE decrypting. Junk envelopes no longer burn the key; a key
    is erased after the first genuine envelope, after MAX_FAIL rejected ones, or after KEY_TTL seconds.
    (Version 5, 10 Dec 2026: failed tags are rate-limited per key, FAIL_BURST at once and FAIL_RATE per second after
    that; envelopes over the limit are dropped before the tag check, cost almost nothing and do not touch the key.
    MAX_FAIL is now 2^17, so forgery over a key's life stays below 2^17 x 2^-139.2 = 2^-122.2.)
  * Inner check: the sender authenticates message + pad with a key carried inside the lattice encryption, so a
    rare decryption failure is detected instead of returning a corrupted message.
  * Pre-shared secret kept in locked memory; conversation numbers journalled to disk (fsync) BEFORE use, so a
    crash or restart can never reuse a chunk; used chunks are zeroed in memory and in the file.
  * Authenticator: three independent Wegman-Carter lanes over GF(2^61 - 1), computed entirely inside locked
    buffers (no Python integers hold key material). Forgery probability per attempt <= 8 ((L + 2) / (2^61 - 1))^3, as in docs/SPEC.md section 8 (the factor 8 covers the 61-bit key values, which make 0 twice as likely as any other value mod p: docs/TAG_ENCODING.md).
  * Every secret (S, E, r, e1, e2, pad, symbols, authenticator keys and states, plaintext) lives in a SecureBuffer
    and is wiped with memset when no longer needed; wiping is verified.
Post-quantum: lattice encryption (n = 768) + information-theoretic authentication and pad.
Research prototype; the security argument and its limits are in docs/PROOF_SKETCH.md.
"""
import fcntl, os, struct, time
import numpy as np
from securemem import SecureBuffer, secure_array, harden_process
from jitter import fill_bits

harden_process()

Q, N, ELL, ETA = 3329, 768, 128, 2
MAGIC_K, MAGIC_E, VERSION = b"DBK5", b"DBE5", 5     # version 5: 1 bit per coefficient (v4: 2 bits); 12-bit packing
MAX_BLOCKS, MAX_FAIL, KEY_TTL = 64, 2 ** 17, 3600.0
FAIL_BURST, FAIL_RATE = 8, 1.0                           # per key: failed tag checks allowed at once, then per second
BLOCK_BYTES = ELL // 8                                   # 16 bytes of K per block: one bit per coefficient
LANE_KEY = 48                                            # bytes of key per authenticator (3 lanes x (k, s))
TAG = 24                                                 # bytes per authenticator tag
P61 = np.uint64((1 << 61) - 1)
U = np.uint64

class Rejected(Exception):
    pass

# ---------------------------------------------------------------- secure randomness
def random_bits_into(out_i64):
    fill_bits(out_i64)

def random_bytes_into(out_u8):
    n = out_u8.size
    bits, b1 = secure_array(np.int64, (n, 8)); acc, b2 = secure_array(np.int64, (n,))
    try:
        random_bits_into(bits)
        for i in range(8):
            np.left_shift(bits[:, i], 7 - i, out=bits[:, i]); np.add(acc, bits[:, i], out=acc)
        np.copyto(out_u8, acc, casting="unsafe")
    finally:
        b1.wipe(); b2.wipe()

def small_into(out_i64):
    """Centred binomial noise in -2..2, written straight into a secure array."""
    k = out_i64.size
    bits, b1 = secure_array(np.int64, (k, 4))
    try:
        random_bits_into(bits)
        flat = out_i64.reshape(-1)
        np.copyto(flat, bits[:, 0]); np.add(flat, bits[:, 1], out=flat)
        np.subtract(flat, bits[:, 2], out=flat); np.subtract(flat, bits[:, 3], out=flat)
    finally:
        b1.wipe()

# ---------------------------------------------------------------- Wegman-Carter, 3 lanes over GF(2^61 - 1)
class Authenticator:
    """Polynomial evaluation MAC. Key = 48 bytes = 3 lanes of (k, s); all state inside one SecureBuffer."""
    def __init__(self, key_u8):
        self.buf = SecureBuffer(8 * 3 * 12 + LANE_KEY)
        v = self.buf.view(np.uint64, (12, 3))
        self.k, self.s, self.h, self.t = v[0], v[1], v[2], v[3:]
        kb = self.buf.view(np.uint8, (LANE_KEY,), offset=8 * 36)          # aligned copy of the key bytes
        np.copyto(kb, key_u8)
        kv = kb.view("<u8")
        np.bitwise_and(kv[0:3], P61, out=self.k); np.bitwise_and(kv[3:6], P61, out=self.s)

    def _reduce(self, x):
        t0 = self.t[0]
        for _ in range(2):
            np.right_shift(x, U(61), out=t0); np.bitwise_and(x, P61, out=x); np.add(x, t0, out=x)
        np.add(x, U(1), out=t0); np.right_shift(t0, U(61), out=t0)       # 1 iff x >= p
        np.multiply(t0, P61, out=t0); np.subtract(x, t0, out=x)

    def _mul_k(self, x):                                   # x <- x * k mod p, in place
        t = self.t; M32 = U(0xFFFFFFFF)
        np.bitwise_and(x, M32, out=t[0]); np.right_shift(x, U(32), out=t[1])
        np.bitwise_and(self.k, M32, out=t[2]); np.right_shift(self.k, U(32), out=t[3])
        np.multiply(t[0], t[2], out=t[4]); np.multiply(t[0], t[3], out=t[5])
        np.multiply(t[1], t[2], out=t[6]); np.multiply(t[1], t[3], out=t[7])
        np.add(t[5], t[6], out=t[5])                                       # middle term
        np.left_shift(t[7], U(3), out=x)                                   # hh * 2^64 = hh * 8
        np.right_shift(t[5], U(29), out=t[6]); np.add(x, t[6], out=x)
        np.bitwise_and(t[5], U((1 << 29) - 1), out=t[5]); np.left_shift(t[5], U(32), out=t[5]); np.add(x, t[5], out=x)
        np.bitwise_and(t[4], P61, out=t[6]); np.add(x, t[6], out=x)
        np.right_shift(t[4], U(61), out=t[4]); np.add(x, t[4], out=x)
        self._reduce(x)

    def tag_into(self, data_u8, out_u8):
        """Authenticate data (uint8 array, may be secret) and write the 24-byte tag into out_u8."""
        n = data_u8.size; nb = -(-n // 7)
        raw, b1 = secure_array(np.uint64, (max(nb, 1) * 7,))
        blocks, b2 = secure_array(np.uint64, (nb + 1,))
        try:
            np.copyto(raw[:n], data_u8, casting="unsafe")                   # contiguous widening copy
            v = raw.reshape(-1, 7)
            for i in range(7):
                np.left_shift(v[:, i], U(8 * i), out=v[:, i]); np.add(blocks[:nb], v[:nb, i], out=blocks[:nb])
            np.add(blocks[:nb], U(1 << 56), out=blocks[:nb])                # block marker
            blocks[nb:] = U(n)                                              # length block (public)
            self.h[:] = 0
            for i in range(nb + 1):
                np.add(self.h, blocks[i:i + 1], out=self.h); self._reduce(self.h); self._mul_k(self.h)
            np.add(self.h, self.s, out=self.h); self._reduce(self.h)
            np.copyto(out_u8, self.h.view(np.uint8))
        finally:
            b1.wipe(); b2.wipe()

    def wipe(self):
        return self.buf.wipe()

def tags_equal(a_u8, b_u8):
    """Constant-time comparison of two 24-byte tags."""
    x, bx = secure_array(np.uint8, (TAG,))
    try:
        np.bitwise_xor(a_u8, b_u8, out=x)
        return int(np.bitwise_or.reduce(x)) == 0
    finally:
        bx.wipe()

def authenticate(key_u8, data_u8, out_u8):
    a = Authenticator(key_u8)
    try:
        a.tag_into(data_u8, out_u8)
    finally:
        a.wipe()

# ---------------------------------------------------------------- the public matrix
def _read_matrix(path):
    """Read a public matrix file and apply the one validity rule both paths share: shape N x N, an integer
    dtype, every value in 0..Q-1. Anything else, including an unreadable or pickled file, is Rejected."""
    try:
        A = np.load(path, allow_pickle=False)
    except (OSError, ValueError, EOFError) as e:
        raise Rejected(f"public matrix file unreadable ({e.__class__.__name__})")
    if A.shape != (N, N) or A.dtype.kind not in "iu" or A.min() < 0 or A.max() >= Q:
        raise Rejected("public matrix malformed")
    return A.astype(np.int64)

def public_matrix(path="public_A.npy", reuse=False):
    """The public matrix A (N x N, uniform mod q), generated from physical noise and saved. A is public, so it
    needs no secure memory, but it is made only after this machine's calibration has been applied.
    An existing file is never overwritten: setup refuses it (reuse=False); demos and tests may reuse a valid
    file (reuse=True), which gets the same checks as load_public_matrix."""
    if os.path.exists(path):
        if not reuse:
            raise Rejected(f"{path} already exists; setup makes a new public matrix: use a new, empty folder")
        return _read_matrix(path)
    import jitter
    if not jitter.CONFIGURED:
        raise jitter.NotCalibrated("no calibration has been applied on this machine, so the public matrix is not "
                                   "made: run 'mdemon.py assess' and entropy.use_profile(<folder>) first")
    need, out = N * N, []
    while need > 0:
        raw = jitter.bits(12 * (need + need // 4 + 64)).reshape(-1, 12).astype(np.int64) @ (1 << np.arange(12))
        x = raw[raw < Q][:need]; out.append(x); need -= x.size
    A = np.concatenate(out).reshape(N, N)
    with open(path, "xb") as f:                              # "x": never replace a file that appeared meanwhile
        np.save(f, A.astype("<u2"))                          # 1.2 MB on disk
    return A

def tag_public_matrix(A, psk, tag_path):
    """At setup: tag A with the pre-shared setup key, so A can travel over any channel afterwards."""
    A = np.asarray(A)
    if A.shape != (N, N) or A.dtype.kind not in "iu" or A.min() < 0 or A.max() >= Q:
        raise Rejected("public matrix malformed")
    tag = np.zeros(TAG, dtype=np.uint8)
    authenticate(psk.setup_key(), np.frombuffer(b"DBA3" + A.astype("<u2").tobytes(), dtype=np.uint8), tag)
    with open(tag_path, "wb") as f:
        f.write(tag.tobytes())

def load_public_matrix(path, tag_path, psk):
    """Load A and check its tag. A swapped A (for instance one with a hidden trapdoor) is refused."""
    A = _read_matrix(path)
    try:
        with open(tag_path, "rb") as f:
            tag = np.frombuffer(f.read(), dtype=np.uint8)
    except OSError as e:
        raise Rejected(f"public matrix tag unreadable ({e.__class__.__name__})")
    if tag.size != TAG:
        raise Rejected("public matrix tag malformed")
    calc, bc = secure_array(np.uint8, (TAG,))
    try:
        authenticate(psk.setup_key(), np.frombuffer(b"DBA3" + A.astype("<u2").tobytes(), dtype=np.uint8), calc)
        if not tags_equal(calc, tag):
            raise Rejected("public matrix failed authentication: it was changed or swapped")
    finally:
        bc.wipe()
    return A

# ---------------------------------------------------------------- pre-shared secret with a crash-safe journal
class PreShared:
    """The secret exchanged once in person. The first 48 bytes authenticate the public matrix A; after that,
    each conversation j owns two 48-byte chunks (2j and 2j + 1)."""
    def __init__(self, path, journal):
        self.path, self.journal = path, journal
        self._lock = None
        self.acquire_lock()                                 # one process per journal (PROOF.md, assumption A3)
        try:
            self._load(path, journal)
        except BaseException:
            self.release_lock()
            raise

    def acquire_lock(self):
        """Hold an exclusive lock on <journal>.lock until close(): a second process using the same journal is
        refused, so two processes can never hand out the same conversation number."""
        f = open(self.journal + ".lock", "a")
        try:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            f.close()
            raise Rejected("another process is using this journal: only one process per journal")
        self._lock = f

    def release_lock(self):
        if self._lock is not None:
            fcntl.flock(self._lock.fileno(), fcntl.LOCK_UN); self._lock.close(); self._lock = None

    def _load(self, path, journal):
        size = os.path.getsize(path)
        self.buf = SecureBuffer(size); self.mem = self.buf.view(np.uint8, (size,))
        with open(path, "rb", buffering=0) as f:
            f.readinto(memoryview(self.buf.mm)[:size])
        self.used = set()
        if os.path.exists(journal):
            with open(journal, "rb") as f:
                raw = f.read()
            # A crash can cut the last entry short; the next append would then merge with it and record a wrong
            # number. Refuse until a person has checked the journal (PROOF.md, assumption A3).
            if raw and not raw.endswith(b"\n"):
                raise Rejected("journal's last line is incomplete (interrupted write): check it before continuing")
            lines = raw.decode("ascii", "replace").split("\n")[:-1] if raw else []
            if any(not line.isdigit() for line in lines):
                raise Rejected("journal holds a line that is not a conversation number: check it before continuing")
            self.used = {int(line) for line in lines}
        self.capacity = (size - LANE_KEY) // (2 * LANE_KEY)

    def reserve(self, j):
        if not (0 <= j < self.capacity):
            raise Rejected("conversation number out of range")
        if j in self.used:
            raise Rejected("conversation number already used")
        with open(self.journal, "a") as f:                  # write-ahead: on disk before first use
            f.write(f"{j}\n"); f.flush(); os.fsync(f.fileno())
        self.used.add(j)

    def setup_key(self):
        return self.mem[:LANE_KEY]

    def chunk(self, j, which):
        o = LANE_KEY + (2 * j + which) * LANE_KEY
        return self.mem[o:o + LANE_KEY]

    def retire(self, j):
        o = LANE_KEY + 2 * j * LANE_KEY
        self.mem[o:o + 2 * LANE_KEY] = 0
        with open(self.path, "r+b", buffering=0) as f:
            f.seek(o); f.write(bytes(2 * LANE_KEY)); os.fsync(f.fileno())

    def close(self):
        ok = self.buf.wipe()
        self.release_lock()
        return ok

def make_preshared(path, conversations):
    """Create the in-person secret straight from physical noise into locked memory, then to disk (mode 0600)."""
    size = LANE_KEY + 2 * LANE_KEY * conversations
    with SecureBuffer(size) as sb:
        random_bytes_into(sb.view(np.uint8, (size,)))
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.write(fd, memoryview(sb.mm)[:size]); os.fsync(fd); os.close(fd)

# ---------------------------------------------------------------- wire formats
def pack12(values):
    """Public numbers in 0..Q-1 (Q < 4096), an even count, packed into 12 bits each: 3 bytes per pair. Lossless."""
    v = np.asarray(values, dtype=np.int64).reshape(-1, 2)
    a, b = v[:, 0], v[:, 1]
    out = np.empty((v.shape[0], 3), dtype=np.uint8)
    out[:, 0] = a & 0xFF; out[:, 1] = (a >> 8) | ((b & 0xF) << 4); out[:, 2] = b >> 4
    return out.tobytes()

def unpack12(wire, count, offset):
    """Inverse of pack12: `count` numbers (even) starting at byte `offset`."""
    t = np.frombuffer(wire, dtype=np.uint8, count=3 * count // 2, offset=offset).reshape(-1, 3).astype(np.int64)
    out = np.empty((t.shape[0], 2), dtype=np.int64)
    out[:, 0] = t[:, 0] | ((t[:, 1] & 0xF) << 8); out[:, 1] = (t[:, 1] >> 4) | (t[:, 2] << 4)
    return out.reshape(-1)

def _key_header(j):
    return MAGIC_K + struct.pack("<BQ", VERSION, j)

def _env_header(j, nb, paylen):
    return MAGIC_E + struct.pack("<BQHI", VERSION, j, nb, paylen)

def parse_key(wire):
    hl = len(_key_header(0)); want = hl + 3 * ELL * N // 2 + TAG
    if not isinstance(wire, (bytes, bytearray)) or len(wire) != want or wire[:4] != MAGIC_K or wire[4] != VERSION:
        raise Rejected("malformed public key")
    j = struct.unpack("<Q", wire[5:13])[0]
    Bt = unpack12(wire, ELL * N, hl).reshape(ELL, N)
    if Bt.max() >= Q:
        raise Rejected("malformed public key")
    return j, Bt, np.frombuffer(wire, dtype=np.uint8, count=TAG, offset=want - TAG), np.frombuffer(wire, dtype=np.uint8, count=want - TAG)

def parse_envelope(wire):
    hl = len(_env_header(0, 0, 0))
    if not isinstance(wire, (bytes, bytearray)) or len(wire) < hl + TAG or wire[:4] != MAGIC_E or wire[4] != VERSION:
        raise Rejected("malformed envelope")
    j, nb, paylen = struct.unpack("<QHI", wire[5:hl])
    if not (1 <= nb <= MAX_BLOCKS) or paylen + TAG + LANE_KEY > BLOCK_BYTES * nb or paylen + TAG + LANE_KEY <= BLOCK_BYTES * (nb - 1):
        raise Rejected("malformed envelope")
    body = 3 * nb * (N + ELL) // 2
    if len(wire) != hl + body + paylen + TAG + TAG:
        raise Rejected("malformed envelope")
    arr = unpack12(wire, nb * (N + ELL), hl).reshape(nb, N + ELL)
    if arr.max() >= Q:
        raise Rejected("malformed envelope")
    payload = np.frombuffer(wire, dtype=np.uint8, count=paylen + TAG, offset=hl + body)
    return j, arr[:, :N], arr[:, N:], payload, np.frombuffer(wire, dtype=np.uint8, count=TAG, offset=len(wire) - TAG), np.frombuffer(wire, dtype=np.uint8, count=len(wire) - TAG)

# ---------------------------------------------------------------- 1-bit encoding (plain; no physics in the encryption)
def bytes_to_centers(k_u8, out_i64):
    """16 secret bytes -> 128 bits -> their positions on Z_q, all in place. Bit 0 sits at Q/8 (45 degrees),
    bit 1 at 5Q/8 (225 degrees); 3Q/8 and 7Q/8 (135 and 315 degrees) are the decision boundaries. A plain encoding:
    it adds no security. One bit per coefficient leaves a margin of Q/4 for the noise (version 4 put 2 bits on four
    points, margin Q/8)."""
    wide, bw = secure_array(np.int64, (8, BLOCK_BYTES))
    try:
        for c in range(8):
            np.copyto(wide[c], k_u8, casting="unsafe")                     # contiguous widening copy
            np.right_shift(wide[c], 7 - c, out=wide[c]); np.bitwise_and(wide[c], 1, out=wide[c])
            np.copyto(out_i64.reshape(BLOCK_BYTES, 8)[:, c], wide[c])
        np.multiply(out_i64, 8 * Q, out=out_i64); np.add(out_i64, 2 * Q + 8, out=out_i64)   # round((4b + 1) Q / 8)
        np.floor_divide(out_i64, 16, out=out_i64)
    finally:
        bw.wipe()

def halves_to_bytes(w_i64, out_u8):
    """Decoded values -> which half of the circle (between the boundaries at 3Q/8 and 7Q/8) -> 16 bytes, in place."""
    np.multiply(w_i64, 8, out=w_i64); np.add(w_i64, Q, out=w_i64)
    np.floor_divide(w_i64, 4 * Q, out=w_i64); np.bitwise_and(w_i64, 1, out=w_i64)      # 1 iff 3Q/8 <= w < 7Q/8
    s = w_i64.reshape(BLOCK_BYTES, 8)
    acc, ba = secure_array(np.int64, (BLOCK_BYTES,))
    try:
        for c in range(8):
            np.left_shift(s[:, c], 7 - c, out=s[:, c]); np.add(acc, s[:, c], out=acc)
        np.copyto(out_u8, acc, casting="unsafe")
    finally:
        ba.wipe()

# ---------------------------------------------------------------- the two parties
class MaxwellsDemon:
    def __init__(self, A, psk: PreShared):
        self.A, self.psk, self.keys = A, psk, {}
        self.erasures = []                                  # verification results of every wipe

    def _erase(self, j):
        rec = self.keys.pop(j, None)
        if rec:
            self.erasures.append(rec["buf"].wipe())
            self.psk.retire(j)

    def _sweep(self):
        now = time.monotonic()
        for j in [j for j, r in self.keys.items() if now - r["t"] > KEY_TTL]:
            self._erase(j)

    def new_key(self, j):
        self.psk.reserve(j)
        St, buf = secure_array(np.int64, (ELL, N))
        Et, ebuf = secure_array(np.int64, (ELL, N))
        try:
            small_into(St); small_into(Et)
            Bt = np.empty((ELL, N), dtype=np.int64)
            np.matmul(St, self.A.T, out=Bt); np.add(Bt, Et, out=Bt); np.mod(Bt, Q, out=Bt)
        finally:
            self.erasures.append(ebuf.wipe())
        now = time.monotonic()
        self.keys[j] = {"St": St, "buf": buf, "fails": 0, "t": now, "tokens": float(FAIL_BURST), "tt": now}
        body = _key_header(j) + pack12(Bt)
        tag = np.zeros(TAG, dtype=np.uint8)
        authenticate(self.psk.chunk(j, 0), np.frombuffer(body, dtype=np.uint8), tag)
        return body + tag.tobytes()

    def open(self, wire):
        """Returns (True, SecureBuffer holding the message) or (False, None). The caller wipes the buffer."""
        self._sweep()
        try:
            j, us, vs, payload, tag, signed = parse_envelope(wire)
        except Rejected:
            return False, None
        rec = self.keys.get(j)
        if rec is None:
            return False, None
        now = time.monotonic()                              # per-key rate limit on failed tags: refill, then gate
        rec["tokens"] = min(float(FAIL_BURST), rec["tokens"] + (now - rec["tt"]) * FAIL_RATE)
        rec["tt"] = now
        if rec["tokens"] < 1.0:                             # over the limit: dropped before the tag check, key untouched
            self.dropped = getattr(self, "dropped", 0) + 1
            return False, None
        calc, bc = secure_array(np.uint8, (TAG,))
        try:
            authenticate(self.psk.chunk(j, 1), signed, calc)
            ok = tags_equal(calc, tag)
        finally:
            bc.wipe()
        if not ok:                                          # junk does not burn the key; it spends one rate token
            rec["tokens"] -= 1.0
            rec["fails"] += 1
            if rec["fails"] >= MAX_FAIL:
                self._erase(j)
            return False, None
        nb, paylen = us.shape[0], payload.size - TAG
        K, bk = secure_array(np.uint8, (BLOCK_BYTES * nb,))
        w, bw = secure_array(np.int64, (ELL,))
        msg_buf = SecureBuffer(paylen + TAG)
        pt = msg_buf.view(np.uint8, (paylen + TAG,))
        try:
            for b in range(nb):
                np.matmul(rec["St"], us[b], out=w); np.subtract(vs[b], w, out=w); np.mod(w, Q, out=w)
                halves_to_bytes(w, K[BLOCK_BYTES * b:BLOCK_BYTES * (b + 1)])
            np.bitwise_xor(payload, K[:paylen + TAG], out=pt)              # message and inner tag
            # inner check: message and pad authenticated under a key that travelled inside the lattice
            inner, bi = secure_array(np.uint8, (TAG,))
            try:
                authenticate(K[paylen + TAG:paylen + TAG + LANE_KEY], pt[:paylen], inner)
                ok = tags_equal(inner, pt[paylen:])
            finally:
                bi.wipe()
        finally:
            self.erasures.append(bk.wipe()); self.erasures.append(bw.wipe())
            self._erase(j)                                  # one genuine envelope per key
        if not ok:
            msg_buf.wipe()
            return False, None
        msg_buf.length = paylen
        return True, msg_buf

class Sender:
    """Forged public keys do not use up conversation numbers: the key's tag is checked first, with the receiver's
    rule (FAIL_BURST at once, then FAIL_RATE per second, at most MAX_FAIL tag checks per number, each written to a
    file next to the journal before the tag is checked, so the cap survives restarts and crashes). The number is journalled only once the tag passes,
    before chunk (j, 1) is used. Forgery per number stays at most MAX_FAIL x 2^-136.9 = 2^-119.9."""
    def __init__(self, A, psk: PreShared):
        self.A, self.psk = A, psk
        self.fail_path = psk.journal + ".keyfail"
        self.fails, self.bucket = {}, {}
        if os.path.exists(self.fail_path):
            with open(self.fail_path, "rb") as f:
                raw = f.read()
            if raw and not raw.endswith(b"\n"):            # a cut-off count line: its tag was never checked, drop it
                with open(self.fail_path, "ab") as f:
                    f.write(b"\n"); f.flush(); os.fsync(f.fileno())
            for line in raw.decode("ascii", "replace").split("\n")[:-1]:
                if line.isdigit():
                    self.fails[int(line)] = self.fails.get(int(line), 0) + 1

    def _check_key(self, j, tag, signed):
        if j in self.psk.used:
            raise Rejected("conversation number already used")
        if self.fails.get(j, 0) >= MAX_FAIL:
            raise Rejected("conversation number retired after too many forged keys")
        now = time.monotonic()
        tokens, tt = self.bucket.get(j, (float(FAIL_BURST), now))
        tokens = min(float(FAIL_BURST), tokens + (now - tt) * FAIL_RATE)
        if tokens < 1.0:                                    # over the limit: refused before the tag check
            self.bucket[j] = (tokens, now)
            raise Rejected("too many forged keys for this conversation number: try again later")
        with open(self.fail_path, "a") as f:                # write-ahead: the try is counted on disk before its tag
            f.write(f"{j}\n"); f.flush(); os.fsync(f.fileno())   # is checked, so a crash cannot hide a try
        self.fails[j] = self.fails.get(j, 0) + 1
        calc, bc = secure_array(np.uint8, (TAG,))
        try:
            authenticate(self.psk.chunk(j, 0), signed, calc)
            ok = tags_equal(calc, tag)
        finally:
            bc.wipe()
        if not ok:
            self.bucket[j] = (tokens - 1.0, now)
            raise Rejected("public key failed authentication: possible man in the middle")

    def seal(self, key_wire, message_u8):
        j, Bt, tag, signed = parse_key(key_wire)
        self._check_key(j, tag, signed)
        self.psk.reserve(j)                                 # never reuse a conversation number
        paylen = message_u8.size
        nb = -(-(paylen + TAG + LANE_KEY) // BLOCK_BYTES)
        if nb > MAX_BLOCKS:
            raise Rejected("message too long")
        K, bk = secure_array(np.uint8, (BLOCK_BYTES * nb,))
        ext, be = secure_array(np.uint8, (paylen + TAG,))
        r, br = secure_array(np.int64, (N,)); e1, b1 = secure_array(np.int64, (N,))
        e2, b2 = secure_array(np.int64, (ELL,)); cen, bcn = secure_array(np.int64, (ELL,))
        try:
            random_bytes_into(K)
            np.copyto(ext[:paylen], message_u8)
            authenticate(K[paylen + TAG:paylen + TAG + LANE_KEY], message_u8, ext[paylen:])
            payload = np.empty(paylen + TAG, dtype=np.uint8)
            np.bitwise_xor(ext, K[:paylen + TAG], out=payload)             # message and inner tag, padded
            us = np.empty((nb, N), dtype=np.int64); vs = np.empty((nb, ELL), dtype=np.int64)
            for b in range(nb):
                small_into(r); small_into(e1); small_into(e2)
                np.matmul(self.A.T, r, out=us[b]); np.add(us[b], e1, out=us[b]); np.mod(us[b], Q, out=us[b])
                bytes_to_centers(K[BLOCK_BYTES * b:BLOCK_BYTES * (b + 1)], cen)
                np.matmul(Bt, r, out=vs[b]); np.add(vs[b], e2, out=vs[b]); np.add(vs[b], cen, out=vs[b]); np.mod(vs[b], Q, out=vs[b])
        finally:
            for x in (bk, be, br, b1, b2, bcn):
                x.wipe()
        body = (_env_header(j, nb, paylen) + pack12(np.concatenate([us, vs], 1))
                + payload.tobytes())
        tag = np.zeros(TAG, dtype=np.uint8)
        authenticate(self.psk.chunk(j, 1), np.frombuffer(body, dtype=np.uint8), tag)
        self.psk.retire(j)
        return body + tag.tobytes()
