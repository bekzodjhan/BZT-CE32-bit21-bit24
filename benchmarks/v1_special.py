#!/usr/bin/env python3
"""BZT-CE32 v1 special-value conformance.

    python3 benchmarks/v1_special.py

Writes results/ce32_v1/special.csv:
    format, code, label, decoded_bits, expected_bits, encode_back, match

and results/ce32_v1/oracle_check.csv: P24 (the binary32 oracle) against the hardware cast
`struct.unpack('f')` over a fixed code sample, plus every boundary code.
"""
from __future__ import annotations

import csv
import pathlib
import struct
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from bzt_ce32.v1 import FORMATS, PRIMARY, ALTERNATIVE, ORACLE

OUT = HERE.parent / "results" / "ce32_v1"

# (code, label) — the same table for every format; the meaning of a code differs per format
# but the boundary classes (+-0, inf, NaN) and the sign bit are shared by all of them.
CODES = [
    (0x00000000, "+0"),
    (0x80000000, "-0"),
    (0x20000000, "smallest subnormal (P24) / redundant +0 (A21 family)"),
    (0x20000001, "second subnormal"),
    (0x00000001, "smallest positive code"),
    (0x007FFFFF, "largest subnormal (P24)"),
    (0x00800000, "smallest normal (P24)"),
    (0x3F7FFFFF, "just below 1"),
    (0x3F800000, "1.0"),
    (0x3F800001, "1.0 + 1 ulp"),
    (0x3FDFFFFF, "largest finite of the A21 BODY class"),
    (0x3FFFFFFF, "reserved BODY exponent (A21) / just below 2 (P24)"),
    (0x40000000, "+2.0 (P24) / +inf (A21 class 10)"),
    (0x7F7FFFFF, "largest finite (P24)"),
    (0x7F800000, "+inf (P24)"),
    (0x7FFFFFFF, "NaN (P24 payload / canonical NaN of the A21 family)"),
    (0xFF800000, "-inf (P24)"),
    (0xFFFFFFFF, "NaN (sign 1)"),
    (0x141C5909, "ring n=80 hull residual (A21 family)"),
    (0x141C0000, "ring n=80 residual 0"),
]


def bits_of(v: float) -> str:
    return f"{struct.unpack('<Q', struct.pack('<d', v))[0]:016x}"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in (PRIMARY, ALTERNATIVE, "a21", "a21_fix", ORACLE, "posit32_es2", "q16.16"):
        f = FORMATS[name]
        for code, label in CODES:
            dec = f.decode_f64(code)
            enc = f.encode(dec) if dec == dec else None       # NaN cannot be encoded back
            rows.append({
                "format": name,
                "code": f"{code:08X}",
                "label": label,
                "decoded_bits": bits_of(dec),
                "decoded": repr(dec),
                "encode_back": f"{enc:08X}" if enc is not None else "-",
                "roundtrip": "-" if enc is None else int(enc == code),
            })
    with (OUT / "special.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {OUT / 'special.csv'} ({len(rows)} rows)")

    # ---- P24 oracle vs the hardware binary32 cast ----------------------------------
    p24 = FORMATS[ORACLE]
    codes = [c for c, _ in CODES]
    state = 0x243F6A8885A308D3

    def rnd() -> int:
        nonlocal state
        state = (state * 6364136223846793005 + 1442695040888963407) & ((1 << 64) - 1)
        return state >> 32

    codes += [rnd() & 0xFFFFFFFF for _ in range(200000)]
    bad = 0
    first_bad = ""
    for c in codes:
        hw = struct.unpack("<f", struct.pack("<I", c))[0]
        py = p24.decode_f64(c)
        if struct.pack("<d", hw) != struct.pack("<d", py) and not (hw != hw and py != py):
            bad += 1
            if not first_bad:
                first_bad = f"{c:08X}"
    enc_bad = 0
    for _ in range(20000):
        x = struct.unpack("<d", struct.pack("<Q", (rnd() << 32) | rnd()))[0]
        if x != x or abs(x) == float("inf"):
            continue
        try:
            hw = struct.unpack("<I", struct.pack("<f", x))[0]
        except OverflowError:                      # beyond binary32: hardware gives +-inf
            hw = 0x7F800000 | (0x80000000 if x < 0 else 0)
        py = p24.encode(x)
        if hw != py:
            enc_bad += 1
    with (OUT / "oracle_check.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["check", "n", "mismatches", "first"])
        w.writerow(["p24_decode_vs_hardware_f32", len(codes), bad, first_bad or "-"])
        w.writerow(["p24_encode_vs_hardware_f32", 20000, enc_bad, "-"])
    print(f"wrote {OUT / 'oracle_check.csv'}: decode mismatches={bad}, encode mismatches={enc_bad}")
    return 0 if bad == 0 and enc_bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
