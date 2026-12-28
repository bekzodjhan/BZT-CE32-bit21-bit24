# BZT-CE32

A 32-bit numeric format family that spends its bits on **absolute precision inside a bounded
integer range** instead of relative precision everywhere, plus the measurements that show
when that is worth it and when it is not.

Status: **research prototype, v1.0.0.** The specification is complete and every claim in it
is backed by a test or a CSV in `results/`. Nothing here is production-ready and nothing here
has been in silicon.

```
python3 -m pytest tests -q        # 252 tests
make -C csrc check                # bit-exactness vs Python + all 2^32 codes decoded
python3 benchmarks/accuracy.py    # -> results/accuracy.csv
```

## 1. What is in the family

| name | layout | what it is |
|---|---|---|
| **BZT-P24** | 1 sign + 8 exponent + 23 fraction | **exactly IEEE-754 binary32.** Implemented to prove it is binary32 and not to claim a new format. The BZT part is the exact accumulator (§4). |
| **BZT-A21** | 1 sign + 2 class + 8 scale + 21 significand (RING: 7 nucleus + 22 ring) | the recommended adaptive format: binary32's range, 2^-23 absolute precision throughout `[1,128)` |
| **BZT-A21-fix** | same, uniform ring grid | the "safe" variant: flat 2^-23 precision in the zone, killing the near-integer win |
| **BZT-A21H** | same geometry, **class field selects the grid** (00 = hull ring, 10 = uniform ring) | the recommended format since 0.2.0: pointwise `min(hull, fix, BODY)` error, so it dominates both parents and beats binary32 and posit32 in every near-integer row |
| **BZT-A22 / A23** | 7/22 and 6/23 scale/significand splits | the same machine with a wider/greater zone; measured, not recommended |
| baselines | Q16.16, posit32 es=2 | implemented in the same package so the comparison is like-for-like |

Bit layout of A21 (bits 31…0):

```
31   30 29   28 … 22        21 … 0            class 00 (RING)
 s    c c    scale (8)      significand (21)
 s    c c    nucleus (7)    ring code (22)   class 01 (BODY)
 s    10     0 …                               class 10 = ±Infinity
 s    11     0 …                               class 11 = NaN (canonical 0x7FFFFFFF)
```

Decode (`u(r)` is the ring map, SPEC §4.1):

```
BODY:  value = (-1)^s * 2^(scale - 127) * (1 + significand / 2^21)
RING:  value = (-1)^s * (nucleus + u(ring))           u in [0,1), gap-relative
```

The ring stores the gap to the nearest integer as a small binary float, so a value `n + d`
is stored with absolute error `<= d * 2^-17` — the closer to an integer, the more precisely
it is stored. That is the whole idea, and `results/near_integer_by_gap.csv` is its proof.

## 2. Install

Pure Python 3.11+ for the package and tests; `numpy` for the vector quantiser and the ML
benchmarks; `gcc` for the native verification and speed numbers.

```
python3 -m venv .venv && . .venv/bin/activate
pip install numpy pytest           # mpmath only if you re-run the old suites
python3 -m pytest tests -q
make -C csrc                       # builds build/{exhaustive,selftest,bench}
```

There is no packaging step and no native extension: `bzt_ce32/` is imported from the
repository root (`conftest.py` puts it on `sys.path`).

## 3. Run the tests

```
python3 -m pytest tests -q                      # everything (252)
python3 -m pytest tests/test_p24_bitexact.py -q # P24 vs hardware float32, bit for bit
python3 -m pytest tests/test_boundaries.py -q   # ±0, ±inf, NaN, subnormals, zone edges
python3 -m pytest tests/test_monotonicity.py -q # ordering, and the proof that raw codes do not sort
python3 -m pytest tests/test_prior_art_bugs.py -q  # reproduces the defects in the old code
python3 -m pytest tests/test_arithmetic.py -q   # correctly rounded ops + exact accumulator
make -C csrc check                              # C vs Python on 16040 vectors, then 4*2^32 codes
```

`tests/` is organised by claim, not by module: `test_p24_bitexact`, `test_boundaries`,
`test_error_bounds`, `test_monotonicity`, `test_roundtrip`, `test_special_values`,
`test_arithmetic`, `test_posit_vectors`, `test_fixedpoint`, `test_vector_agreement`,
`test_prior_art_bugs`.

## 4. Run the benchmarks

```
python3 benchmarks/accuracy.py            # exact reference, 2000 values per dataset (~5 s)
python3 benchmarks/accuracy.py --quick    # 400 per dataset (~1 s)
python3 benchmarks/speed.py               # Python prototype timings + native if built
make -C csrc bench                        # writes results/speed_native.csv
python3 benchmarks/exhaustive.py          # all 2^32 codes x 4 formats (~90 s, 4 cores)
python3 benchmarks/ml_workloads.py        # dot/matmul/softmax/MLP/gradient (~20 s)
```

