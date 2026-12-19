"""Validation part 3: break shrunken versions of the ModulIsing box with a real lattice attack (primal / Kannan
embedding + BKZ reduction, fpylll). Same q = 3329 and noise eta = 2 as the real scheme; only the dimension n
is reduced. Shows how attack cost grows with n; the real scheme uses n = 512."""
import time, numpy as np
from fpylll import IntegerMatrix, LLL, BKZ
from fpylll.algorithms.bkz2 import BKZReduction
import modulising as d

Q = 3329
rng = np.random.default_rng(11)

def cbd(k):
    a = rng.integers(0, 2, (k, 2)).sum(1); b = rng.integers(0, 2, (k, 2)).sum(1); return a - b

def attack(n, m, limit=240):
    A = rng.integers(0, Q, (m, n)); s = cbd(n); e = cbd(m); b = (A @ s + e) % Q
    dim = m + n + 1
    B = IntegerMatrix(dim, dim)
    for i in range(m): B[i, i] = Q
    for k in range(n):
        for i in range(m): B[m + k, i] = int(A[i, k])
        B[m + k, m + k] = 1
    for i in range(m): B[dim - 1, i] = int(b[i])
    B[dim - 1, dim - 1] = 1
    target = np.r_[e, -s, 1]
    t0 = time.perf_counter(); LLL.reduction(B)
    for beta in [10, 20, 30, 40, 50, 60]:
        for r in range(dim):
            row = np.array([B[r, j] for j in range(dim)])
            if np.array_equal(row, target) or np.array_equal(row, -target):
                return True, beta if beta > 10 else "LLL", time.perf_counter() - t0
        if time.perf_counter() - t0 > limit: break
        BKZReduction(B)(BKZ.Param(block_size=min(beta + 10, dim), max_loops=4, flags=BKZ.AUTO_ABORT))
    for r in range(dim):
        row = np.array([B[r, j] for j in range(dim)])
        if np.array_equal(row, target) or np.array_equal(row, -target):
            return True, beta + 10, time.perf_counter() - t0
    return False, None, time.perf_counter() - t0

print(f"{'n':>4} {'samples m':>9} {'lattice dim':>11} {'secret found':>13} {'block size':>11} {'time':>9}")
for n in [20, 30, 40, 50, 60, 70, 80]:
    m = n + 20
    ok, beta, dt = attack(n, m)
    print(f"{n:4d} {m:9d} {n+m+1:11d} {str(ok):>13} {str(beta):>11} {dt:8.1f}s", flush=True)
    if not ok or dt > 240: break
