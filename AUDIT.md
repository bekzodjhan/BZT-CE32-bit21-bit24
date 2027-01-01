# AUDIT.md — every known defect, what is strong, what happens next

Single entry point for the state of BZT-CE32 v1.4.0. It consolidates
[`docs/STATUS.md`](docs/STATUS.md), [`docs/AUDIT_v1.4.md`](docs/AUDIT_v1.4.md) and
[`docs/ROADMAP.md`](docs/ROADMAP.md); if they ever disagree, this file wins until they are
regenerated.

Environment for every number below: `Linux x86_64`, 4 cores (AMD EPYC 9B14),
`gcc 14.2.0 -O2` (no `-ffast-math`, no `-march=native`), `python 3.13.15`, `numpy 2.6.0`.

**Rule of this repository:** no claim without a measurement. Every number here traces to a CSV
in `results/` or to a test in `tests/`.

**Severity** 🔴 critical · 🟠 high · 🟡 medium · ⚪ low
**Status** ✅ fixed · ❌ open · 🔒 open but pinned by a failing-by-design test

---

## 1. TL;DR

1. The **format is finished and verified at the code level**: all 2^32 codes decode, no code loses
   its value, ordering is exact without binary64, C and Python agree bit for bit.
2. Its **accuracy is a zone property, now measured honestly**: 32× better than binary32 in
   absolute terms inside `[1,128)`, up to 275,000× closer near integers, **4× worse in relative
   terms outside `[8,128)`**.
3. It is **9–73× slower** than hardware float32, has no SIMD path for the shipped format, and is
   **not usable for neural-network tensors** (7–27× worse than binary32 on matmul/MLP).
4. **One bug returned a wrong answer silently** (`F-A16`, exact accumulation read binary32
   fields). It is **fixed**: the accumulator now takes the format (`ExactAccum(fmt=…)`,
   `dot_exact_codes(…, fmt)`), a bare code raises `TypeError`, and
   `dot([0x2FF00000],[0x2FF00000]) == 9/4`. Regression: `tests/test_v14_exactdot.py`.
5. The measurements support **one** product: a **price / ledger / decimal-adjacent format**.
   They do not support a general float32 replacement.

---

## 2. What is verified and strong

| property | value | evidence |
|---|---|---|
| total decode, both formats | 2^32 codes each, 0 crashes, 0 invalid codes | `results/v1.4/exhaustive_v14.csv` |
| duplicates that lose their value | **0** | same, `value_lost` column |
| counters | sum to exactly 2^32 | same |
| distinct finite values | 2,965,110,783 (unchanged from v1.3) | `canonical + below_double − 1` |
| C ↔ Python parity | 263,886 encode + 4,030 decode vectors, 0 mismatches | `csrc/build/selftest_v14` |
| comparator parity | 20,000 random code pairs, 0 mismatches | `selftest_v14 --cmp` |
| exact ordering | 0 violations over 100,000 codes | `results/v1.4/ordering.csv` |
| ordering beyond binary64 | 17,498 adjacent pairs binary64 cannot separate, all ordered correctly | same |
| absolute accuracy in `[1,128)` | `2^-23` = 32× better than binary32 | `results/v1.4/accuracy.csv` |
| near-integer accuracy | 275,000× better than binary32 at `d = 1e-9`; 676,000× better median | `accuracy_by_gap.csv` |
| range | `5.6e-45 … 3.4e38`, with ±0, ±INF, NaN | `special_values.csv` |
| class usage | uniform in-zone: 80 % uniform ring / 19 % hull / 1 % BODY; near-integer: 99.8 % hull | §4.3 |
| test suite | 373 passed (2026-12-31; `requirements-test.txt`, `BZT_REQUIRE_NATIVE=1`) | `pytest tests -q` |

---

## 3. Defect register

### 3.1 Summary

