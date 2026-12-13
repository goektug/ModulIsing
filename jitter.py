"""Physical randomness from CPU timing jitter. No algorithmic generator, no cryptographic function.
Raw source: nanosecond time differences around a tiny fixed workload (cache, pipeline, interrupt jitter).
Health tests on the raw samples (repetition count and adaptive proportion, in the style of NIST SP 800-90B).
Extraction: each output bit is the XOR of the least significant bits of FOLD samples taken far apart in time
(sample i, i+n, i+2n, ...), which breaks the short-range correlation of neighbouring timings (piling-up lemma).
Folding neighbouring samples instead failed the statistical tests. Post-processing is deterministic and adds
no randomness of its own; these tests are evidence, not a proof of entropy."""
import time
import numpy as np

FOLD = 16

class HealthError(RuntimeError):
    pass

class NotCalibrated(RuntimeError):
    """Raised when secrets are requested before a per-machine calibration has been applied."""

def bits(n, chunk=1 << 16):
    """Physical bits in ordinary memory, for public values only (research draws in experiments/). Same source
    and health tests as fill_bits, at the calibrated fold if a calibration has been applied, otherwise at the
    default fold. It does not require a calibration, so it must never be used for anything secret; the public
    matrix A checks for a calibration itself (maxwells_demon.public_matrix)."""
    out = np.empty(n, dtype=np.uint8)
    for lo in range(0, n, chunk):
        _fill(out[lo:lo + chunk])
    return out

# ---------------------------------------------------------------- memory-hygienic variant (used by maxwells_demon.py)
def _raw_into(d):
    pc = time.perf_counter_ns; x = 0; prev = pc()
    for i in range(d.size):
        for _ in range(8): x ^= i
        t = pc(); d[i] = t - prev; prev = t

ASSESSED_H = 0.834        # min-entropy per raw LSB, NIST SP 800-90B non-IID assessment on this machine
ALPHA_LOG2 = 40           # false-alarm rate 2^-40 per sample (SP 800-90B allows 2^-20 to 2^-40)
SUB = 65536               # raw samples per health-tested block; a failing block is resampled alone
APT_W = 1024              # adaptive proportion window for binary samples
stats = {"blocks": 0, "retries": 0}

def cutoffs(h):
    """SP 800-90B health-test cutoffs for binary samples with min-entropy h per sample, false alarm 2^-ALPHA."""
    from math import comb, ceil
    rct = 1 + ceil(ALPHA_LOG2 / h)
    p = 2.0 ** (-h); tail = 0.0
    for c in range(APT_W, -1, -1):                      # smallest c with P[X >= c] <= 2^-ALPHA_LOG2
        tail += comb(APT_W, c) * p ** c * (1 - p) ** (APT_W - c)
        if tail > 2.0 ** (-ALPHA_LOG2):
            return rct, c + 1
    return rct, APT_W
RCT_CUTOFF, APT_CUTOFF = cutoffs(ASSESSED_H)
CONFIGURED = False        # True once a per-machine calibration has been applied (entropy.check)

def configure(h, fold):
    """Apply a per-machine calibration: min-entropy per raw bit and the XOR fold that meets the target."""
    global ASSESSED_H, RCT_CUTOFF, APT_CUTOFF, FOLD, CONFIGURED
    ASSESSED_H, FOLD = h, fold
    RCT_CUTOFF, APT_CUTOFF = cutoffs(h)
    CONFIGURED = True

def _health_secure(d):
    """SP 800-90B repetition count and adaptive proportion tests on the raw LSBs, with cutoffs derived from
    the assessed min-entropy. Every intermediate array lives in locked memory and is wiped."""
    from securemem import secure_array
    n = d.size
    s, b1 = secure_array(np.int64, (n,)); cs, b2 = secure_array(np.int64, (n + 1,))
    ws, b3 = secure_array(np.int64, (n,)); flag, b4 = secure_array(np.bool_, (n,))
    try:
        np.bitwise_and(d, 1, out=s)
        np.cumsum(s, out=cs[1:])
        r = RCT_CUTOFF; m = n - r + 1                      # any r identical bits in a row?
        np.subtract(cs[r:], cs[:-r], out=ws[:m])
        np.equal(ws[:m], 0, out=flag[:m]); bad = flag[:m].any()
        np.equal(ws[:m], r, out=flag[:m]); bad = bad or flag[:m].any()
        if bad:
            raise HealthError("repetition count")
        k = n // APT_W                                     # most common bit in each window of 1024
        np.sum(s[:k * APT_W].reshape(k, APT_W), axis=1, out=ws[:k])
        np.greater_equal(ws[:k], APT_CUTOFF, out=flag[:k]); bad = flag[:k].any()
        np.less_equal(ws[:k], APT_W - APT_CUTOFF, out=flag[:k]); bad = bad or flag[:k].any()
        if bad:
            raise HealthError("adaptive proportion")
    finally:
        for b in (b1, b2, b3, b4):
            b.wipe()

def fill_bits(out):
    """Fill the uint8 array `out` (usually in a SecureBuffer) with physical bits for secrets; raw timings are
    wiped. Refuses until a per-machine calibration has been applied (entropy.check, or entropy.use_profile):
    the default fold does not meet the 2^-64 target."""
    if not CONFIGURED:
        raise NotCalibrated("no calibration has been applied on this machine, so no secrets are made: run "
                            "'mdemon.py assess --profile <folder>' once, then call entropy.use_profile(<folder>) "
                            "(the mdemon.py commands do this for you)")
    _fill(out)

def _fill(out):
    from securemem import secure_array
    n = out.size
    d, buf = secure_array(np.int64, (FOLD * n,))
    try:
        for lo in range(0, d.size, SUB):                    # health-test block by block
            blk = d[lo:lo + SUB]
            for attempt in range(5):                        # intermittent alarm: discard the block, resample it
                _raw_into(blk)
                try:
                    _health_secure(blk); break
                except HealthError:
                    stats["retries"] += 1
                    if attempt == 4:
                        raise                               # persistent failure: fail closed
            stats["blocks"] += 1
        np.bitwise_and(d, 1, out=d)
        head = d[:n]
        for i in range(1, FOLD):                            # spread XOR fold, in place
            np.bitwise_xor(head, d[i * n:(i + 1) * n], out=head)
        np.copyto(out.reshape(-1), head, casting="unsafe")
    finally:
        buf.wipe()


if __name__ == "__main__":
    t = time.perf_counter(); b = bits(1_000_000); dt = time.perf_counter() - t
    print(f"1,000,000 bits in {dt:.2f} s ({1e6/dt:,.0f} bits/s)")
    print(f"ones fraction {b.mean():.5f}  (expected 0.5 +- {0.5/1000:.5f})")
    for lag in (1, 2, 3, 8, 64):
        print(f"lag-{lag:<3d} correlation {np.corrcoef(b[:-lag], b[lag:])[0,1]:+.5f}  (+- {1/1000:.4f})")
    runs = 1 + np.count_nonzero(np.diff(b)); print(f"runs {runs:,}  (expected ~{len(b)/2:,.0f} +- {np.sqrt(len(b))/2:,.0f})")
    by = np.packbits(b); c = np.bincount(by, minlength=256); e = by.size / 256
    print(f"byte chi-square {((c-e)**2/e).sum():.1f}  (255 degrees of freedom: 95% range ~212-301)")
