# Changelog

## Unreleased — Python 3.11 syntax gate (T02)

### Fixed
* **`benchmarks/exhaustive.py:69` did not parse on Python 3.11.** It used PEP 701 nested
  same-quote f-strings (`f"{"format":10s} ..."`), which is 3.12+ only. `SyntaxError: f-string:
  expecting '}'` on 3.11; fine on 3.13.

### Why it was invisible
The 3.11 CI job runs only `pytest tests`, and the suite never imports `benchmarks/`. The one
job that runs `exhaustive.py` runs it on **3.13**. So the file was broken for the oldest
supported interpreter and no job could see it.

### Added
* A **syntax gate** in the `tests.yml` matrix: every `.py` is compiled on the matrix
  interpreter before pytest runs. Mutation-tested by restoring the bad f-string —
  `3.13 -> 0 syntax errors` (does not catch), `3.11 -> 1 error` (catches). That is the whole
  argument for gating on the oldest interpreter rather than the newest.

## Unreleased — F-A34 prior art, and two citations that were wrong

### Fixed
* **The quire formula was the draft's, not the standard's.** The paper cited `nbits²/2` as
  "Posit Standard (2022)". The published standard §3.1 says *"There is a quire format of
  precision 16n"*, and Table 1 gives 128/256/512 bits for posit8/16/32. The two formulas
  agree **only at n = 32** — the single width this project compares against — so the error was
  invisible in the one place it was used.
* **The Kulisch width was quoted without its qualifier.** 584 bits includes 30 capacity bits;
  the minimum exact width for binary32 is **554 bits** (Uguen et al. 2017, Table 1). Ratios
  restated as **4.3–4.6×** with both figures, rather than the more flattering one alone.

### Added
* §6 rewritten as real prior art with nine references read directly: Morris (1971) for tapered
  precision, Kulisch (1997), Uguen et al. (2017), the Posit Standard (2022), Gustafson &
  Yonemoto (2017), PT-Float (ARITH 2024), Lindstrom et al. (2018), IEEE 754-2019.
* §6.1 states explicitly that **A21H is not a tapered format**: tapered varies *relative*
  precision by binade, A21H varies the *interpretation of the payload* by class to give
  absolute precision in a declared zone. Conflating them would be the easiest way to overclaim.

Patent databases were not searched, and the paper says so.

## Unreleased — F-A14 numpy is now optional

### Fixed
* **`import bzt_ce32` no longer requires numpy.** `codecs.py` imported numpy at module level
  for one call inside a default `quantize`, and imported `vector` eagerly, which imports numpy
  at *its* module level — so the whole package was unimportable on a bare interpreter even
  though the scalar exact path never touches numpy. Both imports are now lazy: the package
  imports and every scalar path works without numpy, and `quantize` raises a normal
  `ImportError` if it is actually needed and absent.

### A test that was not testing what it claimed
The first guard for this used `find_module`/`load_module`, the finder API **removed in Python
3.12**. On 3.13 the finder was silently ignored, `import numpy` succeeded, and the test would
have passed with the defect present. Rewritten with `find_spec` plus `sys.modules['numpy'] =
None`, and the mutation run confirms it now goes red when the eager import is restored:

```
F-A14  restore the module-level `from . import vector`   -> 1 failed
```

Worth recording because it is the audit's own pattern, one level up: the guard against guards
that cannot fail was itself a guard that could not fail. It was caught only because the test
was run against the unfixed code first.

## Unreleased — tests/test_guards.py, and the mutation run that validates it

### Added
* `tests/test_guards.py` (12 tests). Ten of the fifteen audit findings were a guard that
  could not fail, so these tests assert the **bad** path is reachable, not just that the good
  path works. Each names its finding and what the code did before the fix.

### Mutation-tested
A guard that has never been seen to fail is not a guard, so each fix was reverted in turn and
the suite re-run. All four mutations are caught:

| mutation | result |
|---|---|
| F-A24: every zero result forced to `+0` | 4 failed |
| F-A23: `k_scale` back to the literal `148` | 1 failed |
| F-A29: `EXPECTED_REDUNDANT_ZERO` back to one constant | 1 failed |
| F-A28: `value_lost` dropped from `FIELDS` | 1 failed |

