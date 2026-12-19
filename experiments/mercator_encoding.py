"""Mercator ModulIsing: a lattice (LWE) key exchange whose messages live on the Ising-Mercator globe.

Each ciphertext coefficient w in Z_q is a point on a meridian circle, angle a = 2*pi*w/q.
The four message symbols (2 bits) sit on the four Ising critical points of the globe:
    latitude +45 deg  (Mercator height +2*beta_c, ferromagnetic)      front side  (a =  45)  -> symbol 0
    latitude +45 deg                                                   back side   (a = 135)  -> symbol 1
    latitude -45 deg  (Mercator height -2*beta_c, antiferromagnetic)  back side   (a = 225)  -> symbol 2
    latitude -45 deg                                                   front side  (a = 315)  -> symbol 3
ModulIsing removes the lattice noise with its private key S, projects the point with the inverse Gudermannian
(Mercator: y = gd^-1(latitude)), and reads the symbol: the sign of y (which critical parallel) and the side.
Decision boundaries are the equator (y = 0, infinite temperature) and the poles (y = +-inf, zero temperature):
each symbol owns the infinite Mercator strip between them, centred on its critical parallel.
Without S, the same projection of the ciphertext is spread over the whole globe.

Security comes only from LWE (the problem behind ML-KEM); the Mercator map is the encoding and decoding geometry.
Toy code: not reviewed, parameters not security-estimated. Real use -> ML-KEM (FIPS 203).
"""
import hashlib, secrets, time
import numpy as np

Q, N_DIM, ELL, ETA = 3329, 512, 128, 2              # 128 coefficients x 2 bits = 256-bit key
BC2 = np.log(1 + np.sqrt(2))                        # 2*beta_c = gd^-1(pi/4)
TAG = b"tan(pi/8)=sqrt2-1"
CENTERS = np.round(Q * np.array([1, 3, 5, 7]) / 8).astype(np.int64)   # 45, 135, 225, 315 degrees

def H(*parts):
    h = hashlib.blake2b(TAG, digest_size=32)
    for p in parts: h.update(p)
    return h.digest()

def expand_A(seed, n):
    rng = np.random.Generator(np.random.PCG64(int.from_bytes(hashlib.sha256(seed).digest(), "big")))
    return rng.integers(0, Q, size=(n, n), dtype=np.int64)

def cbd(shape, rng):
    a = rng.integers(0, 2, size=shape + (ETA,)).sum(-1); b = rng.integers(0, 2, size=shape + (ETA,)).sum(-1)
    return (a - b).astype(np.int64)

def keygen(n=N_DIM):
    rng = np.random.default_rng(secrets.randbits(128))
    seed = secrets.token_bytes(32); A = expand_A(seed, n)
    S = cbd((n, ELL), rng); E = cbd((n, ELL), rng)
    return {"seed": seed, "B": (A @ S + E) % Q}, {"S": S}

def seal(public):
    rng = np.random.default_rng(secrets.randbits(128))
    A = expand_A(public["seed"], public["B"].shape[0]); B = public["B"]
    sym = rng.integers(0, 4, size=ELL)                                  # 2 bits per coefficient
    r = cbd((A.shape[0],), rng); e1 = cbd((A.shape[0],), rng); e2 = cbd((ELL,), rng)
    u = (A.T @ r + e1) % Q
    v = (B.T @ r + e2 + CENTERS[sym]) % Q
    return (u, v), H(sym.astype(np.uint8).tobytes())

def mercator(w):
    """Z_q point -> (Mercator height y, side): latitude from the meridian angle, then y = gd^-1(latitude)."""
    a = 2 * np.pi * w / Q
    lat = np.arcsin(np.sin(a))
    with np.errstate(divide="ignore", invalid="ignore"):
        y = np.arcsinh(np.tan(lat))                                     # inverse Gudermannian
    side = np.where(np.cos(a) >= 0, 0, 1)                               # 0 front, 1 back
    return y, side

