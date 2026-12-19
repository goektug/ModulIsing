"""Per-machine entropy assessment for the jitter source, written from NIST SP 800-90B (non-IID track).

Seven of the standard's ten min-entropy estimators are implemented, for binary samples (the raw LSBs):
most common value (6.3.1), collision (6.3.2), Markov (6.3.3), compression (6.3.4), t-tuple (6.3.5),
MultiMCW prediction (6.3.7) and lag prediction (6.3.8). Left out: LRS, MultiMMC and LZ78Y. The assessment is the minimum over all estimators and all runs. Because it uses a
subset, it can only come out higher than NIST's full tool would; `assess(nist_h=...)` takes that result
into account when you have it.

What any statistical assessment cannot see: a source that is deterministic but looks random to these tests
(a hypervisor that replays or synthesizes timings, say). That case is demonstrated in tests/test_assess.py.
"""
import json, os, platform, sys, time
from math import ceil, comb, log, log2, sqrt, exp
import numpy as np
import jitter

Z = 2.576                       # 99% upper confidence bound, as in SP 800-90B
TARGET_LOG2 = 64                # default target: delta <= 2^-64 per conversation
FOLDS = (16, 24, 32, 40, 48, 56, 64)
BITS_PER_CONVERSATION = 2 * 128 * 768 * 4 + 64 * (768 + 768 + 128) * 4 + 64 * 16 * 8   # 1,220,608 (version 5: up to 64 blocks)
H_FLOOR = 0.3                   # below this the source is treated as broken, whatever the fold
QUICK_N = 1 << 18               # raw samples for the cheap re-check before every key
QUICK_TOLERANCE = 0.05          # how far the re-check may fall below the calibrated value
QUICK_TRIES = 3                 # debounce: a transient dip is re-measured before refusing
CAL_FILE = "calibration.json"

# ---------------------------------------------------------------- estimators (binary samples)
def _upper(p, n):
    return min(1.0, p + Z * sqrt(p * (1 - p) / (n - 1)))

def mcv(x):
    p = max(np.count_nonzero(x), x.size - np.count_nonzero(x)) / x.size
    return -log2(_upper(p, x.size))

def markov(x):
    p1 = np.count_nonzero(x) / x.size; p0 = 1 - p1
    a, b = x[:-1], x[1:]
    c00 = np.count_nonzero((a == 0) & (b == 0)); c01 = np.count_nonzero((a == 0) & (b == 1))
    c10 = np.count_nonzero((a == 1) & (b == 0)); c11 = np.count_nonzero((a == 1) & (b == 1))
    P00 = c00 / max(c00 + c01, 1); P01 = 1 - P00; P10 = c10 / max(c10 + c11, 1); P11 = 1 - P10
    cands = [p0 * P00 ** 127, p0 * P01 ** 64 * P10 ** 63, p0 * P01 * P11 ** 126,
             p1 * P10 * P00 ** 126, p1 * P10 ** 64 * P01 ** 63, p1 * P11 ** 127]
    pmax = max(cands)
    return min(-log2(pmax) / 128, 1.0) if pmax > 0 else 1.0

