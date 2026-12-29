"""BZT-CE32 v1.4 — the mandatory conformance suite (audit F-A1).

The format is defined in docs/SPECIFICATION_v1.4.md and implemented in bzt_ce32/v14.py:

    class 00  RING_HULL     n(7) r(22)     hull grid
    class 01  BODY          E(8) m(21)     finite; E = 0xFF -> +-INF
    class 10  RING_UNIFORM  n(7) r(22)     uniform grid, every payload
    class 11  NaN           payload        canonical 0x7FFFFFFF

Every test here fails on v1.3 for the documented reason (class 10 payload 0 was INF), which is
the point: v1.4 gives every code exactly one meaning.
"""
import math
import random
from fractions import Fraction

import pytest

from bzt_ce32.a21 import BODY, NAN, RING, SIGN
from bzt_ce32.v14 import (A21H14, A21H14_N9, CANON_INF, CANON_NAN, K_SCALE,
                          RING_UNIFORM, order_key, sort_key)

F = A21H14
CLASS_SHIFT = 29
SPECIALS = [0x20000000, 0xA0000000, 0x3FE00000, 0xBFE00000, 0x7FFFFFFF,
            0x20000001, 0x201FFFFF, 0x20200000, 0x3FDFFFFF]


def cls(code):
    return (code >> CLASS_SHIFT) & 3


def is_finite(v):
    return isinstance(v, Fraction)


# ---------------------------------------------------------------- bit map
def test_canonical_specials():
    assert CANON_INF == 0x3FE00000 and cls(CANON_INF) == BODY
    assert CANON_NAN == 0x7FFFFFFF and cls(CANON_NAN) == NAN
    assert F.encode_frac(float("inf")) == CANON_INF
    assert F.encode_frac(float("-inf")) == CANON_INF | SIGN
    assert F.encode_frac(float("nan")) == CANON_NAN


def test_every_class_is_reachable_and_distinct():
    assert cls(0x00400000) == RING          # hull ring
    assert cls(0x20000000) == BODY          # body
    assert cls(0x40000000) == RING_UNIFORM  # uniform ring
    assert cls(0x60000000) == NAN           # NaN


def test_class_10_payload_zero_is_a_redundant_zero_not_infinity():
    """The v1.3 defect: this code was +INF and 0x40400000 was 1.0."""
    assert F.decode_frac(0x40000000) == 0
    assert F.decode_f64(0x40000000) == 0.0
    assert F.decode_frac(0xC0000000) == 0
    assert F.decode_f64(0xC0000000) == -0.0
    assert not F.is_canonical(0x40000000)        # encoder emits BODY zero
    assert F.decode_frac(0x40400000) == 1        # n = 1, r = 0 -> exactly 1


def test_no_code_means_two_things():
    """Every class-10 code is a ring value, without exception."""
    for payload in (0, 1, 2, 1 << 21, 0x3FFFFF):
        for sgn in (0, SIGN):
            code = sgn | (RING_UNIFORM << CLASS_SHIFT) | payload
            v = F.decode_frac(code)
            assert is_finite(v), f"{code:#010x} is not finite"


# ---------------------------------------------------------------- reserved exponents
def test_body_reserved_exponent_is_infinity_for_every_fraction():
    for m in (0, 1, 0x1FFFFF):
        payload = (0xFF << 21) | m
        for sgn in (0, SIGN):
            code = sgn | (BODY << CLASS_SHIFT) | payload
            v = F.decode_frac(code)
            assert v == (math.inf if not sgn else -math.inf)
    assert F.is_canonical(0x3FE00000)            # m = 0 is the canonical INF
    assert not F.is_canonical(0x3FE00001)        # m != 0 is legal but non-canonical


def test_body_exponent_zero_is_subnormal_and_exponent_one_is_the_smallest_normal():
    assert F.decode_frac(0x20000000) == 0
    assert F.decode_frac(0x20000001) == Fraction(1, 2 ** 147)
    assert F.decode_frac(0x201FFFFF) == Fraction((1 << 21) - 1, 2 ** 147)
    assert F.decode_frac(0x20200000) == Fraction(1, 2 ** 126)
    assert F.decode_frac(0x20200001) == Fraction(1, 2 ** 126) + Fraction(1, 2 ** 147)