One honest limitation, found by doing this: the F-A23 mutation is caught by
`test_the_two_formats_do_not_share_a_scale`, **not** by the key-ordering test. A uniform
scale change preserves order, so ordering cannot detect it — only the scale assertion can.
The ordering test is still worth having (it caught the 1.5-read-as-1.875 inversion), but it
is not the guard against this particular regression, and the file now says so.

## Unreleased — F-A23b the C comparator could not hold a21h14_n9

### Fixed
* **`bf_cmp_v14` was correct for exactly one format.** `V14_K_SCALE` was the literal `148`,
  which is `bias + M` for `a21h`; `a21h14_n9` needs `530`. The magnitude limbs were also sized
  for the wrong bound: the comment claimed `p * 2^(148-k) < 2^275` and five limbs (320 bits)
  would do, but the real bound is `2^(M + emax)` — **1042 bits** for n9 — so the limb count was
  wrong by 3× too.
* The BODY branch then did `p <<= -kk`, and for `a21h14_n9` `kk` reaches `-492` at `ef = 1022`.
  Shifting a 128-bit temporary by 492 bits is undefined behaviour, and the value it was
  supposed to represent needs 1042 bits regardless.

Now: `v14_k_scale(f) = bias + M` is read from the format, `V14_LIMBS` is 18 (1152 bits) with a
`_Static_assert` on `19 + 1023 + 64`, and the shift lives in the limb placement instead of in
the value.

### Added
* `selftest_v14 --cmp-n9` and a new format struct `BZT_A21H_N9`, so the comparator is exercised
  on the format the constant got wrong. `tests/test_v14_parity.py` is now parametrised over
  both: 20000 random pairs each, `mismatches=0`.

The old test only ever ran `--cmp` — the one format whose scale matched the constant. That is
why the defect survived: the test was correct, and it was testing the wrong thing.

## Unreleased — F-A31/F-A33 the framing, and a spec that misdescribed its own code

### Changed (framing, from F-A31)
* `README.md` and `SPECIFICATION.md` §1 no longer imply that correctly rounded reduction is a
  property of this format. It is a property of exact accumulation, which posit32 has had as the
  quire since 2017, and with a wider significand posit32 is the *more* accurate of the two
  (7.0e-09 vs 1.6e-07). The claim the project now makes is the one the evidence supports: **same
  accuracy, much narrower accumulator** — 128 bits against 584 for a binary32 Kulisch
  accumulator, over a declared range.
* `README.md` known-issues list brought up to date: F-A13 and the driver defects are fixed;
  F-A14 (numpy) and F-A23b (`--cmp` on `a21h14_n9`) remain open.

### Fixed
* **F-A33 — the specification misdescribed its own accumulator.** §10.2 said "a signed integer
  window over `2^[-320, 240]` (4096 bins of 64 bits, or one 384-bit integer in the C path),
  exact while `|count| < 2^40`". The C path is `__int128` — **128 bits**, not 384 — and the
  validity condition is on the magnitude of the sum in units, not on the count. The quoted
  figures describe a proposed binned design and were presented as shipped. Now a table of the
  three implementations (unbounded Python `int`, 128-bit C `acc46`, proposed binned design) with
  the condition each actually enforces.

## Unreleased — F-A32 the exact accumulator wrapped silently

### Fixed
* **`acc46.overflow` was never set (F-A32).** `acc46_result` tested it and returned NaN, and
  the struct declared it, but `acc46_add_product` never wrote it — a guard that could not
  fire. `fix_units` also did `llround(fabs(v) * 8388608.0)` into an `int64_t`, which is
  undefined behaviour for `|v| >= 2^40` (~1.1e12), far inside the `a21_fix` range of 3.35e38.

  Measured before the fix:

  ```
  v=1e+13   v*v exact=1e+26   acc46=1.20893e+24   overflow=0   WRONG
  v=3e+38   v*v exact=9e+76   acc46=1.20893e+24   overflow=0   WRONG
  ```

  One term, an ordinary magnitude, a plausible-looking wrong answer. After the fix both
  return NaN with `overflow = 1`. `fix_units` now reports range failure instead of
  converting, and `__builtin_add_overflow` guards the 128-bit accumulation.
  `selftest_fast` gained six probes (`acc46_probes=6 acc46_mismatches=0`).

### The accumulator width claim that survives F-A31

F-A31 showed that "correctly rounded" is not a BZT differentiator. The claim that does
survive is the width of the accumulator, and it is now measured against published figures:

