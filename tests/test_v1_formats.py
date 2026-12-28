"""v1 tests: the approved configuration (A21H N=7 primary, A21H N=9 alternative, P24 oracle).

Each test names the claim it pins. The v1 numbers live in results/ce32_v1/; these tests are the
part that must never regress.
"""
from __future__ import annotations

import struct
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from bzt_ce32.a21 import A21, A21_FIX, A21_N9, A21_FIX_N9, A21H, A21H_N9
from bzt_ce32.v1 import ALTERNATIVE, FORMATS, ORACLE, PRIMARY

RING, BODY, INF, NAN = 0, 1, 2, 3


# --------------------------------------------------------------------------- registry
def test_v1_registry_is_the_approved_configuration():
    assert PRIMARY == "a21h"
    assert ALTERNATIVE == "a21h_n9"
    assert ORACLE == "p24_oracle"
    for name in (PRIMARY, ALTERNATIVE, "a21", "a21_fix", ORACLE, "posit32_es2", "q16.16"):
        assert name in FORMATS
    assert FORMATS[ORACLE].kind == "oracle"
    assert FORMATS[PRIMARY].fmt.zone == 128
    assert FORMATS[ALTERNATIVE].fmt.zone == 512


# --------------------------------------------------------------------------- N=9 geometry
def test_n9_split_matches_the_bit_budget():
    """E=10, M=19, N=9, F=20: payload 2^29 split as E+M and N+F."""
    assert (A21_N9.E, A21_N9.M, A21_N9.N, A21_N9.F) == (10, 19, 9, 20)
    assert A21_N9.E + A21_N9.M == 29
    assert A21_N9.N + A21_N9.F == 29
    assert A21_N9.zone == 512 and A21_N9.bias == 511 and A21_N9.e_max == 1023


def test_n9_keeps_values_that_n7_loses_to_body():
    """511.999 is inside the N=9 ring (fine) and outside the N=7 zone (BODY, coarse)."""
    x = Fraction(511) + Fraction(999, 1000)
    e7 = abs(A21H.decode_frac(A21H.encode_frac(x)) - x)
    e9 = abs(A21H_N9.decode_frac(A21H_N9.encode_frac(x)) - x)
    assert e9 < e7 / 1000
    assert e9 <= Fraction(1, 2 ** 21)          # uniform floor of the N=9 grid


def test_n9_trades_accuracy_for_range_near_integers():
    """Inside [1,128) the N=7 format is finer, because it spends 2 more ring bits."""
    x = Fraction(80) + Fraction(42118549346924, 10 ** 15)
    e7 = abs(A21H.decode_frac(A21H.encode_frac(x)) - x)
    e9 = abs(A21H_N9.decode_frac(A21H_N9.encode_frac(x)) - x)
    assert e7 < e9


# --------------------------------------------------------------------------- bounds
def test_midpoint_error_equals_the_uniform_floor():
    """The worst case of a uniform grid is the midpoint; it must sit at the stated floor."""
    from benchmarks.v1_inputs import midpoint_values

    for fmt, floor in ((A21H, Fraction(1, 2 ** 23)), (A21H_N9, Fraction(1, 2 ** 21))):
        worst = Fraction(0)
        for x in midpoint_values(80, fmt):
            worst = max(worst, abs(fmt.decode_frac(fmt.encode_frac(x)) - x))
        assert worst <= floor


def test_hybrid_is_never_worse_than_either_parent():
    """A21H picks the better of the two grids, so its exact error is the pointwise minimum."""
    import random

    rng = random.Random(99)
    for hybrid, hull, fix in ((A21H, A21, A21_FIX), (A21H_N9, A21_N9, A21_FIX_N9)):
        for _ in range(300):
            whole = rng.randrange(1, hybrid.zone)
            d = rng.choice([Fraction(0), Fraction(1, 10 ** 7), Fraction(1, 1000),
                            Fraction(3, 10), Fraction(1, 2), Fraction(999, 1000)])
            x = whole + d
            eh = abs(hybrid.decode_frac(hybrid.encode_frac(x)) - x)
            e1 = abs(hull.decode_frac(hull.encode_frac(x)) - x)
            e2 = abs(fix.decode_frac(fix.encode_frac(x)) - x)
            assert eh <= min(e1, e2)


# --------------------------------------------------------------------------- RING R1-R5
def test_ring_code_stores_the_integer_part():
    """R3/R5: for a ring code the integer part is in the code, not inferred from a binade."""
    import random

    rng = random.Random(7)
    for fmt in (A21H, A21H_N9):
        for _ in range(500):
            code = rng.getrandbits(32) & 0x7FFFFFFF
            if (code >> 29) & 3:
                continue
            n = (code & ((1 << 29) - 1)) >> fmt.F
            v = fmt.decode_frac(code)
            if n == 0 or isinstance(v, float):
                continue
            assert int(v) == n                        # floor of the decoded value is n
            assert v - n < 1
            # and the canonical encoding of that exact value round-trips to the same code
            assert fmt.encode_frac(v) == code


