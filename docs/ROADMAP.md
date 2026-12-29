# Roadmap — from "verified prototype" to "usable format"

Derived from [`docs/AUDIT_v1.4.md`](AUDIT_v1.4.md). Ordered by *risk retired per unit of work*,
not by novelty. Every task has a definition of done and a paste-ready prompt in Appendix A, so a
session can start from this file alone.

Effort is in focused sessions (one session ≈ one working block), not calendar time.

| phase | goal | effort | unblocks |
|---|---|---|---|
| **P0** | repository is honest and green | 1 | any external reader; CI can be trusted |
| **P1** | the geometry is decided by evidence | 2–3 (compute heavy) | the final specification |
| **P2** | the ML question is answered against real competitors | 2 | "should anyone use this for AI?" |
| **P3** | the format is usable as a library | 2 | the actual product |

---

## P0 — make the repository honest and green (1 session)

| # | task | definition of done |
|---|---|---|
| P0-1 | **F-A16** exact accumulation for v1.4 | `dot_exact_codes`/`ExactAccum` take a format; v1.4 codes go through `V14Format.dyadic`; exact for every finite code (widened bins) **or** a documented error for hull `g ≥ 6`; the two `xfail` tests in `tests/test_v14_exactdot.py` become passing tests with the marker removed; README's exact-dot row states the classes and cites the new measurement |
| P0-2 | **F-A13/F-A15/F-A17** tooling + CI | `benchmarks/exhaustive.py` runs `a21h14` to completion with per-format expectations and `value_lost`; `make -C csrc check` includes `selftest_v14`; the CI `c` job runs it; the CI `python` job builds `csrc` so `tests/test_v14_parity.py` executes instead of skipping; `CANDIDATES` contains `a21h14`, `a21h14_n9`, `a21h_n9` |
| P0-3 | **F-A14/F-A18/F-A19** hygiene | `import bzt_ce32` works without numpy (numpy only in benchmarks/vec helpers); `results/ce32_v1/NOTICE.md` warns about the posit artefact and `REPORT.md` links to it; `docs/findings.md` F-01 marked fixed upstream; `pyproject.toml` + `py.typed` + a lockfile or pinned versions |

**Exit criterion:** `pytest tests -q` green with no xfail, `make -C csrc check` green, CI green
with the parity step visible in the log, and a fresh clone runs the six commands in
`docs/STATUS.md` without editing anything.

---

## P1 — decide the geometry (2–3 sessions, compute heavy)

The single most valuable experiment left. The current parameters (`E=8, M=21, N=7`, 2-bit class)
are inherited, never compared against alternatives.

| # | task | definition of done |
|---|---|---|
| P1-1 | zone-width sweep | `docs/GEOMETRY.md` with one table: `N ∈ {5,6,7,8}` × {max/mean/median absolute error, max/p99.9 relative error, class histogram, duplicates, zone width} on five datasets; a recommendation with the numbers of the losers |
| P1-2 | class-field cost | the same table for `class = 1` (hull vs BODY, `M = 22`) and `class = 0` (plain binary32 control); a verdict on whether the 2 class bits pay for themselves |
| P1-3 | A22/A23/N9 under v1.4 | the same measurements for `E=7/M=22`, `E=6/M=23`, `E=10/M=19`; exhaustive sweep with `value_lost = 0` for each |

**Exit criterion:** `docs/GEOMETRY.md` names one configuration and justifies it with a metric
table; the specification is updated to that configuration or the current one is kept with a
stated reason.

---

## P2 — answer the ML question properly (2 sessions)

| # | task | definition of done |
|---|---|---|
| P2-1 | real ML baselines | `benchmarks/v14_ml.py` gains fp16, bfloat16 and tf32-style baselines; a 2-layer MLP trained for 200 steps on a deterministic dataset; final loss + curve for float64/float32/fp16/bf16/A21; `docs/FORMAT_COMPARISON.md` §6 rewritten |
| P2-2 | independent implementation | a decoder written from `docs/SPECIFICATION_v1.4.md` alone, compared against `A21H14.decode_frac` over 10^8 samples + every boundary code; a miniature sub-format (`N=3, M=4, E=4`) with an exhaustive proof that `encode` returns the true nearest code |
| P2-3 | benchmark methodology | speed measured with N repetitions across separate processes, median + IQR reported, CPU frequency governor documented; the numbers in `results/v1.4/speed.csv` regenerated with error bars |

