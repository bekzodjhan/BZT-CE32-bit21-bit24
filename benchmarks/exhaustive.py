#!/usr/bin/env python3
"""Drive the exhaustive code-space verification of csrc/exhaustive over all 2^32 codes.

    python3 benchmarks/exhaustive.py            # ~2-4 min on 4 cores
    python3 benchmarks/exhaustive.py --stride 1 # also checks canonicality on every code
"""
import argparse
import concurrent.futures as cf
import csv
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
CSRC = HERE.parent / "csrc"
EXE = CSRC / "build" / "exhaustive"
OUT = HERE.parent / "results"
FIELDS = ["format", "shard", "shards", "stride", "codes", "canonical", "noncanonical",
          "redundant_zero", "checked_canonical", "below_double_resolution", "ring_zero",
          "body_in_zone", "reserved_body", "inf_payload", "nan_codes", "ring_uniform",
          "value_lost", "zero_sign_lost"]
# Redundant zero encodings, per format. In v1.3 BODY with scale 0 and fraction 0 decodes to
# +-0 (0x20000000 / 0xa0000000) while the encoder always emits 0x00000000 / 0x80000000, so
# there are exactly two. In v1.4 the canonical zero *is* 0x20000000 / 0xa0000000, so there
# are none. A single constant was right for one family and wrong for the other (F-A29).
EXPECTED_REDUNDANT_ZERO = {"a21": 2, "a21_fix": 2, "a22": 2, "a23": 2, "a21h": 2,
                           "a21h14": 0, "a21h14_n9": 0}

# Non-canonical codes that are *legal duplicate encodings*, not defects (audit F-A13): the
# ring/hull classes of a hybrid and the uniform ring of v1.4 can spell the same value twice.
# `value_lost` and `zero_sign_lost` are the counters that would catch a real defect; these
# numbers are a regression guard on the count, not a correctness claim. The driver used to
# assert `noncanonical == 0` for every format, which made it impossible to regenerate the
# v1.4 CSV at all -- the assert could never pass (F-A30).
EXPECTED_NONCANONICAL = {"a21": 0, "a21_fix": 0, "a22": 0, "a23": 0,
                         "a21h": 205783040, "a21h14": 205783040,
                         "a21h14_n9": 202440704}


def run(fmt: str, shard: int, shards: int, stride: int):
    out = subprocess.run([str(EXE), "--format", fmt, "--shard", str(shard), str(shards),
                          "--stride", str(stride)], capture_output=True, text=True, check=True)
    rows = list(csv.DictReader(out.stdout.splitlines()))
    if out.stderr:
        sys.stderr.write(out.stderr)
    return rows[0]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stride", type=int, default=61)
    ap.add_argument("--shards", type=int, default=4)
    ap.add_argument("--formats", default="a21,a21_fix,a22,a23")
    ap.add_argument("--out", default=str(OUT / "exhaustive.csv"))
    args = ap.parse_args()
    if not EXE.exists():
        sys.exit("build first: make -C csrc")
    fmts = args.formats.split(",")
    jobs = [(f, s, args.shards, args.stride) for f in fmts for s in range(args.shards)]
    rows = []
    with cf.ThreadPoolExecutor(max_workers=min(len(jobs), 4)) as ex:
        for r in ex.map(lambda j: run(*j), jobs):
            rows.append(r)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"{'format':10s} {'codes':>12s} {'canonical':>13s} {'checked':>13s} "
          f"{'ring_zero':>11s} {'body_in_zone':>12s}")
    for f in fmts:
        rs = [r for r in rows if r["format"] == f]
        tot = {k: sum(int(r[k]) for r in rs) for k in
               ("codes", "canonical", "noncanonical", "redundant_zero", "checked_canonical",
                "below_double_resolution", "ring_zero", "body_in_zone", "reserved_body",
                "inf_payload", "nan_codes", "value_lost", "zero_sign_lost")}
        assert tot["codes"] == 2 ** 32, tot
        print(f"{f:10s} {tot['codes']:12d} {tot['canonical']:13d} "
              f"{tot['checked_canonical']:13d} {tot['ring_zero']:11d} {tot['body_in_zone']:12d}"
              f"  below_double={tot['below_double_resolution']}")
        # The substantive invariants: a duplicate may differ in its code, never in its
        # value and never in the sign of its zero. Both counters are computed by the C
        # program; FIELDS used to drop them, so nothing ever asserted them (F-A28).
        assert tot["value_lost"] == 0, (f, tot)
        assert tot["zero_sign_lost"] == 0, (f, tot)
        if args.stride == 1:
            # exact counts are only meaningful when every code was visited
            assert tot["noncanonical"] == EXPECTED_NONCANONICAL[f], (f, tot)
            assert tot["redundant_zero"] == EXPECTED_REDUNDANT_ZERO[f], (f, tot)
        else:
            # canonicality is sampled 1-in-stride, so the counts are bounds, not values
            assert tot["noncanonical"] <= EXPECTED_NONCANONICAL[f], (f, tot)
            assert tot["redundant_zero"] <= EXPECTED_REDUNDANT_ZERO[f], (f, tot)
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
