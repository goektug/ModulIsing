"""Decryption-failure bound for Maxwell's Demon, with optional rounding (version 6 design).

Computes the exact distribution of the decoding noise
    sum_j (e_j + dB_j) r_j  +  e2 + dv  -  sum_j s_j (e1_j + du_j)      (768 terms each)
by convolution, where e, r, s, e1, e2 follow the centred binomial distribution with eta = 2,
and dB, du, dv are the rounding errors of Compress_d / Decompress_d (as in FIPS 203) applied to
the public key, u and v. Rounding errors are taken over a uniform value mod q, the assumption
of Kyber's own failure analysis; terms are treated as independent. d = 12 means no rounding.

Decoding as in SPEC.md: bit 0 is sent at 416, bit 1 at 2081, and w decodes to 1 exactly when
3q/8 <= w < 7q/8. Per coefficient the script reports the worse bit (log2_coef) and the average
over a random bit (log2_coef_avg, the figure SPEC.md uses); per envelope it takes a union bound
over 128 x 64 coefficients using the worse bit.

Usage: python3 tools/failure_bound.py [out.csv]      (needs numpy; about 10 s)
Version 5 (no rounding) gives 2^-309.5 per coefficient averaged, 2^-296.3 per envelope worst bit.
"""
import csv
import itertools
import math
import sys

import numpy as np

Q, N, ELL, ETA, MAX_BLOCKS = 3329, 768, 128, 2, 64
D_VALUES = [12, 11, 10, 9, 8, 7]
DV_VALUES = [12, 6, 5, 4, 3, 2, 1]


def cbd(eta):
    p = np.zeros(2 * eta + 1)
    for a in range(2 ** (2 * eta)):
        x = bin(a & ((1 << eta) - 1)).count("1") - bin(a >> eta).count("1")
        p[x + eta] += 1
    return (-eta, p / p.sum())


def conv(a, b):
    return (a[0] + b[0], np.convolve(a[1], b[1]))


def product(a, b):
    vals = {}
    for i, pa in enumerate(a[1]):
        for j, pb in enumerate(b[1]):
            v = (a[0] + i) * (b[0] + j)
            vals[v] = vals.get(v, 0.0) + pa * pb
    lo = min(vals)
    p = np.zeros(max(vals) - lo + 1)
    for v, pr in vals.items():
        p[v - lo] += pr
    return (lo, p)


def power(a, k):
    result, base = (0, np.array([1.0])), a
    while k:
        if k & 1:
            result = conv(result, base)
        k >>= 1
        if k:
            base = conv(base, base)
    return result


def round_half_up(x):
    return math.floor(x + 0.5)


def rounding_error(d):
    if d >= 12:  # 2^12 > q: lossless
        return (0, np.array([1.0]))
    counts = {}
    for x in range(Q):
        y = round_half_up((2 ** d) * x / Q) % (2 ** d)
        e = (round_half_up(Q * y / 2 ** d) % Q - x) % Q
        e = e - Q if e > Q // 2 else e
        counts[e] = counts.get(e, 0) + 1
    lo = min(counts)
    p = np.zeros(max(counts) - lo + 1)
    for e, c in counts.items():
        p[e - lo] += c
    return (lo, p / Q)


def fold(dist):
    out = np.zeros(Q)
    np.add.at(out, (np.arange(len(dist[1])) + dist[0]) % Q, dist[1])
    return out


W = np.arange(Q)
DECODES_ONE = (8 * W >= 3 * Q) & (8 * W < 7 * Q)


def failure(noise):
    f0 = noise[DECODES_ONE[(416 + W) % Q]].sum()
    f1 = noise[~DECODES_ONE[(2081 + W) % Q]].sum()
    return f0, f1


def log2(x):
    return math.log2(x) if x > 0 else -math.inf


def main(out_path):
    chi = cbd(ETA)
    key_term = {d: power(product(conv(chi, rounding_error(d)), chi), N) for d in D_VALUES}
    u_term = {d: power(product(chi, conv(chi, rounding_error(d))), N) for d in D_VALUES}
    rows = []
    for d_pk, d_u in itertools.product(D_VALUES, D_VALUES):
        both = conv(key_term[d_pk], u_term[d_u])
        for d_v in DV_VALUES:
            f0, f1 = failure(fold(conv(both, conv(chi, rounding_error(d_v)))))
            block = (N * d_u + ELL * d_v) // 8
            rows.append({
                "d_pk": d_pk, "d_u": d_u, "d_v": d_v,
                "log2_coef": round(log2(max(f0, f1)), 1),
                "log2_coef_avg": round(log2((f0 + f1) / 2), 1),
                "log2_env": round(log2(max(f0, f1)) + math.log2(ELL * MAX_BLOCKS), 1),
                "block_bytes": block,
                "pk_bytes": 37 + N * ELL * d_pk // 8,
                "env_min_bytes": 75 + 5 * block,
                "env_max_bytes": 1019 + MAX_BLOCKS * block,
            })
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for key in [(12, 12, 12), (12, 10, 5)]:
        r = next(r for r in rows if (r["d_pk"], r["d_u"], r["d_v"]) == key)
        print(f"pk {key[0]} bits, u {key[1]}, v {key[2]}: per coefficient 2^{r['log2_coef']} "
              f"(average over bits 2^{r['log2_coef_avg']}), per envelope 2^{r['log2_env']}, "
              f"envelope {r['env_min_bytes']}-{r['env_max_bytes']} bytes")
    print(f"{len(rows)} rows written to {out_path}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "failure_bound.csv")
