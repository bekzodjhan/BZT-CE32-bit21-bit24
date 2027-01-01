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
python3 -m pytest tests -q            # 277 tests
make -C csrc check                    # C path bit-exact + all 2^32 codes per format
python3 benchmarks/v1_accuracy.py     # -> results/ce32_v1/accuracy*.csv
python3 benchmarks/v1_report.py       # -> results/ce32_v1/tables.md
```

`make -C csrc check` takes ~25 min (the exhaustive sweep is 4 formats x 2^32 codes). Run it
in the background and poll the log.

## The format (v1.3.0)

- **A21H N=7 is the format**: `s | class(2) | payload(29)`; BODY `E 8 | m 21`, RING
  `n 7 | r 22`, zone `[1,128)`, error bound `min(2^-23, max(d*2^-17, gap_step/2))` with
  `gap_step = 2^-33*(1+2^-16)` (audit F-A22: the plain `d*2^-17` law fails below `gap_step`).
- **A21H N=9** (`E 10 | m 19`, `n 9 | r 20`, zone `[1,512)`) is a measured alternative, not
  a successor. **P24 is the binary32 oracle**, never a novel format.
- Registry: `bzt_ce32/v1.py` (`FORMATS`, `PRIMARY`, `ALTERNATIVE`).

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