| id | severity | status | one line |
|---|---|---|---|
| **F-A1** | 🔴 critical | ✅ fixed | class `10` had two meanings (uniform ring *and* ±INF), 1,073,741,822 codes |
| **F-A2** | 🟠 high | ✅ fixed | `order_key` / "sort by (class, key)" is not value order (2–4 inversions) |
| **F-A3** | 🟡 medium | ✅ fixed | README claimed 4×–16× better "inside `[1,128)`"; at `[1,2)` it is 4× **worse** |
| **F-A4** | 🟡 medium | ✅ fixed | "0 canonicality defects" headline hid 205,783,040 legal duplicates |
| **F-A5** | ⚪ low | ✅ fixed | stale `results/exhaustive.csv` (4 formats, stride 61) next to the real sweep |
| **F-A6** | ⚪ low | ✅ fixed | `BZT_INF = 2` was the uniform-ring class in the hybrids |
| **F-A7** | ⚪ low | ❌ open | README bit-layout diagram is unlabelled (plain A21 next to the A21H table) |
| **F-A8** | ⚪ low | ❌ open | registry/docs mix format / regime / variant / oracle names |
| **F-A9** | ⚪ low | ✅ none | "smallest subnormal is 2^-148" — not a defect, the text always said `2^-147` |
| **F-A10** | 🔴 critical | ✅ fixed | posit32 baseline encoded **every** underflow as `maxpos` (`1e-45 → 1.33e36`) |
| **F-A11** | 🟡 medium | ✅ fixed | measurement read any `float` result as ±INF, so posit's `+0` counted as overflow |
| **F-A12** | 🟠 high | ✅ fixed | C comparator: 128-bit shift dropped top bits (14/20,000), negative bucket not inverted (2,769/20,000) |
| **F-A13** | 🟠 high | ❌ open | `benchmarks/exhaustive.py` **crashes** on the primary format (`noncanonical == 0` is false for hybrids) |
| **F-A14** | 🟡 medium | ❌ open | `import bzt_ce32` hard-requires numpy |
| **F-A15** | 🟠 high | ✅ fixed | `make check` and CI never ran `selftest_v14`; the parity test was assumed to skip in CI (measured 2026-12-31: it failed instead, on the PATH-resolved python3) |
| **F-A16** | 🔴 critical | ✅ fixed | exact accumulation decoded **binary32** fields → wrong answer for A21H codes, no error. The format is now mandatory |
| **F-A17** | 🟡 medium | ❌ open | `codecs.CANDIDATES` lacks `a21h14`, `a21h14_n9`, `a21h_n9` |
| **F-A18** | ⚪ low | ❌ open | `docs/findings.md` still says the upstream posit encoder drops the sign (fixed upstream) |
| **F-A19** | 🟡 medium | ✅ fixed | v1.3 CSVs still carry the posit artefact (`max_rel = 1.94e+84`) — now warned about |
| **F-A20** | ⚪ low | ❌ open | hull encoder's ±2 candidate window is sampled, not proven; no tie-break test |
| **F-A21** | ⚪ low | ❌ open | no `pyproject.toml`, no `py.typed`; version only in `__init__` |
| **F-A22** | 🔴 **high** | ✅ fixed | hull bound `d·2^-17` was stated for **all** `d`, but it fails below `gap_step = 2^-33·(1+2^-16)`: `r = 0` is reserved for the exact zero offset, so the finest binade does not start at `2^-33` and the error floors at `gap_step/2`. Counterexample `x = 2-2^-40`: measured `2^-40`, old claim `2^-57` (131072×). Spec/README/AGENTS/`results/` corrected; `ring_error_bound` is now piecewise; 4 tests added |
| **F-A22b** | 🔴 **high** | ✅ fixed | `correctly_rounded` built every special result from the v1.3 literal `0x40000000`. In v1.4 that code is the uniform ring with payload 0 and decodes to **0**, so `INF + 0` and `INF * 2` returned `0` with no exception. Now derived per format from `fmt.encode_frac`; formats with no infinity (Q16.16, posit) raise instead of inventing a code |
| **F-A22c** | 🔴 **high** | ✅ fixed | the +INF code `(BODY<<29)\|\(0xFF<<21\)` was a module constant in **both** Python (`v14.py`) and C (`bzt.h`, `bzt_fast.h`). It is correct only for `E=8, M=21`: for `a21h14_n9` (`E=10, M=19`) it decodes to `1.68e+126`, so `encode(inf)` produced that number and `is_canonical(0x3FF80000)` was false. Now `V14Format.canon_inf` / `bf_v14_canon_inf(f)`; caught by the C parity suite, which reported `canonical=263885 mismatches=1` |
| **F-A23** | 🔴 **critical** | ✅ fixed | `sort_key(code, fmt=A21H14)` **does** take a format — the defect is that the **scale** was the module constant `K_SCALE = 148`, which is `bias + M` for `E=8, M=21` only. `a21h14_n9` needs `530`, so every one of its subnormals hit `assert k <= K_SCALE` and raised (`k = 529`), while the default-split key on an `a21h14_n9` code was silently wrong: `1.5` read as `1.875` and 336 of 2990 adjacent sorted pairs were inverted. Now `V14Format.k_scale = bias + M`, an explicit `ValueError` instead of a bare `assert`, and magnitude/order tests over random raw codes. **Correction to the first report:** the earlier claim "sort_key takes no format" was inaccurate — the parameter existed, the constant did not follow it |
| **F-A23b** | 🟡 medium | ❌ **open** | C `bf_cmp_v14` still uses `#define V14_K_SCALE 148` and five 64-bit limbs (320 bits). An `a21h14_n9` key needs `128 + 530 = 658` bits (11 limbs), so the C comparator cannot represent it. It is only reached by `selftest_v14 --cmp`, which runs the default split, so no shipping path is affected; extending it is a separate change |
| **F-A25** | ⚪ low | ✅ fixed | prose test counts drifted: `README.md` said `373 passed` (actual 492) and `260 tests` (actual 24 files / 492 cases); `REPORT_v1.4.md` said `364`, `AUDIT_v1.4.md` said `367`. A stale count reads as evidence, which is worse than no count. The live README now quotes no count and says why; the audit reports are left as historical records |
| **F-A27** | 🟡 medium | ✅ fixed | `redundant_zero` could not tell a *benign* duplicate zero from a *sign-losing* one: both landed in the same bucket, so a codec that returned `+0` for a `-0` word would have been counted as "legal but redundant". Split into `redundant_zero` / `zero_sign_lost` and the sign is now compared through `signbit`. Measured over the full 2^32 code space of `a21h14`, `a21h14_n9`, `a21h`, `a21`: **`zero_sign_lost = 0` everywhere** — the concern did not materialise, but the counter can now see it |
| **F-A28** | 🔴 **high** | ✅ fixed | `benchmarks/exhaustive.py` had a `FIELDS` list that omitted `value_lost`, and `csv.DictWriter(..., extrasaction="ignore")` therefore **silently discarded it**. The C program computed the strongest correctness counter it has — "did any duplicate encoding lose its value" — and the driver threw it away before writing the CSV. Both `value_lost` and the new `zero_sign_lost` are now in `FIELDS` and are asserted to be `0` |
| **F-A29** | 🔴 **high** | ✅ fixed | `EXPECTED_REDUNDANT_ZERO = 2` was a single constant, correct for v1.3 and **wrong for v1.4**, where the canonical zero *is* `0x20000000`/`0xA0000000` and there are none. Same defect class as F-A22c and F-A23: a constant that should have followed the format. Now a per-format dict |
| **F-A30** | 🔴 **high** | ✅ fixed | the driver asserted `noncanonical == 0` for every format, with a comment admitting it is false for the v1.4 hybrids (205,783,040 legal duplicates). The assert could never pass, so **`results/v1.4/exhaustive_v14.csv` could not be regenerated at all** by the committed driver — which is why the CSVs had drifted from the code. The assert is now per-format and stride-aware: exact when every code is visited, an upper bound when canonicality is sampled 1-in-stride |
| **F-A31** | 🔴 **high** | ⚠️ **finding only** | the flagship claim "dot products and reductions correctly rounded" is **never accuracy-benchmarked**. It rests on unit tests alone, and the only exact-accumulator comparison is a *speed* row. New `benchmarks/exact_accum_parity.py` measures naive vs exact accumulation for `a21h14`, `p24`, `posit32_es2`, `q16.16`. Result: **every format is correctly rounded under exact accumulation** (error ≈ 0.5 ulp of its own grid, independent of `n`), so the property is **not a BZT differentiator** — posit32 has had it as the quire since 2017, and with ~28 significand bits it lands at 6.1e-09 where `a21h14`'s 21 bits land at 1.1e-07. Any claim of superior accuracy must be restated as a claim about the **cost** of the accumulator (width, ops per term), not the accuracy it delivers |
| **F-A32** | 🔴 **critical** | ✅ fixed | `acc46.overflow` was **never assigned**. `acc46_result` checked it (`if (a->overflow) return NAN;`) and the field was declared, but `acc46_add_product` just did `a->v += (__int128)ua * (__int128)ub` with no test — so the guard was dead code. Worse, `fix_units` did `llround(fabs(v) * 8388608.0)` into an `int64_t`, which overflows for `|v| ≥ 2⁴⁰ ≈ 1.1e12` — well inside the `a21_fix` range of 3.35e38. Demonstrated: `1e13 × 1e13` returned **1.20893e+24** instead of `1e26`, with `overflow == 0`. **One term**, an ordinary magnitude, a plausible-looking wrong answer. Same pattern as the rest: a guard that could not fire. Now `fix_units` reports range failure and `__builtin_add_overflow` guards the accumulation; both return NaN with `overflow = 1` |
| **F-A33** | 🟡 medium | ✅ fixed | `SPECIFICATION.md` §10.2 described the exact accumulator as "a signed integer window over `2^[-320, 240]` (4096 bins of 64 bits, or **one 384-bit integer in the C path**), exact while `\|count\| < 2^40`". The C path is `__int128` — **128 bits**, not 384 — and the validity condition is on the magnitude of the sum in units, not on the count. The quoted figures describe a proposed binned design and were presented as the shipped implementation. Replaced by a table of the three implementations with the condition each actually enforces |
| **F-A34** | 🟢 low | ✅ fixed | The paper's prior-art table cited the quire as `nbits²/2` "Posit Standard (2022)". That is the **draft** formula; the published standard §3.1 says *"There is a quire format of precision 16n"*. The two agree only at `n = 32`, which is why the error was invisible in the one number this project uses. The Kulisch width was also quoted as 584 bits without qualification — 584 includes 30 capacity bits, and the minimum exact width for binary32 is 554 (Uguen et al. 2017, Table 1). Ratios restated as 4.3–4.6×, both figures given |
| **F-A24** | 🟡 medium | ✅ fixed | every zero result was `+0`: `Fraction` cannot carry a sign on zero, so `encode_frac(va + vb)` discarded it, and the `x / inf` branch had two identical arms. `(-0) + (-0)`, `(-0) - (+0)`, `-2 * 0`, `-0 / 3` and `1 / (-inf)` all returned `+0`. Now IEEE 754 §6.3: `sa and sb` for add/sub, `sa xor sb` for mul/div; 102 parametrised cases over 6 formats |

