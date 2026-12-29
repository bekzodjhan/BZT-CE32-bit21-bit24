#!/usr/bin/env python3
"""BZT-CE32 v1.4 accuracy benchmark — exact reference, one shared input set for every format.

    python3 benchmarks/v1_accuracy.py            # full pass
    python3 benchmarks/v1_accuracy.py --quick    # smaller pass for a fast check

Writes:
    results/ce32_v1/accuracy.csv            per (dataset, format)
    results/ce32_v1/accuracy_by_binade.csv  per exponent bucket, primary + oracle + baselines
    results/ce32_v1/accuracy_by_gap.csv     near-integer error as a function of the gap

The reference is the input `Fraction` itself: an error is the exact difference between the
decoded rational and the input rational. Nothing is compared through binary64 until the CSV is
written.
"""
from __future__ import annotations

import argparse
import csv
import pathlib
import sys
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import v1_inputs
from bzt_ce32.v1 import FORMATS, PRIMARY, ALTERNATIVE, ORACLE, V14, V14_ALT


class _F64:
    """IEEE binary64 as a format under test: the exact rational rounded to 53 bits."""

    name = "float64"
    bits = 64

    def encode(self, x):
        return float(x)                       # correctly rounded from the exact Fraction

    def decode(self, code):
        return Fraction(code)                 # exact


FORMATS["float64"] = _F64()

OUT = HERE.parent / "results" / "v1.4"
COMPARE = [V14, V14_ALT, PRIMARY, ALTERNATIVE, "a21", "a21_fix", ORACLE, "float64",
           "posit32_es2", "q16.16"]


def _num(v: Fraction) -> str:
    return f"{float(v):.6e}"


def _pct(xs: list[Fraction], q: float) -> Fraction:
    if not xs:
        return Fraction(0)
    ordered = sorted(xs)
    idx = min(len(ordered) - 1, max(0, int(round(q * (len(ordered) - 1)))))
    return ordered[idx]


def measure(fmt, values: list[Fraction]) -> dict:
    abs_err: list[Fraction] = []
    rel_err: list[Fraction] = []
    exact = overflow = underflow = nan_out = 0
    for x in values:
        code = fmt.encode(x)
        dec = fmt.decode(code)
        if isinstance(dec, float):                     # only inf/nan are floats here
            if dec != dec:
                nan_out += 1
                continue
            if dec in (float("inf"), float("-inf")):
                overflow += 1
                continue
            dec = Fraction(dec)                        # e.g. posit32's +0
        err = abs(dec - x)
        if x == 0:
            if err == 0:
                exact += 1
                abs_err.append(err)
            continue
        if dec == 0:
            underflow += 1
            continue
        if err == 0:
            exact += 1
        abs_err.append(err)
        rel_err.append(err / abs(x))
    used = len(abs_err)
    mean_abs = sum(abs_err, Fraction(0)) / used if used else Fraction(0)
    mean_rel = sum(rel_err, Fraction(0)) / used if used else Fraction(0)
    return {
        "n": len(values),
        "n_used": used,
        "exact": exact,
        "overflow": overflow,
        "underflow": underflow,
        "nan": nan_out,
        "max_abs": max(abs_err) if abs_err else Fraction(0),
        "mean_abs": mean_abs,
        "median_abs": _pct(abs_err, 0.5),
        "max_rel": max(rel_err) if rel_err else Fraction(0),
        "mean_rel": mean_rel,
        "p90_rel": _pct(rel_err, 0.90),
        "p99_rel": _pct(rel_err, 0.99),
        "p999_rel": _pct(rel_err, 0.999),
    }


