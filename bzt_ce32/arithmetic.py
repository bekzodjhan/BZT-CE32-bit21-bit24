"""Arithmetic for the BZT-CE32 formats.

Two mechanisms are defined by the specification and implemented here:

1. `correctly_rounded` (§10.1) — compute the exact real result on the exact operand values
   and round once into the format. One rounding, `<= 0.5 ulp` error by construction, no
   dependence on evaluation order inside the operation. This is the operator contract for
   A21/A22/A23.

2. `ExactAccum` (§10.2) — the BZT-P24 mechanism: 32-bit *storage* stays IEEE binary32, but
   a reduction (`Σ a_i`, `Σ a_i b_i`) is accumulated in an exact fixed-point window and
   rounded once at the end. The result is the correctly rounded sum of the exact products
   for every length and every ordering.
"""
from __future__ import annotations

import math
from fractions import Fraction

from . import p24

# Window of the exact accumulator: values are represented as  acc / 2^ACC_SCALE.
# A binary32 product is m*2^e with |m| < 2^48 and e >= -298, so ACC_SCALE = 340 leaves
# 42 bits of headroom below the smallest product and 132 bits above the largest.
ACC_SCALE = 340


def _m_e(x: float) -> tuple[int, int]:
    """Exact decomposition x = m * 2^e with integer m."""
    m, e = math.frexp(x)
    return int(m * (1 << 53)), e - 53


def code_m_e(code: int, fmt) -> tuple[int, int]:
    """code -> (m, e) with the value m * 2^e, exactly, decoded with `fmt`.

    `fmt` is mandatory. A bare 32-bit integer carries no layout: reading one as IEEE binary32
    when it is an A21H code returns a plausible but wrong value (finding F-A16, 1.9e-19 instead
    of 2.25, no exception). Both `p24.P24` and `V14Format` expose `dyadic()`, which is what this
    function uses, so the caller always states the meaning of the bits.
    """
    d = fmt.dyadic(code)
    if d is None:
        raise ValueError(f"{fmt.name} code {code:#010x} is a special (NaN/inf), not a dyadic")
    sign, p_, k = d
    return sign * p_, -k


class ExactAccum:
    """Exact binned accumulator (a single wide integer is the exact bin array).

    `fmt` is required for the code-based entry points (`add_code`, `add_code_product`): a code
    without its layout is ambiguous (F-A16). Float entry points do not need it.
    """

    def __init__(self, fmt=None):
        self.fmt = fmt
        self.acc = 0
        self.n = 0
        self.nan = False
        self.inf = 0          # +1 / -1 once an infinity is absorbed

    def add_product(self, a: float, b: float) -> None:
        if not (math.isfinite(a) and math.isfinite(b)):
            self._special_mul(a, b)
            return
        ma, ea = _m_e(a)
        mb, eb = _m_e(b)
        self.acc += (ma * mb) << (ea + eb + ACC_SCALE)
        self.n += 1

    def add_code_product(self, ca: int, cb: int) -> None:
        fmt = self._fmt()
        ma, ea = code_m_e(ca, fmt)
        mb, eb = code_m_e(cb, fmt)
        self.acc += (ma * mb) << (ea + eb + ACC_SCALE)
        self.n += 1

    def add_code(self, code: int) -> None:
        m, e = code_m_e(code, self._fmt())
        self.acc += m << (e + ACC_SCALE)
        self.n += 1

    def _fmt(self):
        if self.fmt is None:
            raise TypeError(
                "ExactAccum needs a format for code input: pass ExactAccum(fmt=p24.P24_FORMAT) "
                "or ExactAccum(fmt=A21H14). A bare code has no layout (F-A16).")
        return self.fmt

    def add(self, x: float) -> None:
        if not math.isfinite(x):
            self._special_add(x)
            return
        m, e = _m_e(x)
        self.acc += m << (e + ACC_SCALE)
        self.n += 1

    def _special_mul(self, a, b):
        if math.isnan(a) or math.isnan(b):
            self.nan = True
        elif a == 0.0 or b == 0.0:
            self.nan = True                      # 0 * inf
        else:
            s = 1 if (a > 0) == (b > 0) else -1
            self.inf = s if self.inf == 0 or self.inf == s else 0
            if self.inf == 0:
                self.nan = True

    def _special_add(self, x):
        if math.isnan(x):
            self.nan = True
        else:
            s = 1 if x > 0 else -1
            self.inf = s if self.inf == 0 or self.inf == s else 0
            if self.inf == 0:
                self.nan = True

    @property
    def exact(self) -> Fraction:
        return Fraction(self.acc, 1 << ACC_SCALE)

    def to_frac(self) -> Fraction:
        if self.nan:
            return Fraction(0)
        return self.exact

    def to_f64(self) -> float:
        if self.nan:
            return math.nan
        if self.inf:
            return math.inf if self.inf > 0 else -math.inf
        return float(self.exact)

    def to_f32(self) -> float:
        if self.nan:
            return math.nan
        if self.inf:
            return math.inf if self.inf > 0 else -math.inf
        return p24.decode_f64(p24.encode_frac(self.exact))