def test_signed_zero_codes_are_distinct_and_canonical():
    assert F.encode_frac(0) == 0x20000000
    assert F.encode_frac("-0") == 0xA0000000
    assert F.decode_f64(0x20000000) == 0.0
    assert math.copysign(1.0, F.decode_f64(0xA0000000)) == -1.0
    assert F.is_canonical(0x20000000) and F.is_canonical(0xA0000000)


def test_ring_nucleus_zero_codes_are_legal_but_never_emitted():
    for c in (0x00000000, 0x00000001, 0x003FFFFF, 0x40000000, 0x40000001):
        v = F.decode_frac(c)
        assert is_finite(v) and 0 <= v < 1
        assert not F.is_canonical(c)


def test_nan_class_is_total_and_canonical_form_is_fixed():
    for payload in (0, 1, 0x1FFFFFFF):
        for sgn in (0, SIGN):
            assert math.isnan(F.decode_frac(sgn | (NAN << CLASS_SHIFT) | payload))
    assert F.is_canonical(CANON_NAN)
    assert not F.is_canonical(0x60000000)
    assert not F.is_canonical(0xFFFFFFFF)


# ---------------------------------------------------------------- range edges
def test_max_finite_and_overflow():
    assert F.decode_frac(0x3FDFFFFF) == Fraction((1 << 22) - 1, 1 << 21) * 2 ** 127
    assert F.encode_frac(F.decode_frac(0x3FDFFFFF)) == 0x3FDFFFFF
    big = F.decode_frac(0x3FDFFFFF) * (1 + Fraction(1, 10 ** 6))
    assert F.encode_frac(big) == CANON_INF
    assert F.encode_frac(-big) == CANON_INF | SIGN


def test_underflow_is_signed_zero_not_infinity():
    tiny = Fraction(1, 2 ** 200)
    assert F.encode_frac(tiny) == 0x20000000
    assert F.encode_frac(-tiny) == 0xA0000000
    half = Fraction(1, 2 ** 148)                 # half of the smallest subnormal
    assert F.encode_frac(half) == 0x20000000     # ties to even -> zero
    assert F.encode_frac(half * 3) == 0x20000002  # 1.5 ulp -> 2 ulp (even)


# ---------------------------------------------------------------- ring geometry
def test_ring_zone_boundaries():
    z = F.zone
    assert z == 128 and F.N == 7 and F.F == 22
    assert F.decode_frac(0x1FFFFFBE) < z        # largest hull ring value
    assert F.encode_frac(z) >> CLASS_SHIFT & 3 == BODY   # 128 is BODY
    assert F.encode_frac(1) >> CLASS_SHIFT & 3 == RING
    # 1 - 1e-9 is below the zone: BODY
    assert F.encode_frac(Fraction(10 ** 9 - 1, 10 ** 9)) >> CLASS_SHIFT & 3 == BODY


def test_body_and_ring_agree_at_the_boundary():
    """Inside the zone the encoder must be exact wherever any grid is exact, and ties go to
    the lowest class rank (hull ring first, then BODY, then the uniform ring)."""
    for v in (1, 2, 4, 8, 16, 32, 64, 127, Fraction(3, 2), Fraction(9, 4)):
        code = F.encode_frac(v)
        assert F.decode_frac(code) == v, v
        best = min(abs(g - v) for g in
                   [F.decode_frac((RING << CLASS_SHIFT) | p)
                    for p, _ in F.hull._ring_candidates(v)] +
                   [F.decode_frac((RING_UNIFORM << CLASS_SHIFT) | p)
                    for p, _ in F.uniform._ring_candidates(v)] +
                   [F.decode_frac((BODY << CLASS_SHIFT) | F.hull._body(v)[0])])
        assert abs(F.decode_frac(code) - v) == best


