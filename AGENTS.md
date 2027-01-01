# AGENTS.md — BZT-CE32-bit21-bit24

Repository notes for AI agents and contributors. Read this before touching the format.

## What this is

The 32-bit numeric format family and its measurement evidence: `bzt_ce32/` (reference
implementation), `csrc/` (bit-exact C path + exhaustive verifier), `benchmarks/`,
`tests/`, `results/` (every number in the docs comes from a CSV here), `archive/` (the
prior-art code the F-series findings are written against).

This repository is the continuation of `Bekzodjon-Teoriyasi/BZT-CE32` (imported at commit
`1d92a78`). Older generations (BZT-R, V2, V3) stay in their original repositories.

## Commands

```bash
python3 -m pip install pytest numpy
python3 -m pytest tests -q            # 507 tests (numpy is optional since F-A14)
make -C csrc check                    # C path bit-exact + all 2^32 codes per format
python3 benchmarks/v1_accuracy.py     # -> results/ce32_v1/accuracy*.csv
python3 benchmarks/v1_report.py       # -> results/ce32_v1/tables.md
```

`make -C csrc check` takes ~25 min (the exhaustive sweep is 4 formats x 2^32 codes). Run it
in the background and poll the log.

## What the 2027-01-01 audit changed

Fifteen defects were found and fourteen fixed (F-A14, A22, A22b, A22c, A23, A23b, A24, A25,
A26, A27, A28, A29, A30, A32, A33); F-A31 is a measurement, not a code change. Read
[`AUDIT.md`](AUDIT.md) for the table and [`docs/PAPER_A_A21H.md`](docs/PAPER_A_A21H.md) for
the resulting claim set.

**Claims that were withdrawn. Do not reintroduce them:**

- *"More accurate because it can accumulate exactly."* False. Correct rounding of a reduction
  is a property of exact accumulation, not of this format; posit32 has had it as the quire
  since 2017 and is the more accurate of the two (7.02e-09 vs 1.56e-07), because its
  significand is wider. The surviving claim is accumulator **width**: 128 bits against
  554 bits (minimum, Uguen et al. 2017) to 584 bits (with 30 capacity bits) for a Kulisch
  binary32 accumulator, and 512 bits for a posit32 quire (`16n`, Posit Standard 2022 — **not**
  `n²/2`, which was the draft and agrees only at n=32).
- *The single-expression hull bound.* False below `d = gap_step`. It is piecewise.
- *"The exact accumulator is exact."* It is exact only for `|v| < 2^40` and `|sum| < 2^127`
  units at `2^-46`. `acc46.overflow` used to be declared, read on output, and **never
  assigned**, so `1e13 * 1e13` returned `1.20893e+24` with `overflow == 0`.

**The pattern to watch for.** Eight of the fifteen were the same shape: *a constant correct
for one format, applied to all of them, behind a guard that could not fail.* Examples:
`0x40000000` as infinity, `K_SCALE = 148`, `ulp = 2^-23`, `EXPECTED_REDUNDANT_ZERO = 2`,
`V14_LIMBS = 5`. When you add a format, grep for every literal that encodes a format
parameter, and for every `if (flag)` whose flag is never written.

**A guard that has never been seen to fail is not a guard.** `tests/test_guards.py` asserts
the *bad* path is reachable, and each fix was reverted in turn to confirm the suite goes red.
Do the same for any new guard: break the code deliberately, watch the test fail, then restore.
Two guards written during the audit were themselves unable to fail and were caught this way —
one used `find_module`, removed in Python 3.12 and silently ignored.

## Evidence labels

Every claim in docs, README and the paper carries one: `PROVED`, `TESTED`, `MEASURED`,
`REPORTED`, `HYPOTHESIS`, `UNKNOWN`, `FAILED`. A number without a label is not a claim. The
paper marks three of its own claims `FAILED`; that is the intended use of the label, not an
error.

## The format (v1.4.0)

- **A21H N=7 is the format**: `s | class(2) | payload(29)`; BODY `E 8 | m 21`, RING
  `n 7 | r 22`, zone `[1,128)`, error bound `min(2^-23, max(d*2^-17, gap_step/2))` with
  `gap_step = 2^-33*(1+2^-16)` (audit F-A22: the plain `d*2^-17` law fails below `gap_step`).
- **A21H N=9** (`E 10 | m 19`, `n 9 | r 20`, zone `[1,512)`) is a measured alternative, not
  a successor. **P24 is the binary32 oracle**, never a novel format.
- Registry: `bzt_ce32/v1.py` (`FORMATS`, `PRIMARY`, `ALTERNATIVE`) for v1.x;
  `bzt_ce32/v14.py` (`A21H14`, `A21H14_N9`) for v1.4.
- `k_scale = bias + M` is a property of the format: 148 for A21H, **530** for A21H-N9. Never
  hardcode it. The magnitude key needs `M + emax` bits (1042 for N9), not `128 + k_scale`.

## Invariants that have already been broken once

- Underflow encodes to **signed zero**, never infinity (F-13).
- `decode_f64` restores the sign of zero (F-14).
- A fast-path refinement must be seeded with the *same candidate's* error (F-16).
- Never quote an analytic value count: the 1.2.0 estimate was 2.7x too high (F-15). The only
  source is `results/ce32_v1/exhaustive_v1.csv` (A21H = 2,965,110,783 finite values).
- Duplicate codes (hull grid meeting the uniform grid) are legal to decode and forbidden to
  emit; the canonical code is the lowest class rank.

## Evidence rules

- Every claim in `README.md`, `SPECIFICATION.md`, `docs/` and `results/ce32_v1/REPORT.md` must
  be reproducible by a script in this repository. If a doc number disagrees with a CSV, the CSV
  wins.
- Report losses as loudly as wins: A21H is 4x worse than binary32 on uniform `[-1,1]`, 27x
  worse on `matmul` storage, 46x slower to encode, and has a ~7-order precision cliff at
  `|x| = 2^N`. Memory is 4 bytes for everything — no memory is saved.
- Prior-art tests load the old modules from `archive/` when the original repository is not
  present. Keep that fallback: it is what keeps the F-series findings executable here.
