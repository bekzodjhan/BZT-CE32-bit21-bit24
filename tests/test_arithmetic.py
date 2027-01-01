"""Arithmetic contract (SPECIFICATION §10): correctly rounded operations and the exact
P24 accumulator."""
from fractions import Fraction

import numpy as np
import pytest

from bzt_ce32 import (FORMATS, A21H14, A21H14_N9, P24_FORMAT, ExactAccum,
                        correctly_rounded, dot_exact)
from bzt_ce32.a21 import A21, A21_FIX, A22, A23, INF, CLASS_SHIFT

rng = np.random.default_rng(11)
FMTS = [A21, A22, A23]
# every format for which §10.1 (correctly rounded operators) is defined
ARITH_FORMATS = [A21, A22, A23, A21H14, A21H14_N9, P24_FORMAT]


@pytest.mark.parametrize("fmt", FMTS)
@pytest.mark.parametrize("op", ["add", "sub", "mul", "div"])
def test_operations_are_correctly_rounded(fmt, op):
    for _ in range(400):
        x = float(np.exp(rng.uniform(-4, 4)) * rng.choice([-1, 1]))
        y = float(np.exp(rng.uniform(-4, 4)) * rng.choice([-1, 1]))
        cx, cy = fmt.encode_frac(x), fmt.encode_frac(y)
        vx, vy = fmt.decode_frac(cx), fmt.decode_frac(cy)
        if not (isinstance(vx, Fraction) and isinstance(vy, Fraction)):
            continue
        if op == "div" and vy == 0:
            continue
        exact = {"add": vx + vy, "sub": vx - vy, "mul": vx * vy, "div": vx / vy}[op]
        got = fmt.decode_frac(correctly_rounded(fmt, op, cx, cy))
        if exact == 0:
            assert got == 0
            continue
        # one rounding: the result is the nearest representable value
        assert abs(got - exact) <= abs(fmt.decode_frac(fmt.encode_frac(exact)) - exact)


def _add_error(fmt, n, inc=Fraction(1, 10 ** 7)):
    x = Fraction(n) + inc
    cx, ci = fmt.encode_frac(x), fmt.encode_frac(inc)
    vx, vi = fmt.decode_frac(cx), fmt.decode_frac(ci)
    got = fmt.decode_frac(correctly_rounded(fmt, "add", cx, ci))
    exact = vx + vi
    err_fmt = float(abs(got - exact))
    g32 = np.float32(np.float32(float(vx)) + np.float32(float(vi)))
    return err_fmt, abs(float(g32) - float(exact))