def test_ring_decode_needs_no_context():
    """R1: decode is a function of the 32 bits only (two calls agree bit for bit)."""
    for fmt in (A21H, A21H_N9):
        for code in (0x141C5909, 0x00000001, 0x1FFFFFFF, 0x20000000, 0x40000000, 0x7FFFFFFF):
            a = fmt.decode_f64(code)
            b = fmt.decode_f64(code)
            assert struct.pack("<d", a) == struct.pack("<d", b)


# --------------------------------------------------------------------------- special values
def test_underflow_goes_to_signed_zero_not_infinity():
    """F-13 regression: an underflowing input used to encode as +inf in the hybrid."""
    # 2^-600 is below the smallest subnormal of both configurations (2^-147 and 2^-529)
    for fmt in (A21H, A21H_N9):
        for x, sign_code in ((Fraction(1, 2 ** 600), 0x00000000),
                             (-Fraction(1, 2 ** 600), 0x80000000)):
            assert fmt.encode_frac(x) == sign_code
            assert fmt.decode_f64(sign_code) == 0.0
    # the N=9 exponent field reaches far below the N=7 one
    assert A21H.encode_frac(Fraction(1, 2 ** 400)) == 0x00000000
    assert A21H_N9.encode_frac(Fraction(1, 2 ** 400)) != 0x00000000


def test_overflow_goes_to_signed_infinity():
    assert A21H.encode_frac(Fraction(2) ** 128) == 0x40000000
    assert A21H.encode_frac(-Fraction(2) ** 128) == 0xC0000000
    assert A21H.decode_f64(0x40000000) == float("inf")
    assert A21H.decode_f64(0xC0000000) == float("-inf")
    # the N=9 configuration has the wider exponent field, so this value is still finite there
    assert A21H_N9.decode_f64(A21H_N9.encode_frac(Fraction(2) ** 128)) == float(2 ** 128)


def test_signed_zero_is_preserved_end_to_end():
    """F-14 regression: the exact-rational API cannot carry -0, the float API must."""
    for fmt in (A21H, A21H_N9, A21, A21_FIX):
        assert fmt.decode_f64(0x80000000) == 0.0
        assert struct.pack("<d", fmt.decode_f64(0x80000000)) == struct.pack("<d", -0.0)
        assert struct.pack("<d", fmt.decode_f64(0x00000000)) == struct.pack("<d", 0.0)
        assert fmt.encode_frac(-0.0) == 0x80000000
        assert fmt.encode_frac(0.0) == 0x00000000


def test_smallest_subnormal_and_max_finite():
    assert A21H.encode_frac(Fraction(1, 2 ** 147)) == 0x20000001
    assert A21H.decode_f64(0x20000001) == float(Fraction(1, 2 ** 147))
    mx = (2 - Fraction(1, 2 ** 21)) * Fraction(2) ** 127
    assert A21H.encode_frac(mx) == 0x3FDFFFFF
    assert A21H.decode_frac(0x3FDFFFFF) == mx


def test_nan_and_infinity_classes_are_total():
    for fmt in (A21H, A21H_N9):
        assert fmt.decode_f64(0x7FFFFFFF) != fmt.decode_f64(0x7FFFFFFF)     # NaN
        assert fmt.decode_f64(0xFFFFFFFF) != fmt.decode_f64(0xFFFFFFFF)
        assert fmt.decode_f64(0x40000000) == float("inf")
        assert fmt.encode_frac(float("nan")) == 0x7FFFFFFF
        assert fmt.encode_frac(float("inf")) == 0x40000000


# --------------------------------------------------------------------------- oracle
def test_p24_oracle_equals_hardware_binary32():
    """P24 is the binary32 oracle: it must agree with struct's float on both directions."""
    p24 = FORMATS[ORACLE]
    state = 0x9E3779B97F4A7C15

    def rnd() -> int:
        nonlocal state
        state = (state * 6364136223846793005 + 1442695040888963407) & ((1 << 64) - 1)
        return state >> 32

    for _ in range(2000):
        code = rnd() & 0xFFFFFFFF
        hw = struct.unpack("<f", struct.pack("<I", code))[0]
        py = p24.decode_f64(code)
        assert struct.pack("<d", hw) == struct.pack("<d", py)
        x = struct.unpack("<d", struct.pack("<Q", (rnd() << 32) | rnd()))[0]
        if x != x or abs(x) == float("inf") or abs(x) > 3.4e38:
            continue
        assert p24.encode(x) == struct.unpack("<I", struct.pack("<f", x))[0]


def test_hybrid_quantiser_agrees_with_the_scalar_encoder():
    """The vectorised path must equal the normative exact encoder on both configurations."""
    import numpy as np

    rng = np.random.default_rng(11)
    for name in (PRIMARY, ALTERNATIVE):
        f = FORMATS[name]
        xs = rng.uniform(-f.fmt.zone, f.fmt.zone, 400)
        vec = f.quantize(xs)
        for x, v in zip(xs, vec):
            assert float(v) == f.decode_f64(f.encode(Fraction(float(x))))