def dot_exact(a, b) -> Fraction:
    """Exact Σ a_i b_i of two float sequences."""
    acc = ExactAccum()
    for x, y in zip(a, b):
        acc.add_product(float(x), float(y))
    return acc.exact


def dot_exact_codes(ca, cb, fmt) -> Fraction:
    """Exact Σ a_i b_i of two code sequences, both decoded with `fmt` (mandatory, F-A16)."""
    acc = ExactAccum(fmt)
    for x, y in zip(ca, cb):
        acc.add_code_product(int(x), int(y))
    return acc.exact


# ------------------------------------------------------------------ §10.1 operators

_NAN_POS = 0x7FFFFFFF
_NAN_NEG = 0xFFFFFFFF

_SPECIALS: dict[int, tuple[int, int, int]] = {}


def _is_nan(v) -> bool:
    return isinstance(v, float) and math.isnan(v)


def _is_inf(v) -> bool:
    return isinstance(v, float) and math.isinf(v)


def _specials(fmt) -> tuple[int, int, int]:
    """Canonical `(inf+, inf-, nan)` codes, read from the format's own encoder.

    Hard-coding `0x40000000` is wrong for v1.4: there it is the uniform ring with payload
    0, which decodes to 0, so `INF + 0` and `INF * 2` returned 0 with no exception
    (F-A22b). Deriving the codes from `fmt.encode_frac` keeps the arithmetic layer in step
    with the format definition instead of duplicating it.

    Formats with no infinity (Q16.16, posit) are outside the §10.1 contract and raise here
    instead of producing a plausible but wrong code.
    """
    got = _SPECIALS.get(id(fmt))
    if got is None:
        try:
            got = (fmt.encode_frac(math.inf), fmt.encode_frac(-math.inf),
                   fmt.encode_frac(math.nan))
        except (OverflowError, TypeError) as exc:
            raise TypeError(
                f"correctly_rounded is undefined for {getattr(fmt, 'name', fmt)!r}: "
                "the format has no infinity") from exc
        _SPECIALS[id(fmt)] = got
    return got


def _inf(fmt, negative: bool) -> int:
    inf_pos, inf_neg, _ = _specials(fmt)
    return inf_neg if negative else inf_pos


def _nan(fmt, negative: bool = False) -> int:
    nan = _specials(fmt)[2]
    return nan | 0x80000000 if negative else nan


def _zero(fmt, negative: bool) -> int:
    """Signed zero. `Fraction` cannot carry a sign on 0, so the bit is set here.

    IEEE 754 §6.3: `(-0) + (-0) = -0`, `(+0) + (-0) = +0`, `(-0) - (+0) = -0`, and for
    mul/div the sign is `sa xor sb`. Before this every zero result was `+0` (F-A24).
    """
    return fmt.encode_frac(Fraction(0)) | (0x80000000 if negative else 0)


def correctly_rounded(fmt, op: str, ca: int, cb: int) -> int:
    """`op` in {add, sub, mul, div} on two codes of `fmt`, correctly rounded."""
    va, vb = fmt.decode_frac(ca), fmt.decode_frac(cb)
    sa, sb = bool(ca & 0x80000000), bool(cb & 0x80000000)
    if _is_nan(va):
        return _nan(fmt, sa)
    if _is_nan(vb):
        return _nan(fmt, sb)
    if op in ("add", "sub"):
        if op == "sub":
            sb = not sb
            vb = -vb if not _is_inf(vb) else (-vb)
        if _is_inf(va) or _is_inf(vb):
            if _is_inf(va) and _is_inf(vb):
                if sa != sb:
                    return _nan(fmt)                         # inf + (-inf)
                return _inf(fmt, sa)
            s = sa if _is_inf(va) else sb
            return _inf(fmt, s)
        total = va + vb
        if total == 0:
            return _zero(fmt, sa and sb)
        return fmt.encode_frac(total)
    if op == "mul":
        if _is_inf(va) or _is_inf(vb):
            if va == 0 or vb == 0:
                return _nan(fmt)
            s = (sa != sb)
            return _inf(fmt, s)
        product = va * vb
        if product == 0:
            return _zero(fmt, sa != sb)
        return fmt.encode_frac(product)
    if op == "div":
        if _is_inf(va) and _is_inf(vb):
            return _nan(fmt)
        if _is_inf(va):
            s = (sa != sb)
            return _inf(fmt, s)
        if _is_inf(vb):
            return _zero(fmt, sa != sb)                  # x / inf = signed zero
        if vb == 0:
            if va == 0:
                return _nan(fmt)
            s = (sa != sb)
            return _inf(fmt, s)
        if va == 0:                                      # 0 / y = signed zero
            return _zero(fmt, sa != sb)
        return fmt.encode_frac(va / vb)
    raise ValueError(f"unknown op {op!r}")


def op_f64(fmt, op: str, ca: int, cb: int) -> float:
    """Convenience: correctly-rounded operation, returned as binary64."""
    return fmt.decode_f64(correctly_rounded(fmt, op, ca, cb))
