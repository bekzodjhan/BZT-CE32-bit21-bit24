# BZT-CE32 v1.4 — report

Scope: full audit of the v1.3.1 state, the v1.4 design decisions, and the implementation +
measurement of v1.4. Nothing here is committed or pushed; the working tree is the deliverable.

## 1. Files examined

**This repository (every code and result file that a claim depends on):**

* `bzt_ce32/` — `a21.py`, `v1.py`, `p24.py`, `posit.py`, `codecs.py`, `arithmetic.py`,
  `fixedpoint.py`, `reference.py`, `__init__.py`
* `csrc/` — `bzt.c`, `bzt.h`, `bzt_fast.c`, `bzt_fast.h`, `exhaustive.c`, `selftest*.c`,
  `bench*.c`, `gen_vectors*.py`, `Makefile`
* `tests/` — all 24 files (364 tests), `benchmarks/` — all `v1_*` drivers
* `results/`, `results/ce32_v1/`, `docs/`, `SPECIFICATION.md`, `README.md`, `CHANGELOG.md`

**External repositories (file-level inspection, not a full audit):**

| repo | what it contains | what was checked |
|---|---|---|
| `bekzodjhan/Bekzodjon-BZT-X-QDI` | `bztqdi/` — the **BZT-R32** kernel (`fast32.py`, `formats.py`, `twolayer.py`, `bound_alloc.py`, …), 345 files | `bzt32_encode`/`bzt32_decode`, the R32 layout and its domain |
| `bekzodjhan/Bekzodjon-Teoriyasi` | 385 files, 14 translated READMEs, `bench/formats.py` (all baselines incl. posit32) | `posit_encode`, negative and underflow handling |

**Result of that inspection (relevant to this project):**

* **BZT-R32 is not the format studied here.** `bzt32_encode` takes *only* `[0,1]` (it raises
  outside), stores the hull side in bit 31 and **binary32 of `d = min(x, 1−x)` in bits 0..30**.
  It has no negatives, no values ≥ 1, no ±INF, no NaN, and it spends the whole float32 exponent
  field on `d ∈ [0, 0.5]`. It cannot represent 128 or 3.4e38 at all, so it is not a candidate for
  the adaptive format in this repository — it is the `[0,1)`-only special case of the same idea.
* **`Bekzodjon-Teoriyasi`'s posit encoder no longer drops the sign** (F-01 in
  `docs/findings.md` is fixed upstream), but it **saturates every underflow to `maxpos`** —
  `1e-45` becomes `1.33e36` there too. That is the same defect found and fixed here as **F-A10**;
  it is why this repository keeps its own validated posit32 baseline.

## 2. Files created or changed

**Created**

| file | content |
|---|---|
| `bzt_ce32/v14.py` | `A21H14`, `A21H14_N9`, `sort_key`, `order_key` — normative v1.4 Python |
| `csrc/selftest_v14.c`, `csrc/gen_vectors_v14.py`, `csrc/bench_v14.c` | C parity test, vector generator, native speed harness |
| `tests/test_v14_format.py`, `test_v14_sortkey.py`, `test_v14_parity.py` | format, ordering and C↔Python parity tests |
| `benchmarks/v14_accuracy.py`, `v14_special.py`, `v14_ordering.py`, `v14_speed.py`, `v14_ml.py` | v1.4 measurement drivers |
| `docs/SPECIFICATION_v1.4.md` | normative specification |
| `docs/FORMAT_COMPARISON.md` | every measured comparison, including the losses |
| `docs/AUDIT_v1.3.1.md` | audit + §9 resolution status F-A1…F-A12 |
| `docs/REPORT_v1.4.md` | this file |
| `results/v1.4/*` (10 CSVs + `speed_env.txt`) | all v1.4 numbers |

**Changed**

| file | change |
|---|---|
| `csrc/bzt_fast.c` | `bf_encode_v14`, `bf_decode_v14`, `bf_cmp_v14`, `v14_mag_shift`, `v14_key_of`; v1.3 path untouched |
| `csrc/bzt.h` | `BZT_RING_UNIFORM` (v1.4), `BZT_INF` kept for v1.3 |
| `csrc/bzt_fast.h` | v1.3/v1.4 class-semantics comment |
| `csrc/exhaustive.c` | v1.4 mode, `value_lost` counter |
| `csrc/Makefile` | `selftest_v14`, `bench_v14` targets, `check` step |
| `bzt_ce32/posit.py` | **F-A10 fix** (underflow, negative zero) |
| `bzt_ce32/v1.py`, `bzt_ce32/__init__.py` | v1.4 registered (`a21h14`, `a21h14_n9`) |
| `tests/test_posit_vectors.py` | F-A10 regression test |
| `SPECIFICATION.md` | "superseded for A21H" note on the class table (F-A1) |
| `README.md` | v1.4 status, corrected binade claim (F-A3), 364 tests |
| `CHANGELOG.md` | 1.4.0 entry |
| `results/README.md` | v1.4 artifact map, which exhaustive file is authoritative (F-A5) |
| `results/exhaustive.csv` → `results/exhaustive_legacy_4fmt_stride61.csv` | renamed (F-A5) |

