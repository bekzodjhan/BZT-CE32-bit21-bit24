# Status — BZT-CE32 v1.4.0

One page: what exists, what is measured, what is broken, what happens next.
Everything below is backed by a file in this repository; nothing is estimated.

* Specification: [`docs/SPECIFICATION_v1.4.md`](SPECIFICATION_v1.4.md)
* Measured comparison: [`docs/FORMAT_COMPARISON.md`](FORMAT_COMPARISON.md)
* Audit of the current state: [`docs/AUDIT_v1.4.md`](AUDIT_v1.4.md)
* Plan and ready-to-run task prompts: [`docs/ROADMAP.md`](ROADMAP.md)

---

## TL;DR

The 32-bit format **works and is fully verified at the code level**: every one of the 2^32 codes
decodes to one well-defined value, no code loses its value, and the ordering key is exact without
binary64. Its **accuracy claim is narrow and now measured honestly**: it is 32× more accurate in
absolute terms inside `[1,128)` and up to 275,000× more accurate near integers, but 4× *less*
accurate in relative terms everywhere else. It is **9–73× slower than hardware float32**, has no
SIMD path for the shipped format, and is **not usable for neural-network tensors**. One known bug
returns a wrong answer silently (`F-A16`); it is documented and marked `xfail`, not hidden.

## What was done in v1.4

| change | why |
|---|---|
| class `10` is the uniform ring for **every** payload; ±INF moved to BODY `E = 0xFF` | v1.3 gave class `10` two meanings (1,073,741,822 codes). One meaning per code is now true by construction (F-A1) |
| `sort_key`: `(bucket, ±|v|·2^148)` | exact value order over all 2^32 codes without binary64; 0 violations, including 17,498 adjacent pairs binary64 cannot separate (F-A2) |
| tie-break = nearest → class rank → **even payload LSB** | the old "lowest code" rule biased exact midpoints by half an ulp |
| exhaustive sweep of all 2^32 codes × 2 formats, stride 1 | `value_lost = 0`, counters sum to exactly 2^32 |
| `bzt_ce32/posit.py` underflow fix | the baseline encoded every underflow as `maxpos` (`1e-45 → 1.33e36`), which made posit32 look catastrophically bad (F-A10) |
| measurement fix: finite `float` results are exact values, not overflow | posit32's `+0` was counted as overflow (F-A11) |
| C↔Python parity test | found and fixed two real bugs in the new C comparator (F-A12) |

## What is strong (with the number)

| property | value | evidence |
|---|---|---|
| absolute accuracy inside `[1,128)` | `2^-23`, 32× better than binary32 | `results/v1.4/accuracy.csv` |
| near-integer accuracy | 275,000× better than binary32 at `d = 1e-9`; 676,000× better median on the near-integer set | `accuracy_by_gap.csv` |
| total decode | all 2^32 codes, 0 crashes, 0 invalid codes, 0 value-losing duplicates | `results/v1.4/exhaustive_v14.csv` |
| exact ordering | 0 violations over 100,000 codes | `results/v1.4/ordering.csv` |
| class usage | uniform in-zone data: 80 % uniform ring, 19 % hull, 1 % BODY; near-integer data: 99.8 % hull | measured, see audit §6 |
| range | `5.6e-45 … 3.4e38`, same as binary32, with ±0, ±INF, NaN | `special_values.csv` |

## What is weak or broken

| # | item | effect |
|---|---|---|
| F-A16 | `dot_exact_codes` decodes **binary32** fields, not A21H codes, and does not raise | silent wrong answer; the "exact dot product" claim is unbacked for the shipped format (only A21-fix is exact) |
| F-A13 | ✅ fixed 2027-01-01 — the driver asserts per-format counts, defaults to `a21h14,a21h14_n9` and writes `results/v1.4/exhaustive_v14.csv` | sweep coverage restored |
| F-A15 | `make check` and CI do not run `selftest_v14`; the parity test **skips** in CI | v1.4 parity is never exercised in CI |
| F-A17 | ✅ fixed 2027-01-01 — `CANDIDATES` includes `a21h14`, `a21h14_n9`, `a21h_n9` | tooling now sees the current format |
| F-A14 | ✅ fixed 2027-01-01 — numpy is imported only in the vectorised path | core imports on a bare interpreter |
| F-A19 | v1.3 CSVs still show the posit artefact (`max_rel = 1.94e+84`) | a reader can quote a bug as a result |
| — | relative accuracy outside `[8,128)` | 4× worse than binary32, and the cliff at 128 is one ulp wide |
| — | speed | 48× encode, 73× add over binary32; no SIMD for v1.4 |
| — | ML | 7–27× worse than binary32 on matmul/MLP |

Full detail, reproduction commands and fix sketches: [`docs/AUDIT_v1.4.md`](AUDIT_v1.4.md).

## What happens next

| phase | goal | done when |
|---|---|---|
| **P0** | make the repository honest and green | F-A16 fixed or failing loudly; `make check` covers v1.4; CI runs the parity test; registry updated; v1.3 artefact annotated |
| **P1** | decide the geometry with evidence | `docs/GEOMETRY.md`: zone width `N ∈ {5,6,7,8}`, 1-bit vs 2-bit class field, A22/A23/N9 measured under v1.4, one recommendation |
| **P2** | answer the ML question against the real competitors | fp16/bfloat16/tf32 baselines, a real training loop, a real dataset |
| **P3** | make it usable | price/ledger API, exact accumulator for v1.4, packaging, numpy-free core |

Details, effort estimates and paste-ready prompts: [`docs/ROADMAP.md`](ROADMAP.md).

## Honest positioning

The measurements support **one** product: a **price / ledger / decimal-adjacent format** where
values live in `[1,128)` and are often close to integers. They do **not** support a general
replacement for float32 (relative accuracy is worse outside `[8,128)`), and they do **not**
support neural-network storage or arithmetic.

## Reproduce in six commands

```bash
python3 -m pytest tests -q                                  # 367 passed, 2 xfailed (F-A16)
make -C csrc                                                # C reference + self-tests
python3 csrc/gen_vectors_v14.py | csrc/build/selftest_v14    # C ↔ Python parity
python3 benchmarks/v14_accuracy.py                          # accuracy CSVs
python3 benchmarks/v14_ordering.py && python3 benchmarks/v14_special.py
for i in 0 1 2 3; do csrc/build/exhaustive --format a21h14 --shard $i 4 --stride 1; done
```