def binade_of(x: Fraction) -> int:
    a = abs(x)
    if a == 0:
        return 0
    e = 0
    while a >= 2:
        a /= 2
        e += 1
    while a < 1:
        a *= 2
        e -= 1
    return e


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()
    n = 250 if args.quick else 1000

    from bzt_ce32.v14 import A21H14

    inputs = v1_inputs.all_inputs(n=n, zone=A21H14.zone, fmt=A21H14)
    OUT.mkdir(parents=True, exist_ok=True)

    fields = ["dataset", "format", "n", "n_used", "exact", "overflow", "underflow", "nan",
              "max_abs", "mean_abs", "median_abs", "max_rel", "mean_rel", "p90_rel",
              "p99_rel", "p999_rel"]
    rows = []
    for ds, values in inputs.items():
        for name in COMPARE:
            m = measure(FORMATS[name], values)
            rows.append({"dataset": ds, "format": name,
                         **{k: (m[k] if k in ("n", "n_used", "exact", "overflow",
                                              "underflow", "nan") else _num(m[k]))
                            for k in fields if k != "dataset" and k != "format"}})
    with (OUT / "accuracy.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {OUT / 'accuracy.csv'} ({len(rows)} rows)")

    # ---- error per exponent bucket -------------------------------------------------
    buckets: dict[int, list[Fraction]] = {}
    for x in inputs["binade_1p1"]:
        buckets.setdefault(binade_of(x), []).append(x)
    bin_rows = []
    for e in sorted(buckets):
        vals = buckets[e]
        row = {"binade": e, "n": len(vals)}
        for name in (V14, V14_ALT, PRIMARY, ALTERNATIVE, ORACLE, "float64", "posit32_es2",
                     "q16.16"):
            m = measure(FORMATS[name], vals)
            row[f"{name}_max_rel"] = _num(m["max_rel"])
            row[f"{name}_exact"] = m["exact"]
        bin_rows.append(row)
    bfields = ["binade", "n"] + [f"{n_}_{k}" for n_ in
                                 (V14, V14_ALT, PRIMARY, ALTERNATIVE, ORACLE, "float64",
                                  "posit32_es2", "q16.16")
                                 for k in ("max_rel", "exact")]
    with (OUT / "accuracy_by_binade.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=bfields)
        w.writeheader()
        w.writerows(bin_rows)
    print(f"wrote {OUT / 'accuracy_by_binade.csv'} ({len(bin_rows)} rows)")

    # ---- error against the gap to the nearest integer -------------------------------
    gaps = [Fraction(1, 10 ** 9), Fraction(1, 10 ** 8), Fraction(1, 10 ** 7),
            Fraction(1, 10 ** 6), Fraction(1, 10 ** 5), Fraction(1, 10 ** 4),
            Fraction(1, 1000), Fraction(1, 100), Fraction(1, 20), Fraction(1, 10),
            Fraction(1, 4), Fraction(1, 2)]
    gap_rows = []
    for g in gaps:
        vals = [Fraction(nn) + g for nn in (1, 3, 7, 15, 31, 63, 100, 127)]
        vals += [Fraction(nn) - g for nn in (2, 4, 8, 16, 32, 64, 101, 128)]
        vals = [v for v in vals if v > 0]
        row = {"gap": _num(g), "n": len(vals)}
        for name in (V14, V14_ALT, PRIMARY, ALTERNATIVE, ORACLE, "float64", "posit32_es2",
                     "q16.16"):
            m = measure(FORMATS[name], vals)
            row[f"{name}_max_abs"] = _num(m["max_abs"])
            row[f"{name}_max_rel"] = _num(m["max_rel"])
        gap_rows.append(row)
    gfields = ["gap", "n"] + [f"{n_}_{k}" for n_ in
                              (V14, V14_ALT, PRIMARY, ALTERNATIVE, ORACLE, "float64",
                               "posit32_es2", "q16.16")
                              for k in ("max_abs", "max_rel")]
    with (OUT / "accuracy_by_gap.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=gfields)
        w.writeheader()
        w.writerows(gap_rows)
    print(f"wrote {OUT / 'accuracy_by_gap.csv'} ({len(gap_rows)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
