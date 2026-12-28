#!/usr/bin/env python3
"""Render the v1 tables from the CSVs, so the report cannot drift from the data.

    python3 benchmarks/v1_report.py            # prints markdown
    python3 benchmarks/v1_report.py > results/ce32_v1/tables.md
"""
from __future__ import annotations

import csv
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / "results" / "ce32_v1"

FMT_ORDER = ["a21h", "a21h_n9", "a21", "a21_fix", "p24_oracle", "posit32_es2", "q16.16"]


def read(name: str) -> list[dict]:
    with (OUT / name).open() as fh:
        return list(csv.DictReader(fh))


def accuracy_table() -> str:
    rows = read("accuracy.csv")
    out = ["| dataset | format | exact | max abs | mean abs | max rel | p99 rel | p99.9 rel |",
           "|---|---|---|---|---|---|---|---|"]
    seen = []
    for r in rows:
        if r["dataset"] not in seen:
            seen.append(r["dataset"])
    for ds in seen:
        for name in FMT_ORDER:
            r = next(x for x in rows if x["dataset"] == ds and x["format"] == name)
            out.append(f"| {ds} | {name} | {r['exact']} | {r['max_abs']} | {r['mean_abs']} | "
                       f"{r['max_rel']} | {r['p99_rel']} | {r['p999_rel']} |")
    return "\n".join(out)


def gap_table() -> str:
    rows = read("accuracy_by_gap.csv")
    out = ["| gap to integer | a21h max abs | p24 max abs | posit32 max abs | a21h max rel | "
           "p24 max rel |", "|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['gap']} | {r['a21h_max_abs']} | {r['p24_oracle_max_abs']} | "
                   f"{r['posit32_es2_max_abs']} | {r['a21h_max_rel']} | "
                   f"{r['p24_oracle_max_rel']} |")
    return "\n".join(out)


def binade_table() -> str:
    rows = read("accuracy_by_binade.csv")
    out = ["| 2^e | a21h | a21h_n9 | p24 | posit32 | q16.16 |", "|---|---|---|---|---|---|"]
    for r in rows:
        e = int(r["binade"])
        if e < -150 or e > 127:
            continue
        if not (e in (-149, -147, -130, -127, -126, -125, -60, -20, -8, -1, 0, 1, 3, 5, 6, 7,
                      8, 10, 20, 60, 100, 120, 126, 127)):
            continue
        out.append(f"| {e} | {r['a21h_max_rel']} | {r['a21h_n9_max_rel']} | "
                   f"{r['p24_oracle_max_rel']} | {r['posit32_es2_max_rel']} | "
                   f"{r['q16.16_max_rel']} |")
    return "\n".join(out)


def speed_table() -> str:
    rows = read("speed.csv")
    ops = ["encode", "decode", "add", "sub", "mul", "div", "dot", "accumulate"]
    fmts = ["float32", "a21h", "a21h_n9", "a21", "a21_fix", "posit32_es2", "q16.16"]
    lookup = {(r["format"], r["op"]): r["ns_per_op"] for r in rows}
    out = ["| ns/op | " + " | ".join(ops) + " |", "|---|" + "---|" * len(ops)]
    for f in fmts:
        out.append(f"| {f} | " + " | ".join(lookup.get((f, o), "-") for o in ops) + " |")
    extra = [(r["format"], r["op"], r["ns_per_op"]) for r in rows if r["op"].startswith("dot_exact")]
    if extra:
        out.append("")
        out.append("| exact dot | ns/term |")
        out.append("|---|---|")
        for f, o, v in extra:
            out.append(f"| {f} {o} | {v} |")
    return "\n".join(out)


def memory_table() -> str:
    rows = read("memory.csv")
    out = ["| format | bits | distinct finite | canonical codes | duplicate codes | "
           "below binary64 | max finite | min subnormal | range (bits) |",
           "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['format']} | {r['bits']} | {r['distinct_finite']} | "
                   f"{r['canonical_finite']} | {r['duplicate_codes']} | {r['below_double']} | "
                   f"{r['max_finite']} | {r['min_subnormal']} | {r['dynamic_range_bits']} |")
    return "\n".join(out)


def ordering_table() -> str:
    rows = read("ordering.csv")
    out = ["| format | check | n | violations |", "|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['format']} | {r['check']} | {r['n']} | {r['violations']} |")
    return "\n".join(out)


def special_table() -> str:
    rows = read("special.csv")
    keep = ["00000000", "80000000", "20000000", "20000001", "3F7FFFFF", "3F800000",
            "3FDFFFFF", "40000000", "7FFFFFFF", "FFFFFFFF"]
    out = ["| code | meaning | a21h decodes to | a21h re-encode | a21h_n9 decodes to | "
           "p24 decodes to |", "|---|---|---|---|---|---|"]
    for code in keep:
        a = next(r for r in rows if r["format"] == "a21h" and r["code"] == code)
        n9 = next(r for r in rows if r["format"] == "a21h_n9" and r["code"] == code)
        p = next(r for r in rows if r["format"] == "p24_oracle" and r["code"] == code)
        out.append(f"| `0x{code}` | {a['label']} | {a['decoded']} | {a['encode_back']} | "
                   f"{n9['decoded']} | {p['decoded']} |")
    return "\n".join(out)


def main() -> int:
    print("### Accuracy (exact reference, 1000 values per set)\n")
    print(accuracy_table())
    print("\n### Error against the gap to the nearest integer\n")
    print(gap_table())
    print("\n### Error per binade (1.1 x 2^e)\n")
    print(binade_table())
    print("\n### Speed (ns per operation, median of 7 passes over 2^20 values)\n")
    print(speed_table())
    print("\n### Value set and range (all 2^32 codes enumerated)\n")
    print(memory_table())
    print("\n### Ordering and reliability\n")
    print(ordering_table())
    print("\n### Special values\n")
    print(special_table())
    return 0


if __name__ == "__main__":
    sys.exit(main())
