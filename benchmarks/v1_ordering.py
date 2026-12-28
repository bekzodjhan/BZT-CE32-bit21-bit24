#!/usr/bin/env python3
"""BZT-CE32 v1 ordering and reliability checks.

    python3 benchmarks/v1_ordering.py

Writes results/ce32_v1/ordering.csv:

    format, check, n, violations, note

Checks
  class_order     inside one class the raw code order is the numeric order (positive half
                  ascending, negative half descending). This is the property the exhaustive
                  sweep checks over every code; here it is re-checked on a 200k sample so the
                  Python path is covered too.
  encode_monotone x1 < x2 must give decode(encode(x1)) <= decode(encode(x2)): rounding is
                  monotone across class boundaries (SPEC §8). Raw *code* order is not
                  sortable and cannot be tested this way (Proposition 2).
  roundtrip       encode(decode(encode(x))) == encode(x) for 100k values (canonical fixpoint).
  random_codes    every one of 200k random 32-bit codes decodes without an exception.
"""
from __future__ import annotations

import csv
import math
import pathlib
import random
import sys
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from bzt_ce32.v1 import FORMATS, PRIMARY, ALTERNATIVE

OUT = HERE.parent / "results" / "ce32_v1"


def rank(v) -> Fraction:
    if isinstance(v, float):
        if v != v:
            return Fraction(0)                       # NaN sorts at the origin, never used
        return Fraction(10) ** 400 if v > 0 else -Fraction(10) ** 400
    return v


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(31337)
    rows = []
    for name in (PRIMARY, ALTERNATIVE, "a21", "a21_fix"):
        f = FORMATS[name]
        codes = [rng.getrandbits(32) for _ in range(200000)]

        # within-class order: group by (sign, class), sort by payload, compare values
        groups: dict[tuple[int, int], list[tuple[int, Fraction]]] = {}
        for c in codes:
            cls = (c >> 29) & 3
            if cls == 3:
                continue
            sgn = (c >> 31) & 1
            groups.setdefault((sgn, cls), []).append((c & 0x1FFFFFFF, rank(f.decode(c))))
        viol = 0
        for (sgn, _cls), items in groups.items():
            items.sort(key=lambda t: t[0])
            prev = None
            for _, v in items:
                if prev is not None:
                    if (sgn == 0 and v < prev) or (sgn == 1 and v > prev):
                        viol += 1
                prev = v
        rows.append({"format": name, "check": "class_order", "n": len(codes),
                     "violations": viol, "note": "within a class, code order is value order"})

        # rounding is monotone
        viol = 0
        for _ in range(100000):
            a = Fraction(rng.randrange(-10 ** 6, 10 ** 6), 10 ** 6)
            b = a + Fraction(rng.randrange(1, 10 ** 6), 10 ** 6)
            if rank(f.decode(f.encode(a))) > rank(f.decode(f.encode(b))):
                viol += 1
        rows.append({"format": name, "check": "encode_monotone", "n": 100000,
                     "violations": viol, "note": "x1 < x2 => F(x1) <= F(x2)"})

        # canonical fixpoint
        viol = 0
        for _ in range(100000):
            x = Fraction(rng.randrange(-127 * 10 ** 6, 127 * 10 ** 6), 10 ** 6)
            c = f.encode(x)
            if f.encode(f.decode(c)) != c:
                viol += 1
        rows.append({"format": name, "check": "roundtrip", "n": 100000,
                     "violations": viol, "note": "encode(decode(encode(x))) == encode(x)"})

        # total decode
        bad = 0
        for c in codes:
            try:
                f.decode(c)
            except Exception:                        # noqa: BLE001 - the point is totality
                bad += 1
        rows.append({"format": name, "check": "random_codes", "n": len(codes),
                     "violations": bad, "note": "decode is total over 2^32"})

    with (OUT / "ordering.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(f"{r['format']:9s} {r['check']:13s} n={r['n']:>7d} violations={r['violations']}")
    print(f"wrote {OUT / 'ordering.csv'}")
    return 0 if all(r["violations"] == 0 for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