| accumulator | width | source |
|---|---|---|
| posit32 quire | **512 bits** | Posit Standard (2022), `16·nbits` = `nbits²/2` |
| binary32 Kulisch super-accumulator | **584 bits** | Kulisch sizing, `2(bias+fbits) + 2·bias + 2 + 30` |
| this project, `acc46` | **128 bits** | `__int128` in `csrc/bzt_fast.h` |

So the accumulator is **4.6× narrower** than a Kulisch accumulator for the same 32-bit
storage — but with a restricted validity domain (`|v| < 2^40`, `|sum| < 2^127` units at
2^-46), which F-A32 has now made explicit and enforced instead of silent. That is the
defensible claim: same accuracy, much narrower accumulator, over a declared range.

## Unreleased — F-A31 exact-accumulation parity benchmark

### Added
* `benchmarks/exact_accum_parity.py` — measures naive vs exact accumulation for
  `a21h14`, `p24`, `posit32_es2` and `q16.16` against the exact rational sum of the
  quantised operands, and writes `results/exact_accum_parity.txt`.

### Finding (no code changed)
Under exact accumulation **every** format is correctly rounded: the error is about half an
ulp of its own grid and does not grow with `n`. So "correctly rounded dot product" is a
property of exact accumulation, not of BZT — posit32 has had it as the quire since 2017.
The measured spread is the formats' own significand widths, not accumulation quality:

| format | significand | naive | exact |
|---|---|---|---|
| a21h14 | 21 | 8.8e-07 | 1.1e-07 |
| p24 | 24 | 3.1e-06 | 5.5e-08 |
| posit32_es2 | ~28 | 1.9e-07 | **6.1e-09** |
| q16.16 | fixed | 2.1e-05 | 5.7e-06 |

A claim that BZT is more accurate *because* it accumulates exactly has to be restated: the
defensible claim is the cost of the accumulator (width, ops per term), not the accuracy.

## Unreleased — F-A27..F-A30 exhaustive verifier and its driver

### Fixed
* **`zero_sign_lost` (F-A27).** `redundant_zero` merged two different things: a benign
  duplicate zero, and a zero that came back with the wrong sign. The second is a defect.
  Split, with `signbit` compared across the round trip. Result over the whole 2^32 code
  space of `a21h14`, `a21h14_n9`, `a21h`, `a21`: `zero_sign_lost = 0` for all four, so the
  worry did not materialise — but it is now visible if it ever does.
* **`FIELDS` dropped `value_lost` (F-A28).** `csv.DictWriter(..., extrasaction="ignore")`
  discarded the one counter that says "a duplicate encoding lost its value", so no CSV ever
  contained it and nothing asserted it. Added, together with `zero_sign_lost`, and both are
  now asserted to be `0`.
* **`EXPECTED_REDUNDANT_ZERO` was one constant (F-A29).** It is `2` for v1.3 and `0` for
  v1.4, where the canonical zero *is* the BODY zero. Now a per-format dict.
* **The driver could not regenerate the v1.4 CSV (F-A30).** `assert noncanonical == 0` is
  false for the v1.4 hybrids by design (205,783,040 legal duplicate encodings, F-A13), so
  the assert could never pass and the CSV was unmaintainable. Replaced by per-format
  expectations and stride-aware bounds: exact at `--stride 1`, an upper bound otherwise.

### Regenerated
`results/exhaustive.csv` (v1.3, 4 formats) and `results/v1.4/exhaustive_v14.csv`
(a21h14, a21h14_n9, `--stride 1`). **Every pre-existing cell is byte-identical** — only the
new column was added. The measurements did not change; the instrumentation did.

## Unreleased — F-A25 prose test counts

### Changed (docs)
* `README.md` no longer quotes a test count. It said `373 passed` (actual 492) and
  `260 tests`. A number that is right on the day it is written and wrong a week later reads
  as evidence and is not; the suite's own output is the number. The v1.3.1/v1.4 audit and
  report counts are left untouched as historical records.

## Unreleased — F-A23 sort-key scale

### Fixed (normative)
* **`sort_key` scaled by a constant, not by the format.** `K_SCALE = 148` is `bias + M` for
  the default split (`E=8, M=21`). `a21h14_n9` (`E=10, M=19`) needs `530`, so:
  `sort_key(code, A21H14_N9)` raised `AssertionError: dyadic exponent 529 exceeds K_SCALE`
  on every subnormal, and `sort_key(code)` with the default argument decoded `a21h14_n9`
  words under the wrong split — the code for `1.5` produced the key for `1.875`, and
  336 of 2990 adjacent sorted pairs came out inverted. `V14Format.k_scale = bias + M` now
  drives the scaling, and the bare `assert` (which `python -O` removes) is an explicit
  `ValueError`.
