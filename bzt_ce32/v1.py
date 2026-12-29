"""BZT-CE32 v1 — the approved configuration (docs/DESIGN_v1_proposal.md).

Primary format: ``a21h`` — the hybrid adaptive format with ``N = 7``, zone ``[1, 128)``,
class field selecting the ring grid (``00`` hull, ``01`` BODY, ``10`` uniform, ``11`` NaN).

Measured alternative: ``a21h_n9`` — the same machine with ``N = 9`` (zone ``[1, 512)``,
``E = 10, M = 19, F = 20``). It exists only to quantify the range/accuracy trade-off; it is
not the format.

``p24_oracle`` is IEEE-754 binary32. It is the oracle, not a new format: every "P24 result"
in v1 is the binary32 result, and the specification says so in its first line.
"""
from __future__ import annotations

from fractions import Fraction

from .a21 import (A21, A21_FIX, A21_N9, A21_FIX_N9, A21H, A21H_N9, HybridFormat,
                  AdaptiveFormat)
from .fixedpoint import Q16_16
from .p24 import P24_FORMAT
from .posit import POSIT32
from .v14 import A21H14, A21H14_N9, sort_key as v14_sort_key
from . import vector


class AdaptiveAdapter:
    """Uniform API over an AdaptiveFormat or a HybridFormat."""

    def __init__(self, fmt, bits: int = 32):
        self.fmt = fmt
        self.name = fmt.name
        self.bits = bits
        self.kind = "adaptive"

    @property
    def hybrid(self) -> bool:
        return isinstance(self.fmt, HybridFormat)

    def encode(self, x, negative_zero: bool = False) -> int:
        return self.fmt.encode_frac(x, negative_zero)

    def decode(self, code: int):
        return self.fmt.decode_frac(code)

    def decode_f64(self, code: int) -> float:
        return self.fmt.decode_f64(code)

    def quantize(self, x):
        if self.hybrid:
            return vector.q_a21h(x, self.fmt)
        return vector.q_a21(x, self.fmt)


class OracleAdapter:
    """binary32 (P24). Same API, flagged so reports can label it as the oracle."""

    name = "p24_oracle"
    bits = 32
    kind = "oracle"

    def __init__(self):
        self.fmt = P24_FORMAT

    def encode(self, x, negative_zero: bool = False) -> int:
        return P24_FORMAT.encode_frac(x, negative_zero)

    def decode(self, code: int):
        return P24_FORMAT.decode_frac(code)

    def decode_f64(self, code: int) -> float:
        return P24_FORMAT.decode_f64(code)

    def quantize(self, x):
        return P24_FORMAT.quantize(x)


class _Plain:
    def __init__(self, impl, name: str, kind: str = "baseline"):
        self.fmt = impl
        self.name = name
        self.bits = 32
        self.kind = kind

    def encode(self, x, negative_zero: bool = False) -> int:
        return self.fmt.encode_frac(x, negative_zero)

    def decode(self, code: int):
        return self.fmt.decode_frac(code)

    def decode_f64(self, code: int) -> float:
        return self.fmt.decode_f64(code)

    def quantize(self, x):
        return self.fmt.quantize(x)


def _make():
    fmts = {
        "a21h": AdaptiveAdapter(A21H),                       # headline, N=7
        "a21": AdaptiveAdapter(A21),                         # N=7, hull ring only
        "a21_fix": AdaptiveAdapter(A21_FIX),                 # N=7, uniform ring only
        "a21h_n9": AdaptiveAdapter(A21H_N9),                 # alternative, N=9
        "a21h14": AdaptiveAdapter(A21H14),                   # v1.4: class 10 is the grid
        "a21h14_n9": AdaptiveAdapter(A21H14_N9),             # v1.4 alternative, N=9
        "a21_n9": AdaptiveAdapter(A21_N9),                   # N=9, hull ring only
        "a21_fix_n9": AdaptiveAdapter(A21_FIX_N9),           # N=9, uniform ring only
        "p24_oracle": OracleAdapter(),
        "posit32_es2": _Plain(POSIT32, "posit32_es2"),
        "q16.16": _Plain(Q16_16, "q16.16"),
    }
    return fmts


FORMATS = _make()

#: headline format, N = 7
PRIMARY = "a21h"
#: measured alternative, N = 9
ALTERNATIVE = "a21h_n9"
#: binary32 oracle
ORACLE = "p24_oracle"
#: v1.4 format (one meaning per code); see docs/SPECIFICATION_v1.4.md
V14 = "a21h14"
V14_ALT = "a21h14_n9"

__all__ = ["FORMATS", "PRIMARY", "ALTERNATIVE", "ORACLE", "V14", "V14_ALT",
           "AdaptiveAdapter", "OracleAdapter", "v14_sort_key", "Fraction"]