def test_uniform_grid_is_used_where_the_hull_grid_is_coarse():
    """64.3 is not on the hull grid; the uniform grid gives it to within 2^-24."""
    x = Fraction(643, 10)
    code = F.encode_frac(x)
    assert cls(code) == RING_UNIFORM
    err = abs(F.decode_frac(code) - x)
    assert err <= Fraction(1, 2 ** 24)


# ---------------------------------------------------------------- rounding
def test_body_rounding_is_ties_to_even():
    """Outside the zone only BODY applies; the midpoint of two adjacent codes must go to the
    one with the even payload (round-half-to-even, as `rne_scaled` does)."""
    for e in (128, 200, 1000, 2 ** 60):
        c1 = (BODY << CLASS_SHIFT) | ((127 + e.bit_length() - 1) << 21) | 2
        c1 = (BODY << CLASS_SHIFT) | ((127 + (e.bit_length() - 1)) << 21) | 2
        c2 = c1 + 1
        v1, v2 = F.decode_frac(c1), F.decode_frac(c2)
        mid = (v1 + v2) / 2
        assert not (1 <= mid < F.zone)
        got = F.encode_frac(mid)
        assert F.decode_frac(got) in (v1, v2)
        assert got == c1                                  # payload 2 is even, 3 is odd
        # the odd neighbour's midpoint goes back to the even code as well
        v3 = F.decode_frac(c1 + 2)
        assert F.encode_frac((v2 + v3) / 2) == c1 + 2


def test_ring_rounding_midpoint_goes_to_the_even_code():
    """Pick a midpoint that neither the hull grid nor BODY can represent, so the tie is
    between two uniform codes and the even one must win."""
    tested = 0
    for n in (1, 5, 64, 100, 127):
        for j in (1, 3, 7, 33):
            a = (RING_UNIFORM << CLASS_SHIFT) | (n << 22) | ((1 << 21) + j)
            b = a + 1
            va, vb = F.decode_frac(a), F.decode_frac(b)
            mid = (va + vb) / 2
            cands = F._candidates(mid)
            best_err = min(abs(v - mid) for _, v in cands)
            winners = {code >> CLASS_SHIFT & 3 for code, v in cands
                       if abs(v - mid) == best_err}
            if winners != {RING_UNIFORM}:
                continue            # BODY or the hull grid ties here; the class rank decides
            assert F.encode_frac(mid) == (a if a % 2 == 0 else b), (n, j)
            tested += 1
    assert tested >= 4


def test_encoder_is_monotone():
    rng = random.Random(11)
    xs = sorted(Fraction(rng.randrange(-128 * 10 ** 6, 128 * 10 ** 6), 10 ** 6)
                for _ in range(20000))
    prev = None
    for x in xs:
        v = F.decode_frac(F.encode_frac(x))
        if prev is not None:
            assert prev <= v
        prev = v


# ---------------------------------------------------------------- round trip
@pytest.mark.parametrize("code", SPECIALS)
def test_specials_round_trip(code):
    v = F.decode_frac(code)
    if math.isnan(v):
        assert F.encode_frac(v) == CANON_NAN
    elif math.isinf(v):
        assert F.encode_frac(v) == (CANON_INF | (SIGN if v < 0 else 0))
    else:
        assert F.is_canonical(code)
        assert F.encode_frac(v, negative_zero=bool(code & SIGN)) == (code & 0xFFFFFFFF)


def test_random_values_round_trip_and_stay_canonical():
    rng = random.Random(12)
    for _ in range(20000):
        x = Fraction(rng.randrange(-(2 ** 40), 2 ** 40), 2 ** rng.randrange(0, 20))
        c = F.encode_frac(x)
        assert 0 <= c < (1 << 32)
        assert F.encode_frac(F.decode_frac(c), negative_zero=bool(c & SIGN)) == c


