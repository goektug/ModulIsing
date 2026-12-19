import sys, numpy as np
sys.path.insert(0, "/home/claude/repo/modulising/experiments")
from ea_inversion import random_lattice, forward, invert
r = int(sys.argv[1]); p = 0.5 + 1 / (2 * np.sqrt(2)); rng = np.random.default_rng(4100 + r)
c0 = random_lattice(2, 100, p, rng); tgt = forward(2, c0, 2, p)
st, dt, pre, nv, ncl = invert(2, tgt, 2, p, 600)
ok = pre is not None and forward(2, pre, 2, p) == tgt
print(f"100,10000,{r},{st},{dt:.0f},{int(ok)}", flush=True)