**Exit criterion:** the ML verdict is stated against fp16/bfloat16 (not float32), the encoder's
nearest-neighbour property is proven in miniature, and speed numbers carry an uncertainty.

---

## P3 — make it usable (2 sessions)

| # | task | definition of done |
|---|---|---|
| P3-1 | price/ledger API | `bzt_ce32/price.py`: exact cents, add/sub/mul-by-int, compare, `to_decimal`, no float in the API; a documented rounding policy at the zone boundary |
| P3-2 | exact arithmetic for prices | accumulator exact on the `2^-148` grid (from P0-1), tested against `Fraction` on 10^5 random books |
| P3-3 | end-to-end evidence | a 10,000-entry synthetic order book: total notional error and mis-ordered prices for float64 vs Q16.16 vs A21H14 → `results/v1.4/prices.csv` |
| P3-4 | packaging | `pip install -e .` works, `py.typed`, numpy-free core, version in one place, `python -c "import bzt_ce32"` on a bare image |

**Exit criterion:** a user can install the package, encode prices exactly, add them without
rounding drift, and reproduce the error table.

---

## Not planned (and why)

* **Hardware design / RTL.** Decode is ~20 integer operations; without a hardware consumer this
  is speculative. Revisit only if P1 shows a configuration with a 2–3 operation decode.
* **A general float32 replacement.** The measurements do not support it (relative accuracy is
  4× worse outside `[8,128)`).
* **Neural-network storage.** The measured verdict is negative; P2-1 only closes the question
  against the right competitors.

---

# Appendix A — paste-ready prompts

Each block is self-contained: repository path, the facts to verify first, the requirements, and
the acceptance test. They assume no memory of previous sessions.

## A.1 — P0-1: exact accumulation (F-A16)

```
Repo: /workspace/project/BZT-CE32-bit21-bit24.

Task: fix the silent wrong-answer path in exact accumulation for BZT-A21 v1.4 (finding F-A16).

Verify first: bzt_ce32/arithmetic.py::code_m_e decodes IEEE binary32 fields, and
dot_exact_codes()/ExactAccum.add_code_product() accept any uint32 with no format parameter.
Measured: ExactAccum().add_code_product(0x004B0001, 0x3F800000).exact == 6.887663613147805e-39,
while A21H14.decode_frac(0x004B0001) == 274877972481/274877906944 (1.0000002384222171).

Requirements:
1. Add an explicit format argument (default p24/binary32, for back-compat) to
   ExactAccum.add_code_product and dot_exact_codes. For v1.4 codes use V14Format.dyadic()
   (exact for every finite code) — never code_m_e.
2. Document and enforce the exactness domain: hull codes with g >= 6 are not multiples of 2^-23
   (measured: (v-n)*2^23 is not an integer). Either widen the accumulator to 2^-148 bins so the
   result is exact for every finite v1.4 code, or raise a documented UnsupportedCode error.
   Silent rounding is not acceptable.
3. Turn the two strict xfails in tests/test_v14_exactdot.py into passing tests (remove the
   markers) and add: every hull g in 0..31, uniform ring, BODY, subnormal, NaN/INF propagation,
   and a 10^4-element random dot compared against a Fraction sum.
4. Update README: the "BZT-A21H ... 3.57 ns on the uniform grid / 0 error" row must state which
   classes are exact, cite the new measurement, and drop the A21-fix extrapolation.
5. Update docs/STATUS.md and docs/AUDIT_v1.4.md: mark F-A16 fixed with the commit hash.

Acceptance: pytest tests -q green with no xfail; make -C csrc green; no claim without a number.
```

## A.2 — P0-2: exhaustive driver and CI (F-A13, F-A15, F-A17)

