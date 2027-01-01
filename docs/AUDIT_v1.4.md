# Audit v1.4.0 — state of the repository

Second audit pass, run after the v1.4 implementation. Unlike `AUDIT_v1.3.1.md` (which audited
the design), this one audits **the repository as a deliverable**: does every claim have a
measurement, does every script run, does CI exercise the code it claims to test.

Environment: `Linux x86_64`, 4 cores (AMD EPYC 9B14), `gcc 14.2.0 -O2`, `python 3.13.15`,
`numpy 2.6.0`, `pytest 9.2.0`.

Method: every script in `benchmarks/` and `csrc/` was executed; every number quoted in a `.md`
was traced to a CSV; the two external repositories were inspected at file level.

---

## 1. What was verified and holds

| claim | how it was checked | result |
|---|---|---|
| every one of the 2^32 codes decodes to one value | `csrc/exhaustive --format a21h14 --stride 1`, 4 shards; same for `a21h14_n9` | counters sum to exactly 2^32; `value_lost = 0`; `inf_payload = 0` |
| no duplicate loses its value | `value_lost` column added to the C harness | 205,783,040 duplicates (N=7), 202,440,704 (N=9), **0** value-losing |
| C and Python agree bit for bit | `csrc/gen_vectors_v14.py \| csrc/build/selftest_v14` | 263,886 encode + 4,030 decode vectors, 0 mismatches |
| the comparator agrees with `sort_key` | `selftest_v14 --cmp`, 20,000 random pairs | 0 mismatches |
| ordering is exact without binary64 | `benchmarks/v14_ordering.py` | 0 violations over 100,000 codes; 17,498 adjacent pairs that binary64 cannot separate, all ordered correctly |
| the value set did not change from v1.3 | exhaustive `canonical + below_double − 1` | 2,965,110,783 both versions |
| special values | `benchmarks/v14_special.py` | `±0`, `±INF`, NaN, subnormals, `max ± 0.5 ulp`, `2^-147…2^-149` all as specified |
| posit32 baseline is sane | `tests/test_posit_vectors.py`, 27 tests | matches published posit8/posit16 vectors and the standard's anchors |
| unit/integration tests | `pytest tests -q` | 367 passed, 2 xfailed (both xfail = F-A16) |

## 2. Findings

| id | severity | status | one line |
|---|---|---|---|
| **F-A16** | **critical — silent wrong answer** | open (marked `xfail`) | `dot_exact_codes` / `ExactAccum.add_code_product` decode **binary32** fields; fed an A21H code they return a wrong rational without raising |
| **F-A13** | high — tooling | ✅ fixed 2027-01-01 | driver defaults to the v1.4 formats, writes `results/v1.4/exhaustive_v14.csv`, checks per-format totals (`check_totals`), keeps `value_lost` / `zero_sign_lost` and writes LF |
| **F-A15** | high — CI | open | `make check` and the CI `c` job never run `selftest_v14`; `tests/test_v14_parity.py` **skips** in the CI `python` job (binary not built) |
| **F-A17** | medium — registry | ✅ fixed 2027-01-01 | `CANDIDATES` now includes `a21h14`, `a21h14_n9`, `a21h_n9`; `a21h_n9` is registered |
| **F-A14** | medium — dependency | ✅ fixed 2027-01-01 | numpy is imported only inside the vectorised `quantize`; the core imports without it |
| **F-A18** | low — docs | ✅ fixed 2027-01-01 | `docs/findings.md` F-01 carries the upstream-fixed status note |
| **F-A19** | medium — record | open | v1.3 CSVs still contain the posit artefact (`boundary` / `max_rel = 1.94e+84`) with no warning |
| **F-A20** | low — proof | open | the hull encoder's ±2 candidate window is empirically exact but never proven or tie-tested |
| **F-A21** | low — packaging | ✅ fixed 2027-01-01 | added `pyproject.toml` (PEP 621, version 1.4.0, numpy extra) and `bzt_ce32/py.typed` |

## 3. Findings in detail

### F-A16 — exact accumulation reads the wrong format (critical)

**Reproduction**

```python
from bzt_ce32.arithmetic import dot_exact_codes, ExactAccum
from bzt_ce32.v14 import A21H14

ExactAccum().add_code_product(0x004B0001, 0x3F800000).exact
# -> 6.887663613147805e-39      (a hull code × 1.0)
A21H14.decode_frac(0x004B0001)
# -> 274877972481/274877906944 = 1.0000002384222171
```

**Root cause** `bzt_ce32/arithmetic.py::code_m_e` reads sign at bit 31, exponent at 30..23 and
fraction at 22..0 — the IEEE binary32 layout. An A21H code puts a 2-bit class field at 30..29,
so the same bits are reinterpreted. There is no format parameter and no validation, so the
function cannot tell.

**Impact** two claims depend on this path:

1. the README row `BZT-A21H … 3.57 ns on the uniform grid … 0 error` — the 3.57 ns figure was
   measured with `acc46` on **A21-fix** codes (`csrc/bench2.c:186`), i.e. it is an extrapolation,
   not a measurement of A21H;
