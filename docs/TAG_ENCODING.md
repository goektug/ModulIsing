# From tagged bytes to the polynomials of Tag.lean

`lean/vcvio/MaxwellsDemon/Tag.lean` bounds forgeries for polynomials over GF(p), p = 2^61 − 1, under a key that is
uniform on GF(p). The code tags bytes, with keys read from the pre-shared file. This file checks that the code meets
the theorem's hypotheses. It does for the encoding, and nearly for the key: the key is not exactly uniform, which
costs a factor of at most 8 in the bound (section 3).

## 1. The code computes a polynomial

For data of n bytes, cut into L = ⌈n / 7⌉ blocks, each lane computes by Horner's rule (SPEC.md section 8)

    t = s + m_1·k^(L+1) + m_2·k^L + … + m_L·k^2 + n·k   (mod p),   m_j = (7-byte block j, little-endian) + 2^56.

So t = s + P(k), where P has the coefficients m_1, …, m_L, n, highest power first, and no constant term.
`tests/test_tags.py` checks the numpy code against a plain-Python reference on random and edge-case inputs, with
two planted bugs caught, and checks that the reference equals P evaluated directly.

## 2. The encoding meets the hypotheses

Tag.lean needs, for the genuine object's polynomial A and each try's polynomial B: B − A ≠ 0, (B − A) has no
constant term, and deg(B − A) ≤ d.

- **No constant term.** P(0) = 0 for every message, so (B − A)(0) = 0.
- **Coefficients below p.** A block is below 2^56 before its marker and below 2^57 after it; the length n is at most
  87,035 bytes. Both are below p, so different integers stay different numbers mod p.
- **Distinct objects give distinct polynomials.** If two messages have different lengths, their coefficients of k
  (the length n) differ. If they have the same length, they have the same L and some byte differs, so the block that
  holds it differs: 7 bytes read little-endian determine the block and back. Either way B − A ≠ 0.
- **Degree.** A non-empty message's first coefficient is at least 2^56, so deg P = L + 1 exactly (the empty message
  gives P = 0). Hence deg(B − A) ≤ L_max + 1 < L_max + 2, the d used in ε(L) = ((L + 2)/p)^3.
- **One genuine object per key.** A public key is tagged with chunk (j, 0), an envelope with chunk (j, 1), the
  public matrix A with its own chunk; each chunk tags one genuine object only (A3). An object can therefore never be
  replayed under another object's key, and no cross-type confusion needs ruling out.

The first four points are also checked in Lean for every message shorter than p, with p > 2^57
(lean/vcvio/MaxwellsDemon/Encoding.lean: `coeff_poly_zero`, `poly_injective`, `natDegree_poly_le`, `forge_hyps`); `encOf_hyps` makes them the hypotheses of the end-to-end theorem `final_tag`.

The tests check each point on 635 messages chosen to stress it: the empty message, block boundaries (6, 7, 8 and
14 bytes), all-zero and all-0xFF data, a trailing zero byte added or removed, and single-byte changes.

## 3. The key is not exactly uniform: the bound grows by at most 8

Each lane's evaluation point k and pad s is 8 key bytes masked to 61 bits, a value in 0 … 2^61 − 1 = 0 … p. The
value p acts as 0 (checked in the tests). So k ≡ 0 has probability 2/2^61 and every other value 1/2^61; s alike.
Tag.lean assumes k and s uniform on GF(p), so its bound does not apply as it stands.

**Corrected bound.** Fix what the attacker saw on one lane, the genuine tag τ = A(k) + s, and one try (B, t'), which
is a function of τ (as in `card_adaptive3_le`). With c(x) = 2 if x ≡ 0 and 1 otherwise, the try is accepted with
probability

    Σ over roots k of (B − A)(k) = t' − τ  of  c(k)·c(τ − A(k))   /   Σ over all k  of  c(k)·c(τ − A(k)).

The denominator is at least p. The equation has at most d roots. Each nonzero root contributes at most 2 and the root
k = 0, if it is one, at most 4, so the numerator is at most 2d + 2 (this simpler count is Raymond Chang's), also
when the genuine polynomial is zero. The try is accepted with probability at most 2(d + 1)/p ≤ 2(L + 2)/p per lane. The three lanes have independent keys, and τ on one lane says
nothing about another, so a try passes all three with probability at most 8·((L + 2)/p)^3 = 8·ε(L).

**What changes.** Every forgery figure is 3 bits weaker: 2^-142.2 per envelope try becomes 2^-139.2, the public
key's 2^-139.9 becomes 2^-136.9, and A's 2^-130.9 becomes 2^-127.9. The terms of ε_forge (PROOF.md section 4)
become C · 2^-122.2 + C · 2^-119.9 + Q_A · 2^-127.9. The factor 8 is a crude upper bound; it is not known to be
reached.

**Version 6.** When the pre-shared file is made, any 8-byte value whose 61 bits equal p is drawn again. That makes k
and s exactly uniform mod p, keeps the key size and the format, and removes the factor 8 (suggested by Raymond
Chang). Version 5 stays frozen, and its documents carry the corrected figures.
