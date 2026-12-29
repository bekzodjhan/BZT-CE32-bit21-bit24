# Changelog

## 1.3.1 — 2026-12-29

### Added
* `tests/test_bit_budget.py` (42 tests) — the bit-budget rule made machine-checkable: for every
  format, `1 + 2 + E + M == 32` (BODY) and `1 + 2 + N + F == 32` (RING), fields adjacent and
  covering bits 31..0 with no gap or overlap, `M == 29 - E`, `F == 29 - N`, the P24 identity
  `1 + 8 + 23 (+1 implicit) == 32`, and no encoded extreme leaving the word.
* SPECIFICATION §17.4 — the bit-budget identity. "21" and "24" are the two cores affordable
  from eight scale bits (with a class field: `29 - E`; IEEE implicit bit: `32 - E`), which
  cannot coexist: `1 + 2 + 8 + 24 = 35 > 32`.

### Changed
* README §8 — the 21/24 wording: 21 is A21's *BODY* core, not "the RING format" (the RING
  class spends 7 + 22). Tests: 319.

## 1.3.0 — 2026-12-28

The v1 pass: the approved configuration is implemented, measured end to end and written up as
one evidence package in `results/ce32_v1/`. Four defects found, three of them in code the
previous passes had called verified.

### Added
* `bzt_ce32/v1.py` — the v1 registry: `a21h`, `a21h_n9` (the two configurations in scope),
  `a21`, `a21_fix`, `a21_n9`, `a21_fix_n9`, `p24_oracle`, `posit32_es2`, `q16.16`.
* `benchmarks/v1_inputs.py`, `v1_accuracy.py`, `v1_special.py`, `v1_speed.py`, `v1_memory.py`,
  `v1_ordering.py`, `v1_report.py` → `results/ce32_v1/{accuracy,accuracy_by_binade,
  accuracy_by_gap,special,oracle_check,speed,memory,ordering,tables}.csv|md`.
* `results/ce32_v1/REPORT.md` — the v1 report: layouts, formulas, the four defects, accuracy,
  speed, value set, special values, ordering, ML, verdict, reproduction, open problems.
* `results/ce32_v1/exhaustive_v1.csv` — all six formats over all 2^32 codes, 8 shards each.
* `csrc/gen_vectors_v1.py` — 263,886 vectors, ~260,000 of them *exact grid points* (decode a
  code, require that value to re-encode to the same code). `csrc/selftest_v1.c` checks them.
* SPECIFICATION §17 — the v1 conformance record: both configurations, the five rules v1 had to
  state explicitly, and the evidence table.

### Fixed
* **F-13** — the Python hybrid encoder returned `+inf` for every input below `2^-148`
  (underflow was implemented as overflow). Now signed zero; pinned by
  `test_underflow_goes_to_signed_zero_not_infinity`.
