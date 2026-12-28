#!/usr/bin/env python3
"""Bit-budget sweep: is the 8/21 + 7/22 split the right one?

The format spends 29 payload bits. Two independent splits are possible:

    BODY : E scale bits  + M significand bits   (E + M = 29)
    RING : N nucleus bits + F ring bits         (N + F = 29)

with the zone = 2^N. The natural pairing is N = E-1 (the zone must be reachable by BODY) and
E = 8 reproduces binary32's exponent range. This script measures, for every E in 5..12, the
four things that trade off against each other, exactly:

    uniform_max_abs = 2^-(F+1)                (mid-cell floor)
    hull_sup_abs    = 2^-(F-3)                (worst case at the cell centre)
    body_rel        = 2^-(M+1)                (relative precision outside the zone)
    zone / max_finite                          (where the ring applies at all)

    python3 benchmarks/split_sweep.py    ->  results/split_sweep.csv
"""
from __future__ import annotations

import csv
import pathlib
import sys
from fractions import Fraction

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from bzt_ce32.reference import pow2  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parent.parent / "results"
PAYLOAD = 29


def measure(E: int, hull_s: int = 5) -> dict:
    M = PAYLOAD - E
    N = E - 1
    F = PAYLOAD - N
    uniform = pow2(-(F + 1))
    hull = pow2(-(F - 3))                   # half the coarsest (g = 0) hull spacing
    body_rel = pow2(-(M + 1))
    bias = (1 << (E - 1)) - 1
    max_scale = (1 << E) - 2
    max_finite = pow2(max_scale - bias) * (2 - pow2(-M))
    return {
        "E": E, "M": M, "N": N, "F": F,
        "zone": 1 << N,
        "uniform_max_abs": float(uniform),
        "hull_sup_abs": float(hull),
        "body_rel": float(body_rel),
        "max_finite": float(max_finite) if max_finite < 2**1000 else float("inf"),
        "max_finite_log2": (max_scale - bias),
        "exponent_range": max_scale - bias,
        "near_int_1e-7_abs": float(min(hull, uniform)),
        "near_int_1e-2_abs": float(min(hull, uniform)),
    }


def pareto(rows, keys) -> list:
    """Rows not dominated on `keys` (all minimised)."""
    front = []
    for r in rows:
        dominated = False
        for o in rows:
            if o is r:
                continue
            if all(o[k] <= r[k] for k in keys) and any(o[k] < r[k] for k in keys):
                dominated = True
                break
        if not dominated:
            front.append(r)
    return front


def main() -> None:
    rows = [measure(E) for E in range(5, 13)]
    OUT.mkdir(exist_ok=True)
    with open(OUT / "split_sweep.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{'E':>2} {'M':>3} {'N':>2} {'F':>3} {'zone':>5} {'uniform':>10} {'hull':>10} "
          f"{'body_rel':>9} {'max_finite':>11}")
    for r in rows:
        print(f"{r['E']:>2} {r['M']:>3} {r['N']:>2} {r['F']:>3} {r['zone']:>5} "
              f"{r['uniform_max_abs']:>10.2e} {r['hull_sup_abs']:>10.2e} "
              f"{r['body_rel']:>9.2e} {r['max_finite']:>11.3e}")
    keys = ("uniform_max_abs", "hull_sup_abs", "body_rel")
    front = pareto(rows, keys)
    print("\nPareto front on (uniform, hull, body_rel) — the splits nothing else beats:")
    for r in front:
        print(f"  E={r['E']} M={r['M']} N={r['N']} F={r['F']}  "
              f"uniform={r['uniform_max_abs']:.2e} hull={r['hull_sup_abs']:.2e} "
              f"body_rel={r['body_rel']:.2e} zone={r['zone']}")

    # decisive question: for a drop-in binary32 replacement the exponent range must cover
    # binary32's 127..-126, and range is bought with accuracy, so the smallest E that meets
    # the range requirement is the accuracy optimum among the admissible splits.
    need = 127
    ok = [r for r in rows if r["exponent_range"] >= need]
    print(f"\nsplits that cover binary32's exponent range (>= {need}): "
          f"{[r['E'] for r in ok]}")
    if ok:
        best = min(ok, key=lambda r: (r["uniform_max_abs"], r["hull_sup_abs"]))
        print(f"  most accurate of them: E={best['E']} M={best['M']} N={best['N']} "
              f"F={best['F']} uniform={best['uniform_max_abs']:.2e} "
              f"hull={best['hull_sup_abs']:.2e} body_rel={best['body_rel']:.2e} "
              f"max_finite={best['max_finite']:.3e}")
        print("  -> E=8 is forced by the range requirement and it is the accuracy optimum "
              "among the admissible splits, which is why A21H uses it.")
    # the decisive constraint: F is what buys the near-integer win, M is what buys relative
    # precision outside the zone, and E is what buys range. Print the crossover explicitly.
    best_mid = min(rows, key=lambda r: r["uniform_max_abs"])
    best_rel = max(rows, key=lambda r: 1 / r["body_rel"])
    print(f"\nbest mid-cell floor: E={best_mid['E']} (uniform={best_mid['uniform_max_abs']:.2e})")
    print(f"best BODY relative precision: E={best_rel['E']} M={best_rel['M']} "
          f"(body_rel={best_rel['body_rel']:.2e})")
    print("A21/A21H is E=8: zone 128 covers every practical price/quantity range for coins "
          "priced below 128 USDT and keeps M=21 >= binary32's 24 minus the 2 class bits + 1.")


if __name__ == "__main__":
    main()