@pytest.mark.parametrize("fmt", FMTS)
def test_ring_zone_crossover_with_binary32(fmt):
    """Measured crossover (recorded in results/summary.md).

    In [1,2) binary32 spends 24 significand bits while the RING grid spends 23, so the
    uniform grid loses by at most 2x at the bottom of the zone; from |x| >= 2 it wins,
    and by a factor 2^(7-23)/2^-24 ~ 128 at the top. Asserted so the claim stays tied to
    the measurement.
    """
    e1, f1 = _add_error(fmt, 1)
    assert e1 <= 2.5 * f1, (e1, f1)
    for n in sorted({8, fmt.zone // 2, fmt.zone - 1}):
        e, f = _add_error(fmt, n)
        assert e < f / 5, (n, e, f)


def test_hull_grid_is_far_better_for_tiny_gaps():
    """The actual payoff of the author's ring idea: gap-relative precision.

    1 + 1e-7: the uniform grid quantises the gap to 2^-22, the hull grid keeps ~17
    significant bits of the gap itself.
    """
    n, inc = 1, Fraction(1, 10 ** 7)
    e_fix, _ = _add_error(A21_FIX, n)
    e_hull, _ = _add_error(A21, n)
    assert e_hull < e_fix / 1000, (e_hull, e_fix)


@pytest.mark.parametrize("fmt", ARITH_FORMATS)
def test_special_value_arithmetic(fmt):
    """The special codes come from `fmt`, never from a literal (F-A22b, F-A22c)."""
    inf = fmt.encode_frac(float("inf"))
    nan = fmt.encode_frac(float("nan"))
    zero = fmt.encode_frac("0")
    one = fmt.encode_frac("1")
    assert fmt.decode_frac(inf) == float("inf")
    assert correctly_rounded(fmt, "add", inf, inf | 0x80000000) == nan
    assert correctly_rounded(fmt, "mul", zero, inf) == nan
    assert correctly_rounded(fmt, "div", zero, zero) == nan
    assert correctly_rounded(fmt, "div", one, zero) == inf
    assert correctly_rounded(fmt, "div", one | 0x80000000, zero) == (inf | 0x80000000)
    assert correctly_rounded(fmt, "add", nan, one) == nan
    assert correctly_rounded(fmt, "mul", nan, zero) == nan
    assert correctly_rounded(fmt, "sub", inf, inf) == nan


@pytest.mark.parametrize("fmt", [A21H14, A21H14_N9])
def test_infinity_is_absorbing_for_v14(fmt):
    """F-A22b: `INF + 0` and `INF * 2` are INF. They used to be 0.

    `correctly_rounded` emitted the v1.3 INF `0x40000000`, which in v1.4 is the uniform
    ring with payload 0 and decodes to 0, so both returned 0 with no exception.
    """
    inf = fmt.encode_frac(float("inf"))
    ninf = fmt.encode_frac(float("-inf"))
    zero = fmt.encode_frac(0)
    assert fmt.decode_frac(correctly_rounded(fmt, "add", inf, zero)) == float("inf")
    assert fmt.decode_frac(correctly_rounded(fmt, "mul", inf, fmt.encode_frac(2))) == float("inf")
    assert fmt.decode_frac(correctly_rounded(fmt, "add", ninf, zero)) == float("-inf")
    nan = fmt.decode_frac(correctly_rounded(fmt, "add", inf, ninf))
    assert nan != nan


def test_canon_inf_depends_on_the_split():
    """F-A22c: +INF is BODY with the exponent field all ones for THIS split.

    The module-level `CANON_INF` is only correct for E=8, M=21; for `a21h14_n9`
    (E=10, M=19) it decodes to a finite number, so `encode(inf)` produced a huge finite
    value and `is_canonical` rejected the real infinity code.
    """
    assert A21H14.canon_inf == 0x3FE00000                 # E=8,  M=21
    assert A21H14_N9.canon_inf == 0x3FF80000              # E=10, M=19
    assert A21H14.canon_inf != A21H14_N9.canon_inf
    for fmt in (A21H14, A21H14_N9):
        assert fmt.decode_frac(fmt.canon_inf) == float("inf")
        assert fmt.is_canonical(fmt.canon_inf)


SIGNED_ZERO_CASES = [
    # (op, x, y, sign of the zero result) -- IEEE 754 section 6.3
    ("add", -0.0, -0.0, True), ("add", 0.0, -0.0, False), ("add", -0.0, 0.0, False),
    ("sub", -0.0, -0.0, False), ("sub", -0.0, 0.0, True), ("sub", 0.0, -0.0, False),
    ("sub", 1.0, 1.0, False), ("add", -1.0, 1.0, False),
    ("mul", -2.0, 0.0, True), ("mul", 2.0, -0.0, True), ("mul", 0.0, 0.0, False),
    ("div", -0.0, 3.0, True), ("div", 0.0, 4.0, False),
    ("div", 1.0, float("-inf"), True), ("div", -1.0, float("inf"), True),
    ("div", 1.0, float("inf"), False), ("div", -1.0, float("-inf"), False),
]


@pytest.mark.parametrize("fmt", ARITH_FORMATS)
@pytest.mark.parametrize("op,x,y,negative", SIGNED_ZERO_CASES)
def test_zero_results_carry_the_ieee_sign(fmt, op, x, y, negative):
    """F-A24: every zero result used to be `+0`.

    `Fraction` cannot carry a sign on zero, so `encode_frac(va + vb)` threw it away. The
    signs now follow IEEE 754 section 6.3: `sa and sb` for add/sub, `sa xor sb` for mul/div.
    """
    code = correctly_rounded(fmt, op, fmt.encode_frac(x), fmt.encode_frac(y))
    assert fmt.decode_frac(code) == 0
    assert bool(code & 0x80000000) is negative, hex(code)


def test_posit_nar_does_not_invent_an_infinity_code():
    """posit32 has no infinity, so a NaR operand is outside §10.1: it must say so
    rather than return `0x40000000`, which in posit is an ordinary finite value."""
    posit = FORMATS["posit32_es2"]
    assert posit.decode_frac(0x80000000) != posit.decode_frac(0x80000000)   # NaR reads as NaN
    with pytest.raises(TypeError, match="no infinity"):
        correctly_rounded(posit, "add", 0x80000000, posit.encode_frac("1"))


def test_q16_16_has_no_specials_at_all():
    """Q16.16 has no NaN and no infinity, so the guard is only reachable directly.

    It is asserted directly because `correctly_rounded` on two finite Q16.16 codes never
    reaches the special path -- which is the correct behaviour, not a gap.
    """
    from bzt_ce32.arithmetic import _specials
    with pytest.raises(TypeError, match="no infinity"):
        _specials(FORMATS["q16.16"])


def test_exact_accumulator_matches_rational_reference():
    a = (rng.standard_normal(3000) * 10.0 ** rng.integers(-6, 6, 3000)).astype(np.float32)
    b = (rng.standard_normal(3000) * 10.0 ** rng.integers(-6, 6, 3000)).astype(np.float32)
    acc = ExactAccum()
    for x, y in zip(a, b):
        acc.add_product(float(x), float(y))
    ref = sum(Fraction(float(x)) * Fraction(float(y)) for x, y in zip(a, b))
    assert acc.exact == ref


def test_accumulator_result_is_correctly_rounded():
    a = (rng.standard_normal(2000) * 10.0 ** rng.integers(-8, 8, 2000)).astype(np.float32)
    b = (rng.standard_normal(2000) * 10.0 ** rng.integers(-8, 8, 2000)).astype(np.float32)
    acc = ExactAccum()
    for x, y in zip(a, b):
        acc.add_product(float(x), float(y))
    exact = acc.exact
    from bzt_ce32 import p24
    assert Fraction(acc.to_f32()) == Fraction(p24.decode_f64(p24.encode_frac(exact)))
    assert acc.to_f64() == float(exact)


def test_accumulator_is_order_independent():
    a = (rng.standard_normal(1500)).astype(np.float32)
    b = (rng.standard_normal(1500)).astype(np.float32)
    acc1 = ExactAccum()
    for x, y in zip(a, b):
        acc1.add_product(float(x), float(y))
    perm = rng.permutation(len(a))
    acc2 = ExactAccum()
    for i in perm:
        acc2.add_product(float(a[i]), float(b[i]))
    assert acc1.exact == acc2.exact


def test_sequential_float32_sum_drifts_and_the_exact_one_does_not():
    """The measured case for the P24 mechanism: 1e6 centred products."""
    n = 200000
    a = rng.standard_normal(n).astype(np.float32)
    b = rng.standard_normal(n).astype(np.float32)
    exact = dot_exact(a, b)
    acc = ExactAccum()
    for x, y in zip(a, b):
        acc.add_product(float(x), float(y))
    seq = np.float32(0.0)
    for x, y in zip(a, b):
        seq = np.float32(seq + np.float32(x * y))
    err_seq = abs(Fraction(float(seq)) - exact) / abs(exact)
    err_acc = abs(Fraction(acc.to_f32()) - exact) / abs(exact)
    assert err_acc < err_seq


def test_cancellation_example():
    """Kahan's classic: binary32 sequential sum of 1, 1e-8 ... loses every small term."""
    vals = [1.0] + [1e-8] * 10000
    seq = np.float32(0.0)
    for v in vals:
        seq = np.float32(seq + np.float32(v))
    acc = ExactAccum()
    for v in vals:
        acc.add(float(v))
    exact = 1.0 + 10000 * 1e-8
    assert abs(float(seq) - exact) > 5e-5
    assert abs(acc.to_f64() - exact) < 1e-12
