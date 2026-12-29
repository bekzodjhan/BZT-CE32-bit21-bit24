#!/usr/bin/env python3
"""BZT-CE32 v1.4 ordering — within-class order, encode monotonicity, sort_key, order_key.

    python3 benchmarks/v14_ordering.py

Writes results/v1.4/ordering.csv with one row per (format, check):

    class_order          within a class, ascending code = ascending value
    encode_monotone      x1 < x2  =>  F(x1) <= F(x2)
    roundtrip            encode(decode(encode(x))) == encode(x)
    random_codes         decode is total over random 32-bit codes
    order_key_inversions sorting by order_key is NOT the value order across classes
    sort_key_order       sorting by sort_key IS the value order (v1.4 only)
    sort_key_vs_double   pairs that sort_key separates and binary64 cannot
"""
from __future__ import annotations

import csv
import pathlib
import random
import sys
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from bzt_ce32.v1 import FORMATS, V14, V14_ALT                      # noqa: E402
from bzt_ce32.v14 import A21H14, order_key, sort_key              # noqa: E402

OUT = HERE.parent / "results" / "v1.4"
FMT_LIST = (V14, V14_ALT, "a21h", "a21")
N_SAMPLE = 100_000


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(20261228)
    rows = []

    for name in FMT_LIST:
        f = FORMATS[name]
        codes = [rng.getrandbits(32) for _ in range(N_SAMPLE)]

        groups: dict[tuple[int, int], list[tuple[int, Fraction]]] = {}
        for c in codes:
            cls = (c >> 29) & 3
            if cls == 3:
                continue
            v = f.decode(c)
            if isinstance(v, float):
                continue
            groups.setdefault(((c >> 31) & 1, cls), []).append((c & 0x1FFFFFFF, v))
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

        viol = 0
        for _ in range(N_SAMPLE):
            a = Fraction(rng.randrange(-10 ** 6, 10 ** 6), 10 ** 6)
            b = a + Fraction(rng.randrange(1, 10 ** 6), 10 ** 6)
            va, vb = f.decode(f.encode(a)), f.decode(f.encode(b))
            if isinstance(va, Fraction) and isinstance(vb, Fraction) and va > vb:
                viol += 1
        rows.append({"format": name, "check": "encode_monotone", "n": N_SAMPLE,
                     "violations": viol, "note": "x1 < x2 => F(x1) <= F(x2)"})

        viol = 0
        for _ in range(N_SAMPLE):
            x = Fraction(rng.randrange(-127 * 10 ** 6, 127 * 10 ** 6), 10 ** 6)
            c = f.encode(x)
            v = f.decode(c)
            if isinstance(v, Fraction):
                if f.encode(v, negative_zero=bool(c & 0x80000000)) != c:
                    viol += 1
        rows.append({"format": name, "check": "roundtrip", "n": N_SAMPLE,
                     "violations": viol, "note": "encode(decode(encode(x))) == encode(x)"})

        bad = 0
        for c in codes:
            try:
                f.decode(c)
            except Exception:                        # noqa: BLE001 - the point is totality
                bad += 1
        rows.append({"format": name, "check": "random_codes", "n": len(codes),
                     "violations": bad, "note": "decode is total over 2^32"})

        # order_key is a within-class key only: count cross-class inversions
        pair = sorted(codes, key=order_key)
        inversions = 0
        prev = None
        for c in pair:
            v = f.decode(c)
            if not isinstance(v, Fraction):
                continue
            if prev is not None and prev > v:
                inversions += 1
            prev = v
        rows.append({"format": name, "check": "order_key_inversions", "n": len(codes),
                     "violations": inversions,
                     "note": "sorting codes by order_key is not the value order (F-A2)"})

    for name, fmt in ((V14, A21H14), (V14_ALT, FORMATS[V14_ALT].fmt)):
        codes = [fmt.encode(Fraction(rng.randrange(-10 ** 7, 10 ** 7), 2 ** rng.randrange(0, 12)))
                 for _ in range(N_SAMPLE)]
        ordered = sorted(codes, key=lambda c: sort_key(c, fmt))
        viol = 0
        prev = None
        for c in ordered:
            v = fmt.decode_frac(c)
            if isinstance(v, Fraction):
                if prev is not None and prev > v:
                    viol += 1
                prev = v
        rows.append({"format": name, "check": "sort_key_order", "n": len(codes),
                     "violations": viol,
                     "note": "sorting codes by sort_key is the exact value order"})

        # how many adjacent pairs does binary64 fail to separate? The random sample is mostly
        # outside the zone, so scan a dense block of hull codes at n = 127 as well.
        probe = ordered + [(0 << 29) | (127 << fmt.F) | r for r in range(0, 20000)]
        probe.sort(key=lambda c: sort_key(c, fmt))
        finer = 0
        unsep = 0
        for a, b in zip(probe, probe[1:]):
            va, vb = fmt.decode_frac(a), fmt.decode_frac(b)
            if not (isinstance(va, Fraction) and isinstance(vb, Fraction)) or va == vb:
                continue
            finer += 1
            if float(va) == float(vb):
                unsep += 1
        rows.append({"format": name, "check": "sort_key_vs_double", "n": finer,
                     "violations": 0,
                     "note": f"{unsep} adjacent canonical pairs are equal in binary64 but "
                             f"distinct in the format (L-3)"})

    with (OUT / "ordering.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(f"{r['format']:11s} {r['check']:20s} n={r['n']:>7d} violations={r['violations']}")
    print(f"wrote {OUT / 'ordering.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
