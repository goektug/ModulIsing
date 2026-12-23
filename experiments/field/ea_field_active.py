"""F3 check (forward steps only): how many target cells the field changes, on the same starting lattice, by starting
density. Exact live count k = round(s * n), 10 lattices per size and density, seeds sha256("F3-act|d|L|k|r"); for each
lattice the same start is stepped under f = -2/3, -1/3, -1/6 and under zero field.
Writes every measurement to field_active.csv and prints the medians.  Usage: python3 ea_field_active.py"""
import csv, hashlib, os, statistics, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "escalation"))
import ea_field_f3 as T

SIZES = [(2, 16), (2, 32), (3, 4), (3, 5)]
STARTS = (0.125, 0.1875, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875)
FIELDS_F = (-2 / 3, -1 / 3, -1 / 6)
REPS = 10


def seed(*p):
    return int.from_bytes(hashlib.sha256("|".join(map(str, ("F3-act",) + p)).encode()).digest()[:8], "big")


rows = []
for d, L in SIZES:
    n = L ** d; B = 2 * 3 ** (d - 1); out = []
    for s in STARTS:
        k = round(s * n); med = []
        for fr in FIELDS_F:
            delta = round(fr * B); v = []
            for r in range(REPS):
                c0 = T.lattice(n, k, seed(d, L, k, r))
                a = T.step(c0, d, L, delta); z = T.step(c0, d, L, 0)
                h = sum(u != w for u, w in zip(a, z)); v.append(h / n)
                rows.append(dict(d=d, L=L, n=n, s=s, k=k, rep=r, f=round(fr, 6), delta=delta, hamming=h,
                                 share=round(h / n, 6), field_target_live=sum(a), zero_target_live=sum(z)))
            med.append(statistics.median(v))
        out.append(f"{s:.3f}:" + "/".join(f"{x:.2f}" for x in med))
    print(f"{L}^{d} start: changed share for f=-2/3/-1/3/-1/6 ->", "  ".join(out))
with open(os.path.join(HERE, "field_active.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, list(rows[0])); w.writeheader(); w.writerows(rows)
print(f"saved {len(rows)} measurements to field_active.csv")
