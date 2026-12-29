"""The bit-budget rule: the core takes its bits from the 32-bit word, the rest must fit.

Every layout in this package must satisfy, exactly,

    BODY:  1 (sign) + 2 (class) + E (scale) + M (core)      == 32
    RING:  1 (sign) + 2 (class) + N (nucleus) + F (ring)    == 32

and, for the IEEE-shaped reference, 1 + E + frac == 32 with a 24-bit significand
(23 stored + 1 implicit). Nothing is allowed to be wider than 32, nothing is allowed to
leave bits unused, and the two identities below are what `21` and `24` actually mean:

    with a class field:   M = 29 - E     (E=8 -> 21, E=7 -> 22, E=6 -> 23)
    IEEE, implicit bit:  sig = 32 - E    (E=8 -> 24)

So a 21-bit core and a 24-bit core are *alternatives for the same 8 scale bits*, not two
halves of one word: 1 + 2 + 8 + 21 = 32 and 1 + 8 + 23 (+1 implicit) = 32, but
1 + 2 + 8 + 24 = 35 > 32.
"""
import pytest

from bzt_ce32.a21 import (A21, A21_FIX, A21_N9, A21_FIX_N9, A21H, A21H_N9, A22, A23,
                          AdaptiveFormat)
from bzt_ce32.p24 import P24_FORMAT
from bzt_ce32.v1 import FORMATS

ADAPTIVE = {
    "a21": A21, "a21_fix": A21_FIX, "a21_n9": A21_N9, "a21_fix_n9": A21_FIX_N9,
    "a21h": A21H.base, "a21h_n9": A21H_N9.base,
    "a22": A22, "a23": A23,
}


def _bases():
    return dict(ADAPTIVE)


@pytest.mark.parametrize("name,fmt", sorted(_bases().items()))
def test_body_layout_fills_exactly_32_bits(name, fmt):
    assert isinstance(fmt, AdaptiveFormat)
    assert 1 + 2 + fmt.E + fmt.M == 32, f"{name}: BODY is {1 + 2 + fmt.E + fmt.M} bits"


@pytest.mark.parametrize("name,fmt", sorted(_bases().items()))
def test_ring_layout_fills_exactly_32_bits(name, fmt):
    assert 1 + 2 + fmt.N + fmt.F == 32, f"{name}: RING is {1 + 2 + fmt.N + fmt.F} bits"


@pytest.mark.parametrize("name,fmt", sorted(_bases().items()))
def test_core_budget_identity(name, fmt):
    """M = 29 - E with a class field: the core is what the class bits leave over."""
    assert fmt.M == 29 - fmt.E
    assert fmt.F == 29 - fmt.N


def test_the_two_budgets_for_eight_scale_bits_are_21_and_24():
    assert A21.E == 8 and A21.M == 21                       # class field present
    assert 1 + 2 + A21.E + A21.M == 32
    from bzt_ce32 import p24
    exp_bits = (p24.EXP_MASK >> 23).bit_length()
    assert exp_bits == 8 and p24.MMA == 23                   # implicit bit, no class
    assert 1 + exp_bits + p24.MMA == 32
    assert p24.MMA + 1 == 24                                 # the 24-bit significand


def test_21_bit_core_and_24_bit_core_cannot_share_one_word():
    """The reason the family has alternatives instead of a wider core."""
    assert 1 + 2 + 8 + 24 > 32
    assert 1 + 2 + A23.E + A23.M == 32                      # 24-bit *ring*, not a 24-bit core
    assert A23.F == 24


@pytest.mark.parametrize("name,fmt", sorted(_bases().items()))
def test_fields_are_disjoint_and_cover_every_bit(name, fmt):
    """Sign 31, class 30..29, then the payload 28..0 with no gap and no overlap."""
    # sign 31 | class 30..29 | payload 28..0 = head (E bits) then tail (M bits)
    fields = {"sign": (31, 1), "class": (30, 2), "head": (28, fmt.E), "tail": (28 - fmt.E, fmt.M)}
    assert fmt.E + fmt.M == 29
    covered = set()
    for start, width in fields.values():
        bits = set(range(start - width + 1, start + 1))
        assert not (covered & bits), f"{name}: bit overlap {sorted(covered & bits)}"
        covered |= bits
    assert covered == set(range(32)), f"{name}: uncovered bits {sorted(set(range(32)) - covered)}"


@pytest.mark.parametrize("name,fmt", sorted(_bases().items()))
def test_no_code_exceeds_the_word(name, fmt):
    """Extremes of every class stay inside 32 bits."""
    from fractions import Fraction
    codes = [fmt.encode_frac(Fraction(0)), fmt.encode_frac(Fraction(1)),
             fmt.encode_frac(Fraction(127)), fmt.encode_frac(-Fraction(127)),
             fmt.encode_frac(Fraction(10 ** 30)), fmt.encode_frac(Fraction(1, 10 ** 30)),
             fmt.encode_frac(Fraction("0.999999999999")), fmt.encode_frac(Fraction("1.0000000001"))]
    for code in codes:
        assert 0 <= code < (1 << 32), f"{name}: code {code:#x} does not fit in 32 bits"
    # the largest ring code and the largest body code, built by hand, also fit
    assert ((3 << 30) | 0x3FFFFFFF) < (1 << 32)
    assert ((1 << 30) | 0x3FFFFFFF) < (1 << 32)
