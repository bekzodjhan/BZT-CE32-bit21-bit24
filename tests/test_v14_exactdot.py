"""Exact accumulation over BZT-A21 v1.4 codes — regression for finding F-A16.

Before the fix, `bzt_ce32.arithmetic.dot_exact_codes` took no format argument and decoded its
input with `code_m_e`, which reads IEEE binary32 fields (sign at 31, exponent at 30..23). An
A21H code has a class field at 30..29, so the same call returned a plausible but *wrong*
rational instead of raising:

    dot_exact_codes([0x2FF00000], [0x2FF00000])   # 1.5 * 1.5
    -> 225/1180591620717411303424 = 1.906e-19     # instead of 9/4

The code path now goes through `fmt.dyadic()` and the format is mandatory, so a bare code cannot
be silently reinterpreted: `ExactAccum()` without a format raises `TypeError` for code input.
"""
from __future__ import annotations

import random
from fractions import Fraction

import pytest

from bzt_ce32 import p24
from bzt_ce32.arithmetic import ExactAccum, code_m_e, dot_exact_codes
from bzt_ce32.v14 import A21H14, A21H14_N9, CANON_INF, CANON_NAN

HULL_FINE = 0x004B0001          # class 00 (hull ring), g = 20, value 1.0000002384222171
UNIFORM = 0x50000001            # class 10 (uniform ring), value 1 + 2^-22
BODY_128 = 0x30C00000           # class 01 (BODY), value 128
ONE_AND_A_HALF = 0x2FF00000     # class 00 (BODY), value 1.5 — the audit reproducer


def test_the_audit_reproducer_is_25_not_1_9e_19():
    got = dot_exact_codes([ONE_AND_A_HALF], [ONE_AND_A_HALF], A21H14)
    assert got == Fraction(9, 4)
    assert float(got) == 2.25


def test_binary32_codes_are_exact_when_the_format_says_so():
    fmt = p24.P24_FORMAT
    assert dot_exact_codes([0x3F800000], [0x40000000], fmt) == 2
    acc = ExactAccum(fmt)
    acc.add_code_product(0x3F800000, 0x3F000000)          # 1.0 * 0.5
    assert acc.exact == Fraction(1, 2)


def test_a_code_without_a_format_is_loud():
    with pytest.raises(TypeError, match="F-A16"):
        ExactAccum().add_code_product(ONE_AND_A_HALF, ONE_AND_A_HALF)
    with pytest.raises(TypeError, match="F-A16"):
        ExactAccum().add_code(ONE_AND_A_HALF)


def test_a_special_code_raises_instead_of_returning_a_number():
    with pytest.raises(ValueError):
        code_m_e(CANON_NAN, A21H14)
    with pytest.raises(ValueError):
        code_m_e(CANON_INF, A21H14)


def test_dyadic_is_exact_for_every_class():
    for fmt in (A21H14, A21H14_N9):
        for code in (HULL_FINE, UNIFORM, BODY_128, fmt.encode_frac(Fraction(3, 2)),
                     fmt.encode_frac(Fraction(1, 3))):
            sign, p, k = fmt.dyadic(code)
            assert Fraction(sign * p, 1 << k) == fmt.decode_frac(code), (fmt.name, hex(code))


def test_dyadic_returns_none_for_specials():
    assert A21H14.dyadic(CANON_NAN) is None
    assert A21H14.dyadic(CANON_INF) is None
    assert A21H14.dyadic(CANON_INF | 0x80000000) is None


@pytest.mark.parametrize("fmt", [A21H14, A21H14_N9], ids=lambda f: f.name)
def test_a21h_accumulation_matches_the_exact_rational(fmt):
    """Every iteration of the accumulator must agree with Fraction arithmetic on the codes."""
    rng = random.Random(20260101)
    codes = [fmt.encode_frac(Fraction(rng.randint(-10**6, 10**6), rng.choice([1, 3, 7, 1024])))
             for _ in range(400)]
    codes = [c for c in codes if fmt.dyadic(c) is not None]
    acc = ExactAccum(fmt)
    want = Fraction(0)
    for code in codes:
        acc.add_code(code)
        want += fmt.decode_frac(code)
    assert acc.exact == want
    assert float(acc.to_f64()) == float(want)


def test_a21h_dot_matches_the_exact_rational():
    rng = random.Random(7)
    ca = [A21H14.encode_frac(Fraction(rng.randint(1, 255), 64)) for _ in range(200)]
    cb = [A21H14.encode_frac(Fraction(rng.randint(1, 255), 64)) for _ in range(200)]
    got = dot_exact_codes(ca, cb, A21H14)
    want = sum((A21H14.decode_frac(a) * A21H14.decode_frac(b) for a, b in zip(ca, cb)),
               Fraction(0))
    assert got == want
