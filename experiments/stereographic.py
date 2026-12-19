"""Stereographic ModulIsing: the projection from the presentation (slide 22), s = tan(phi/2) = tanh(psi/2),
used as the readout, and extended to d dimensions by reading d coefficients together.

1D (one coefficient): the meridian angle a maps to the line by s = tan(a/2). The four symbols on the critical
points (a = 45, 135, 225, 315 deg) land on
    s = +tan(pi/8) = +tanh(beta_c) = sqrt2 - 1     s = +cot(pi/8) = +coth(beta_c) = sqrt2 + 1
    s = -(sqrt2 + 1)                               s = -(sqrt2 - 1)
i.e. Kramers-Wannier dual pairs s <-> 1/s, and the decision boundaries are s = 0, +-1 (self-dual), infinity.
d dimensions: a block of d coefficients is a point of R^d (one stereographic axis per coefficient). Symbols use a
Gray labelling (neighbouring regions differ by one bit) and the block carries one parity bit over its 2d bits.
ModulIsing decodes each axis, and if the parity fails it moves the least reliable axis (the one closest to a
boundary s = 0, +-1, inf) across that boundary. Any single misread axis in a block is corrected.
Rate: (2d - 1) bits per d coefficients. Security still comes only from the LWE noise.
"""
import secrets
import numpy as np
import mercator_encoding as dm

GRAY = np.array([[0, 0], [0, 1], [1, 1], [1, 0]])          # quadrant 0..3 -> bits; neighbours differ in one bit

def stereo(w):
    a = 2 * np.pi * w / dm.Q
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.tan(a / 2)

def read(w):
    """Quadrant (0..3) from the stereographic coordinate, and the margin (degrees) to the nearest boundary."""
    s = stereo(w)
    quad = np.select([(s > 0) & (s < 1), s >= 1, s <= -1], [0, 1, 2], 3)
    a = np.degrees(2 * np.arctan(s)) % 360                  # back to the angle, only to measure reliability
    margin = 45 - np.abs((a % 90) - 45)
    toward = np.where((a % 90) < 45, -1, 1)                 # which neighbouring quadrant is closer
    return quad, margin, toward

def noise_pool(eta=8, trials=300):
    dm.ETA = eta; pub, priv = dm.keygen(); devs = []
    rng = np.random.default_rng(secrets.randbits(64))
    for _ in range(trials):
        A = dm.expand_A(pub["seed"], pub["B"].shape[0]); B = pub["B"]
        sym = rng.integers(0, 4, size=dm.ELL)
        r = dm.cbd((A.shape[0],), rng); e1 = dm.cbd((A.shape[0],), rng); e2 = dm.cbd((dm.ELL,), rng)
        u = (A.T @ r + e1) % dm.Q; v = (B.T @ r + e2 + dm.CENTERS[sym]) % dm.Q
        w = (v - priv["S"].T @ u) % dm.Q
        devs.append((w - dm.CENTERS[sym] + dm.Q // 2) % dm.Q - dm.Q // 2)   # the real decryption noise
    return np.concatenate(devs)

def run_blocks(dev, d, rng):
    nblk = len(dev) // d
    dev = dev[: nblk * d].reshape(nblk, d)                  # consecutive coefficients form a block
    bits = rng.integers(0, 2, size=(nblk, 2 * d))
    if d > 1:
        bits[:, -1] = bits[:, :-1].sum(1) % 2               # parity bit
    quads = np.zeros((nblk, d), dtype=int)
    for q in range(4):
        quads[(bits.reshape(nblk, d, 2) == GRAY[q]).all(-1)] = q
    w = (dm.CENTERS[quads] + dev) % dm.Q
    got, margin, toward = read(w)
    if d > 1:
        par = GRAY[got].reshape(nblk, 2 * d).sum(1) % 2
        bad = par == 1
        j = np.argmin(margin, axis=1)                       # least reliable axis
        rows = np.where(bad)[0]
        got[rows, j[rows]] = (got[rows, j[rows]] + toward[rows, j[rows]]) % 4
    out = GRAY[got].reshape(nblk, 2 * d)
    data = slice(0, 2 * d - 1) if d > 1 else slice(0, 2)
    ber = (out[:, data] != bits[:, data]).mean()
    bler = (out[:, data] != bits[:, data]).any(1).mean()
    return ber, bler, (2 * d - 1 if d > 1 else 2) / d

if __name__ == "__main__":
    print(f"critical symbols on the stereographic line: +-{np.sqrt(2)-1:.6f} = +-tanh(beta_c), "
          f"+-{np.sqrt(2)+1:.6f} = +-coth(beta_c); boundaries s = 0, +-1, inf")
    dev = noise_pool()
    rng = np.random.default_rng(3)
    print(f"real decryption noise, eta = 8: {dev.size} coefficients, angular std "
          f"{np.degrees(2*np.pi*dev/dm.Q).std():.1f} deg\n")
    print(f"{'d':>3} {'bits per coefficient':>21} {'bit error rate':>15} {'block error rate':>17}")
    for d in [1, 2, 4, 8, 16]:
        ber, bler, rate = run_blocks(dev, d, rng)
        print(f"{d:3d} {rate:21.3f} {ber:15.2e} {bler:17.2e}")
