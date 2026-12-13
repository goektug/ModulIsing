"""Tests for the per-machine entropy assessment (entropy.py) and the runtime gate.

Synthetic sources here use numpy's generator to fake timings: that is test scaffolding only. The scheme itself
never uses an algorithmic generator, and the last check shows why that matters: a deterministic source that
looks random passes every statistical test, so no assessment can stand in for physical noise.

Run: python3 tests/test_assess.py   (about two minutes)
"""
import copy, json, os, shutil, sys, tempfile
from math import log2
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import entropy, jitter

failures = []
def check(name, cond, detail=""):
    print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
    if not cond:
        failures.append(name)

rng = np.random.default_rng(1)            # synthetic test data only

def source_from_bits(make):
    """Turn a bit generator into a fake timing source: LSB = the bit, upper bits arbitrary."""
    def fill(d):
        d[:] = make(d.size).astype(np.int64) + 2 * rng.integers(1000, 5000, d.size)
    return fill

fair = source_from_bits(lambda n: rng.integers(0, 2, n))
def biased(p):
    return source_from_bits(lambda n: (rng.random(n) < p).astype(np.int64))
def sticky(stay):                          # Markov chain: repeats the last bit with probability `stay`
    def make(n):
        flips = rng.random(n) >= stay
        return (np.cumsum(flips) & 1)
    return source_from_bits(make)
def periodic(period=37, noise=0.02):       # a hidden period of 37 plus a little noise
    def make(n):
        base = (np.arange(n) % period * 7919 % 11 > 5).astype(np.int64)
        return base ^ (rng.random(n) < noise)
    return source_from_bits(make)
def stuck(d):
    d[:] = 4242

# ---------------------------------------------------------------- 0. no secrets before a calibration
print("0. Before any calibration")
import maxwells_demon as md
tmp = tempfile.mkdtemp()
def raises(fn, exc):
    try:
        fn(); return False
    except exc:
        return True
check("the secret generator refuses until a calibration is applied",
      not jitter.CONFIGURED and raises(lambda: jitter.fill_bits(np.zeros(64, np.uint8)), jitter.NotCalibrated))
check("the library refuses to make a pre-shared secret or a public matrix uncalibrated",
      raises(lambda: md.make_preshared(os.path.join(tmp, "psk.bin"), 1), jitter.NotCalibrated)
      and raises(lambda: md.public_matrix(os.path.join(tmp, "A.npy")), jitter.NotCalibrated)
      and not os.path.exists(os.path.join(tmp, "A.npy")))
check("public draws for experiments still work uncalibrated", jitter.bits(1000).size == 1000)

# ---------------------------------------------------------------- 1. estimators on known sources
print("1. Estimators on sources with known min-entropy")
n = 1_000_000
x = entropy.raw_lsbs(n, fair); res = {k: f(x) for k, f in entropy.ESTIMATORS.items()}; h = min(res.values())
# The collision and compression estimators are conservative by design: NIST's own tool scores a perfect coin
# at about 0.85 bits (0.847 on one million fair bits). So does ours; that is the ceiling any source can reach.
check("fair coin: every estimator at least 0.8 (compression/collision cap a perfect coin near 0.85)", h >= 0.8,
      ", ".join(f"{k} {v:.3f}" for k, v in res.items() if v < 0.95))
x = entropy.raw_lsbs(n, biased(0.7)); h = entropy.mcv(x)
check("70/30 coin: most-common-value estimate near -log2(0.7) = 0.515", abs(h - 0.515) < 0.01, f"{h:.3f}")
x = entropy.raw_lsbs(n, sticky(0.85))
hm, hk = entropy.mcv(x), entropy.markov(x)
check("sticky Markov source (repeat 85%): MCV is fooled, Markov is not", hm > 0.95 and hk < 0.3, f"MCV {hm:.3f}, Markov {hk:.3f}")
x = entropy.raw_lsbs(n, periodic())
hl = entropy.lag_prediction(x)
check("hidden period 37: lag predictor finds it", hl < 0.2, f"{hl:.3f}")

# ---------------------------------------------------------------- 2. the gate
print("2. The runtime gate")
cal = entropy.assess(runs=1, n=n, report=lambda s: None)
check("real jitter on this machine calibrates", cal["fold"] is not None, f"H {cal['assessed_h']}, fold {cal['fold']}, delta 2^{cal['delta_log2']}")
try:
    now = entropy.check(cal); ok = True
except entropy.CalibrationError as e:
    now, ok = str(e), False
