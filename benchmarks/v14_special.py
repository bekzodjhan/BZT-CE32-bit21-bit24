#!/usr/bin/env python3
"""BZT-CE32 v1.4 special values — codes, signed zeros, infinities, subnormals, near-integers.

    python3 benchmarks/v14_special.py

Writes (results/v1.4/):
    special.csv         the boundary code table, one row per (format, code)
    special_values.csv  exact decimal inputs: code, class, exact absolute/relative error
    oracle_check.csv    P24 vs the hardware binary32 cast (decode and encode)

Every error is computed from exact rationals: the input is parsed from the decimal string, so
0.99 is 99/100 and never a binary64 approximation of it.
"""
from __future__ import annotations

import csv
import pathlib
import struct
import sys
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from bzt_ce32.v1 import ALTERNATIVE, FORMATS, ORACLE, PRIMARY, V14, V14_ALT  # noqa: E402
from bzt_ce32.v14 import A21H14                                               # noqa: E402

OUT = HERE.parent / "results" / "v1.4"
FMT_LIST = (V14, V14_ALT, PRIMARY, ALTERNATIVE, "a21", "a21_fix", ORACLE, "posit32_es2",
            "q16.16")

# the same codes for every format: the boundary classes and the sign bit are shared, the
# meaning of a payload differs per format
CODES = [
    (0x00000000, "+0 (ring)"),
    (0x80000000, "-0 (ring)"),
    (0x20000000, "canonical +0 (BODY)"),
    (0xA0000000, "canonical -0 (BODY)"),
    (0x20000001, "smallest positive subnormal"),
    (0x201FFFFF, "largest subnormal"),
    (0x20200000, "smallest normal"),
    (0x3FDFFFFF, "largest finite"),
    (0x3FE00000, "v1.4 +INF / v1.3 uniform 1.0"),
    (0xBFE00000, "v1.4 -INF"),
    (0x3FE00001, "v1.4 non-canonical +INF"),
    (0x40000000, "v1.4 redundant +0 (uniform) / v1.3 +INF"),
    (0x40400000, "v1.4 uniform 1.0 / v1.3 +INF"),
    (0x7FFFFFFF, "canonical NaN"),
    (0x60000000, "NaN payload 0"),
    (0xFFFFFFFF, "NaN, sign 1"),
    (0x1FFFFFBE, "largest hull ring value"),
    (0x141C5909, "ring n=80 hull residual"),
]

# exact decimal inputs; the strings are the values, not their binary64 approximations
VALUES = ["0", "-0", "0.99", "0.999", "0.999999", "0.9999999", "1", "1.000001",
          "1.0000001", "1.00000001", "-0.999999", "1.5", "64.3", "127.999999", "128",
          "128.000001", "-128.5", "3.4e38", "1e-45", "-1e-45", "1e38", "2e-147"]


def bits_of(v: float) -> str:
    return f"{struct.unpack('<Q', struct.pack('<d', v))[0]:016x}"


def num(x: Fraction) -> str:
    return f"{float(x):.6e}"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    rows = []
    for name in FMT_LIST:
        f = FORMATS[name]
        for code, label in CODES:
            dec = f.decode_f64(code)
            enc = f.encode(dec) if dec == dec else None
            rows.append({"format": name, "code": f"{code:08X}", "label": label,
                         "decoded_bits": bits_of(dec), "decoded": repr(dec),
                         "encode_back": f"{enc:08X}" if enc is not None else "-",
                         "roundtrip": "-" if enc is None else int(enc == code)})
    with (OUT / "special.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {OUT / 'special.csv'} ({len(rows)} rows)")

    vrows = []
    for text in VALUES:
        x = Fraction(text)
        for name in FMT_LIST:
            f = FORMATS[name]
            code = f.encode(x)
            dec = f.decode(code)
            if isinstance(dec, float):                     # inf / nan / a plain float zero
                if dec != dec or abs(dec) == float("inf"):
                    vrows.append({"value": text, "format": name, "code": f"{code:08X}",
                                  "class": "-", "decoded": repr(dec), "abs_err": "inf",
                                  "rel_err": "inf", "exact": 0})
                    continue
                dec = Fraction(dec)
            err = abs(dec - x)
            rel = err / abs(x) if x != 0 else Fraction(0)
            vrows.append({"value": text, "format": name, "code": f"{code:08X}",
                          "class": (code >> 29) & 3, "decoded": repr(float(dec)),
                          "abs_err": num(err), "rel_err": num(rel),
                          "exact": int(err == 0)})
    with (OUT / "special_values.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(vrows[0]))
        w.writeheader()
        w.writerows(vrows)
    print(f"wrote {OUT / 'special_values.csv'} ({len(vrows)} rows)")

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
        except OverflowError:
            continue
        if hw != p24.encode(x):
            enc_bad += 1
    with (OUT / "oracle_check.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["check", "n", "mismatches", "first"])
        w.writerow(["decode_vs_hardware_binary32", len(codes), bad, first_bad])
        w.writerow(["encode_vs_hardware_binary32", 20000, enc_bad, ""])
    print(f"wrote {OUT / 'oracle_check.csv'}: decode mismatches={bad}, encode mismatches={enc_bad}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