Nothing was deleted: the v1.3 code path, its results (`results/ce32_v1/`) and its specification
are intact and still tested (`selftest_v1`: 263,886 encode + 4,030 decode vectors, 0 mismatches).

## 3. Bugs found

| id | severity | where | what |
|---|---|---|---|
| F-A1 | critical (normative) | `SPECIFICATION.md` class table vs `A21H` code | class `10` meant "uniform ring" *and* "±INF"; 1,073,741,822 codes affected |
| F-A2 | high (API) | `order_key`, "sort by (class, key)" recipe | not value order across classes: 2 inversions (A21), 4 (hybrid) |
| F-A3 | medium (claim) | `README.md` | "beats binary32 by 4x-16x inside [1,128)" — at `[1,2)` it is 4× **worse** |
| F-A4 | medium (claim) | `README.md`/`REPORT.md` headline | "0 canonicality defects" hid 205,783,040 legal duplicates |
| F-A5 | low | `results/exhaustive.csv` | stale 4-format stride-61 sweep next to the real one |
| F-A6 | low | `csrc/bzt.h` | `BZT_INF = 2` was the uniform-ring class in the hybrids |
| F-A7 | low | `README.md` | unlabelled bit diagram (plain A21) next to the A21H table |
| F-A8 | low | registry/docs | format/regime/variant/oracle names mixed |
| F-A10 | **critical for the baseline** | `bzt_ce32/posit.py` | every underflow encoded as `maxpos` (`1e-45` → `1.33e36`); negative underflow → NaR |
| F-A11 | medium (measurement) | `benchmarks/v1_accuracy.py`, `v1_special.py` | any `float` result read as ±INF, so posit's `+0` counted as overflow |
| F-A12 | high (implementation) | `csrc/bzt_fast.c` `v14_mag_shift` / `bf_cmp_v14` | 128-bit shift dropped the top bits (14/20,000 wrong); negative bucket not inverted (2,769/20,000 wrong) |

## 4. Bugs fixed

* **F-A1** — v1.4: class `10` is the uniform ring for every payload; ±INF is BODY `E = 0xFF`.
  Exhaustive sweep: `inf_payload = 0`, `reserved_body = 4,194,304`, all decoding to ±INF.
* **F-A2** — `sort_key`: `(bucket, ±|v|·2^148)`, exact, no binary64. 0 violations over 100,000
  codes, including 17,498 adjacent pairs binary64 cannot separate. `order_key` kept as a
  within-class key and its inversions are now measured and published.
* **F-A3/F-A4** — README/report claims replaced with the measured per-binade ratios and the
  duplicate counts (205,783,040 / 202,440,704, `value_lost = 0`).
* **F-A5/F-A6** — stale CSV renamed; `BZT_RING_UNIFORM` added.
* **F-A10** — posit32 underflow rounds to the nearest of `{0, minpos, …}`, ties to the even code;
  negative zero encodes as `+0`. Regression test added.
* **F-A11** — finite `float` results are converted to exact rationals instead of being counted
  as overflow. (The v1.3 CSVs keep the artefact and are marked as such.)
* **F-A12** — `v14_mag_shift` builds the shifted 128-bit value from 64-bit pieces; the negative
  bucket inverts the magnitude comparison. Both were found by the new parity test.
* **Tie-break** — inside a grid, exact midpoints now round to the even payload LSB instead of
  "the lower code", which biased midpoints by half an ulp.

## 5. Bit layouts (v1.4)

```
A21H14  (E=8, M=21, N=7, F=22)          A21H14_N9 (E=10, M=19, N=9, F=20)
 bit 31      sign                         bit 31      sign
 bits 30..29 class  (00 hull, 01 BODY,    bits 30..29 class
             10 uniform, 11 NaN)          bits 28..19 E (bias 511, 1023 = INF)
 bits 28..21 E (bias 127, 255 = INF)      bits 18..0  m (19 bits)
 bits 20..0  m (21 bits)                  ring: n = 9 bits, r = 20 bits
 ring: n = 7 bits, r = 22 bits
```

Canonical codes: `+0 0x20000000`, `-0 0xA0000000`, `+INF 0x3FE00000`, `-INF 0xBFE00000`,
NaN `0x7FFFFFFF`.

## 6. Formulas

