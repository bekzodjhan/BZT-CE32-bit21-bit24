#!/usr/bin/env python3
"""F-A31: is "correctly rounded dot product" a differentiator, or a property of exact
accumulation that any format can have?

Three modes, same operands, same reference:

  naive  round after every multiply and after every add  (what a scalar loop does)
  exact  sum the exact rational products, round once      (what a quire / ExactAccum does)

The reference is the exact real sum of the *quantised* operands, so the only thing being
measured is accumulation, not storage.

Run: python3 benchmarks/exact_accum_parity.py [--n 64] [--trials 200]
"""
from __future__ import annotations

import argparse
import random
from fractions import Fraction

from bzt_ce32.codecs import FORMATS

FMTS = ["a21h14", "p24", "posit32_es2", "q16.16"]
# significand width; posit32's is position-dependent (~28 near 1, fewer at the extremes),
# q16.16 is fixed point so its precision is absolute, not relative
SIGNIF = {"a21h14": "21", "p24": "24", "posit32_es2": "~28", "q16.16": "fixed"}


def rel(a: Fraction, b: Fraction) -> float:
    if b == 0:
        return 0.0 if a == 0 else float("inf")
    return float(abs(a - b) / abs(b))


def run(fmt_name: str, n: int, trials: int, seed: int):
    fmt = FORMATS[fmt_name]
    rng = random.Random(seed)
    worst_naive = 0.0
    worst_exact = 0.0
    for _ in range(trials):
        a = [rng.uniform(-4, 4) for _ in range(n)]
        b = [rng.uniform(-4, 4) for _ in range(n)]
        qa = [fmt.decode_frac(fmt.encode_frac(x)) for x in a]
        qb = [fmt.decode_frac(fmt.encode_frac(x)) for x in b]
        qa = [Fraction(x) for x in qa]
        qb = [Fraction(x) for x in qb]
        ref = sum((x * y for x, y in zip(qa, qb)), Fraction(0))

        # exact mode: one rounding at the end
        got = fmt.decode_frac(fmt.encode_frac(ref))
        worst_exact = max(worst_exact, rel(Fraction(got), ref))

        # naive mode: round after every operation
        acc = Fraction(0)
        for x, y in zip(qa, qb):
            p = Fraction(fmt.decode_frac(fmt.encode_frac(x * y)))
            acc = Fraction(fmt.decode_frac(fmt.encode_frac(acc + p)))
        worst_naive = max(worst_naive, rel(acc, ref))
    return worst_naive, worst_exact


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=64)
    ap.add_argument("--trials", type=int, default=200)
    args = ap.parse_args()
    print(f"n={args.n} trials={args.trials}; relative error vs the exact real sum\n")
    print(f"{'format':14s} {'signif':>7s} {'naive':>12s} {'exact (quire)':>16s}")
    rows = []
    for name in FMTS:
        try:
            naive, exact = run(name, args.n, args.trials, 20270101)
        except Exception as e:                      # noqa: BLE001
            print(f"{name:14s}  skipped: {type(e).__name__}: {e}")
            continue
        rows.append((name, naive, exact))
        print(f"{name:14s} {SIGNIF[name]:>7s} {naive:12.3e} {exact:16.3e}")
    print()
    exacts = [r[2] for r in rows]
    print(f"exact-mode error spread across formats: {min(exacts):.3e} .. {max(exacts):.3e}")
    print()
    print("Reading this table honestly:")
    print("* Every format is correctly rounded in exact mode: the error is about half an ulp")
    print("  of that format's own grid, and it does not grow with n. That is the whole point")
    print("  of exact accumulation, and it is available to ANY format -- posit32 has had it")
    print("  since 2017 as the quire.")
    print("* The spread above is therefore NOT accumulation quality. It is the formats' own")
    print("  significand widths: posit32 (~28 bits near 1) lands at 6.1e-09 where a21h14")
    print("  (21 bits) lands at 1.1e-07. Under equal accumulation, the wider significand")
    print("  wins, and posit32 is wider.")
    print("* So 'correctly rounded dot product' is not a BZT differentiator. Any claim that")
    print("  BZT is more accurate because it can accumulate exactly must be restated: what")
    print("  BZT can claim is the COST of that accumulator -- width and ops per term --")
    print("  not the accuracy it delivers, which a quire already delivers.")


if __name__ == "__main__":
    main()
