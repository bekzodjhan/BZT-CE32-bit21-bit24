"""Boundary, transition and near-integer coverage (handoff document §14.2)."""
from decimal import Decimal
from fractions import Fraction

import pytest

from bzt_ce32 import FORMATS
from bzt_ce32.a21 import (A21, A21_FIX, A22, A23, A21_HULL_S4, A21_HULL_S6,
                          A21_N9)
from bzt_ce32.reference import frac, pow2

FORMATS_A = [A21, A21_FIX, A22, A23]
HULL_FORMATS = [A21, A22, A23, A21_N9, A21_HULL_S4, A21_HULL_S6]

NEAR_INTEGER = ["0.99", "0.999", "0.999999", "1.000001", "1.0000001", "-0.999999",
                "12.999999", "99.9999999", "-12.999999", "2.999999999"]
TINY = ["1e-7", "-1e-7", "1e-12", "3.5e-9", "0.0000001", "-0.0000001"]


@pytest.mark.parametrize("fmt", FORMATS_A)
@pytest.mark.parametrize("s", NEAR_INTEGER + TINY)
def test_documented_values_are_encoded_within_the_class_bound(fmt, s):
    x = Fraction(Decimal(s))
    code = fmt.encode_frac(s)
    got = fmt.decode_frac(code)
    assert isinstance(got, Fraction)
    err = abs(got - x)
    if 1 <= abs(x) < fmt.zone:                     # RING zone
        assert err <= fmt.ring_error_bound(x), (s, float(err), float(fmt.ring_error_bound(x)))
        assert abs(got) < fmt.zone
    else:                                          # BODY
        if abs(x) >= fmt.min_normal():
            bound = abs(x) * fmt.body_rel_bound()
            assert err <= bound * (1 + Fraction(1, 10 ** 6)), (s, float(err), float(bound))
        else:
            assert err <= fmt.min_subnormal() / 2


@pytest.mark.parametrize("fmt", FORMATS_A)
def test_zone_boundary_is_contiguous_and_monotone(fmt):
    z = Fraction(fmt.zone)
    below = [z - pow2(-fmt.F) * k for k in (1, 2, 3)]
    vals = sorted(below + [z] + [z + z * pow2(-fmt.M) * k for k in (1, 2, 3)])
    codes = [fmt.encode_frac(v) for v in vals]
    out = [fmt.decode_frac(c) for c in codes]
    assert all(isinstance(v, Fraction) for v in out)
    assert out == sorted(out)
    assert out[2] <= z <= out[3]


@pytest.mark.parametrize("fmt", FORMATS_A)
def test_every_integer_in_zone_is_exact(fmt):
    for n in range(1, fmt.zone):
        assert fmt.decode_frac(fmt.encode_frac(n)) == n


@pytest.mark.parametrize("fmt", FORMATS_A)
def test_subnormal_staircase(fmt):
    ms = fmt.min_subnormal()
    prev = Fraction(0)
    for k in range(1, 64):
        v = ms * k
        got = fmt.decode_frac(fmt.encode_frac(v))
        assert got == v
        assert got > prev
        prev = got
    # the last subnormal and the first normal are adjacent
    last_sub = fmt.min_normal() - ms
    assert fmt.decode_frac(fmt.encode_frac(last_sub)) == last_sub
    assert fmt.decode_frac(fmt.encode_frac(fmt.min_normal())) == fmt.min_normal()


@pytest.mark.parametrize("fmt", FORMATS_A)
def test_binade_transitions(fmt):
    for e in (-126, -100, -20, -1, 0, 1, 20, fmt.bias - 2, fmt.bias - 1):
        if e < 1 - fmt.bias or e > fmt.bias:
            continue
        base = pow2(e)
        for delta in (-1, 1):
            v = base + delta * pow2(e - fmt.M)
            got = fmt.decode_frac(fmt.encode_frac(v))
            assert isinstance(got, Fraction)
            assert abs(got - v) <= (got if delta > 0 else v) * fmt.body_rel_bound() * 2


@pytest.mark.parametrize("fmt", FORMATS_A)
def test_overflow_threshold(fmt):
    mx = fmt.max_finite()
    assert fmt.decode_frac(fmt.encode_frac(mx)) == mx
    above = mx + mx * pow2(-fmt.M)
    assert fmt.encode_frac(above) == 0x40000000


# ---------------------------------------------------------------------------------
# F-A22 — the gap-relative bound stops at the hull grid's finest binade.
#
# The bound `err <= d * 2^-17` with `d` = distance to the nearer integer is false for
# small `d`. The hull grid has 2^hull_s gap binades, so below `gap_step` there is a hole
# between the exact integer and the first reachable offset, and the encoder falls back to
# BODY. The correct statement is piecewise (SPECIFICATION §9).
# ---------------------------------------------------------------------------------

def test_gap_floor_and_gap_step_match_the_grid():
    """`gap_step` must equal the first reachable non-zero offset, computed by `u_of_r`."""
    for fmt in HULL_FORMATS:
        assert fmt.gap_floor == pow2(-((1 << fmt.hull_s) + 1))
        assert fmt.gap_step == fmt.u_of_r(1), fmt.name
        assert fmt.u_of_r((1 << fmt.F) - 1) == 1 - fmt.gap_floor, fmt.name


def test_ring_bound_holds_over_the_whole_gap_domain():
    """Every binade boundary, midpoint and hole point satisfies `ring_error_bound`."""
    for fmt in HULL_FORMATS:
        m2 = fmt.F - 1 - fmt.hull_s
        pts = set()
        for g in range(0, 1 << fmt.hull_s):
            lo, hi, sp = pow2(-(g + 2)), pow2(-(g + 1)), pow2(-(g + 2 + m2))
            for p in (lo, lo + sp / 2, lo + sp, hi - sp, hi - sp / 2, (lo + hi) / 2):
                if 0 < p <= Fraction(1, 2):
                    pts.add(p)
        pts.update(fmt.gap_step * Fraction(k, 64) for k in range(1, 64))
        pts.update({fmt.gap_floor, fmt.gap_step / 2, Fraction(1, 2)})
        for d in pts:
            for n in (1, 2, 64, 127):
                if n >= fmt.zone:
                    continue
                for x in (Fraction(n) + d, Fraction(n + 1) - d):
                    err = abs(fmt.decode_frac(fmt.encode_frac(x)) - x)
                    assert err <= fmt.ring_error_bound(x), (fmt.name, float(d), n)


def test_ring_bound_is_tight_at_the_gap_step():
    """`gap_step / 2` is attained, so the corrected bound is not slack."""
    fmt = A21
    x = Fraction(2) + fmt.gap_step / 2
    err = abs(fmt.decode_frac(fmt.encode_frac(x)) - x)
    assert err == fmt.gap_step / 2


def test_counterexample_f_a22_below_integer():
    """Audit F-A22: `2 - 2^-40` must not be claimed at `2^-57`.

    The old symmetric claim `min(2^-23, d*2^-17)` with `d` the distance to the nearer
    integer gives `2^-57` here; the measured error is `2^-40`, i.e. 131072x the claim.
    """
    x = Fraction(2) - pow2(-40)
    err = abs(A21.decode_frac(A21.encode_frac(x)) - x)
    old_claim = min(pow2(-23), pow2(-40) * pow2(-17))
    assert err == pow2(-40)                 # measured, not assumed
    assert err > old_claim                  # the old claim is false
    assert err <= A21.ring_error_bound(x)   # the corrected claim holds
    assert A21.ring_error_bound(x) == A21.gap_step / 2