Legend for the "where" of each open defect: the marker `BUG F-Axx` is written **in the code** at
the defect site (`bzt_ce32/arithmetic.py`, `benchmarks/exhaustive.py`, `bzt_ce32/codecs.py`), so a
reader of the source cannot miss it.

### 3.2 Fixed in v1.4 (F-A1 … F-A12)

| id | fix | evidence |
|---|---|---|
| F-A1 | class `10` is the uniform ring for every payload; ±INF moved to BODY `E = 0xFF` (`0x3FE00000`). One meaning per code, `decode` total. | exhaustive: `inf_payload = 0`, `reserved_body = 4,194,304`, all decoding to ±INF |
| F-A2 | `sort_key = (bucket, ±|v|·2^148)` — exact integer, no binary64. `order_key` kept as a within-class key and its inversions published. | 0 violations / 100,000 codes |
| F-A3 | README row rewritten with the measured per-binade ratios | §4.2 |
| F-A4 | duplicate counts published (205,783,040 / 202,440,704), `value_lost = 0` | `exhaustive_v14.csv` |
| F-A5 | stale file renamed `results/exhaustive_legacy_4fmt_stride61.csv`; `results/README.md` says which file is authoritative | — |
| F-A6 | `BZT_RING_UNIFORM` added; `BZT_INF` kept for the v1.3 path | `csrc/bzt.h` |
| F-A9 | no change needed | `SPECIFICATION.md:96,509` already said `2^-147` |
| F-A10 | underflow rounds to the nearest of `{0, minpos, …}`, ties to the even code; a negative value that underflows encodes as `+0` (posit has no −0) | `tests/test_posit_vectors.py::test_underflow_rounds_towards_zero_not_to_maxpos` |
| F-A11 | finite `float` results are converted to exact rationals instead of being counted as overflow | `benchmarks/v14_*.py` |
| F-A12 | `v14_mag_shift` builds the shifted 128-bit value from 64-bit pieces; the negative bucket inverts the comparison | `tests/test_v14_parity.py`, 20,000 pairs, 0 mismatches |
| F-A19 | `results/ce32_v1/NOTICE.md` + banner in `REPORT.md` | — |