check("the same machine passes the re-check", ok, f"{now}")
check("the gate applies the calibration to the generator",
      jitter.CONFIGURED and jitter.FOLD == cal["fold"] and jitter.ASSESSED_H == cal["assessed_h"])

def refused(c, source=None):
    try:
        entropy.check(c, source); return False, ""
    except entropy.CalibrationError as e:
        return True, str(e)[:90]

c = copy.deepcopy(cal); c["machine"]["cpu"] = "some other CPU"
r, why = refused(c); check("calibration from another machine is refused", r, why)
c = copy.deepcopy(cal); c["assessed_h"] = 0.2
r, why = refused(c); check("min-entropy below the floor is refused", r, why)
c = copy.deepcopy(cal); c["fold"] = 1; c["rct_cutoff"] = 9999
r, _ = refused(c)
check("stored fold and cutoffs are ignored and recomputed", not r and jitter.FOLD == entropy.choose_fold(cal["assessed_h"])
      and jitter.RCT_CUTOFF == jitter.cutoffs(cal["assessed_h"])[0])
r, why = refused(cal, stuck); check("a stuck source is refused", r, why)
r, why = refused(cal, biased(0.75)); check("a source degraded to 75/25 is refused", r, why)
r, why = refused(cal, sticky(0.8)); check("a correlated source is refused", r, why)
r, why = refused(cal, periodic()); check("a periodic source is refused", r, why)
check("after a refused check, no secrets are made", raises(lambda: jitter.fill_bits(np.zeros(64, np.uint8)), jitter.NotCalibrated))

check("assess refuses a target weaker than 2^-64", raises(lambda: entropy.assess(runs=1, n=1000, target_log2=32, report=lambda s: None), ValueError))
c = copy.deepcopy(cal); c["target_log2"] = 16
r, why = refused(c)
check("a weaker target stored in the file is ignored: the fold still meets 2^-64",
      not r and jitter.FOLD == entropy.choose_fold(cal["assessed_h"], 64)
      and entropy.delta_log2(jitter.ASSESSED_H, jitter.FOLD) <= -64, why or f"fold {jitter.FOLD}")
bad = []
for edit_ in (lambda c: c.pop("assessed_h"), lambda c: c.update(assessed_h="abc"), lambda c: c.update(assessed_h=1.5),
              lambda c: c.update(machine="x"), lambda c: c.update(quick_reference=None)):
    c = copy.deepcopy(cal); edit_(c); bad.append(refused(c)[0])
prof = os.path.join(tmp, "prof"); os.makedirs(prof)
open(os.path.join(prof, entropy.CAL_FILE), "w").write("{not json")
bad.append(raises(lambda: entropy.load(prof), entropy.CalibrationError))
open(os.path.join(prof, entropy.CAL_FILE), "w").write("[1, 2]")
bad.append(raises(lambda: entropy.load(prof), entropy.CalibrationError))
check("malformed calibration files are refused with a clear message, not a crash", all(bad), f"{sum(bad)} of {len(bad)}")
shutil.rmtree(tmp, ignore_errors=True)

# ---------------------------------------------------------------- 3. continuous health tests fail closed
print("3. Continuous health tests")
entropy.check(cal)                                   # a good calibration again, so the generator may run
orig = jitter._raw_into
try:
    jitter._raw_into = stuck
    try:
        jitter.fill_bits(np.zeros(1000, np.uint8)); closed = False
    except jitter.HealthError:
        closed = True
    check("source stuck during key generation: generator stops (fails closed)", closed)
    jitter._raw_into = biased(0.85)
    try:
        jitter.fill_bits(np.zeros(1000, np.uint8)); closed = False
    except jitter.HealthError:
        closed = True
    check("source collapsing to 85/15 during key generation: generator stops", closed)
finally:
    jitter._raw_into = orig

# ---------------------------------------------------------------- 4. the blind spot, demonstrated
print("4. What no test can catch")
fake = np.random.default_rng(12345)          # deterministic: anyone with the seed predicts every bit
def deterministic(d):
    d[:] = fake.integers(0, 1 << 20, d.size)
c = entropy.assess(runs=1, n=n, source=deterministic, report=lambda s: None)
r, _ = refused(c, deterministic)
check("a deterministic fake source passes assessment and gate (expected: this is the documented blind spot)",
      c["fold"] is not None and not r, f"assessed {c['assessed_h']} bits per sample, true min-entropy 0")

print()
print("All assessment checks passed." if not failures else f"{len(failures)} FAILED: {failures}")
sys.exit(1 if failures else 0)
