"""An external magnetic field for the Ising automaton (prototype, 23 Dec 2026; exploratory, not a test).

In the Ising model a field h adds a bias towards "up" to every spin's local field. In a threshold automaton that
bias moves the threshold of the comparison that decides whether a cell ends up alive or dead.

In this rule that comparison is the Moore count g against B = 2 * 3^(d-1), and it appears twice with opposite
meaning:
  * a dead cell is born when crowded:            alive iff g > B
  * a live cell (with enough von Neumann neighbours) writes itself dead when crowded: stays alive iff g <= B
A field favouring "alive" therefore moves the two thresholds in opposite directions, by delta neighbour counts:
  * birth:    alive iff g > B - delta      (easier to be born)
  * survival: alive iff g <= B + delta     (harder to be crowded out)
delta may differ per cell (a random field); delta = 0 everywhere is the original rule exactly (check()).

The threshold q is not a field: in this rule the comparison of g with q decides only WHERE a live cell writes a 1
(right, left or onto itself), never whether it writes a 1 or a 0. Shifting q per cell (experiments/ea_field.py,
10 Dec) scrambled write directions; it biased nothing towards alive or dead.

Counts are integers, so a uniform field acts in whole steps of delta. A fractional mean field h is a quenched
random field: delta_i = floor(h) or floor(h) + 1 per cell, with mean h, drawn once and published with the target.

Escalation code (experiments/escalation/ea_core.py) and the frozen Test 14 are untouched: these are copies with one change.
Run: python3 ea_field2.py check | density
"""
import itertools, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "escalation")); sys.path.insert(0, HERE)
import ea_core as K
from ea_core import at_least_k, _add, _ge, _eq


def _deltas(delta, n):
    return list(delta) if isinstance(delta, (list, tuple)) else [int(delta)] * n


def field_drive_step(cnf, c, nc, d, L, q, planes=((0, 1),), H=None, delta=0):
    """ea_core.drive_step with a field: per-cell birth and survival thresholds B - delta_i and B + delta_i."""
    nc = list(nc); n3 = 3 ** d; B = 2 * 3 ** (d - 1); T = 3 ** (d - 2); H = d if H is None else H
    offs = [o for o in itertools.product((-1, 0, 1), repeat=d) if any(o)]
    gts = [g for g in range(n3) if g / n3 > q]; eqs = [g for g in range(n3) if g / n3 == q]
    G1 = min(gts) if gts else n3
    dims = list(L) if isinstance(L, (tuple, list)) else [L] * d
    dl = _deltas(delta, math.prod(dims))
    def idx(co):
        i = 0
        for v, n in zip(co, dims): i = i * n + (v % n)
        return i
    def le(nb, k):                       # literal: at most k of nb alive (k clamped to the possible range)
        if k < 0: return False
        if k >= len(nb): return True
        neg = [cnf.neg(a) for a in nb]
        return at_least_k(cnf, neg, [len(nb) - k])[len(nb) - k]
    for co in itertools.product(*[range(n) for n in dims]):
        i = idx(co); live = c[i]; dead = cnf.neg(live)
        nb = [c[idx([a + b for a, b in zip(co, o)])] for o in offs]
        nc[i] = cnf.ITE(dead, cnf.neg(le(nb, B - dl[i])), nc[i])          # born iff g > B - delta
        if live is False:
            continue
        stay = le(nb, B + dl[i])                                           # stays alive iff g <= B + delta
        vn = [c[idx([a + (1 if j == ax else 0) * s for j, a in enumerate(co)])] for ax in range(d) for s in (1, -1)]
        h_ok = at_least_k(cnf, vn, [H])[H]
        gr = at_least_k(cnf, nb, sorted({G1, G1 + 1} | ({eqs[0], eqs[0] + 1} if eqs else set())))
        gr_gt = gr[G1]
        gr_eq = cnf.AND(gr[eqs[0]], cnf.neg(gr[eqs[0] + 1])) if eqs else False
        gr_lt = cnf.AND(cnf.neg(gr_gt), cnf.neg(gr_eq))
        for X, Y in planes:
            face = lambda ax, s: [c[idx([a + b for a, b in zip(co, o)])] for o in itertools.product((-1, 0, 1), repeat=d) if o[ax] == s]
            cnt = {}
            for name, ax, s in (("m", Y, 1), ("n", Y, -1), ("k", X, 1), ("l", X, -1)):
                r = at_least_k(cnf, face(ax, s), [T, T + 1]); cnt[name] = (cnf.AND(r[T], cnf.neg(r[T + 1])), cnf.neg(r[T + 1]))
            m_eq, m_le = cnt["m"]; n_eq, n_le = cnt["n"]; k_eq = cnt["k"][0]; l_eq = cnt["l"][0]
            condk = cnf.AND(k_eq, cnf.OR(m_le, n_le)); condl = cnf.AND(l_eq, cnf.OR(cnf.neg(m_le), cnf.neg(n_le)))
            def sh(dx, dy):
                cc = list(co); cc[X] += dx; cc[Y] += dy; return idx(cc)
            for z in (-1, 0, 1):
                for tgt, cond, val in ((sh(0, 1), m_eq, True), (sh(0, -1), n_eq, True), (sh(1, z), condk, True),
                                       (sh(-1, z), condl, False), (i, h_ok, stay), (sh(1, 0), gr_gt, True),
                                       (sh(-1, 0), gr_lt, True), (i, gr_eq, True)):
                    nc[tgt] = cnf.ITE(cnf.AND(live, cond), val, nc[tgt])
    return nc