### 3.3 Open defects — detail

#### 🔴 F-A16 — exact accumulation reads the wrong format (critical, pinned)

**Where** `bzt_ce32/arithmetic.py::code_m_e` (marked `BUG F-A16`), used by
`ExactAccum.add_code_product` and `dot_exact_codes`.

**Reproduce**

```python
from bzt_ce32.arithmetic import ExactAccum
from bzt_ce32.v14 import A21H14
ExactAccum().add_code_product(0x004B0001, 0x3F800000).exact
# -> 6.887663613147805e-39          (a hull code times 1.0)
A21H14.decode_frac(0x004B0001)
# -> 274877972481/274877906944 = 1.0000002384222171
```

**Cause** `code_m_e` reads IEEE binary32 fields (sign 31, exponent 30..23). An A21H code has a
2-bit class field at 30..29, so the same bits are reinterpreted. No format argument, no check.

**Impact** (a) a caller passing v1.4 codes gets a wrong answer silently; (b) the README row
`BZT-A21H … 3.57 ns on the uniform grid … 0 error` was an extrapolation from A21-fix
(`csrc/bench2.c:186` measures `acc46` on A21-fix codes), and it is false for hull codes with
`g ≥ 6`, which are not multiples of `2^-23` (§4.4).

**Status** ✅ **fixed (2026-12-31).** `code_m_e(code, fmt)` decodes through `fmt.dyadic()`;
`ExactAccum(fmt)` and `dot_exact_codes(ca, cb, fmt)` require the format; a code entry without one
raises `TypeError` naming F-A16; a NaN/inf code raises `ValueError` instead of returning a number.
`p24.P24_FORMAT.dyadic()` was added so binary32 codes go through the same single path.

```python
dot_exact_codes([0x2FF00000], [0x2FF00000], A21H14)   # 9/4 = 2.25, was 1.906e-19
```

**Pinned by** `tests/test_v14_exactdot.py` — the audit reproducer, the loud-failure paths, a
400-term accumulator check per format against `Fraction`, and a 200-term dot check.