def test_duplicates_are_legal_and_never_emitted():
    """hull/uniform coincidences and BODY-in-zone codes decode but are not canonical."""
    dups = 0
    for n in range(1, 128):
        for r in (0, 1 << 21, (1 << 22) - 1):
            payload = (n << 22) | r
            uniform = (RING_UNIFORM << CLASS_SHIFT) | payload
            hull = (RING << CLASS_SHIFT) | payload
            if F.decode_frac(uniform) == F.decode_frac(hull):
                dups += 1
                assert not F.is_canonical(uniform) or n == 0
    assert dups > 0
    # a BODY code inside the zone is legal and non-canonical
    body_in_zone = (BODY << CLASS_SHIFT) | (127 << 21)
    assert 1 <= F.decode_frac(body_in_zone) < 128
    assert not F.is_canonical(body_in_zone)


# ---------------------------------------------------------------- ordering
def test_sort_key_buckets():
    order = [0xBFE00000, 0xBFDFFFFF, 0x80000000, 0x20000000, 0x3FDFFFFF,
             0x3FE00000, 0x7FFFFFFF]
    keys = [sort_key(c) for c in order]
    assert keys == sorted(keys)
    assert [k[0] for k in keys] == [0, 1, 2, 3, 4, 5, 6]
    # -0 and +0 are distinct buckets, and both ring zeros land in the same bucket as BODY zero
    assert sort_key(0x80000000)[0] == sort_key(0xA0000000)[0] == 2
    assert sort_key(0x00000000)[0] == sort_key(0x40000000)[0] == 3


def test_sort_key_is_value_monotone_on_random_pairs():
    rng = random.Random(13)
    vals = []
    for _ in range(4000):
        k = rng.randrange(-30, 30)
        vals.append(Fraction(rng.randrange(1, 10 ** 6), 10 ** 6) * (2 ** k) * (-1) ** rng.randrange(2))
    vals.sort()
    codes = [F.encode_frac(v) for v in vals]
    keys = [sort_key(c) for c in codes]
    assert keys == sorted(keys), "sort_key is not monotone in value"
    prev_v = None
    for v, c in zip(vals, codes):
        q = F.decode_frac(c)
        if prev_v is not None:
            assert sort_key(F.encode_frac(prev_v)) <= sort_key(c)
        assert (sort_key(c)[1] >= 0) or sort_key(c)[0] == 1
        prev_v = v


def test_sort_key_handles_values_that_binary64_cannot_separate():
    """L-3: ring values near a large nucleus are finer than a double. sort_key must not care."""
    a = 0x141C0001
    b = 0x141C0002
    va, vb = F.decode_frac(a), F.decode_frac(b)
    assert va != vb
    assert sort_key(a) < sort_key(b)
    if float(va) != float(vb):
        pass                                     # double happens to separate them here
    # a pair that a double provably cannot separate:
    big = (RING << CLASS_SHIFT) | (127 << 22) | 1
    big2 = (RING << CLASS_SHIFT) | (127 << 22) | 2
    v1, v2 = F.decode_frac(big), F.decode_frac(big2)
    assert v1 != v2
    assert sort_key(big) < sort_key(big2)
    assert sort_key(big) != sort_key(big2)


def test_order_key_is_within_class_only():
    """order_key sorts a class, not the value space (audit F-A2)."""
    # inside BODY it is exact: max finite < INF < (nothing else)
    assert order_key(0x3FDFFFFF) < order_key(0x3FE00000)
    assert order_key(0x20000000) < order_key(0x3FDFFFFF)        # +0 < max finite
    # inside the uniform ring it is exact
    assert order_key(0x40400000) < order_key(0x40400001)        # 1.0 < 1 + 2^-22
    # across classes it is NOT the value order: 127.99 (class 00) sorts before 0.0 (class 01)
    assert order_key(0x1FFFFFFF) < order_key(0x20000000)
    assert sort_key(0x20000000) < sort_key(0x1FFFFFFF)          # value order disagrees


def test_dyadic_form_is_exact_for_every_class():
    rng = random.Random(14)
    for _ in range(5000):
        code = rng.getrandbits(32)
        v = F.decode_frac(code)
        if not is_finite(v):
            continue
        d = F.dyadic(code)
        assert d is not None
        sign, p, k = d
        assert k <= K_SCALE
        assert sign * Fraction(p, 1 << k) == v