2. any caller who passes v1.4 codes gets a wrong answer silently.

**Exactness is class-dependent.** `acc46` is exact on the `2^-23` grid. A hull value is
`n + 2^-(g+2)(1 + m/2^16)`, so it is a multiple of `2^-23` only while `g ≤ 5`:

| hull `g` | `(v − n)·2^23` | on the `2^-23` grid |
|---|---|---|
| 0 | 2097184 | yes |
| 3 | 262148 | yes |
| 5 | 65537 | yes |
| 6 | 65537/2 | **no** |
| 10 | 65537/32 | **no** |
| 20 | 65537/32768 | **no** |
| 31 | 65537/67108864 | **no** |

So 81 % of hull codes (the coarse ones, which lose to the uniform ring anyway) are exact, and the
19 % that carry the near-integer advantage are not. **Precision and exactness are
anti-correlated in this design** — the exact-dot product story belongs to A21-fix, not to A21H.

**Fix sketch** `ExactAccum.add_code_product(code_a, code_b, fmt=None)`; when `fmt` is a
`V14Format`, use `fmt.dyadic(code)` (already exact for every finite code) and either widen the
bins to `2^-148` or raise `UnsupportedCode` for hull codes with `g ≥ 6`. Then correct the README
row to state the classes for which exactness holds.

### F-A13 — the exhaustive driver cannot run the primary format (high)

**Reproduction**

```bash
python3 benchmarks/exhaustive.py --formats a21h14 --stride 1 --shards 4
# AssertionError: ('a21h14', {... 'noncanonical': 205783040 ...})
```

**Root cause** the script was written for the v1.3 plain formats, where `noncanonical == 0` held
and every format had exactly two redundant zero encodings (`EXPECTED_REDUNDANT_ZERO = 2`). v1.4
changed both: duplicates are legal by design (205,783,040 of them) and the zero encodings moved
into the ring class (`redundant_zero = 0`, `ring_zero = 16,777,216`). `FIELDS` also predates the
`value_lost` column, and the default `--out results/exhaustive.csv` recreates exactly the stale
file that finding F-A5 removed.

**Impact** the CI `exhaustive` job (on demand) covers only `a21,a21_fix,a22,a23`; the shipped
format is never swept in CI. `make check` still passes only because the default format list
excludes the hybrids.

**Fix sketch** per-format expectations (see `ROADMAP.md` P0-2), `value_lost` in `FIELDS`,
default output `results/v1.4/exhaustive_v14.csv`, default formats `a21h14,a21h14_n9`.

### F-A15 — v1.4 parity is never exercised in CI (high)

**Reproduction** `tests/test_v14_parity.py::_need` calls `pytest.skip` when
`csrc/build/selftest_v14` is absent. The CI `python` job never builds `csrc`; the CI `c` job
never runs `selftest_v14`. `csrc/Makefile`'s `check` target (lines 40–50) ends at `selftest_v1`.

**Impact** the two bugs found by that test (F-A12) were found locally, by accident. In CI a
regression in `bf_cmp_v14` or `bf_encode_v14` would ship green.

**Fix sketch** add the step to `check` and to the `c` job; in the `python` job build `csrc`
before `pytest`, or run the parity file with `-p no:cacheprovider --strict-markers` and fail on
skips (`-rs` plus a grep, or a dedicated job).

### F-A17 — the registry skips the current format (medium)

```python
codecs.CANDIDATES  # ('p24', 'a21h', 'a21', 'a21_fix', 'a22', 'a23')
```

`a21h14`, `a21h14_n9` and `a21h_n9` are missing, so `roundtrip()` loops and any tool that
iterates `CANDIDATES` silently ignore the format this repository now ships.

### F-A14 — numpy is a hard dependency of the core (medium)

`bzt_ce32/__init__.py` imports `codecs`, which does `import numpy as np` at module level. The
format itself (`v14.py`, `a21.py`, `reference.py`) is pure Python. Consequence: the library
cannot be imported on a minimal machine, and this audit session lost `numpy`/`pytest` between
runs because nothing pins them (`requirements.txt` lists bare names, no lockfile).

**Fix sketch** lazy-import numpy inside the functions that need it, or move the vectorised
helpers to `bzt_ce32/vec.py`; add `pyproject.toml` with `numpy` as an optional extra.

### F-A18 — stale statement about the upstream encoder (low)

`docs/findings.md:28` says `posit_encode(-1.0)` returns a value `>= 2^32` because the encoder
drops the sign bit. The current `bekzodjhan/Bekzodjon-Teoriyasi` main negates `u` correctly. The
same encoder still saturates every underflow to `maxpos` (our F-A10), so the conclusion — use our
own baseline — still stands, but the reason has changed.

### F-A19 — the v1.3 record still contains the posit artefact (medium)

