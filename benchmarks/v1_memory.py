#!/usr/bin/env python3
"""BZT-CE32 v1 memory / code-space table.

    python3 benchmarks/v1_memory.py

Reads results/ce32_v1/exhaustive_v1.csv (written by csrc/build/exhaustive over all 2^32 codes)
and writes results/ce32_v1/memory.csv:

    format, bits, codes, canonical_finite, below_double, distinct_finite, values_per_bit,
    max_finite, min_subnormal, dynamic_range_bits

`distinct_finite` = canonical codes + codes whose value is finer than binary64 can round-trip
(`below_double`) + one zero. It is the count of different numbers the format can hold.
"""
from __future__ import annotations

import csv
import math
import pathlib
import sys
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

OUT = ROOT / "results" / "ce32_v1"

ADAPTIVE = {"a21h": "a21h", "a21h_n9": "a21h_n9", "a21": "a21", "a21_fix": "a21_fix",
            "a22": "a22", "a23": "a23"}


def format_limits(name: str):
    """(max finite, min positive subnormal) as exact Fractions."""
    from bzt_ce32.a21 import A21, A21_FIX, A21H, A21H_N9, A22, A23
    from bzt_ce32.p24 import P24

    fmts = {"a21h": A21H.base, "a21h_n9": A21H_N9.base, "a21": A21, "a21_fix": A21_FIX,
            "a22": A22, "a23": A23}
    if name in fmts:
        f = fmts[name]
        max_finite = (2 - Fraction(1, 1 << f.M)) * Fraction(2) ** (f.e_max - 1 - f.bias)
        min_sub = Fraction(1, 1 << (f.bias - 1 + f.M))
        return max_finite, min_sub
    if name == "p24_oracle":
        p = P24()
        return ((2 - Fraction(1, 1 << 23)) * Fraction(2) ** 127, Fraction(1, 2 ** 149))
    if name == "posit32_es2":
        from bzt_ce32.posit import POSIT32

        max_finite = POSIT32.decode_frac(0x7FFFFFFF - 1)
        min_sub = POSIT32.decode_frac(1)
        return max_finite, min_sub
    if name == "q16.16":
        return Fraction((1 << 31) - 1, 1 << 16), Fraction(1, 1 << 16)
    raise KeyError(name)


def main() -> int:
    src = OUT / "exhaustive_v1.csv"
    if not src.exists():
        print(f"missing {src}; run the exhaustive sweep first (see results/ce32_v1/REPORT.md)",
              file=sys.stderr)
        return 2
    totals: dict[str, dict[str, int]] = {}
    with src.open() as fh:
        for row in csv.DictReader(fh):
            name = row["format"]
            t = totals.setdefault(name, {})
            for k in ("codes", "canonical", "noncanonical", "below_double_resolution",
                      "redundant_zero", "ring_zero", "body_in_zone", "reserved_body",
                      "inf_payload", "nan_codes"):
                t[k] = t.get(k, 0) + int(row[k])
    rows = []
    for name, t in totals.items():
        distinct = t["canonical"] + t["below_double_resolution"] + 1        # + one zero
        mx, mn = format_limits(name)
        rows.append({
            "format": name,
            "bits": 32,
            "codes": t["codes"],
            "canonical_finite": t["canonical"],
            "below_double": t["below_double_resolution"],
            "duplicate_codes": t["noncanonical"],
            "redundant_zero": t["redundant_zero"],
            "distinct_finite": distinct,
            "values_per_bit": f"{math.log2(distinct) / 32:.6f}",
            "max_finite": f"{float(mx):.6e}",
            "min_subnormal": f"{float(mn):.6e}",
            "dynamic_range_bits": f"{math.log2(mx.numerator / mn.numerator) + math.log2(mn.denominator / mx.denominator):.1f}",
        })
    order = ["a21h", "a21h_n9", "a21", "a21_fix", "a22", "a23"]
    rows.sort(key=lambda r: order.index(r["format"]) if r["format"] in order else 99)
    with (OUT / "memory.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(f"{r['format']:9s} distinct={r['distinct_finite']:>12d} "
              f"max={r['max_finite']:>11s} min_sub={r['min_subnormal']:>10s} "
              f"range_bits={r['dynamic_range_bits']:>6s}")
    print(f"wrote {OUT / 'memory.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