```
Repo: /workspace/project/BZT-CE32-bit21-bit24.

Task: make the exhaustive driver and CI actually cover v1.4 (F-A13, F-A15, F-A17).

Reproduce: python3 benchmarks/exhaustive.py --formats a21h14 --stride 1 --shards 4
-> AssertionError: noncanonical == 0 (205,783,040). EXPECTED_REDUNDANT_ZERO = 2 is v1.3-only
(v1.4 reports redundant_zero = 0, ring_zero = 16,777,216); FIELDS drops the value_lost column;
the default --out recreates results/exhaustive.csv, the stale name removed in F-A5.

Requirements:
1. Per-format expectations: v1.3 hybrids (noncanonical > 0, redundant_zero == 2); v1.4
   (noncanonical == 205,783,040 for N=7, 202,440,704 for N=9, redundant_zero == 0,
   ring_zero > 0). Assert value_lost == 0 for every format and add value_lost to FIELDS.
2. Defaults: --formats a21h14,a21h14_n9, --out results/v1.4/exhaustive_v14.csv; legacy formats
   reachable by flag only.
3. csrc/Makefile check: add "python3 gen_vectors_v14.py | build/selftest_v14"; point the
   exhaustive step at the v1.4 formats and the new output path.
4. .github/workflows/tests.yml: the c job runs the v1.4 selftest; the python job builds csrc (or
   a dedicated job does) so tests/test_v14_parity.py runs instead of skipping — make a skip fail.
5. bzt_ce32/codecs.py: add a21h14, a21h14_n9, a21h_n9 to CANDIDATES.

Acceptance: make -C csrc check green; a clean checkout runs the parity test (no skip) in CI;
python3 benchmarks/exhaustive.py --formats a21h14 --stride 1 completes and reports
value_lost = 0.
```

## A.3 — P0-3: hygiene (F-A14, F-A18, F-A19, F-A21)

```
Repo: /workspace/project/BZT-CE32-bit21-bit24.

Task: repository hygiene; no behaviour changes to the format itself.

1. Make the core importable without numpy: move vectorised helpers to bzt_ce32/vec.py (or
   lazy-import numpy inside functions) so `python -c "import bzt_ce32"` works on an image with no
   numpy. Add a CI step that installs only pytest and runs the pure-Python tests.
2. results/ce32_v1/NOTICE.md: state that the posit32 rows were produced before the F-A10/F-A11
   fixes (e.g. boundary/posit max_rel = 1.94e+84 is an artefact) and point to results/v1.4/ as
   authoritative. Link it from results/ce32_v1/REPORT.md and results/README.md.
3. docs/findings.md F-01: mark fixed upstream (bekzodjhan/Bekzodjon-Teoriyasi main now negates
   the input) and note that the same encoder still has the F-A10 underflow bug.
4. pyproject.toml (PEP 621), py.typed, numpy as an optional extra, version read from
   bzt_ce32/__init__.py, and a pinned requirements-dev.txt.

Acceptance: import works with numpy uninstalled; pip install -e . works; NOTICE is linked from
both results READMEs; no stale claim remains (grep the repo for "1.94e+84" and "drops the sign").
```

## A.4 — P1-1/P1-2: geometry (the main scientific task)

```
Repo: /workspace/project/BZT-CE32-bit21-bit24.

Task: choose the final bit allocation with measurements (P1-1, P1-2). Do not tune on the data
you report: keep a held-out input set.

Configurations (all with the v1.4 one-meaning-per-code rule and canonical specials):
  class=2, E=8, M=21, N=7   current A21H
  class=2, E=8, M=21, N=5   zone [1,32)
  class=2, E=8, M=21, N=6   zone [1,64)
  class=2, E=8, M=21, N=8   zone [1,256)
  class=1, E=8, M=22, N=6   one class bit (hull vs BODY), no uniform ring
  class=1, E=8, M=22, N=7
  class=0, E=8, M=23, N=0   plain binary32 (control)
For each: accuracy on uniform_pm1, uniform_pm128, near_integer, market_cents, loguniform_pm8dec
(max/mean/median absolute, max/p99.9 relative), class histogram, duplicate count, zone width,
and "relative precision bits per decade".

Deliverable: docs/GEOMETRY.md — one table, a recommendation with reasoning, and the numbers of
the losers. If the evidence says the 2-bit class field does not pay for itself, recommend the
1-bit or 0-bit variant and say what is lost.
Implement the winner in bzt_ce32/v14.py behind a name; keep the current one for comparison.

Acceptance: every row of the table is a CSV in results/geometry/; the recommendation names the
metric that decided it.
```

