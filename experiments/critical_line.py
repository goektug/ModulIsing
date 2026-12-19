"""Mercator ModulIsing on the anisotropic critical line  sinh(2K) sinh(2L) = 1.

Symbols sit at latitude theta = gd(2K) in each quadrant of the meridian circle (front/back, north/south).
Their distance to the equator is gd(2K); their distance to the pole is 90 deg - gd(2K) = gd(2L), because
on the critical line gd(2K) + gd(2L) = 90 deg. So every point (K, L) of the critical line is a valid symbol
placement: the two decoding margins are exactly the two Gudermannian angles of the couplings.
Isotropic K = L = beta_c gives equal margins (45 deg each).

Experiment: sweep K along the critical line, and measure ModulIsing's symbol error rate with the lattice noise
turned up (eta = 8) so that errors become visible. Security still comes only from the LWE noise.
"""
import secrets, time
import numpy as np
import mercator_encoding as dm

BC = np.log(1 + np.sqrt(2)) / 2
gd = lambda u: np.arctan(np.sinh(u))

def partner(K):                                   # L on the critical line
    return 0.5 * np.arcsinh(1 / np.sinh(2 * K))

def centers_for(K):
    th = np.degrees(gd(2 * K))
    ang = np.array([th, 180 - th, 180 + th, 360 - th])          # symbols 0..3, same quadrant order as before
    return np.round(dm.Q * ang / 360).astype(np.int64) % dm.Q

def run(K, eta, trials, pub, priv):
    dm.ETA = eta
    dm.CENTERS = centers_for(K)
    errs = total = 0
    rng = np.random.default_rng(secrets.randbits(64))
    for _ in range(trials):
        A = dm.expand_A(pub["seed"], pub["B"].shape[0]); B = pub["B"]
        sym = rng.integers(0, 4, size=dm.ELL)
        r = dm.cbd((A.shape[0],), rng); e1 = dm.cbd((A.shape[0],), rng); e2 = dm.cbd((dm.ELL,), rng)
        u = (A.T @ r + e1) % dm.Q; v = (B.T @ r + e2 + dm.CENTERS[sym]) % dm.Q
        _, _, got = dm.receiver_open(priv, (u, v))
        errs += (got != sym).sum(); total += sym.size
    return errs / total

if __name__ == "__main__":
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    Ks = [0.12, 0.18, 0.25, 0.32, 0.38, BC, 0.50, 0.58, 0.70, 0.85, 1.05]
    print(f"{'K':>7} {'L':>7} {'sinh2K*sinh2L':>14} {'gd(2K)':>8} {'gd(2L)':>8} {'sum':>6} "
          f"{'errors, eta=2':>14} {'errors, eta=8':>14}")
    rows = []
    for eta in (2, 8):
        dm.ETA = eta
        pub, priv = dm.keygen()
        for i, K in enumerate(Ks):
            rate = run(K, eta, 60 if eta == 8 else 30, pub, priv)
            if eta == 2: rows.append([K, rate, None])
            else: rows[i][2] = rate
    for K, r2, r8 in rows:
        L = partner(K); a, b = np.degrees(gd(2 * K)), np.degrees(gd(2 * L))
        print(f"{K:7.4f} {L:7.4f} {np.sinh(2*K)*np.sinh(2*L):14.10f} {a:7.2f}° {b:7.2f}° {a+b:5.1f}° "
              f"{r2:14.2e} {r8:14.2e}")
    th = [np.degrees(gd(2 * K)) for K, _, _ in rows]
    fig, ax = plt.subplots(figsize=(7.5, 4.6), dpi=150)
    ax.semilogy(th, [max(r8, 1e-5) for _, _, r8 in rows], color="#257de0", lw=2, marker="o", ms=5, label="symbol error rate (noise eta = 8)")
    ax.axvline(45, color="#555555", ls="--", lw=1); ax.text(45.8, 0.3, "K = L = β_c\n(isotropic)", fontsize=8, color="#333333")
    sec = ax.secondary_xaxis("top", functions=(lambda t: 90 - t, lambda t: 90 - t)); sec.set_xlabel("gd(2L)  (degrees, margin to the pole)")
    ax.set_xlabel("gd(2K)  (degrees, margin to the equator)"); ax.set_ylabel("ModulIsing's symbol error rate")
    ax.set_title("Symbol placement along sinh(2K)·sinh(2L) = 1", fontsize=10)
    ax.grid(color="#eeeeee"); ax.spines[["top", "right"]].set_visible(False); ax.legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig("modulising_critical.png")