Every script writes a CSV into `results/` and prints the same numbers. `results/README.md`
is a transposition of those CSVs.

## 5. Results in one screen

Absolute error at `n + d` for `n` in `[1,127]`, both signs, exact reference
(`results/near_integer_by_gap.csv`). **A21H is best or equal-best in all 12 measured gaps**;
the bold row entries are the per-row minimum:

| gap `d` | P24 (binary32) | **A21H** | A21 (hull) | A21-fix | posit32 es=2 |
|---|---|---|---|---|---|
| 1e-7 | 1.0e-7 | **1.5e-13** | 1.5e-13 | 1.0e-7 | 1.0e-7 |
| 1e-4 | 8.2e-7 | **1.7e-10** | 1.7e-10 | 1.0e-7 | 1.4e-7 |
| 1e-2 | 2.1e-6 | **9.5e-9** | 9.5e-9 | 9.5e-9 | 2.3e-7 |
| 0.1 | 1.5e-6 | **9.5e-8** | 3.8e-7 | 9.5e-8 | 3.8e-7 |
| 0.3 | 3.1e-6 | **4.8e-8** | 7.6e-7 | 4.8e-8 | 1.9e-7 |
| 0.49 | 2.1e-6 | **9.5e-9** | 1.7e-6 | 9.5e-9 | 2.3e-7 |

So on near-integer data A21H is up to **6.6e5x** more accurate than binary32 and up to
**3.2e3x** more accurate than posit32 — and never worse than either, in any row.

### Proved, not sampled: worst case over the whole zone

`results/worst_case.csv` evaluates the *supremum* of the error, not a sample: inside a binade
the hull grid is locally uniform, so the error is maximal at the midpoint between two adjacent
codes and that midpoint is computed exactly with `Fraction`.

| candidate | sup abs error in the zone | where it is attained |
|---|---|---|
| hull ring | 1.907e-6 (2^-19) | cell centre, `d -> 1/2` |
| uniform ring | 1.192e-7 (2^-23) | everywhere |
| BODY in zone | 1.526e-5 | worst binade `[64,128)` |
| **A21H** | **1.192e-7 (2^-23)** | uniform midpoints; relative error stays `<= 2^-17` |

So A21H has a *uniform* 2^-23 ceiling over the whole zone — the same number binary32 gives at
`[1,2)` — while keeping 1.5e-13 at gap 1e-7. `docs/` records the closed-form bound
`err_A21H(n+d) <= min(2^-23, d * 2^-17)`.

### The bit split is not arbitrary

`results/split_sweep.csv` sweeps `E = 5..12` (`M = 29-E`, `N = E-1`, `F = 29-N`) and measures
the four things that trade off. Splits that cover binary32's exponent range are `E >= 8`, and
among those **E=8 is the most accurate** (uniform floor 1.19e-7, hull 1.9e-6, BODY relative
2.4e-7). Smaller E is more accurate but collapses the range: E=7 tops out at 1.8e19, E=6 at
4.3e9 — which is exactly the A23 ceiling. Range costs accuracy bit for bit, so an E=8 field is
the accuracy optimum *subject to being a drop-in binary32 replacement*.

Uniform data in `[-1,1]` (`results/accuracy.csv`): P24 max rel `5.7e-8`, A21 `2.3e-7`
(the two class bits cost exactly two significand bits), A23 `5.7e-8`, posit32 `2.2e-8`.
Log-uniform data over 24 decades (`10^-12 .. 10^12`): P24 `5.9e-8`, A21 `2.4e-7`,
posit32 `3.6e-6`, and A23/Q16.16 overflow to infinity (`1.0`). A21 beats posit32 here by 15x
because posit32 spends regime bits on every extra exponent while A21 keeps a fixed 8-bit
scale field — the opposite of the `[-1,1]` result, which is why both tables are reported.

Speed, one compiler (`gcc -O2`, no `-march=native`), one process, identical arrays, warm-up
plus median of 7 repetitions (`results/speed_fair.csv`, protocol in
`benchmarks/native_bench.py`):

| format | encode ns | decode ns | exact dot ns/term | dot error |
|---|---|---|---|---|
| float32 (hardware cast) | **0.89** | **0.89** | 0.89 (sequential) | 6.9e-6 |
| float64 | 0.89 | — | 0.89 (sequential) | 5.4e-14 |
| Q16.16 | 1.27 | — | — | — |
| posit32 es=2 (C) | 6.93 | **3.60** | 5.96 (decode+double add) | 5.4e-14 |
| BZT-A21-fix | 8.34 | 3.67 | **3.57 (`acc46`)** | **0** |
| BZT-A21 (hull) | 36.8 | 7.81 | — | — |
| BZT-A21H | 42.2 | 8.60 | 3.57 on the uniform grid | **0** |
| exact Kulisch accumulator on float32 | — | — | 28.1 | **0** |

