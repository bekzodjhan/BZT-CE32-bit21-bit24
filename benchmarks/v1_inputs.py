"""Shared, deterministic v1 input sets (docs/DESIGN_v1_proposal.md §6).

Every reference value is an exact `Fraction`. Nothing here goes through binary64 on the way
in, so a format is never charged for a rounding it did not commit. Inputs are generated from
a fixed seed, so two runs produce identical CSVs.
"""
from __future__ import annotations

import pathlib
import sys
from fractions import Fraction

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

SEED = 20261228


def _lcg(seed: int):
    state = seed & ((1 << 64) - 1)

    def nxt() -> int:
        nonlocal state
        state = (state * 6364136223846793005 + 1442695040888963407) & ((1 << 64) - 1)
        return state >> 11

    return nxt


def _uniform(n: int, lo: Fraction, hi: Fraction, rnd) -> list[Fraction]:
    span = hi - lo
    return [lo + span * Fraction(rnd(), 1 << 53) for _ in range(n)]


def datasets(n: int = 1000, zone: int = 128) -> dict[str, list[Fraction]]:
    """Named input sets. `zone` is the primary format's zone (N=7 -> 128)."""
    rnd = _lcg(SEED)
    out: dict[str, list[Fraction]] = {}

    out["uniform_pm1"] = _uniform(n, Fraction(-1), Fraction(1), rnd)
    out["uniform_pm128"] = _uniform(n, Fraction(-zone), Fraction(zone), rnd)

    decades = []
    for _ in range(n):
        k = rnd() % 17 - 8                                  # 10^-8 .. 10^8
        m = Fraction(rnd() % 1000 + 1, 1000)
        mag = Fraction(10) ** k if k >= 0 else Fraction(1, 10 ** (-k))
        decades.append(m * mag * (1 if rnd() & 1 else -1))
    out["loguniform_pm8dec"] = decades

    gaps = [Fraction(0), Fraction(1, 10 ** 9), Fraction(-1, 10 ** 9), Fraction(1, 10 ** 7),
            Fraction(-1, 10 ** 7), Fraction(1, 10 ** 6), Fraction(1, 10 ** 4),
            Fraction(-1, 10 ** 4), Fraction(1, 1000), Fraction(-1, 1000),
            Fraction(1, 100), Fraction(1, 10), Fraction(1, 4), Fraction(1, 2)]
    near = []
    for _ in range(n):
        whole = rnd() % zone + 1
        d = gaps[rnd() % len(gaps)]
        v = whole + d
        near.append(v if rnd() & 1 else -v)
    out["near_integer"] = near

    market = []
    for _ in range(n):
        whole = rnd() % zone + 1
        cents = rnd() % 100
        v = whole + Fraction(cents, 100)
        market.append(v if rnd() & 1 else -v)
    out["market_cents"] = market

    boundary = [
        Fraction(0), Fraction(1), Fraction(-1),
        Fraction(1) - Fraction(1, 2 ** 30), Fraction(1) + Fraction(1, 2 ** 30),
        Fraction(2), Fraction(-2), Fraction(1, 2), Fraction(-1, 2),
        Fraction(zone) - Fraction(1, 10 ** 4), Fraction(zone), Fraction(-zone),
        Fraction(zone) + Fraction(1, 2), Fraction(zone) * 2, Fraction(511) + Fraction(999, 1000),
        Fraction(512), Fraction(513), Fraction(1, 2 ** 126), Fraction(1, 2 ** 147),
        Fraction(1, 2 ** 148), (2 - Fraction(1, 2 ** 21)) * Fraction(2) ** 127,
        Fraction(2) ** 128, Fraction(2) ** -160, Fraction(10) ** -8, Fraction(10) ** 8,
    ]
    out["boundary"] = boundary

    exact_binades = []
    for e in range(-145, 128, 3):
        v = Fraction(3, 2) * (Fraction(2) ** e)
        exact_binades.append(v)
        exact_binades.append(-v)
    out["binade_exact"] = exact_binades

    # 1.1 * 2^e: an infinite binary expansion, so every format has to round it
    generic = []
    for e in range(-145, 128, 1):
        v = Fraction(11, 10) * (Fraction(2) ** e)
        generic.append(v)
    out["binade_1p1"] = generic

    return out


def uniform_midpoints(fmt, n_cells: int = 200) -> list[Fraction]:
    """Exact midpoints of adjacent uniform-ring codes: the true worst case (2^-(F+1))."""
    out = []
    for k in range(n_cells):
        n = 1 + (k * 7) % (fmt.zone - 1)
        r = (k * 2654435761) % ((1 << fmt.F) - 1)
        code = (2 << 29) | (n << fmt.F) | r
        v1 = fmt.decode_frac(code)
        v2 = fmt.decode_frac(code + 1)
        if isinstance(v1, float) or isinstance(v2, float):
            continue
        out.append((v1 + v2) / 2)
    return out


def midpoint_values(n_cells: int = 200, fmt=None) -> list[Fraction]:
    """Exact midpoints of adjacent canonical codes: the worst case of a uniform grid.

    Built by walking the code space of `fmt` upward, which needs no knowledge of the grid.
    """
    if fmt is None:
        from bzt_ce32.a21 import A21H as _default

        fmt = _default
    out = []
    code = fmt.encode_frac(Fraction(1))
    prev = fmt.decode_frac(code)
    steps = 0
    while steps < n_cells:
        code = (code + 1) & 0x7FFFFFFF
        val = fmt.decode_frac(code)
        if isinstance(val, float) or isinstance(prev, float):
            prev = val
            continue
        if val > prev:
            out.append((val + prev) / 2)
            steps += 1
        prev = val
    return out


def all_inputs(n: int = 1000, zone: int = 128, fmt=None) -> dict[str, list[Fraction]]:
    out = datasets(n=n, zone=zone)
    out["hull_midpoints"] = midpoint_values(200, fmt)
    out["uniform_midpoints"] = uniform_midpoints(fmt, 200)
    return out
