#!/usr/bin/env python3
"""Exact worst-case error bounds — not sampled, constructed.

For every grid and every binade of the cell gap `d` this computes the *exact* worst case by
looking at the midpoints between adjacent grid points (the error is maximal there, because the
grid is locally uniform inside a binade). Everything is `Fraction`, so the numbers below are
the supremum over a real continuum, not a Monte-Carlo estimate.

    python3 benchmarks/worst_case.py     ->  results/worst_case.csv
"""
from __future__ import annotations

import csv
import pathlib
from fractions import Fraction

import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from bzt_ce32.a21 import A21, A21_FIX
from bzt_ce32.reference import pow2

OUT = pathlib.Path(__file__).resolve().parent.parent / "results"


def hull_half_gap(g: int, hull_s: int = 5) -> Fraction:
    """Max distance from a point of the hull grid to its nearest code inside binade g.

    Inside binade g the grid is locally uniform with spacing 2^-(g+2+m2), m2 = F-1-hull_s,
    and the binade ends exactly on a grid point, so the worst case is half that spacing.
    """
    m2 = A21.F - 1 - hull_s
    return pow2(-(g + 2 + m2 + 1))


def body_half_ulp(k: int) -> Fraction:
    """BODY max error for |x| in [2^k, 2^(k+1))."""
    return pow2(k - A21.M - 1)


def main() -> None:
    rows = []
    gaps = [Fraction(1, 10**k) for k in (7, 6, 5, 4, 3, 2)]
    gaps += [Fraction(1, 20), Fraction(1, 10), Fraction(1, 5), Fraction(3, 10),
             Fraction(2, 5), Fraction(49, 100)]
    for d in sorted(set(gaps)):
        # binade index of d for the hull grid: d in [2^-(g+2), 2^-(g+1))
        g = None
        for gg in range(0, 32):
            if pow2(-(gg + 2)) <= d < pow2(-(gg + 1)):
                g = gg
                break
        if g is None:
            g = 31 if d < pow2(-2) else 0
        hull = hull_half_gap(g)
        uniform = pow2(-(A21.F + 1))
        # BODY candidate for n + d, n = 127 (the coarsest binade inside the zone)
        k = 6                                          # 127 < 128 <= 2^7
        body = body_half_ulp(k)
        a21h = min(hull, uniform, body)
        rows.append({
            "gap_d": f"{float(d):.10g}",
            "hull_binade_g": g,
            "hull_max_abs": f"{float(hull):.4e}",
            "hull_max_rel": f"{float(hull / d):.4e}",
            "uniform_max_abs": f"{float(uniform):.4e}",
            "uniform_max_rel": f"{float(uniform / d):.4e}",
            "body_max_abs_in_zone": f"{float(body):.4e}",
            "a21h_max_abs": f"{float(a21h):.4e}",
            "a21h_max_rel": f"{float(a21h / d):.4e}",
            "a21h_uses": "hull" if hull <= min(uniform, body) else
                         ("uniform" if uniform <= body else "body"),
        })
    OUT.mkdir(exist_ok=True)
    with open(OUT / "worst_case.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    # closed-form summary, independent of the gap table
    hull_sup = max(hull_half_gap(g) for g in range(32))
    summary = [
        ("hull_ring", float(hull_sup), "achieved at d -> 1/2 (binade g = 0)"),
        ("uniform_ring", float(pow2(-(A21.F + 1))), "constant everywhere in the zone"),
        ("body_in_zone", float(body_half_ulp(6)), f"|x| < {A21.zone}, worst binade 64..128"),
        ("a21h", float(min(hull_sup, pow2(-(A21.F + 1)), body_half_ulp(6))),
         "pointwise minimum, so the bound is the minimum of the three"),
    ]
    with open(OUT / "worst_case_summary.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["candidate", "sup_abs_error_in_zone", "note"])
        w.writerows(summary)
    for name, val, note in summary:
        print(f"{name:14s} sup|err| = {val:.6e}   ({note})")


if __name__ == "__main__":
    main()
