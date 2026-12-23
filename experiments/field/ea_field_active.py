"""F3 check (forward steps only): share of target cells the field changes, on the same starting lattice, by starting
density (exact live count, 10 lattices each, seeds sha256("F3-act|d|L|k|r")). Usage: python3 ea_field_active.py"""
import sys, hashlib, statistics, numpy as np
HERE = __import__("os").path.dirname(__import__("os").path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, HERE + "/../escalation")
import ea_field_f3 as T
def seed(*p): return int.from_bytes(hashlib.sha256("|".join(map(str, ("F3-act",) + p)).encode()).digest()[:8], "big")
for d, L in ((2, 16), (2, 32), (3, 4), (3, 5)):
    n = L ** d; B = 2 * 3 ** (d - 1); out = []
    for s in (0.125, 0.1875, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875):
        k = round(s * n); row = []
        for fr in (-2/3, -1/3, -1/6):
            delta = round(fr * B); v = []
            for r in range(10):
                c0 = T.lattice(n, k, seed(d, L, k, r))
                a = T.step(c0, d, L, delta); z = T.step(c0, d, L, 0)
                v.append(sum(u != w for u, w in zip(a, z)) / n)
            row.append(statistics.median(v))
        out.append(f"{s:.3f}:" + "/".join(f"{x:.2f}" for x in row))
    print(f"{L}^{d} start: changed share for f=-2/3/-1/3/-1/6 ->", "  ".join(out))