Vectorised (`csrc/bench3_avx2.c`, `results/avx2.csv`, 8-wide, all values verified bit-exact
against the scalar path): on in-zone market data, where every code in a block is a ring code,

| kernel (same binary, both compiled `-mavx2`) | ns/value | vs scalar |
|---|---|---|
| scalar A21-fix decode | 5.55 | 1.0x |
| **AVX2 A21-fix decode** | **0.50** | **11x faster** |
| hardware float32 cast (auto-vectorised) | 0.31 | — |
| AVX2 decode, random codes of all classes | 10.2 | 0.9x (no gain) |

So a vectorised software decoder lands within **1.7x of a hardware float32 widening** on the
data the format is for, and gains nothing when the classes are mixed.

Read that honestly: **hardware float32 wins every speed column** and posit32's scalar
encode is 20% faster than A21-fix's. What BZT wins is the *exact* dot product: 3.57 ns per
term with zero rounding error, i.e. **1.7x faster than posit32's inexact dot and 7.9x faster
than the Kulisch exact accumulator**, because an A21-fix value is an integer multiple of
2^-23, a product is a multiple of 2^-46, and a sum of products is one `__int128` add.

## 6. What this project does **not** claim

* That A21H is a better format than binary32 or posit32 in general. It is better in exactly
  two measured places: absolute accuracy for values near integers inside `[1,128)` (every gap
  row of §5), and exact accumulation (`acc46`, 3.57 ns/term, zero error). On uniform data in
  `[-1,1]` it loses to binary32 (2.3e-7 vs 5.7e-8) because the two class bits cost two
  significand bits.
* That it saves memory. Every code is 32 bits, same as binary32 — no compression claim.
* That it is fast. Encoding costs 8.3 ns (A21-fix) to 42 ns (A21H) against 0.89 ns for a
  hardware float32 cast; decode is 3.7 ns against 0.89 ns. The single speed win is the exact
  dot product, and it is only a win against *software* exact accumulators, not against
  hardware FMA.
* That the old code was wrong. It passes its own 137 tests; it is unproven in the places
  listed in `docs/findings.md`.
* That bit patterns sort. They do not, and §8 of the specification proves they cannot.

## 7. Documentation map

| file | content |
|---|---|
| `SPECIFICATION.md` | normative: bit layouts, encode/decode formulas, class rules, special values, error bounds with proofs, limitations |
| `docs/findings.md` | review of the existing BZT code, defects F-01…F-06 with reproductions, audit of the handoff document's numbers |
| `docs/design-decisions.md` | D-1…D-10: every design choice with the measurement that forced it |
| `results/README.md` | all measured tables, generated from the CSVs |
| `results/*.csv` | accuracy, accuracy per binade, near-integer by gap, ML workloads, native speed, exhaustive code-space |
| `archive/` | the old codecs, frozen, with provenance |
| `csrc/` | C core (encode/decode/accumulator), exhaustive verifier, vector self-test, benchmark |
| `tests/` | 260 tests, one file per claim |

## 8. Status

* Specification: complete for A21H/A21/A21-fix/A22/A23, P24, Q16.16, posit32 es=2.
* Tests: 262 passing; C self-test 16,040 Python vectors + 1.6e6 random doubles, both C paths
  bit-identical; `acc46` exact dot checked bit-for-bit against `Fraction` arithmetic.
* Exhaustive code space: every one of the 2^32 codes of each of the four adaptive formats,
  checked on **every** code (not sampled) — 0 canonicality defects, 0 monotonicity violations,
  exactly 2 redundant zero codes per format (SPEC L-5) and 71,303,168 codes whose exact value is
  finer than binary64 (L-3, excluded by an exact bit-span test rather than a heuristic).
* Fixed in 0.2.0: two reference-encoder defects (F-07 rounded-difference tie-break, F-08
  non-canonical zero on underflow). Fixed in 1.2.0: two verifier defects (F-12 — a stride-61
  canonicality sample hid the two redundant zeros, and a below-double heuristic mis-flagged 56
  A23 codes that are canonical in exact arithmetic).
* Machine learning (`results/ml.csv`): measured, and **negative**. Tensors live in `[-1,1]`,
  which is BODY, where 21 significand bits are 4x coarser than binary32 and 8x coarser than
  posit32; A21H is 4x-40x worse than float32/posit32 on dot, matmul, softmax, an MLP forward
  pass and gradient accumulation. The one ML-relevant win stays exact accumulation on
  price-shaped data. The format is a market-data format, not an ML format — that is now a
  measured statement, not an opinion.
* Open: an AVX2 *encoder* (decode exists, `csrc/bench3_avx2.c`), a fixed-point API that keeps
  the deepest ring binades (limitation L-3), and a wider posit comparison (posit16/posit8).
