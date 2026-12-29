#!/usr/bin/env python3
"""Encoder/decoder vectors for the v1.4 formats, from the normative Python code.

stdout records:
    E <format> <16 hex bits of the binary64 input> <8 hex expected code>
    D <format> <8 hex code> <16 hex bits of the expected binary64 value>

The value set deliberately covers the ends of the range: the smallest subnormal, the tie at
half of it, values far below the smallest subnormal (underflow to zero), the largest finite
value, and values above it (overflow to infinity). The 1.1/1.2 vector set never left the
`[-200, 200]` band, which is how the Python hybrid encoder kept returning +inf for an
underflowing input (finding F-13).
"""
from __future__ import annotations

import pathlib
import random
import struct
import sys
from fractions import Fraction

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from bzt_ce32.v14 import A21H14, A21H14_N9   # noqa: E402

FMTS = {"a21h14": A21H14, "a21h14_n9": A21H14_N9}
rng = random.Random(4242)


def bits_of(v: float) -> str:
    return f"{struct.unpack('<Q', struct.pack('<d', v))[0]:016x}"


def values() -> list[float]:
    out = [
        0.0, -0.0, 0.5, 1.0, 1.0 + 1e-7, 12.999999, 127.999999, 128.0, 128.5, 511.999,
        512.0, 513.0, 1e8, -1e8,
        2.0 ** -148, 2.0 ** -147, 2.0 ** -149, 2.0 ** -160, 1e-320, 1e-300, 5e-324,
        2.0 ** 127, 2.0 ** 128, 3.5e38, 1e38, 1e154, 1e-200, -2.0 ** -160,
        3.4028234663852886e38, 1.7976931348623157e308,
    ]
    for _ in range(2000):
        kind = rng.randrange(5)
        if kind == 0:
            out.append(rng.uniform(-1, 1))
        elif kind == 1:
            out.append(rng.uniform(-200, 200))
        elif kind == 2:
            out.append(rng.uniform(1, 128) + rng.choice([1e-9, 1e-7, 1e-5, 1e-3, 0.1, 0.5]))
        elif kind == 3:
            out.append(rng.uniform(-1e-6, 1e-6))
        else:
            e = rng.randrange(-160, 160)
            out.append(rng.choice([1.0, -1.0, 1.5, 3.0]) * 2.0 ** e)
    return out


def grid_vectors(fmt) -> list[tuple[float, int]]:
    """Exact grid points: decode a code, and if its exact value fits in binary64, encoding
    that value must return the same code. This is the set that caught F-16 (the C hybrid
    encoder seeded its hull refinement with the wrong error and replaced an exact code)."""
    out = []
    F, K, m2 = fmt.F, fmt.F - 1, fmt.F - 1 - fmt.hull_s
    rs = [0, 1, 2, 3, 1 << m2, (1 << m2) - 1, (1 << m2) + 1, (1 << K) - 1, 1 << K,
          (1 << K) + 1, (1 << K) + (1 << m2), (1 << F) - 1]
    rng2 = random.Random(5150)
    rs += [rng2.randrange(1 << F) for _ in range(120)]
    for n in (1, 2, 3, 7, 15, 16, 17, 63, 64, 80, 100, 127):
        for cls in (0, 2):
            for r in rs:
                code = (cls << 29) | (n << F) | r
                v = fmt.decode_frac(code)
                if isinstance(v, float):
                    continue
                fv = float(v)
                if Fraction(fv) != v:              # below binary64 resolution: not testable
                    continue
                out.append((fv, code))
    for code in range(0, 1 << 30, 8192):           # sweep of the hull class
        v = fmt.decode_frac(code)
        if isinstance(v, float):
            continue
        fv = float(v)
        if Fraction(fv) == v:
            out.append((fv, code))
    return out


def codes() -> list[int]:
    out = [0x00000000, 0x80000000, 0x20000000, 0xA0000000, 0x40000000, 0xC0000000,
           0x7FFFFFFF, 0xFFFFFFFF, 0x00000001, 0x1FFFFFFF, 0x20000001, 0x3FDFFFFF,
           0x3FFFFFFF, 0x5FFFFFFF, 0x141C5909]
    out += [rng.getrandbits(32) for _ in range(2000)]
    return out


def main() -> None:
    vals = values()
    for name, fmt in FMTS.items():
        for v in vals:
            code = fmt.encode_frac(v)
            print(f"E {name} {bits_of(v)} {code:08x}")
        for v, code in grid_vectors(fmt):
            # duplicate values exist (class 10 with r = 0 repeats class 00): keep only the
            # canonical code, whose defining property is that it re-encodes to itself
            if fmt.encode_frac(v) != code:
                continue
            print(f"E {name} {bits_of(v)} {code:08x}")
        for code in codes():
            # decode_f64, not float(decode_frac): the exact rational cannot carry -0
            print(f"D {name} {code:08x} {bits_of(fmt.decode_f64(code))}")


if __name__ == "__main__":
    main()