#### 🟠 F-A13 — the exhaustive driver cannot run the primary format (open)

**Where** `benchmarks/exhaustive.py:68` (marked `F-A13`).

**Reproduce** `python3 benchmarks/exhaustive.py --formats a21h14 --stride 1 --shards 4`
→ `AssertionError: ('a21h14', {... 'noncanonical': 205783040 ...})`.

**Cause** written for v1.3: it asserts `noncanonical == 0` and `EXPECTED_REDUNDANT_ZERO == 2`.
v1.4 has legal duplicates and moved the zero encodings into the ring class
(`redundant_zero = 0`, `ring_zero = 16,777,216`). `FIELDS` also drops the `value_lost` column,
and the default `--out results/exhaustive.csv` recreates the stale name removed by F-A5.

**Impact** the CI `exhaustive` job (on demand) covers only `a21,a21_fix,a22,a23`; the shipped
format is never swept in CI.

**Fix** see prompt A.2.

#### 🟠 F-A15 — v1.4 parity is never exercised in CI (open)

**Where** `csrc/Makefile` `check` target (ends at `selftest_v1`), `.github/workflows/tests.yml`,
`tests/test_v14_parity.py::_need` (calls `pytest.skip`).

**Cause** the CI `python` job never built `csrc`, so the parity tests skipped; the CI `c` job
built `selftest_v14` through `make -C csrc` but **never ran it**.

**Measured 2026-12-31 (clean venv)** — the parity test did **not** skip, it **failed**:
`tests/test_v14_parity.py` invoked `python3` from `PATH` instead of `sys.executable`, and the
system interpreter had no numpy. On the author machine the two interpreters coincide, which is why
this repository recorded "367 passed". The skip path was therefore never the whole story.

**Status** ✅ **fixed (2026-12-31).** `sys.executable`; `BZT_REQUIRE_NATIVE=1` turns a missing
binary into a failure; the CI `c` job runs `gen_vectors_v14.py | selftest_v14` (the log prints the
vector count) and then `pytest tests -q` with `BZT_REQUIRE_NATIVE=1`. Measured: 373 passed.

**Pinned by** `tests/test_v14_parity.py` (4 tests: encoder/decoder vectors, 20,000 comparator
pairs, specials) and the CI step above.

#### 🟡 F-A14 — numpy is a hard dependency of the core (open)

**Where** `bzt_ce32/codecs.py:8` `import numpy as np`, imported by `bzt_ce32/__init__.py`.

**Impact** `import bzt_ce32` fails on a minimal machine even though `v14.py`, `a21.py`,
`reference.py` are pure Python. Nothing pins the version either.

**Fix** see prompt A.3.

#### 🟡 F-A17 — the registry skips the current format (open)

**Where** `bzt_ce32/codecs.py:72` (marked `F-A17`).

**Impact** `roundtrip()` loops and any tool iterating `CANDIDATES` silently ignore `a21h14`,
`a21h14_n9`, `a21h_n9`.

**Fix** see prompt A.2.

#### ⚪ F-A7 / F-A8 / F-A18 / F-A20 / F-A21

| id | what | fix |
|---|---|---|
| F-A7 | README bit diagram is plain A21 and unlabelled | label it, or replace with the v1.4 diagram from `docs/SPECIFICATION_v1.4.md` |
| F-A8 | names mix format / regime / variant / oracle | adopt the table in `docs/AUDIT_v1.3.1.md` §5.1; renaming is a breaking change, deferred |
| F-A18 | `docs/findings.md` F-01 says the upstream posit encoder drops the sign — fixed upstream | annotate (the same encoder still has the F-A10 underflow bug) |
| F-A20 | hull ±2 candidate window sampled (561 hull choices, penalty 0) but not proven; no tie-break test | miniature sub-format proof + midpoint differential test (prompt A.7) |
| F-A21 | no packaging | `pyproject.toml`, `py.typed`, numpy as an extra (prompt A.3) |

---

## 4. Measurements

### 4.1 Comparison — same 32 bits, same inputs, exact rational reference