## A.5 — P1-3: A22/A23/N9 under v1.4

```
Repo: /workspace/project/BZT-CE32-bit21-bit24.

Task: bring A22 (E=7, M=22), A23 (E=6, M=23) and the N=9 variant (E=10, M=19) into v1.4 and
measure them exactly like the main format.

1. Add the three parameter sets to bzt_ce32/v14.py with the same class rules, canonical codes
   and tie-break. (A21H14_N9 already exists as the template.)
2. Run v14_accuracy, v14_special, v14_ordering, v14_speed, v14_ml for each; write one CSV row
   set per format into results/v1.4/.
3. Exhaustive sweep per format (2^32, stride 1, 4 shards) with value_lost = 0.
4. docs/FORMAT_COMPARISON.md: add the rows and state which parameter set wins and why.

Acceptance: three new formats in the tables, exhaustive counters summing to 2^32 each, and a
one-paragraph verdict.
```

## A.6 — P2-1: ML against the real competitors

```
Repo: /workspace/project/BZT-CE32-bit21-bit24.

Task: answer "is A21 useful for ML?" against fp16 / bfloat16 / tf32, not against float32.

1. Extend benchmarks/v14_ml.py with float16 (numpy), bfloat16 (ml_dtypes or manual truncation of
   float32), and a tf32-like 10-bit-mantissa baseline; keep the existing storage/arithmetic split.
2. Add a real training loop: 2-layer MLP, deterministic dataset committed under data/, 200 SGD
   steps, final loss and the loss curve for float64/float32/fp16/bf16/A21.
3. Report where A21 wins (expected: price-like inputs in [1,128)) and where it loses (matmul,
   MLP) with exact numbers. Rewrite docs/FORMAT_COMPARISON.md §6 and docs/STATUS.md.

Acceptance: the ML verdict is stated relative to fp16/bfloat16; results/v1.4/ml.csv contains the
new rows; no claim without a number.
```

## A.7 — P2-2: independent implementation and the encode proof

```
Repo: /workspace/project/BZT-CE32-bit21-bit24.

Task: remove the single-author risk and prove the encoder's nearest-neighbour property.

1. Write a deliberately naive decoder from docs/SPECIFICATION_v1.4.md only (separate module, no
   imports from bzt_ce32.v14) and compare against A21H14.decode_frac over 10^8 samples plus every
   boundary code.
2. Miniature sub-format N=3, M=4, E=4: enumerate every code, and for every value on a dense grid
   verify that encode() returns the true nearest code by brute force over the whole code space.
3. Tie-break differential test: for every adjacent candidate pair, feed the exact midpoint and
   assert Python and C both pick the even payload LSB.

Acceptance: the independent decoder matches on every sample; the miniature proof is a test that
runs in CI in under 60 s; the tie test covers all candidate pairs of the miniature format.
```

## A.8 — P3: price/ledger product

```
Repo: /workspace/project/BZT-CE32-bit21-bit24.

Task: turn the format into a usable price/ledger library — the only use case the measurements
support.

1. bzt_ce32/price.py: Price on A21H14 with exact cents, add/sub/mul-by-int, compare, to_decimal;
   no float in the API; documented rounding at the zone boundary.
2. Exact accumulator for prices (2^-148 bins, from P0-1), tested against Fraction on 10^5 random
   books.
3. End-to-end: a 10,000-entry synthetic order book; total notional error and mis-ordered prices
   for float64 vs Q16.16 vs A21H14 -> results/v1.4/prices.csv.
4. Packaging: pip install -e ., py.typed, numpy-free core, single version source.

Acceptance: a user can install, encode prices exactly, sum them with zero drift, and reproduce
the error table.
```