* Tests: `sort_key` magnitude is checked to be exactly `|value| * 2**k_scale` for random raw
  codes of both formats, and the order is checked over the whole sampled code space of each.
* C `bf_cmp_v14` is unchanged and remains default-split-only: an `a21h14_n9` key needs 658
  bits, the comparator carries 320 (`V14_K_SCALE 148`, five limbs). Registered as F-A23b.

## Unreleased — F-A24 signed zero

### Fixed (normative)
* **Zero results carry the IEEE 754 §6.3 sign.** `Fraction` cannot represent `-0`, so
  `encode_frac(va + vb)` threw the sign away and every zero came back as `+0`:
  `(-0) + (-0)`, `(-0) - (+0)`, `-2 * 0`, `-0 / 3` and `1 / (-inf)` were all `+0`. The
  `x / inf` branch also had two identical arms, which is how it went unnoticed. Signs are
  now `sa and sb` for add/sub and `sa xor sb` for mul/div; `1 - 1` stays `+0`.
  Covered by 102 parametrised cases over A21/A22/A23/a21h14/a21h14_n9/p24.

## Unreleased — F-A22b/F-A22c format-aware special values

### Fixed (normative)
* **Special values are derived per format, not hard-coded.** `correctly_rounded` returned
  the v1.3 INF literal `0x40000000` for every special result. In v1.4 that code is the
  uniform ring with payload 0 and decodes to **0**, so `INF + 0` and `INF * 2` silently
  returned `0`. The codes now come from `fmt.encode_frac`; a format with no infinity
  (Q16.16, posit32) raises `TypeError` instead of inventing a plausible code (F-A22b).
* **+INF is a function of the payload split.** `(BODY << 29) | (0xFF << 21)` was a module
  constant in Python (`v14.py`) and in C (`bzt.h`). It is only correct for `E=8, M=21`:
  for `a21h14_n9` (`E=10, M=19`) it decodes to `1.68e+126`, so `encode_frac(inf)` returned
  that finite number and `is_canonical` rejected the real infinity code `0x3FF80000`.
  Replaced by `V14Format.canon_inf` and `bf_v14_canon_inf(f)`. The C parity suite caught
  the C half (`canonical=263885 mismatches=1`) and now reports `263886, 0` (F-A22c).
* Tests: the special-value suite now runs over `A21, A22, A23, a21h14, a21h14_n9, p24`
  instead of the v1.3 trio, and asserts `INF + 0`, `INF * 2`, `-INF + 0` and the per-split
  infinity code.

### Known open
* **F-A23** — `sort_key(code)` takes no format, so it is wrong for `a21h14_n9`: the
  magnitude is wrong and 336 of 2990 adjacent sorted pairs break. Not fixed here; it needs
  a signature change and is tracked separately.

## Unreleased — F-A22 error-bound correction

### Fixed (normative)
* **The hull error bound is piecewise, not a single law.** `|err| <= d·2^-17` was stated for
  every `d` = distance to the nearer integer. It fails below `gap_step = 2^-(2^hull_s+1)·(1+2^-m2)`
  (`2^-33·(1+2^-16)` for A21): `r = 0` is reserved for the exact zero offset, so the finest hull
  binade starts at `gap_step`, not at `2^-33`. Below it the encoder stores the exact integer
  (BODY) and the error floors at `gap_step/2` (5.82e-11 for A21). Counterexample
  `x = 2 - 2^-40`: measured error `2^-40`, the old claim gave `2^-57` (131072x).
  `AdaptiveFormat.ring_error_bound` is now piecewise and `gap_floor` / `gap_step` are exposed;
  `docs/SPECIFICATION_v1.4.md` §9, `SPECIFICATION.md` §4.1b/§9.3, `README.md`, `AGENTS.md` and
  `results/ce32_v1/REPORT.md` were corrected. **No encoder/decoder behaviour changed** — the C
  parity suite (263,886 encode + 4,030 decode vectors) still reports 0 mismatches.

## 1.4.0 (unreleased)

