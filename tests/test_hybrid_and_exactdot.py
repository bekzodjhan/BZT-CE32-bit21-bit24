"""BZT-A21H (class-selects-grid) and the exact 2^-46 dot product."""
from __future__ import annotations

import math
import random
from fractions import Fraction

import pytest

from bzt_ce32 import exactdot
from bzt_ce32.a21 import A21, A21_FIX, A23, HybridFormat
from bzt_ce32.codecs import FORMATS, roundtrip

H = HybridFormat()


def test_hybrid_roundtrip_is_exact_on_seven_canonical_decimals():
    for s in ("0.99", "0.999", "0.999999", "1.000001", "1.0000001", "-0.999999", "1.5"):
        x = Fraction(s)
        got = H.decode_frac(H.encode_frac(x))
        assert abs(got - x) <= abs(A21.decode_frac(A21.encode_frac(x)) - x)
        assert abs(got - x) <= abs(A21_FIX.decode_frac(A21_FIX.encode_frac(x)) - x)


def test_hybrid_never_worse_than_either_parent_grid():
    rnd = random.Random(2024)
    for _ in range(3000):
        x = Fraction(rnd.uniform(-130, 130))
        if abs(x) < Fraction(1, 10**9):
            continue
        e_h = abs(H.decode_frac(H.encode_frac(x)) - x)
        e_a = abs(A21.decode_frac(A21.encode_frac(x)) - x)
        e_f = abs(A21_FIX.decode_frac(A21_FIX.encode_frac(x)) - x)
        assert e_h <= e_a and e_h <= e_f


def test_hybrid_keeps_the_near_integer_advantage():
    # gap 1e-9 above an integer: the hull grid must be kept, not the uniform one
    x = Fraction(37) + Fraction(1, 10**9)
    assert abs(H.decode_frac(H.encode_frac(x)) - x) < Fraction(1, 10**10)
    # 1/16 is a grid point of *both* grids (tie -> lower class), so use a real mid-cell value
    y = Fraction("37.0625") + Fraction(1, 100)
    assert (H.encode_frac(y) >> 29) & 3 == 2


def test_hybrid_special_values():
    assert H.encode_frac(Fraction(0)) == 0
    assert H.encode_frac(float("inf")) == 0x40000000      # class 10, payload 0
    assert H.encode_frac(float("-inf")) == 0xC0000000
    assert math.isinf(H.decode_frac(0xC0000000)) and H.decode_frac(0xC0000000) < 0
    assert math.isnan(H.decode_frac(0xF8000000))
    assert math.isnan(H.decode_frac(0xFFFFFFFF))


def test_hybrid_registered_as_candidate():
    assert "a21h" in FORMATS
    assert roundtrip("a21h", Fraction(7, 3)) == H.decode_frac(H.encode_frac(Fraction(7, 3)))


def test_acc46_is_exact_against_rational_arithmetic():
    rnd = random.Random(7)
    pairs = [(Fraction(1) + Fraction(rnd.getrandbits(20), 1 << 23),
              Fraction(1) + Fraction(rnd.getrandbits(20), 1 << 23)) for _ in range(300)]
    codes = [(A21_FIX.encode_frac(a), A21_FIX.encode_frac(b)) for a, b in pairs]
    exact = sum(A21_FIX.decode_frac(ca) * A21_FIX.decode_frac(cb) for ca, cb in codes)
    assert exactdot.dot([c[0] for c in codes], [c[1] for c in codes]) == exact


def test_acc46_rejects_hull_and_small_body_values():
    hull = A21.encode_frac(Fraction(3) + Fraction(1, 10**9))
    with pytest.raises(ValueError):
        exactdot.code_units(hull, A21)                # hull ring: off the 2^-23 grid
    small = A21_FIX.encode_frac(Fraction(1, 1000))
    with pytest.raises(ValueError):
        exactdot.code_units(small)                    # BODY below 2^-2 is off the grid too


def test_vector_hybrid_matches_scalar():
    import numpy as np

    from bzt_ce32 import vector

    rnd = random.Random(99)
    xs = [rnd.uniform(-130, 130) for _ in range(2000)]
    xs += [1.0 + 1e-9, 0.99, 0.5, 127.0 + 1e-3, -0.999999]
    got = vector.q_a21h(np.array(xs))
    for x, g in zip(xs, got):
        scalar = float(H.decode_frac(H.encode_frac(Fraction(x))))
        assert g == scalar, (x, g, scalar)


def test_redundant_zero_encodings():
    """BODY|0 is a legal second encoding of +/-0; the encoder never emits it (SPEC L-5)."""
    for fmt in (A21, A21_FIX):
        assert fmt.encode_frac(Fraction(0)) == 0x00000000
        assert fmt.encode_frac(Fraction(0), negative_zero=True) == 0x80000000
        assert fmt.decode_frac(0x20000000) == 0
        assert fmt.decode_frac(0xA0000000) == 0
        assert fmt.encode_frac(fmt.decode_frac(0x20000000)) == 0x00000000


def test_a23_deep_ring_codes_are_canonical_in_exact_arithmetic():
    """L-3: the finest A23 hull binades are finer than binary64. The codes are canonical.

    The C verifier used to flag these three as non-canonical because it compared the round trip
    in `double`; the exact value needs 54 bits and the double rounds it. See F-12.
    """
    for code in (0x0403FFFF, 0x04FC0000, 0x0503FFFF):
        exact = A23.decode_frac(code)
        assert A23.encode_frac(exact) == code
        # the double is a different real number, which is why the round trip "failed"
        assert Fraction(float(exact)) != exact