def field_compact_step(cnf, c, nc, d, L, q, planes=((0, 1),), H=None, delta=0):
    """ea_core.compact_step (the attacker's SAT encoding) with the same field."""
    nc = list(nc); n3 = 3 ** d; B = 2 * 3 ** (d - 1); T = 3 ** (d - 2); H = d if H is None else H
    dims = list(L) if isinstance(L, (tuple, list)) else [L] * d
    dl = _deltas(delta, math.prod(dims))
    gts = [g for g in range(n3) if g / n3 > q]; eqs = [g for g in range(n3) if g / n3 == q]
    G1 = min(gts) if gts else n3
    def idx(co):
        i = 0
        for v, n in zip(co, dims): i = i * n + (v % n)
        return i
    cells = list(itertools.product(*[range(n) for n in dims]))
    def shift_sum(A, ax):
        out = [None] * len(A)
        for co in cells:
            m = list(co); m[ax] -= 1; p = list(co); p[ax] += 1
            out[idx(co)] = _add(cnf, _add(cnf, A[idx(m)], A[idx(co)]), A[idx(p)])
        return out
    base = [[a] for a in c]
    face_axes = sorted({a for pl in planes for a in pl})
    partial = {}
    for ax in face_axes:
        A = base
        for other in range(d):
            if other != ax: A = shift_sum(A, other)
        partial[ax] = A
    box = shift_sum(partial[face_axes[0]], face_axes[0])
    for co in cells:
        i = idx(co); live = c[i]; dead = cnf.neg(live); bx = box[i]
        g_ge = lambda k: cnf.ITE(live, _ge(cnf, bx, k + 1), _ge(cnf, bx, k))      # g = box - centre
        nc[i] = cnf.ITE(dead, g_ge(B - dl[i] + 1), nc[i])                          # born iff g > B - delta
        if live is False:
            continue
        stay = cnf.neg(g_ge(B + dl[i] + 1))                                         # stays iff g <= B + delta
        vn = [c[idx([a + (1 if j == ax else 0) * s for j, a in enumerate(co)])] for ax in range(d) for s in (1, -1)]
        h_ok = at_least_k(cnf, vn, [H])[H]
        gr_gt = g_ge(G1)
        gr_eq = cnf.AND(g_ge(eqs[0]), cnf.neg(g_ge(eqs[0] + 1))) if eqs else False
        gr_lt = cnf.AND(cnf.neg(gr_gt), cnf.neg(gr_eq))
        for X, Y in planes:
            def face(ax, s):
                p = list(co); p[ax] += s; return partial[ax][idx(p)]
            cnt = {}
            for name, ax, s in (("m", Y, 1), ("n", Y, -1), ("k", X, 1), ("l", X, -1)):
                f = face(ax, s); cnt[name] = (_eq(cnf, f, T), cnf.neg(_ge(cnf, f, T + 1)))
            m_eq, m_le = cnt["m"]; n_eq, n_le = cnt["n"]; k_eq = cnt["k"][0]; l_eq = cnt["l"][0]
            condk = cnf.AND(k_eq, cnf.OR(m_le, n_le)); condl = cnf.AND(l_eq, cnf.OR(cnf.neg(m_le), cnf.neg(n_le)))
            def sh(dx, dy):
                cc = list(co); cc[X] += dx; cc[Y] += dy; return idx(cc)
            for z in (-1, 0, 1):
                for tgt, cond, val in ((sh(0, 1), m_eq, True), (sh(0, -1), n_eq, True), (sh(1, z), condk, True),
                                       (sh(-1, z), condl, False), (i, h_ok, stay), (sh(1, 0), gr_gt, True),
                                       (sh(-1, 0), gr_lt, True), (i, gr_eq, True)):
                    nc[tgt] = cnf.ITE(cnf.AND(live, cond), val, nc[tgt])
    return nc


