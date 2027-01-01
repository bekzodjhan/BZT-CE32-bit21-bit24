"""sort_key (audit F-A2): the total order over the whole code space, exact.

Invariant under test: for canonical finite codes `a`, `b`

    value(a) < value(b)  <=>  sort_key(a) < sort_key(b)

with -INF < negative finite < -0 < +0 < positive finite < +INF < NaN, and no dependence on
binary64 (the ring grids are finer than a double near a large nucleus, limitation L-3).
"""
import math
import random
from fractions import Fraction

import pytest

from bzt_ce32.v14 import (A21H14, A21H14_N9, CANON_INF, CANON_NAN, RING_UNIFORM,
                          sort_key)

F = A21H14
SIGN = 1 << 31


def value(code):
    return F.decode_frac(code)


def sample_codes(n=20000, seed=20261229):
    """A mix of random codes, encoder outputs and hand-picked boundaries."""
    rng = random.Random(seed)
    codes = set()
    for _ in range(n):
        codes.add(rng.getrandbits(32))
    for _ in range(n // 2):
        k = rng.randrange(-40, 40)
        x = Fraction(rng.randrange(-10 ** 6, 10 ** 6), 10 ** 6) * (2 ** k)
        codes.add(F.encode_frac(x))
    codes |= {0x20000000, 0xA0000000, 0x3FE00000, 0xBFE00000, 0x7FFFFFFF, 0xFFFFFFFF,
              0x00000000, 0x80000000, 0x40000000, 0xC0000000, 0x20000001, 0xA0000001,
              0x201FFFFF, 0xA01FFFFF, 0x20200000, 0x3FDFFFFF, 0xBFDFFFFF,
              0x1FFFFFBE, 0x9FFFFFBE, 0x00400000, 0x80400000}
    return sorted(codes)


def order_of(v):
    """Exact comparison key for a decoded value (Fraction or float)."""
    if isinstance(v, Fraction):
        return (2, v)
    if v != v:
        return (4, Fraction(0))
    return (3, Fraction(0)) if v > 0 else (1, Fraction(0))


def test_canonical_codes_sort_exactly():
    codes = [c for c in sample_codes() if F.is_canonical(c)]
    assert len(codes) > 5000
    by_key = sorted(codes, key=sort_key)
    prev = None
    for c in by_key:
        v = value(c)
        if prev is not None:
            pv, pc = prev
            if isinstance(v, Fraction) and isinstance(pv, Fraction):
                assert pv <= v, f"{pc:#010x} ({pv}) sorts after {c:#010x} ({v})"
                if pv < v:
                    assert sort_key(pc) < sort_key(c)
        prev = (v, c)


def test_strict_inequality_both_ways():
    codes = [c for c in sample_codes(6000, seed=7) if F.is_canonical(c)]
    rng = random.Random(8)
    for _ in range(20000):
        a, b = rng.choice(codes), rng.choice(codes)
        va, vb = value(a), value(b)
        if not (isinstance(va, Fraction) and isinstance(vb, Fraction)):
            continue
        if va == vb:
            assert (sort_key(a) == sort_key(b)) == (a == b or
                                                   (va == 0 and vb == 0))
        elif va < vb:
            assert sort_key(a) < sort_key(b)
        else:
            assert sort_key(a) > sort_key(b)


def test_bucket_order_is_the_documented_one():
    seq = [0xBFE00000,                       # -INF
           0xBFDFFFFF,                       # -max finite
           0xA0000001,                       # smallest negative subnormal
           0xA0000000,                       # -0
           0x20000000,                       # +0
           0x20000001,                       # smallest positive subnormal
           0x3FDFFFFF,                       # +max finite
           0x3FE00000,                       # +INF
           0x7FFFFFFF]                       # NaN
    keys = [sort_key(c) for c in seq]
    assert keys == sorted(keys)
    assert len(set(keys)) == len(keys)
    assert sort_key(0x7FFFFFFF)[0] == 6 and sort_key(0x60000000)[0] == 6


def test_nan_is_deterministic_and_last():
    nans = [0x60000000, 0x7FFFFFFF, 0xFFFFFFFF, 0xE0000001]
    keys = {sort_key(c) for c in nans}
    assert keys == {(6, 0)}
    assert all(sort_key(c) > sort_key(0x3FE00000) for c in nans)


def test_double_cannot_separate_but_sort_key_can():
    """Ring codes at the top of the zone: the exact values differ by less than a double ulp."""
    pairs = [(0x1FFFFF00, 0x1FFFFF01), (0x1FFFFFBE, 0x1FFFFFBF),
             (0x5FFFFFFF, 0x5FFFFFF0), (0x141C0001, 0x141C0002)]
    for a, b in pairs:
        va, vb = value(a), value(b)
        if not (isinstance(va, Fraction) and isinstance(vb, Fraction)):
            continue
        lo, hi = (a, b) if va < vb else (b, a)
        assert sort_key(lo) < sort_key(hi)


def test_zero_signs_are_ordered_and_stable():
    assert sort_key(0x80000000) < sort_key(0x20000000)       # -0 < +0
    assert sort_key(0x80000000) == sort_key(0xA0000000)      # both -0 codes agree
    assert sort_key(0x00000000) == sort_key(0x40000000)      # both +0 codes agree


def test_n9_alternative_has_the_same_guarantees():
    codes = []
    for _ in range(4000):
        codes.append(A21H14_N9.encode_frac(Fraction(random.Random(_).randrange(-10 ** 6, 10 ** 6), 10 ** 6)))
    keys = [sort_key(c, A21H14_N9) for c in codes]
    vals = [A21H14_N9.decode_frac(c) for c in codes]
    order = sorted(range(len(codes)), key=lambda i: sort_key(codes[i], A21H14_N9))
    prev = None
    for i in order:
        v = vals[i]
        if isinstance(v, Fraction) and isinstance(prev, Fraction):
            assert prev <= v
        if isinstance(v, Fraction):
            prev = v
    assert len(keys) == len(codes)


# ---------------------------------------------------------------------------------
# F-A23 — the key's scale is `bias + M`, not the module constant `K_SCALE`.
#
# `K_SCALE = 148` is `bias + M` for the default split (E=8, M=21). For `a21h14_n9`
# (E=10, M=19) it is 530, and every subnormal of that format has a dyadic exponent
# above 148, so `sort_key(code, A21H14_N9)` raised AssertionError on them.
# ---------------------------------------------------------------------------------

def test_sort_key_scale_follows_the_format():
    assert A21H14.k_scale == A21H14.bias + A21H14.M == 148
    assert A21H14_N9.k_scale == A21H14_N9.bias + A21H14_N9.M == 530
    # k = 529 for the smallest a21h14_n9 subnormal: this used to raise AssertionError
    smallest = (1 << 29) | 1
    assert A21H14_N9.decode_frac(smallest) == Fraction(1, 2 ** 529)
    bucket, mag = sort_key(smallest, A21H14_N9)
    assert mag == 2                      # 1 * 2**(530 - 529)


@pytest.mark.parametrize("fmt", [A21H14, A21H14_N9])
def test_sort_key_magnitude_is_the_exact_value(fmt):
    """The integer in the key is `|value| * 2**k_scale`, exactly, over random raw codes.

    This is stronger than order alone: it pins the magnitude, so a scale error cannot
    hide behind a bucket boundary.
    """
    rng = random.Random(20270101)
    checked = 0
    for _ in range(2000):
        code = rng.getrandbits(32)
        v = fmt.decode_frac(code)
        if not isinstance(v, Fraction):
            continue
        _, mag = sort_key(code, fmt)          # `mag` is negated on the negative half
        assert Fraction(abs(mag), 2 ** fmt.k_scale) == abs(v), hex(code)
        checked += 1
    assert checked > 1000


@pytest.mark.parametrize("fmt", [A21H14, A21H14_N9])
def test_sort_key_orders_the_whole_space_of_its_own_format(fmt):
    """No adjacent pair of sorted finite values may be inverted by the key."""
    rng = random.Random(20261231)
    vals = []
    for _ in range(4000):
        code = rng.getrandbits(32)
        v = fmt.decode_frac(code)
        if isinstance(v, Fraction):
            vals.append((code, v))
    vals.sort(key=lambda cv: cv[1])
    inverted = [(hex(a), hex(b)) for (a, va), (b, vb) in zip(vals, vals[1:])
                if va < vb and sort_key(a, fmt) >= sort_key(b, fmt)]
    assert not inverted, inverted[:5]