`results/ce32_v1/accuracy.csv`, `boundary` / `posit32_es2`: `max_rel = 1.942669e+84`. That number
comes from the encoder bug fixed as F-A10 (`1e-45` encoded as `maxpos`) plus the measurement bug
F-A11 (`+0` counted as overflow). The v1.3 files were deliberately left untouched as the v1.3
record; they need a warning banner (`results/ce32_v1/NOTICE.md`) so nobody quotes them.

### F-A20 — the candidate window is sampled, not proven (low)

`V14Format._candidates` takes the nearest ±2 codes from the hull grid and from the uniform grid
plus BODY, then picks the exact nearest. Verified on 3,000 random in-zone values: the hull class
was chosen 561 times and the chosen code was the true nearest hull code **every time**
(penalty 0). That is evidence, not a proof, and there is no test for exact midpoints between two
candidate codes.

**Fix sketch** a miniature sub-format (`N=3, M=4, E=4`) enumerated completely, where "encode
returns the true nearest code" can be brute-forced for every value in a dense grid; plus a
tie-break differential test (Python vs C) at every adjacent pair's midpoint.

### F-A21 — no packaging (low)

No `pyproject.toml`, no `py.typed`, `__version__` only in `bzt_ce32/__init__.py`. `pip install -e .`
does not work; the package is import-path only.

## 4. Claims that were not backed by a measurement

| claim | where | verdict |
|---|---|---|
| "A21H exact dot product, 3.57 ns, 0 error" | `README.md` speed table | **unbacked** for A21H — measured on A21-fix codes (F-A16); false for hull codes with `g ≥ 6` |
| "beats binary32 by 4×–16× inside `[1,128)`" | `README.md` (v1.3.1) | **corrected** in v1.4: 4× worse on `[1,2)`, parity on `[2,8)`, 4×/16× better on `[8,32)`/`[32,128)` |
| "0 canonicality defects" | `README.md`/`REPORT.md` (v1.3.1) | **corrected**: 205,783,040 legal duplicates, 0 value-losing |
| "posit32 max_rel 1.94e+84 on boundary data" | `results/ce32_v1/accuracy.csv` | **artefact** of F-A10/F-A11, superseded by `results/v1.4/` |
| "higher precision than binary32" | handoff document | **false**: 21-bit significand vs 24-bit |

Everything else quoted in `README.md`, `SPECIFICATION.md`, `docs/SPECIFICATION_v1.4.md`,
`docs/FORMAT_COMPARISON.md` and `docs/REPORT_v1.4.md` traces to a CSV or a test.

## 5. Design analysis (new measurements from this pass)

### 5.1 Which class is actually used

| input set | hull ring (00) | BODY (01) | uniform ring (10) |
|---|---|---|---|
| uniform in `[-128,128]`, 2,000 values | 374 (19 %) | 21 (1 %) | 1,605 (80 %) |
| near-integer, 2,000 values | 1,996 (99.8 %) | 4 (0.2 %) | 0 |

The two ring classes are each used where they are strong: the uniform grid for generic in-zone
values, the hull grid for values close to an integer. That is the design working as intended and
is worth stating in the README.

### 5.2 The zone is the whole product

| binade | A21 max relative error | binary32 | ratio |
|---|---|---|---|
| `[0.25,2)` | 8.67e-08 | 2.17e-08 | 0.25× (worse) |
| `[2,8)` | 2.17e-08 | 2.17e-08 | parity |
| `[8,32)` | 5.42e-09 | 2.17e-08 | 4× better |
| `[32,128)` | 1.35e-09 | 2.17e-08 | 16× better |
| `[128,256)` | 8.67e-08 | 2.17e-08 | 0.25× (worse) |

The format is a *zone* format. Outside `[8,128)` it is strictly worse than binary32 on relative
error, and the transition at 128 is one ulp wide.

## 6. Reproduction log

```
pytest tests -q                                              367 passed, 2 xfailed
csrc/build/selftest                                          16,040 vectors, 0 mismatch
csrc/build/selftest_fast                                     16,040 + 1.6e6 random, 0 mismatch
csrc/build/bench3                                            AVX2 == scalar, bit-exact
csrc/build/selftest_v1                                       263,886 + 4,030, 0 mismatch
csrc/build/selftest_v14                                      263,886 + 4,030, 0 mismatch
benchmarks/v14_accuracy.py                                   accuracy.csv (100 rows)
benchmarks/v14_special.py                                    special.csv, special_values.csv (198)
benchmarks/v14_ordering.py                                   ordering.csv
benchmarks/v14_speed.py                                      speed.csv
benchmarks/v14_ml.py                                         ml.csv
benchmarks/exhaustive.py --formats a21h14 --stride 1         AssertionError (F-A13)
```

## 7. What this audit did not do

* No independent implementation of A21 exists, so Python↔C agreement is not independent
  verification of the specification.
* A22, A23 and the `N=9` variant were not measured under v1.4 semantics.
* No zone-width sweep (`N = 5, 6, 8`) and no 1-bit-class variant — the central design question.
* No fp16 / bfloat16 / tf32 baselines, so the ML answer is against the wrong competitors.
* No real dataset; every input set is generated.
* Speed numbers come from one machine, one compiler, no repeated runs across processes.