* **F-14** — `HybridFormat.decode_f64` dropped the sign of zero. Now preserved.
* **F-15** — the A21H distinct-value count in the 1.2.0 notes (8.30e9) was 2.7× too high. The
  exhaustive sweep gives **2,965,110,783** (69 % of binary32's 4,278,190,080). The estimate is
  retracted everywhere and replaced by the enumeration.
* **F-16** — `bf_encode_hybrid` seeded its hull refinement with the *uniform* candidate's
  error, so an exact hull code could be replaced by a worse neighbour (`16 + 2^-32` encoded as
  `0x0400ffff` instead of `0x04010000`). One-word fix, present since 1.1.0; the pre-fix binary
  fails 1,371 of the new vectors, the fixed one none.
* `csrc/exhaustive.c` — hybrid-aware INF class handling (class 10 is the uniform ring, not
  "reserved"), per-class grid selection in the below-double span test, and a `ring_uniform`
  counter. Without these the hybrid sweep aborted and mis-classified 100M+ codes.
* `benchmarks/v1_memory.py` — `log2` overflow on `Fraction` ratios and a format-string bug.

### Changed
* `benchmarks/ml_workloads.py` re-run with the fixed encoder (`results/ml.csv`, copied to
  `results/ce32_v1/ml.csv`). The ML verdict is unchanged: A21H stores competitively (1.36e-7
  vs binary32's 1.58e-7 on `dot_prices`) and accumulates 3.8× worse (2.80e-6 vs 7.29e-7).
* `benchmarks/v1_inputs.py` — `binade_1p5` (always exact, useless as a binade table) replaced
  by `binade_1p1`, and `grid_midpoints` split into `hull_midpoints` / `uniform_midpoints` so
  the 2^-23 worst case is actually exercised.
* README: v1.3.0 status, the v1 configuration, the corrected value count, the v1 commands.
* Tests: 277.

## 1.2.0 — 2026-12-28

Deep-analysis pass: proved (not sampled) error bounds, a bit-budget sweep that derives the
split, a SIMD decoder, and the machine-learning verdict.

### Added
* `benchmarks/worst_case.py` -> `results/worst_case*.csv`: exact supremum of the error per
  binade of the gap. `sup_A21H = 2^-23` over the whole zone, `sup_hull = 2^-19`,
  `sup_rel = 2^-17` — closed form, `Fraction` arithmetic.
* `benchmarks/split_sweep.py` -> `results/split_sweep.csv`: E=5..12 sweep showing that E=8 is
  the accuracy optimum among the splits that cover binary32's range (E>=8).
* `csrc/bench3_avx2.c` -> `results/avx2.csv`: 8-wide AVX2 decoder, block-specialised for
  all-RING blocks, bit-exact against the scalar path; 11x faster on market data, within 1.7x
  of a hardware float32 widening, no gain on mixed classes.
* `benchmarks/ml_workloads.py`: `dot_prices` workload and the `a21h` row in all workloads.
* `bzt_ce32/vector.py:q_a21h` with `test_vector_hybrid_matches_scalar`.
* `make check` now also runs the fast-path self-test and the AVX2 kernel verification.

### Fixed
* **F-12** — the exhaustive verifier sampled canonicality every 61st code, which hid the two
  redundant zero encodings (`0x20000000`, `0xa0000000`); and its below-double heuristic
  mis-flagged 56 A23 codes that are canonical in exact arithmetic (their exact value needs 54
  bits). Canonicality is now checked on every code, redundant zeros are counted separately
  (`redundant_zero = 2`, SPEC L-5) and the exclusion is an exact bit-span test. Result over all
  4 x 2^32 codes: 0 defects, 0 monotonicity violations.
* Removed `cand_less` from `csrc/bzt.c` (dead since the F-07 fix).
* `make` builds warning-free (unused parameters silenced).

### Changed
* README and SPEC record the proved bounds, the split derivation, the SIMD numbers and the
  negative ML result.
* Tests: 262.

## 1.1.0 — 2026-12-28

Second iteration: new hybrid format, fast C path, exact-error canonicality, and a fair
speed protocol. Two defects in the reference encoder were found and fixed.

### Added
* **BZT-A21H** (`bzt_ce32.a21.HybridFormat`, `csrc/bzt_fast.h:BZT_A21H`) — class `00` = hull
  ring, `10` = uniform ring, so a single code holds `min(2^-23, d * 2^-17)` error. Best or
  equal-best in all 12 near-integer gap rows; dominates both parent grids pointwise.
* `csrc/bzt_fast.{c,h}` — integer-only fast encode/decode for the a-family, A21H and posit32
  es=2, all bit-identical to the reference and to Python.
* `acc46` — exact dot product on the 2^-23 grid (one `__int128` multiply-add per term,
  3.57 ns/term, zero error), plus `bzt_ce32/exactdot.py` and its tests.
* `csrc/bench2.c` + `benchmarks/native_bench.py` + `results/speed_fair.csv` — one process, one
  compiler, identical arrays, warm-up, median of 7 repetitions, accuracy printed next to speed.
* `csrc/selftest_fast.c` — cross-checks the fast path against the reference on 1.6e6 random
  doubles and against the Python vectors.
* `tests/test_hybrid_and_exactdot.py` — 7 new tests (259 total).
* `docs/findings.md` F-07…F-09, `docs/design-decisions.md` D-11…D-13, SPEC §8A–§8C.

### Fixed
* **F-07** — the reference encoder chose between BODY and ring using rounded double
  differences; 4,760 of 1.6e6 in-zone values got a non-canonical code (e.g. `x =
  105.00000000014143` returned `0x1A4036FE` for an exactly representable value). Now compares
  exact dyadic residues; `results/exhaustive.csv` regenerated (0 non-canonical over 4 x 2^32).
* **F-08** — underflow returned `BODY|0` (`0x20000000`) instead of the canonical zero.
* Fast posit32 encode/decode were cross-validated against `bzt_ce32/posit.py`
  (4,013 encode, 20,004 decode values, 0 mismatches) before being used as a baseline.

### Changed
* `benchmarks/accuracy.py` measures A21H too; the near-integer table now has 7 columns.
* README §5 reports the fair speed table and states plainly which columns BZT loses.

## 1.0.0 — 2026-12-28

First complete research drop: specification, implementation, verification, measurements.

### Added
* `SPECIFICATION.md` — normative description of BZT-P24, BZT-A21, BZT-A21-fix, BZT-A22,
  BZT-A23, plus the Q16.16 and posit32 es=2 baselines, with proved error bounds (§9),
  the total-decode contract (§7), the ordering impossibility proof (§8) and six measured
  limitations (§15).
* `bzt_ce32/` — exact-rational reference (`reference.py`), P24 (`p24.py`), the adaptive
  family (`a21.py`), the exact accumulator and correctly rounded operations (`arithmetic.py`),
  posit32 (`posit.py`), Q16.16 (`fixedpoint.py`), numpy quantisers (`vector.py`),
  format registry (`codecs.py`).
* `csrc/` — C implementation of P24, the adaptive family, Q16.16 and the Kulisch accumulator;
  `selftest` (bit-exact against Python on 16,040 vectors), `exhaustive` (all 2^32 codes per
  format), `bench` (native timings, dot-product comparison).
* `tests/` — 252 tests: bit-exactness, boundaries, monotonicity, round trip, error bounds,
  arithmetic and special values, posit vectors, fixed point, vector/scalar agreement and
  reproductions of the prior-art defects.
* `benchmarks/` — accuracy (exact reference), speed (Python and native), exhaustive code
  space, ML workloads.
* `results/` — CSVs and a generated summary of every measurement.
* `docs/` — findings review and design decisions.
* `archive/` — the old codec files, frozen.

### Decided (with the measurement that decided it)
* The gap-relative ring grid (`hull_flt`) is canonical; the uniform grid stays as `a21_fix`.
* Bit-sortability is given up; ordering is `(class rank, signed key)` inside a class.
* P24 is reported as binary32; the BZT mechanism attached to it is the exact accumulator.
* A21 is the recommended member of the family; A22/A23 exist to measure the trade-off.

### Fixed (against the prior art)
* Independent posit32 encoder/decoder that does not inherit the sign bug of
  `bench/formats.py::posit_encode` (F-01).
* A ring implementation that does not recompute `1 - f` in floating point, so the class of
  defect that makes the old bound unreachable (F-04) cannot occur — and where a similar
  limitation is inherent (§15, L-3) it is counted and reported instead of hidden.

### Not done
* No hardware, no SIMD, no compression claim, no KYC-style "production ready" claim.
