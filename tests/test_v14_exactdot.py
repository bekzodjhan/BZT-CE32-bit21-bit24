"""Exact accumulation vs BZT-A21 v1.4 codes — finding F-A16.

`bzt_ce32.arithmetic.dot_exact_codes` takes no format argument and decodes its input with
`code_m_e`, which reads IEEE binary32 fields (sign at 31, exponent at 30..23). An A21H code
has a class field at 30..29, so the same call returns a plausible but wrong rational instead
of raising. The xfail test below *is* the bug: when the fix lands, strict xfail turns into a
failure and forces the marker to be removed.

`V14Format.dyadic` already returns `(sign, p, k)` with `value = sign·p/2^k` for every finite
v1.4 code, which is the building block for the fix.
"""
from __future__ import annotations

from fractions import Fraction

import pytest

from bzt_ce32.arithmetic import ExactAccum, dot_exact_codes
from bzt_ce32.v14 import A21H14, A21H14_N9, CANON_INF, CANON_NAN

HULL_FINE = 0x004B0001          # class 00 (hull ring), g = 20, value 1.0000002384222171
UNIFORM = 0x50000001            # class 10 (uniform ring), value 1 + 2^-22
BODY_128 = 0x30C00000           # class 01 (BODY), value 128


def test_binary32_codes_are_exact():
    assert dot_exact_codes([0x3F800000], [0x40000000]) == 2
    acc = ExactAccum()
    acc.add_code_product(0x3F800000, 0x3F000000)          # 1.0 * 0.5
    assert acc.exact == Fraction(1, 2)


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


@pytest.mark.xfail(strict=True, reason="F-A16: code_m_e decodes binary32, not A21H")
def test_a21h_codes_are_not_misread_as_binary32():
    acc = ExactAccum()
    try:
        acc.add_code_product(HULL_FINE, 0x3F800000)        # × 1.0 (binary32)
    except (ValueError, TypeError):
        return                                            # loud failure is acceptable
    assert acc.exact == A21H14.decode_frac(HULL_FINE)


@pytest.mark.xfail(strict=True, reason="F-A16: code_m_e decodes binary32, not A21H")
def test_a21h_dot_does_not_silently_differ():
    got = dot_exact_codes([UNIFORM], [UNIFORM])
    want = A21H14.decode_frac(UNIFORM) ** 2
    assert got == want, f"got {float(got):.6g}, want {float(want):.6g}"