| | binary32 | binary64 | posit32 es=2 | Q16.16 | **A21 v1.4** |
|---|---|---|---|---|---|
| bits | 32 | 64 | 32 | 32 | 32 |
| significand bits | 24 | 53 | ≤ 30 | 16 frac | 21 |
| range | 1.4e-45 … 3.4e38 | 4.9e-324 … 1.8e308 | 7.5e-37 … 1.3e36 | ±32768 | 5.6e-45 … 3.4e38 |
| ±0 / ±INF / NaN | ✓ / ✓ / ✓ | ✓ / ✓ / ✓ | – / – / NaR | – / – / – | ✓ / ✓ / ✓ |
| `[-1,1]` max abs | 2.98e-08 | 0 | 1.86e-09 | 7.62e-06 | 1.19e-07 |
| `[-128,128]` max abs | 3.80e-06 | 0 | 4.77e-07 | 7.62e-06 | **1.19e-07** |
| near-integer median abs | 1.00e-07 | 2.33e-15 | 4.63e-08 | 1.00e-07 | **1.48e-13** |
| 1 ulp from an integer, max abs | 1.00e-09 | 3.64e-15 | 1.00e-09 | 1.00e-09 | **3.64e-15** |
| encode / decode (ns) | 0.92 / 0.89 | — | 6.9 / 3.6 | 3.9 / 0.9 | 44.2 / 8.0 |
| add / mul (ns) | 0.89 / 0.89 | — | 19.8 / 23.0 | 3.9 / 3.9 | 65.0 / 64.6 |
| storage per value | 4 B | 8 B | 4 B | 4 B | 4 B |

### 4.2 Where A21 wins and where it loses (relative error per binade)

| binade | A21 | binary32 | ratio |
|---|---|---|---|
| `[0.25,2)` | 8.67e-08 | 2.17e-08 | 0.25× — **worse** |
| `[2,8)` | 2.17e-08 | 2.17e-08 | parity |
| `[8,32)` | 5.42e-09 | 2.17e-08 | 4× better |
| `[32,128)` | 1.35e-09 | 2.17e-08 | 16× better |
| `[128,256)` | 8.67e-08 | 2.17e-08 | 0.25× — **worse** |

The zone is the whole product. The transition at 128 is one ulp wide.

### 4.3 Which class is used

| input set | hull ring (00) | BODY (01) | uniform ring (10) |
|---|---|---|---|
| uniform in `[-128,128]`, 2,000 values | 374 (19 %) | 21 (1 %) | 1,605 (80 %) |
| near-integer, 2,000 values | 1,996 (99.8 %) | 4 (0.2 %) | 0 |

Each ring class is used where it is strong. That is the design working as intended.

### 4.4 Precision and exactness are anti-correlated

A hull value is `n + 2^-(g+2)(1 + m/2^16)`; it is a multiple of `2^-23` only while `g ≤ 5`:

| hull `g` | `(v − n)·2^23` | on the `2^-23` grid |
|---|---|---|
| 0 | 2097184 | yes |
| 3 | 262148 | yes |
| 5 | 65537 | yes |
| 6 | 65537/2 | **no** |
| 10 | 65537/32 | **no** |
| 20 | 65537/32768 | **no** |
| 31 | 65537/67108864 | **no** |

81 % of hull codes are exact on the `2^-23` grid — and those are the coarse ones that lose to
the uniform ring. The 19 % that carry the near-integer advantage are not. The exact-dot-product
story therefore belongs to A21-fix, not to A21H (see F-A16).

### 4.5 ML — where it helps and where it hurts

| workload | A21 storage | binary32 storage | A21 arithmetic |
|---|---|---|---|
| dot | 7.79e-08 | 3.41e-07 | 2.66e-06 |
| dot on prices | 1.36e-07 | 7.29e-07 | 2.80e-06 |
| gradient accumulation | 8.33e-08 | 7.24e-07 | 8.54e-06 |
| 32×32 matmul | 1.30e-03 | 4.73e-05 | 3.67e-05 |
| MLP forward | 8.11e-04 | 4.09e-05 | 1.15e-03 |
| softmax | 2.26e-07 | 7.45e-07 | 5.05e-07 |

Storage wins only while the data stays in `[1,128)`; products leave it immediately. **Do not
store NN weights or activations in A21.**

---

## 5. Roadmap

| phase | goal | done when |
|---|---|---|
| **P0** | repository is honest and green | F-A16 fixed or failing loudly; `make check` and CI cover v1.4; parity runs in CI; registry updated; numpy-free import; v1.3 artefact annotated |
| **P1** | geometry decided by evidence | `docs/GEOMETRY.md`: zone `N ∈ {5,6,7,8}`, 1-bit vs 2-bit class field, A22/A23/N9 under v1.4, one recommendation with the losers' numbers |
| **P2** | ML answered against real competitors | fp16 / bfloat16 / tf32 baselines, a real training loop, a real dataset, an independent decoder, benchmark error bars |
| **P3** | usable as a library | price/ledger API, exact accumulator for v1.4, packaging, numpy-free core |

Detail and effort: [`docs/ROADMAP.md`](docs/ROADMAP.md).

---

## 6. Task prompts

Self-contained; each assumes no memory of previous sessions. Copy one per session.

### A.1 — P0-1: exact accumulation (F-A16)