def random_field(h, n, bits):
    """Quenched field with mean h: delta_i = floor(h) + (one bit with probability frac(h)), from public random bits."""
    base = math.floor(h); frac = h - base
    return [base + (1 if b < frac else 0) for b in bits]


def check(trials=20):
    """delta = 0 is the original rule; the field encoding inverts the field forward step."""
    import random
    from pysat.solvers import Solver
    rnd = random.SystemRandom()
    for d, L, q, pl in ((3, (4, 4, 4), 6 / 27, ((0, 1),)), (4, (3, 3, 3, 3), 4 / 27, ((0, 1), (2, 3)))):
        n = math.prod(L); p = (1 + math.sqrt(1 - 4 * q)) / 2
        for _ in range(trials):
            s = [rnd.random() < p for _ in range(n)]
            a = K.drive_step(K.CNF(), s, [False] * n, d, L, q, pl)
            b = field_drive_step(K.CNF(), s, [False] * n, d, L, q, pl, delta=0)
            assert a == b, "delta = 0 differs from the original forward step"
        for delta in (1, -1, [rnd.choice((-1, 0, 1)) for _ in range(n)]):
            s = [rnd.random() < p for _ in range(n)]
            t = field_drive_step(K.CNF(), s, [False] * n, d, L, q, pl, delta=delta)
            cnf = K.CNF(); v = [cnf.var() for _ in range(n)]
            out = field_compact_step(cnf, v, [False] * n, d, L, q, pl, delta=delta)
            sol = Solver(name="cadical153")
            for cl in cnf.clauses: sol.add_clause(cl)
            for lit, want in zip(out, t):
                if isinstance(lit, bool):
                    assert lit == want, "constant output contradicts the target"
                else:
                    sol.add_clause([lit if want else -lit])
            assert sol.solve(assumptions=[x if b else -x for x, b in zip(v, s)]), "planted start rejected"
            assert sol.solve(), "no predecessor found"
            pos = set(x for x in sol.get_model() if x > 0)
            pre = [x in pos for x in v]
            assert field_drive_step(K.CNF(), pre, [False] * n, d, L, q, pl, delta=delta) == t, "found predecessor fails"
            sol.delete()
        print(f"check passed, d = {d}: delta = 0 equals the original rule; field encoding inverts the field step")


def density(steps=6, trials=6):
    """What the field does: density after a few steps for uniform delta, against a shift of q (the old 'field')."""
    import random
    rnd = random.SystemRandom()
    d, L, q, pl = 3, (6, 6, 6), 6 / 27, ((0, 1),)
    n = math.prod(L); p = (1 + math.sqrt(1 - 4 * q)) / 2
    def run(delta=0, qq=q):
        out = []
        for _ in range(trials):
            s = [rnd.random() < p for _ in range(n)]
            for _ in range(steps):
                s = field_drive_step(K.CNF(), s, [False] * n, d, L, qq, pl, delta=delta)
            out.append(sum(s) / n)
        return sum(out) / len(out)
    print(f"3D 6^3, start density {p:.3f}, {steps} steps, mean of {trials}:")
    for dl in (-3, -2, -1, 0, 1, 2, 3):
        print(f"  field delta = {dl:+d}: density {run(delta=dl):.3f}")
    for k in (-2, -1, 1, 2):
        print(f"  q shift {k:+d}/27 (old 'field'): density {run(qq=q + k / 27):.3f}")


if __name__ == "__main__":
    {"check": check, "density": density}[sys.argv[1] if len(sys.argv) > 1 else "check"]()
