"""F3 step 1 (forward steps only, no solver): how the target density depends on the starting density, per field.

For each size and field (f = 0, -1/6, -1/3, -2/3), starting lattices with an exact number k of live cells, placed
uniformly at random, are run one step forward; the target density is recorded. k runs over 33 evenly spaced counts
from 0 to n (n = cells), 20 lattices per count. The result shows, for each starting density, the range of target
densities each field reaches, and so where a field instance and a zero-field instance can match on both densities.

Seeds: a named range, sha256("F3-map|d|L|delta|k|rep"), so no instance can coincide with F1, F2 or a later step.
Usage: python3 ea_field_map.py run [out.csv]  |  python3 ea_field_map.py overlap [out.csv]
"""
import csv, hashlib, os, statistics, sys
from fractions import Fraction as Fr
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "escalation"))
import ea_core as K
import ea_field2 as F

CFG = {2: (1 / 8, ((0, 1),)), 3: (6 / 27, ((0, 1),))}
SIZES = [(2, 16), (2, 32), (3, 4), (3, 5)]
FIELDS_F = [Fr(0), Fr(-1, 6), Fr(-1, 3), Fr(-2, 3)]
GRID = 33
REPS = 20
COLS = ["d", "L", "f", "delta", "k", "start_density", "rep", "target_live", "target_density"]


def seed(*parts):
    return int.from_bytes(hashlib.sha256("|".join(map(str, ("F3-map",) + parts)).encode()).digest()[:8], "big")


def run(path):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, COLS); w.writeheader()
        for d, L in SIZES:
            n = L ** d; q, pl = CFG[d]; B = 2 * 3 ** (d - 1)
            ks = sorted(set(round(i * n / (GRID - 1)) for i in range(GRID)))
            for f in FIELDS_F:
                delta = int(f * B)
                for k in ks:
                    for rep in range(REPS):
                        rng = np.random.default_rng(seed(d, L, delta, k, rep))
                        c0 = np.zeros(n, bool); c0[rng.choice(n, k, replace=False)] = True
                        t = F.field_drive_step(K.CNF(), [bool(x) for x in c0], [False] * n, d, (L,) * d, q, pl, delta=delta)
                        w.writerow(dict(d=d, L=L, f=str(f), delta=delta, k=k, start_density=round(k / n, 6), rep=rep,
                                        target_live=sum(t), target_density=round(sum(t) / n, 6)))
                print(f"{L}^{d} f={str(f):>5} done", flush=True)


def overlap(path):
    """Per size and field: the starting counts (all-dead and all-alive left out: every field gives the same target
    there) at which the field's target-density range over 20 lattices overlaps the zero field's at the same count."""
    rows = list(csv.DictReader(open(path)))
    print("Start density [overlapping target-density range], per size and field; 0 and 1 left out.\n")
    for d, L in SIZES:
        n = L ** d; R = {}
        for x in rows:
            if int(x["d"]) == d and int(x["L"]) == L:
                R.setdefault((x["f"], int(x["k"])), []).append(float(x["target_density"]))
        ks = sorted({k for (_, k) in R if 0 < k < n})
        for f in FIELDS_F[1:]:
            segs = []
            for k in ks:
                v, z = R[(str(f), k)], R[("0", k)]
                lo, hi = max(min(v), min(z)), min(max(v), max(z))
                if lo <= hi: segs.append(f"{k / n:.2f}[{lo:.2f}-{hi:.2f}]")
            print(f"{L}^{d} f={str(f):>5}: " + (" ".join(segs) if segs else "none"))
        for f in FIELDS_F:
            med = [(k / n, statistics.median(R[(str(f), k)])) for k in ks]
            peak = max(med, key=lambda t: t[1])
            print(f"   f={str(f):>5}: median target density peaks at {peak[1]:.3f} (start {peak[0]:.3f})")
        print()


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "overlap"
    path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "field_map.csv")
    {"run": run, "overlap": overlap}[cmd](path)