```
Repo: /workspace/project/BZT-CE32-bit21-bit24.

Task: fix the silent wrong-answer path in exact accumulation for BZT-A21 v1.4 (finding F-A16,
see AUDIT.md).

Verify first: bzt_ce32/arithmetic.py::code_m_e decodes IEEE binary32 fields, and
dot_exact_codes()/ExactAccum.add_code_product() accept any uint32 with no format parameter.
Measured: ExactAccum().add_code_product(0x004B0001, 0x3F800000).exact == 6.887663613147805e-39,
while A21H14.decode_frac(0x004B0001) == 274877972481/274877906944 (1.0000002384222171).

Requirements:
1. Add an explicit format argument (default p24/binary32, for back-compat) to
   ExactAccum.add_code_product and dot_exact_codes. For v1.4 codes use V14Format.dyadic()
   (exact for every finite code) - never code_m_e.
2. Document and enforce the exactness domain: hull codes with g >= 6 are not multiples of 2^-23
   (measured: (v-n)*2^23 is not an integer). Either widen the accumulator to 2^-148 bins so the
   result is exact for every finite v1.4 code, or raise a documented UnsupportedCode error.
   Silent rounding is not acceptable.
3. Turn the two strict xfails in tests/test_v14_exactdot.py into passing tests (remove the
   markers) and add: every hull g in 0..31, uniform ring, BODY, subnormal, NaN/INF propagation,
   and a 10^4-element random dot compared against a Fraction sum.
4. Update README and AUDIT.md: the "BZT-A21H ... 3.57 ns on the uniform grid / 0 error" row must
   state which classes are exact, cite the new measurement, and drop the A21-fix extrapolation.
   Mark F-A16 fixed with the commit hash.

Acceptance: pytest tests -q green with no xfail; make -C csrc green; no claim without a number.
```

### A.2 — P0-2: exhaustive driver and CI (F-A13, F-A15, F-A17)

```
Repo: /workspace/project/BZT-CE32-bit21-bit24.

Task: make the exhaustive driver and CI actually cover v1.4 (F-A13, F-A15, F-A17; see AUDIT.md).

Reproduce: python3 benchmarks/exhaustive.py --formats a21h14 --stride 1 --shards 4
-> AssertionError: noncanonical == 0 (205,783,040). EXPECTED_REDUNDANT_ZERO = 2 is v1.3-only
(v1.4 reports redundant_zero = 0, ring_zero = 16,777,216); FIELDS drops value_lost; the default
--out recreates results/exhaustive.csv, the stale name removed by F-A5.

Requirements:
1. Per-format expectations: v1.3 hybrids (noncanonical > 0, redundant_zero == 2); v1.4
   (noncanonical == 205,783,040 for N=7, 202,440,704 for N=9, redundant_zero == 0,
   ring_zero > 0). Assert value_lost == 0 for every format and add value_lost to FIELDS.
2. Defaults: --formats a21h14,a21h14_n9, --out results/v1.4/exhaustive_v14.csv; legacy formats
   reachable by flag only.
3. csrc/Makefile check: add "python3 gen_vectors_v14.py | build/selftest_v14"; point the
   exhaustive step at the v1.4 formats and the new output path.
4. .github/workflows/tests.yml: the c job runs the v1.4 selftest; the python job builds csrc (or
   a dedicated job does) so tests/test_v14_parity.py runs instead of skipping - make a skip fail.
5. bzt_ce32/codecs.py: add a21h14, a21h14_n9, a21h_n9 to CANDIDATES and remove the F-A17 marker.

Acceptance: make -C csrc check green; a clean checkout runs the parity test (no skip) in CI;
python3 benchmarks/exhaustive.py --formats a21h14 --stride 1 completes with value_lost = 0.
```

### A.3 — P0-3: hygiene (F-A14, F-A18, F-A21)

```
Repo: /workspace/project/BZT-CE32-bit21-bit24.

Task: repository hygiene; no behaviour change to the format.

1. Make the core importable without numpy: move vectorised helpers to bzt_ce32/vec.py (or
   lazy-import numpy inside functions) so `python -c "import bzt_ce32"` works with no numpy.
   Add a CI step that installs only pytest and runs the pure-Python tests.
2. docs/findings.md F-01: mark fixed upstream (bekzodjhan/Bekzodjon-Teoriyasi main now negates
   the input) and note the same encoder still has the F-A10 underflow bug.
3. pyproject.toml (PEP 621), py.typed, numpy as an optional extra, version read from
   bzt_ce32/__init__.py, pinned requirements-dev.txt.

Acceptance: import works with numpy uninstalled; pip install -e . works; grep for "drops the
sign" finds no stale claim.
```

### A.4 — P1: geometry (the main scientific task)

```
Repo: /workspace/project/BZT-CE32-bit21-bit24.

Task: choose the final bit allocation with measurements. Do not tune on the data you report:
keep a held-out input set.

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

Deliverable: docs/GEOMETRY.md - one table, a recommendation with reasoning, the losers' numbers.
If the evidence says the 2-bit class field does not pay for itself, recommend the 1-bit or 0-bit
variant and say what is lost. Implement the winner in bzt_ce32/v14.py behind a name; keep the
current one for comparison.

Acceptance: every row is a CSV in results/geometry/; the recommendation names the deciding metric.
```