def collision(x):
    """6.3.2 for bit strings: time until the first repeated value is 2 or 3 samples; E[t] = 2 + 2p(1 - p)."""
    L = x.size; ts = []; i = 0
    eq = (x[:-1] == x[1:])
    # walk: at i, t = 2 if x[i] == x[i+1] else 3 (three bits always contain a repeat)
    t = np.empty(L // 2 + 1, dtype=np.int8); v = 0
    while i + 2 < L:
        t[v] = 2 if eq[i] else 3
        i += int(t[v]); v += 1
    t = t[:v].astype(np.float64)
    xbar = t.mean(); sig = t.std(ddof=1)
    xb = xbar - Z * sig / sqrt(v)
    pq = (xb - 2) / 2
    if pq >= 0.25:
        return 1.0
    p = 0.5 + sqrt(0.25 - max(pq, 0.0))
    return -log2(p)

def _G(z, d, L):
    u = np.arange(1, L + 1, dtype=np.float64)
    w = np.log2(u) * np.exp((u - 1) * np.log1p(-z)) if z < 1 else np.where(u == 1, 0.0, 0.0)
    first = z * z * np.sum(w[:L - 1] * (L - np.maximum(u[:L - 1], d)))
    second = z * np.sum(w[d:L])
    return (first + second) / (L - d)

def compression(x, b=6, d=1000):
    """6.3.4 for bit strings: Maurer-style distances between repeats of 6-bit blocks."""
    nb = x.size // b
    sym = np.zeros(nb, dtype=np.int64)
    for j in range(b):
        sym = (sym << 1) | x[j:nb * b:b].astype(np.int64)
    L = nb; v = L - d
    last = np.zeros(1 << b, dtype=np.int64); D = np.empty(v, dtype=np.float64)
    for i in range(d):
        last[sym[i]] = i + 1
    sl = sym.tolist()
    for i in range(d, L):
        s_ = sl[i]; prev = last[s_]
        D[i - d] = (i + 1 - prev) if prev else (i + 1)
        last[s_] = i + 1
    lg = np.log2(D)
    xbar = lg.mean(); c = 0.5907
    sig = c * sqrt(max((lg * lg).sum() / (v - 1) - xbar * xbar, 0.0))
    xb = xbar - Z * sig / sqrt(v)
    k = (1 << b) - 1
    f = lambda p: _G(p, d, L) + k * _G((1 - p) / k, d, L)
    lo, hi = 1.0 / (1 << b), 1.0
    if f(lo) < xb:                       # even full entropy cannot explain the distances: b bits per block
        return 1.0
    for _ in range(60):                  # f decreases from f(1/2^b) to f(1)
        mid = (lo + hi) / 2
        if f(mid) > xb:
            lo = mid
        else:
            hi = mid
    return -log2(lo) / b

def t_tuple(x):
    L = x.size; code = x.astype(np.int64); best = 0.0; i = 1
    while True:
        n = code.size
        q = int(np.bincount(code).max()) if i <= 22 else int(np.unique(code, return_counts=True)[1].max())
        if q < 35:
            break
        best = max(best, (q / n) ** (1 / i))
        if i >= 40 or n < 2:
            break
        code = (code[:-1] << 1) | x[i:].astype(np.int64); i += 1
    return -log2(_upper(best, L)) if best > 0 else 1.0

def _p_local(N, run):
    """SP 800-90B 6.3.7 step 9: the success probability at which a longest run of `run` successes in N
    predictions has 99% probability."""
    r = run + 1
    def f(p):
        q = 1 - p; x = 1.0
        for _ in range(60):
            x = 1 + q * p ** r * x ** (r + 1)
        num = 1 - p * x; den = (r + 1 - r * x) * q
        if num <= 0 or den <= 0:
            return 0.0
        return exp(log(num / den) - (N + 1) * log(x))
    lo, hi = 0.0, 1.0 - 1e-12
    for _ in range(80):
        mid = (lo + hi) / 2
        if f(mid) > 0.99:
            lo = mid
        else:
            hi = mid
    return lo

def _predictor_entropy(correct):
    N = correct.size; C = int(np.count_nonzero(correct))
    pg = C / N
    pg_u = 1 - 0.01 ** (1 / N) if C == 0 else _upper(pg, N)
    # longest run of correct predictions
    c = np.r_[0, correct.astype(np.int8), 0]; edges = np.flatnonzero(np.diff(c))
    run = int((edges[1::2] - edges[::2]).max()) if edges.size else 0
    return -log2(max(pg_u, _p_local(N, run), 0.5))

def _winner_scores(hits, valid, chunk=65536):
    """hits[d, i]: subpredictor d right at i. The scoreboard winner (ties to the larger d, initial winner 0)
    predicts at i using scores up to i - 1. Returns whether the winner was right at each i."""
    D, N = hits.shape
    score = np.zeros(D, dtype=np.int64); out = np.zeros(N, dtype=bool)
    for lo in range(0, N, chunk):
        h = hits[:, lo:lo + chunk].astype(np.int32)
        cs = np.cumsum(h, axis=1); before = np.concatenate([np.zeros((D, 1), np.int32), cs[:, :-1]], axis=1) + score[:, None]
        win = D - 1 - np.argmax(before[::-1], axis=0)            # ties go to the larger index
        if lo == 0:
            win[0] = 0
        cols = np.arange(h.shape[1])
        out[lo:lo + chunk] = h[win, cols].astype(bool) & valid[lo:lo + chunk]
        score += cs[:, -1]
    return out

def lag_prediction(x, D=128):
    L = x.size; idx = np.arange(1, L)                              # predictions for x[1..L-1]
    hits = np.zeros((D, L - 1), dtype=bool)
    for d in range(1, D + 1):
        hits[d - 1, d - 1:] = x[d:] == x[:-d]                      # subpredictor d needs i >= d
    return _predictor_entropy(_winner_scores(hits, np.ones(L - 1, bool)))

def multi_mcw(x, W=(63, 255, 1023, 4095)):
    L = x.size; start = W[0]; N = L - start
    cs = np.r_[0, np.cumsum(x, dtype=np.int64)]
    hits = np.zeros((len(W), N), dtype=bool)
    for j, w in enumerate(W):
        i = np.arange(start, L); ok = i >= w
        ones = cs[i] - cs[np.maximum(i - w, 0)]
        pred = (2 * ones > w).astype(np.uint8)                     # windows are odd: no ties
        hits[j] = ok & (pred == x[start:])
    return _predictor_entropy(_winner_scores(hits, np.ones(N, bool)))

ESTIMATORS = {"most common value": mcv, "collision": collision, "Markov": markov, "compression": compression,
              "t-tuple": t_tuple,
              "MultiMCW prediction": multi_mcw, "lag prediction": lag_prediction}
QUICK = {"most common value": mcv, "Markov": markov, "lag prediction": lag_prediction}

# ---------------------------------------------------------------- sampling, bounds, machine identity
def raw_lsbs(n, source=None):
    d = np.empty(n, dtype=np.int64)
    (source or jitter._raw_into)(d)
    return (d & 1).astype(np.uint8)

def delta_log2(h, fold, nbits=BITS_PER_CONVERSATION):
    """log2 of the statistical-distance bound for one conversation, assuming independent raw bits."""
    eps0 = 2.0 ** (-h) - 0.5
    if eps0 <= 0:
        return -float("inf")
    return log2(nbits) + (fold - 1) + fold * log2(eps0)

def choose_fold(h, target_log2=TARGET_LOG2):
    for f in FOLDS:
        if delta_log2(h, f) <= -target_log2:
            return f
    return None

def machine_id():
    def read(path):
        try:
            with open(path) as f:
                return f.read()
        except OSError:
            return ""
    cpu = next((l.split(":", 1)[1].strip() for l in read("/proc/cpuinfo").splitlines() if l.startswith("model name")), "")
    return {"machine-id": read("/etc/machine-id").strip(), "cpu": cpu, "arch": platform.machine(),
            "cores": os.cpu_count(), "python": "%d.%d" % sys.version_info[:2]}

# ---------------------------------------------------------------- assessment and the runtime gate
class CalibrationError(RuntimeError):
    pass

def assess(runs=4, n=1_000_000, target_log2=TARGET_LOG2, nist_h=None, source=None, report=print):
    if target_log2 < TARGET_LOG2:
        raise ValueError(f"target 2^-{target_log2} is weaker than the project's bound 2^-{TARGET_LOG2}; "
                         "only stricter targets are allowed")
    t0 = time.perf_counter(); results = []
    for r in range(runs):
        x = raw_lsbs(n, source)
        res = {name: fn(x) for name, fn in ESTIMATORS.items()}
        results.append(res)
        report(f"  run {r + 1}/{runs}: " + ", ".join(f"{k} {v:.3f}" for k, v in res.items()))
    h = min(min(r.values()) for r in results)
    if nist_h is not None:
        h = min(h, nist_h)
    quick = min(min(fn(raw_lsbs(QUICK_N, source)) for fn in QUICK.values()) for _ in range(2))
    fold = choose_fold(h, target_log2)
    rct, apt = jitter.cutoffs(h)
    cal = {"version": 1, "assessed_h": round(h, 4), "quick_reference": round(quick, 4), "fold": fold,
           "target_log2": target_log2, "rct_cutoff": rct, "apt_cutoff": apt,
           "delta_log2": None if fold is None else round(delta_log2(h, fold), 1),
           "samples": runs * n, "nist_h": nist_h, "estimators": results, "machine": machine_id(),
           "date": time.strftime("%Y-%m-%d %H:%M:%S"), "seconds": round(time.perf_counter() - t0, 1)}
    return cal

def save(profile, cal):
    os.makedirs(profile, exist_ok=True)
    path = os.path.join(profile, CAL_FILE); tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(cal, f, indent=1); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)