```
BODY (E != 0, E != 255)   v = (2^M + m) · 2^(E - bias - M)          M = 21, bias = 127
BODY (E = 0)              v = m · 2^(1 - bias - M) = m · 2^-147
BODY (E = 255)            v = ±INF
uniform ring              v = ±(n + r/2^F)                           F = 22
hull ring                 side = r >> (F-1)                      (F-1 = 21 bits of residual)
                          j    = side ? (2^(F-1)-1) - (r & (2^(F-1)-1)) : (r & (2^(F-1)-1))
                          g    = (2^hull_s - 1) - (j >> 16) = 31 - (j >> 16)  (hull_s = 5 gap bits)
                          m    = j & 0xFFFF                                (16 residual bits)
                          d    = 2^-(g+2) · (1 + m/2^16);  u = side ? 1 - d : d;  v = ±(n + u)
error bounds              BODY: |err| ≤ 2^-22·|x|;  uniform: |err| ≤ 2^-23;
                          hull: |err| ≤ d·2^-17 for d ≥ gap_step, else gap_step/2  (F-A22)
                                gap_step = 2^-(2^hull_s+1)·(1+2^-m2) = 2^-33·(1+2^-16)
                          hybrid in zone: |err| ≤ 2^-23
sort key                  bucket ∈ {−INF:0, neg:1, −0:2, +0:3, pos:4, +INF:5, NaN:6}
                          key = (bucket, ±|v|·2^148)   — an exact integer < 2^276
```

## 7. Test results

```
python3 -m pytest tests -q            364 passed
csrc/build/selftest                   16,040 vectors, 0 mismatches
csrc/build/selftest_fast              16,040 vectors + 1,600,000 random, 0 mismatches
csrc/build/bench3 (AVX2 vs scalar)    bit-exact
csrc/build/selftest_v1               263,886 encode + 4,030 decode, 0 mismatches; 1,000,000 invariants, 0 violations
csrc/build/selftest_v14              263,886 encode + 4,030 decode, 0 mismatches, all emitted codes canonical
tests/test_v14_parity.py             20,000 comparator pairs vs Python, 0 mismatches
```

Exhaustive decode, all 2^32 codes, stride 1, both v1.4 formats (`results/v1.4/exhaustive_v14.csv`):

| counter | A21 (N=7) | A21 N=9 |
|---|---|---|
| codes | 4,294,967,296 | 4,294,967,296 |
| canonical | 2,893,807,616 | 2,932,801,536 |
| duplicate, value-preserving | 205,783,040 | 202,440,704 |
| **value-losing** | **0** | **0** |
| redundant zero | 16,777,216 | 4,194,304 |
| BODY inside the zone | 29,360,128 | 9,437,184 |
| reserved exponent (→ ±INF) | 4,194,304 | 1,048,576 |
| NaN | 1,073,741,824 | 1,073,741,824 |
| exact value finer than binary64 | 71,303,168 | 71,303,168 |

Every counter set sums to exactly 2^32; distinct finite values = 2,965,110,783.

## 8. Comparison table (measured, `docs/FORMAT_COMPARISON.md`)

| | binary32 | binary64 | posit32 es=2 | Q16.16 | A21 v1.4 |
|---|---|---|---|---|---|
| bits | 32 | 64 | 32 | 32 | 32 |
| precision (significand) | 24 | 53 | ≤ 30 | 16 frac | 21 |
| range | 1.4e-45 … 3.4e38 | 4.9e-324 … 1.8e308 | 7.5e-37 … 1.3e36 | ±32768 | 5.6e-45 … 3.4e38 |
| ±0 | yes | yes | no | no | yes |
| ±INF | yes | yes | no (maxpos) | no | yes |
| NaN | yes | yes | NaR | no | yes |
| uniform `[-1,1]` max_abs | 2.98e-08 | 0 | 1.86e-09 | 7.62e-06 | 1.19e-07 |
| uniform `[-128,128]` max_abs | 3.80e-06 | 0 | 4.77e-07 | 7.62e-06 | **1.19e-07** |
| near-integer median abs | 1.00e-07 | 2.33e-15 | 4.63e-08 | 1.00e-07 | **1.48e-13** |
| gap 1e-9 max_abs | 1.00e-09 | 3.64e-15 | 1.00e-09 | 1.00e-09 | **3.64e-15** |
| encode ns | 0.92 | — | 6.87 | 3.87 | 44.2 |
| decode ns | 0.89 | — | 3.58 | 0.89 | 8.00 |
| add ns | 0.89 | — | 19.8 | 3.86 | 65.0 |
| mul ns | 0.89 | — | 23.0 | 3.89 | 64.6 |
| storage/value | 4 B | 8 B | 4 B | 4 B | 4 B |

## 9. Accuracy (`results/v1.4/accuracy.csv`)

See `docs/FORMAT_COMPARISON.md` §2 for the five datasets and §2.5 for the binade table. Summary:

* `[1,128)`: absolute error `2^-23` — 32× better than binary32; relative error 4× worse at
  `[1,2)`, parity at `[2,8)`, 4× better at `[8,32)`, 16× better at `[32,128)`.
* outside the zone: relative error `2^-22` — 4× worse than binary32 everywhere.
* near integers: 275,000× better than binary32 at `d = 1e-9`, 16× at `d = 0.1`.

## 10. Speed (`results/v1.4/speed.csv`, native C, AMD EPYC 9B14, gcc 14.2 `-O2`)

encode 48.4×, decode 9.0×, add 73.2×, sub 71.9×, mul 72.3×, div 46.2×, dot 11.3×,
accumulate 9.4× binary32. Identical to v1.3 within noise: only two codes changed meaning.

## 11. Special values and ordering

* Every required case is in `results/v1.4/special_values.csv` (±0, ±INF, NaN, smallest/largest
  subnormal, smallest normal, largest finite, `0.99`, `0.999`, `0.999999`, `1.000001`,
  `1.0000001`, `1.00000001`, `-0.999999`, `127.999999`, `128.000001`, `3.4e38`, `1e-45`).
* Underflow/overflow boundaries measured exactly: `2^-148` → `+0` (tie to even), `2^-147` →
  smallest subnormal, `max + 0.5 ulp` → `+INF`.
* `sort_key`: 0 ordering violations over 100,000 codes; 17,498 binary64-indistinguishable
  adjacent pairs all ordered correctly.

## 12. ML (`results/v1.4/ml.csv`)

| workload | A21 storage | binary32 storage | A21 arithmetic |
|---|---|---|---|
| dot | 7.79e-08 | 3.41e-07 | 2.66e-06 |
| dot on prices | 1.36e-07 | 7.29e-07 | 2.80e-06 |
| grad accumulation | 8.33e-08 | 7.24e-07 | 8.54e-06 |
| 32×32 matmul | 1.30e-03 | 4.73e-05 | 3.67e-05 |
| MLP forward | 8.11e-04 | 4.09e-05 | 1.15e-03 |
| softmax | 2.26e-07 | 7.45e-07 | 5.05e-07 |

A21 wins on *storage* for data that stays in `[1,128)` (softmax, prices, gradients) and loses by
7–27× as soon as products leave the zone (matmul, MLP). Arithmetic is worse than binary32 in
every workload. **Recommendation: do not store NN weights/activations in A21.**

## 13. Commits

None. The working tree holds every change; nothing was committed or pushed (per instruction to
ask first).

## 14. Open problems

1. **No hardware path.** 48× encode / 73× add over binary32 in software. Without a decode that
   is a single instruction (or an ALU that understands the class field), the format cannot be
   used in a hot loop.
2. **The zone is the whole value proposition.** Outside `[1,128)` A21 is strictly worse than
   binary32 on relative error, and the cliff at 128 is 1 ulp wide.
3. **Duplicates.** 205,783,040 codes (4.8 % of the space) are legal but non-canonical. `sort_key`
   handles order, but any hardware/format consumer must canonicalise on write.
4. **`order_key` is still exported** and is still the wrong tool for a mixed code stream (F-A2);
   only documentation protects callers.
5. **F-A7/F-A8** (README diagram, identifier names) remain open — cosmetic, deferred.
6. **v1.3 CSVs** keep the F-A11 posit artefact; they are historical records, not corrected.
7. **posit32 baseline is home-grown.** It matches the published posit8/posit16 vectors and the
   standard's anchors, but it is not the reference C implementation; the numbers agree with
   published posit32 behaviour on the points we checked, no more.

## 15. Next steps, in priority order

1. **Decide the product.** Either (a) a *price/ledger* format — keep A21, drop the ML ambition,
   and build the decimal-facing API (`encode_cents`, `add_exact`, `compare`), or (b) a *general*
   format — then the 2-bit class field must go: 1+8+23 binary32 with an exact accumulator wins.
   Everything measured here says the current design is (a).
2. **Hardware feasibility study** for `bf_encode_v14`/`bf_decode_v14`: they are ~20 integer ops;
   a decode that is 2 ops (mask + shift) requires a table or a different layout.
3. **Zone re-parameterisation**: measure N = 5, 6, 8 (zone `[1,32)`, `[1,64)`, `[1,256)`) against
   real price feeds — the cliff position matters more than the hull grid's shape.
4. **A22/A23 re-measurement** with v1.4 semantics (they were measured under v1.3).
5. **Exact arithmetic API**: `acc46` already gives a zero-error dot product on the `2^-46` grid;
   wrap it as the "why this format exists" deliverable.
6. **Then, and only then**, revisit ML: a storage-only path (weights in A21, compute in binary32)
   is the only variant the measurements support.