### A.5 — P1: A22/A23/N9 under v1.4

```
Repo: /workspace/project/BZT-CE32-bit21-bit24.

Task: bring A22 (E=7, M=22), A23 (E=6, M=23) and N=9 (E=10, M=19) into v1.4 and measure them
like the main format.

1. Add the three parameter sets to bzt_ce32/v14.py with the same class rules, canonical codes and
   tie-break (A21H14_N9 is the template).
2. Run v14_accuracy, v14_special, v14_ordering, v14_speed, v14_ml for each into results/v1.4/.
3. Exhaustive sweep per format (2^32, stride 1, 4 shards) with value_lost = 0.
4. docs/FORMAT_COMPARISON.md and AUDIT.md: add the rows and state which set wins and why.

Acceptance: three new formats in the tables; counters sum to 2^32 each; one-paragraph verdict.
```

### A.6 — P2: ML against the real competitors

```
Repo: /workspace/project/BZT-CE32-bit21-bit24.

Task: answer "is A21 useful for ML?" against fp16 / bfloat16 / tf32, not against float32.

1. Extend benchmarks/v14_ml.py with float16 (numpy), bfloat16 (ml_dtypes or manual truncation of
   float32) and a tf32-like 10-bit-mantissa baseline; keep the storage/arithmetic split.
2. Add a real training loop: 2-layer MLP, deterministic dataset committed under data/, 200 SGD
   steps, final loss and loss curve for float64/float32/fp16/bf16/A21.
3. Report where A21 wins and where it loses with exact numbers; rewrite the ML section of
   docs/FORMAT_COMPARISON.md and AUDIT.md §4.5.

Acceptance: the ML verdict is stated relative to fp16/bfloat16; results/v1.4/ml.csv has the new
rows; no claim without a number.
```

### A.7 — P2: independent implementation and the encode proof

```
Repo: /workspace/project/BZT-CE32-bit21-bit24.

Task: remove the single-author risk and prove the encoder's nearest-neighbour property (F-A20).

1. Write a deliberately naive decoder from docs/SPECIFICATION_v1.4.md only (separate module, no
   imports from bzt_ce32.v14) and compare against A21H14.decode_frac over 10^8 samples plus every
   boundary code.
2. Miniature sub-format N=3, M=4, E=4: enumerate every code; for every value on a dense grid
   verify that encode() returns the true nearest code by brute force over the whole code space.
3. Tie-break differential test: for every adjacent candidate pair, feed the exact midpoint and
   assert Python and C both pick the even payload LSB.

Acceptance: the independent decoder matches on every sample; the miniature proof runs in CI in
under 60 s; the tie test covers all candidate pairs of the miniature format.
```

### A.8 — P3: price/ledger product

```
Repo: /workspace/project/BZT-CE32-bit21-bit24.

Task: turn the format into a usable price/ledger library - the only use case the measurements
support.

1. bzt_ce32/price.py: Price on A21H14 with exact cents, add/sub/mul-by-int, compare, to_decimal;
   no float in the API; documented rounding at the zone boundary.
2. Exact accumulator for prices (2^-148 bins, from A.1), tested against Fraction on 10^5 random
   books.
3. End-to-end: a 10,000-entry synthetic order book; total notional error and mis-ordered prices
   for float64 vs Q16.16 vs A21H14 -> results/v1.4/prices.csv.
4. Packaging: pip install -e ., py.typed, numpy-free core, single version source.

Acceptance: install, encode prices exactly, sum them with zero drift, reproduce the error table.
```

---

## 7. Reproduce

```bash
python3 -m pytest tests -q                                    # 367 passed, 2 xfailed (F-A16)
make -C csrc                                                  # C reference, self-tests, benches
python3 csrc/gen_vectors_v14.py | csrc/build/selftest_v14      # C <-> Python parity
python3 csrc/gen_vectors_v1.py  | csrc/build/selftest_v1       # the v1.3 path is still green
python3 benchmarks/v14_accuracy.py                             # accuracy CSVs
python3 benchmarks/v14_special.py                              # special values, oracle check
python3 benchmarks/v14_ordering.py                             # ordering, sort_key vs order_key
python3 benchmarks/v14_speed.py                                # native C speed
python3 benchmarks/v14_ml.py                                   # ML workloads
for i in 0 1 2 3; do csrc/build/exhaustive --format a21h14 --shard $i 4 --stride 1; done
```

## 8. Maintenance rule

Every new defect gets an id `F-A<n>`, a severity, a reproduction, a fix sketch and a status, in
this file. Every fix moves the row to §3.2 and cites its evidence. A defect may not be closed by
deleting a test or by weakening a claim — only by a measurement.