def load(profile):
    path = os.path.join(profile, CAL_FILE)
    if not os.path.exists(path):
        raise CalibrationError(f"{path} is missing: run 'mising.py assess --profile {profile}' on this machine first")
    try:
        with open(path) as f:
            cal = json.load(f)
    except (OSError, ValueError) as e:
        raise CalibrationError(f"{path} cannot be read ({e.__class__.__name__}); run 'mising.py assess' again")
    if not isinstance(cal, dict):
        raise CalibrationError(f"{path} is malformed; run 'mising.py assess' again")
    return cal

def check(cal, source=None):
    """Re-derive everything from the stored min-entropy, refuse a calibration from another machine or one
    below the bar, re-measure the source cheaply, and only then configure the generator. The target is never
    weaker than TARGET_LOG2, whatever the file says. Returns the fresh estimate."""
    jitter.CONFIGURED = False                           # a failed check leaves no earlier calibration in force
    here, there = machine_id(), cal.get("machine", {})
    if not isinstance(there, dict):
        raise CalibrationError("calibration is malformed (machine); run 'mising.py assess' again")
    for k in ("machine-id", "cpu", "arch", "python"):
        if there.get(k) != here.get(k):
            raise CalibrationError(f"calibration was made on another machine or Python ({k}: "
                                   f"{there.get(k)!r} there, {here.get(k)!r} here); run 'mising.py assess' again")
    try:
        h = float(cal["assessed_h"]); ref = min(float(cal["quick_reference"]), 1.0)
        stored_target = int(cal.get("target_log2", TARGET_LOG2))
    except (KeyError, TypeError, ValueError) as e:
        raise CalibrationError(f"calibration is malformed ({e.__class__.__name__}); run 'mising.py assess' again")
    target = max(TARGET_LOG2, stored_target)          # a stored target may be stricter, never weaker
    if not h <= 1.0:
        raise CalibrationError(f"assessed min-entropy {h} is impossible for one bit; run 'mising.py assess' again")
    if h < H_FLOOR:
        raise CalibrationError(f"assessed min-entropy {h:.3f} is below the floor {H_FLOOR}")
    fold = choose_fold(h, target)                       # never trust a stored fold or cutoff: recompute
    if fold is None:
        raise CalibrationError(f"no fold up to {FOLDS[-1]} reaches delta <= 2^-{target} at {h:.3f} bits per sample")
    if not delta_log2(h, fold) <= -TARGET_LOG2:         # belt and braces: never configure below the bound
        raise CalibrationError(f"fold {fold} gives delta 2^{delta_log2(h, fold):.1f}, above 2^-{TARGET_LOG2}")
    for attempt in range(QUICK_TRIES):
        now = min(fn(raw_lsbs(QUICK_N, source)) for fn in QUICK.values())
        if now >= min(ref, h) - QUICK_TOLERANCE and now >= H_FLOOR:
            jitter.configure(h, fold)                   # only a source that passes the re-check makes secrets
            return now
    raise CalibrationError(f"the source measures {now:.3f} bits per sample now, below the calibrated "
                           f"{min(ref, h):.3f} - {QUICK_TOLERANCE}; refusing to make secrets (tried {QUICK_TRIES} times)")

def use_profile(profile, source=None):
    """For library use: load this machine's calibration from a profile folder, check it and apply it, exactly as
    the mising.py commands do. Until this (or check) succeeds, jitter.fill_bits refuses to make secrets."""
    return check(load(profile), source)
