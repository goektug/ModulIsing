"""Per-key decryption-failure bound: how bad can one fixed key be? (docs/V6B_ARGUMENT.md)

For a fixed key row (s, e), the decoding noise of a coefficient is
    sum_j e_j r_j + e2 + dv  -  sum_j s_j (e1_j + du_j),
whose law depends only on how many entries of e and of s are +-1 and +-2 (chi is symmetric). The script
computes the failure probability exactly for given counts, by convolution, and bounds it for all but a small
share of keys: each of the four counts is at most its 2^-t upper quantile (binomial, 768 draws), and the
failure is evaluated at that upper corner. The corner bound assumes failure grows with each count (checked
along each axis below), and a union bound gives the share of keys with any row outside the corner.

Caveats: conservative (all four counts at their extreme together); the rounding error of 6a is treated as
symmetric, which it is up to 3e-4 in probability. Usage: python3 tools/failure_fixed_key.py (numpy, scipy).
"""
import math
import numpy as np
from scipy.stats import binom

Q, N, ELL = 3329, 768, 128
CHI = (-2, np.array([1, 4, 6, 4, 1]) / 16)


def conv(a, b):
    return (a[0] + b[0], np.convolve(a[1], b[1]))


def scale(a, c):
    p = np.zeros((len(a[1]) - 1) * c + 1)
    for i, v in enumerate(a[1]):
        p[i * c] += v
    return (a[0] * c, p)


def power(a, k):
    result, base = (0, np.array([1.0])), a
    while k:
        if k & 1:
            result = conv(result, base)
        k >>= 1
        if k:
            base = conv(base, base)
    return result


def rounding_error(d):
    if d >= 12:
        return (0, np.array([1.0]))
    counts = {}
    for x in range(Q):
        y = math.floor((2 ** d) * x / Q + 0.5) % (2 ** d)
        e = (math.floor(Q * y / 2 ** d + 0.5) % Q - x) % Q
        e = e - Q if e > Q // 2 else e
        counts[e] = counts.get(e, 0) + 1
    lo = min(counts)
    p = np.zeros(max(counts) - lo + 1)
    for e, c in counts.items():
        p[e - lo] += c
    return (lo, p / Q)


def row_failure(a1, a2, b1, b2, Y, W):
    """Failure of one coefficient for a key row with a1 entries +-1 and a2 entries +-2 in e, b1, b2 in s."""
    d = conv(power(CHI, a1), power(scale(CHI, 2), a2))
    d = conv(d, power(Y, b1))
    d = conv(d, power(scale(Y, 2), b2))
    lo, p = conv(d, W)
    v = np.arange(len(p)) + lo
    return p[(v < -832) | (v > 831)].sum()


def upper_quantile(p, t):
    a = int(N * p)
    while binom.sf(a, N, p) > 2.0 ** -t:
        a += 1
    return a


def main():
    for label, du, dv in [("version 5 (no rounding)", 12, 12), ("version 6a (u 10 bits, v 5 bits)", 10, 5)]:
        Y = conv(CHI, rounding_error(du))
        W = conv(CHI, rounding_error(dv))
        typical = row_failure(384, 96, 384, 96, Y, W)
        print(f"{label}: typical key, per coefficient 2^{math.log2(typical):.1f}")
        for t in (40, 64):
            a1, a2 = upper_quantile(0.5, t), upper_quantile(0.125, t)
            worst = row_failure(a1, a2, a1, a2, Y, W)
            print(f"  all but 2^{math.log2(ELL * 4 * 2.0 ** -t):.1f} of keys: per envelope <= "
                  f"2^{math.log2(64 * ELL * worst):.1f} (counts of +-1 <= {a1}, of +-2 <= {a2})")
    Y, W = conv(CHI, rounding_error(10)), conv(CHI, rounding_error(5))
    for k, name in enumerate(["e +-1", "e +-2", "s +-1", "s +-2"]):
        vals = []
        for step in (0, 8, 16):
            x = [384, 96, 384, 96]
            x[k] += step
            vals.append(round(math.log2(row_failure(*x, Y, W)), 1))
        print(f"  monotonicity check, {name} +0/+8/+16: {vals}")


if __name__ == "__main__":
    main()