The v1.4 design pass: one meaning per code, an exact ordering key, and the C/Python parity
that proved the first two. No accuracy, range or storage claim changes — the value set is
bit-for-bit the v1.3 value set (2,965,110,783 distinct finite values, verified exhaustively).

### Changed (normative)
* **Class `10` is the uniform ring for every payload.** ±INF moved to BODY `E = 0xFF`
  (`0x3FE00000` / `0xBFE00000`), the code BODY already reserved for it. `decode` is total and
  every class is a pure statement about the bit pattern (fixes F-A1).
* Canonical zero is BODY `0x20000000` / `0xA0000000`; the ring zero codes (`0x00000000`,
  `0x40000000`, ±) stay legal but are never emitted.
* Tie-break inside a grid is now nearest → even payload LSB (was "lowest code", which biased
  exact midpoints by half an ulp). Across classes: nearest → hull < BODY < uniform.
* `docs/SPECIFICATION_v1.4.md` is the normative document; `SPECIFICATION.md` carries a
  "superseded for A21H" note on the class table.

### Added
* `bzt_ce32/v14.py` — `A21H14`, `A21H14_N9`, `sort_key` (exact value order over all 2^32 codes,
  no binary64), `order_key` (within-class only).
* `csrc/bzt_fast.c` — `bf_encode_v14`, `bf_decode_v14`, `bf_cmp_v14`; `BZT_RING_UNIFORM` in
  `csrc/bzt.h` (F-A6); `csrc/selftest_v14.c`, `csrc/gen_vectors_v14.py`, `csrc/bench_v14.c`.
* `tests/test_v14_format.py`, `tests/test_v14_sortkey.py`, `tests/test_v14_parity.py` — the last
  one replays 263,886 encode + 4,030 decode vectors and 20,000 comparator pairs against Python.
* `benchmarks/v14_accuracy.py`, `v14_special.py`, `v14_ordering.py`, `v14_speed.py`, `v14_ml.py`
  → `results/v1.4/` (accuracy, binade, gap, special, special values, oracle check, ordering,
  speed, ML, exhaustive).
* `docs/FORMAT_COMPARISON.md` — every measured comparison (binary32, binary64, posit32 es=2,
  Q16.16), including where A21 loses.
* `docs/AUDIT_v1.3.1.md` §9 — resolution status of F-A1…F-A12.

### Fixed
* **F-A10 (new)** `bzt_ce32/posit.py` encoded every underflow as `maxpos` (`1e-45` → `1.33e36`)
  and negative underflow as NaR. Now rounds to the nearest of `{0, minpos, …}` with ties to the
  even code; regression test added. All posit numbers in `results/v1.4/` are post-fix.
* **F-A11 (new)** the accuracy/special scripts read any `float` result as ±INF, so posit's `+0`
  was counted as overflow. Fixed in the v1.4 scripts; the v1.3 CSVs keep the artefact.
* **F-A12 (new)** `v14_mag_shift` dropped the top bits of a 128-bit shift (14 wrong comparator
  answers per 20,000) and the negative bucket was not inverted (2,769 per 20,000). Found by the
  parity test, fixed, re-verified.
* **F-A5** `results/exhaustive.csv` → `results/exhaustive_legacy_4fmt_stride61.csv` so the stale
  stride-61 sweep cannot be cited by accident.
* `csrc/exhaustive.c` gained a `value_lost` counter: duplicates must decode to the value of their
  canonical code. Both v1.4 formats: 0 over all 2^32 codes.

### Measured (v1.4, this machine — `results/v1.4/`)
* Accuracy: `2^-23` absolute in `[1,128)` (32× better than binary32); relative error 4× worse
  below 1 and above 128, parity on `[2,8)`, 4×/16× better on `[8,32)`/`[32,128)`.
* Near integers: 275,000× better than binary32 at `d = 1e-9`, 16× at `d = 0.1`.
* Speed (native C): encode 48.4×, decode 9.0×, add 73.2×, mul 72.3× binary32 — unchanged from
  v1.3, because only two codes changed meaning.
* Ordering: `sort_key` 0 violations over 100,000 codes, including 17,498 adjacent pairs binary64
  cannot separate; `order_key` still has 2 (plain) / 4 (hybrid) cross-class inversions.
* Exhaustive 2^32 × 2 formats, stride 1: counters sum to exactly 2^32, 0 value-losing duplicates.
* Tests: 364.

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