def read_symbol(y, side):
    north = y > 0
    return np.where(north, np.where(side == 0, 0, 1), np.where(side == 1, 2, 3))

def receiver_open(private, ct):
    u, v = ct
    w = (v - private["S"].T @ u) % Q                                    # ModulIsing strips the noise
    y, side = mercator(w)
    sym = read_symbol(y, side)
    return H(sym.astype(np.uint8).tobytes()), w, sym

if __name__ == "__main__":
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    pub, priv = keygen()
    print(f"2*beta_c = gd^-1(45 deg) = {BC2:.6f};  symbol centres in Z_q: {CENTERS.tolist()} of q = {Q}")
    fails, ws, syms, t = 0, [], [], time.perf_counter()
    for _ in range(300):
        ct, k_sender = seal(pub)
        k_receiver, w, sym = receiver_open(priv, ct)
        fails += k_sender != k_receiver
        ws.append(w); syms.append(sym)
    dt = (time.perf_counter() - t) / 300
    ws = np.concatenate(ws); syms = np.concatenate(syms)
    y, side = mercator(ws)
    dev = (ws - CENTERS[syms] + Q // 2) % Q - Q // 2
    print(f"300 key exchanges, {dt*1e3:.1f} ms each, mismatches: {fails}")
    print(f"ModulIsing's points: angular noise std {np.degrees(2*np.pi*dev/Q).std():.2f} deg, "
          f"max {np.degrees(2*np.pi*np.abs(dev)/Q).max():.2f} deg, margin to equator/pole 45 deg")
    for s in range(4):
        print(f"  symbol {s}: median Mercator height {np.median(y[syms == s]):+.4f}")

    # attacker's view: the ciphertext coefficient v itself, projected the same way
    ct, _ = seal(pub); va = []
    for _ in range(300): va.append(seal(pub)[0][1])
    ya, sa = mercator(np.concatenate(va))

    cols = ["#257de0", "#f47230", "#00b894", "#f2a600"]
    names = ["0: +45 deg front", "1: +45 deg back", "2: -45 deg back", "3: -45 deg front"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 6), dpi=150, sharey=True)
    rng = np.random.default_rng(1)
    for s in range(4):
        m = syms == s
        a1.scatter(side[m] * 180 + rng.normal(0, 18, m.sum()), np.clip(y[m], -4, 4), s=3, color=cols[s], label=names[s], alpha=0.6)
    a2.scatter(sa * 180 + rng.normal(0, 18, sa.size), np.clip(ya, -4, 4), s=3, color="#888888", alpha=0.35, label="ciphertext without S")
    for a in (a1, a2):
        for yy, lab in [(BC2, "+2β_c  (45° N, critical)"), (-BC2, "−2β_c  (45° S, critical)"), (0, "equator: infinite temperature")]:
            a.axhline(yy, color="#555555", lw=0.8, ls="--" if yy else "-")
            a.text(265, yy + 0.06, lab, fontsize=7, color="#333333", ha="right")
        a.set_xticks([0, 180]); a.set_xticklabels(["front side", "back side"]); a.set_xlim(-90, 270)
        a.spines[["top", "right"]].set_visible(False); a.grid(axis="y", color="#eeeeee")
        a.legend(fontsize=7, frameon=False, loc="lower left", markerscale=3)
    a1.set_ylabel("Mercator height y = gd⁻¹(latitude)   (clipped at ±4 ≈ ±88°; poles at ±∞)")
    a1.set_title("ModulIsing (private key S): four clusters on the critical parallels", fontsize=10)
    a2.set_title("Attacker (public key only): spread over the whole globe", fontsize=10)
    fig.suptitle("Mercator ModulIsing: 2-bit symbols on the Ising critical points of the globe", fontsize=12)
    fig.tight_layout(); fig.savefig("modulising_mercator.png")
