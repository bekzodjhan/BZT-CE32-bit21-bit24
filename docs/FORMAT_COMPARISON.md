# BZT-A21 v1.4 vs float32, float64, posit32 es=2 and Q16.16 — measured

Every number in this file comes from a script in `benchmarks/` writing a CSV in `results/v1.4/`.
Nothing here is estimated. Re-run any row with the command named in §9.

Machine (written to `results/v1.4/speed_env.txt`):

```
os: Linux-6.8.0-1055-gke-x86_64-with-glibc2.41   machine: x86_64   cpus: 4
cpu: AMD EPYC 9B14
compiler: gcc (Debian 14.2.0-19) 14.2.0
flags: -O2 -std=c11 (no -ffast-math, no -march=native)
python: 3.13.15
```

## 1. The formats

| format | bits | exponent/scale | significand | precision | range (positive) | specials | signed zero |
|---|---|---|---|---|---|---|---|
| IEEE binary32 | 32 | 8 (bias 127) | 23+1 | 24 | `[1.40e-45, 3.40e38]` | ±0, ±INF, NaN | yes |
| IEEE binary64 | 64 | 11 (bias 1023) | 52+1 | 53 | `[4.94e-324, 1.80e308]` | ±0, ±INF, NaN | yes |
| posit32 es=2 | 32 | regime+2 | ≤ 29 | ≤ 30 | `[7.52e-37, 1.33e36]` | NaR (0x80000000) | no |
| Q16.16 | 32 | fixed 2^-16 | 32 | 16 frac | `[-32768, 32768)` | none | no |
| **BZT-A21 v1.4 (N=7)** | 32 | 8 (bias 127) + 7-bit nucleus | 21 | 21 | `[5.61e-45, 3.40e38]` | ±0, ±INF, NaN | yes |
| BZT-A21 v1.4 N=9 | 32 | 10 (bias 511) + 9-bit nucleus | 19 | 19 | `[5.61e-45, 1.68e153]` | ±0, ±INF, NaN | yes |

All five 32-bit formats occupy **exactly 4 bytes per value** — BZT saves no storage versus
binary32, posit32 or Q16.16, and costs half of binary64. Any memory claim for BZT would be
false; the argument has to be precision *at the same* 32 bits.

Precision column = bits of significand (binary32's 24 includes the hidden bit, A21's 21 does
not have one).

## 2. Accuracy — one input set, exact reference

`benchmarks/v14_accuracy.py` → `results/v1.4/accuracy.csv`. The reference is a `Fraction` parsed
from the exact decimal/dyadic input, so "exact" counts are true zeros, not binary64 artefacts.
1000 values per dataset. `max_abs`/`mean_abs`/`median_abs` absolute, `max_rel`/`p99.9_rel`
relative.

### 2.1 Uniform in [-1, 1]

| format | max_abs | mean_abs | median_abs | max_rel | p99.9_rel | exact |
|---|---|---|---|---|---|---|
| A21 v1.4 | 1.19e-07 | 3.95e-08 | 3.14e-08 | 2.28e-07 | 2.27e-07 | 0 |
| binary32 | 2.98e-08 | 9.63e-09 | 7.39e-09 | 5.89e-08 | 5.65e-08 | 0 |
| binary64 | 0 | 0 | 0 | 0 | 0 | 1000 |
| posit32 es=2 | 1.86e-09 | 6.67e-10 | 5.33e-10 | 1.01e-08 | 7.77e-09 | 0 |
| Q16.16 | 7.62e-06 | 3.81e-06 | 3.86e-06 | 4.07e-03 | 1.89e-03 | 0 |

A21 is **4× worse than binary32** and ~59× worse than posit32 on this set: below 1 the zone
does not apply and only the 21-bit BODY significand is left.

### 2.2 Uniform in [-128, 128] (the zone)

| format | max_abs | mean_abs | median_abs | max_rel | p99.9_rel | exact |
|---|---|---|---|---|---|---|
| A21 v1.4 | 1.19e-07 | 5.87e-08 | 5.81e-08 | 1.84e-07 | 1.38e-07 | 0 |
| binary32 | 3.80e-06 | 1.27e-06 | 9.30e-07 | 5.65e-08 | 5.61e-08 | 0 |
| binary64 | 0 | 0 | 0 | 0 | 0 | 1000 |
| posit32 es=2 | 4.77e-07 | 1.61e-07 | 1.23e-07 | 7.07e-09 | 6.93e-09 | 0 |
| Q16.16 | 7.62e-06 | 3.74e-06 | 3.70e-06 | 2.12e-04 | 1.48e-05 | 0 |

**32× lower absolute error than binary32** (1.19e-07 vs 3.80e-06) across the zone, but its
*relative* error is 3.3× worse, because 1.19e-07 is `2^-23` while binary32's ulp near 128 is
`2^-17`.

### 2.3 Near-integer values (the reason the format exists)

`near_integer` = values within `2^-k` of integers 1..128 for `k = 0..12`.

| format | max_abs | mean_abs | median_abs | max_rel | exact |
|---|---|---|---|---|---|
| A21 v1.4 | 2.44e-05 | 5.59e-08 | **1.48e-13** | 1.91e-07 | 218 |
| binary32 | 7.08e-06 | 4.38e-07 | 1.00e-07 | 5.67e-08 | 218 |
| binary64 | 5.94e-15 | 2.28e-15 | 2.33e-15 | 1.05e-16 | 218 |
| posit32 es=2 | 5.49e-07 | 9.32e-08 | 4.63e-08 | 7.15e-09 | 218 |
| Q16.16 | 7.08e-06 | 2.90e-06 | 1.00e-07 | 6.81e-06 | 218 |

**Median absolute error is 676,000× lower than binary32** (1.48e-13 vs 1.00e-07) and 313× lower
than posit32 — the hull ring resolves `1 ± 2^-33` exactly. The mean is only 7.8× better and the
maximum is 3.4× **worse** (2.44e-05, a value near 128 that lands just outside the hull's
fine region), so the win is concentrated where the input is genuinely close to an integer.

### 2.4 Real-market decimals (`market_cents`: prices in cents, 0.01 steps)

| format | max_abs | mean_abs | median_abs | max_rel |
|---|---|---|---|---|
| A21 v1.4 | 2.93e-05 | 1.76e-07 | 5.72e-08 | 2.27e-07 |
| binary32 | 7.32e-06 | 1.29e-06 | 9.16e-07 | 5.68e-08 |
| posit32 es=2 | 6.87e-07 | 1.62e-07 | 1.14e-07 | 7.15e-09 |
| Q16.16 | 7.32e-06 | 3.84e-06 | 3.66e-06 | 6.46e-06 |

Mean error 7.3× better than binary32 and 22× better than Q16.16; maximum 4× worse. Prices are
the one workload where the trade pays off, and only in the mean.

### 2.5 Error by binade (`accuracy_by_binade.csv`, dataset `binade_1p1`)

| binade | A21 v1.4 max_rel | binary32 max_rel | ratio |
|---|---|---|---|
| 2^-2 … 2^0 | 8.67e-08 | 2.17e-08 | 0.25× (A21 4× worse) |
| 2^1, 2^2 | 2.17e-08 | 2.17e-08 | 1.0× (parity) |
| 2^3, 2^4 | 5.42e-09 | 2.17e-08 | 4.0× (A21 better) |
| 2^5, 2^6 | 1.36e-09 | 2.17e-08 | 16.0× (A21 better) |
| ≥ 2^7 | 8.67e-08 | 2.17e-08 | 0.25× (A21 4× worse) |

The zone is real but narrow: A21 wins relative error only on `[8, 128)`. Below 1 and above 128
the 21-bit significand loses by 4×.

### 2.6 Error vs the distance to the nearest integer (`accuracy_by_gap.csv`)

Values `n ± g` for integers `n = 1..128` and the gap `g` in the table; `max_abs` over the set.

| gap to integer | A21 v1.4 max_abs | binary32 max_abs | A21 better by |
|---|---|---|---|
| 1e-9 | 3.64e-15 | 1.00e-09 | 275,000× |
| 1e-8 | 7.93e-15 | 1.00e-08 | 1,261,000× |
| 1e-7 | 1.48e-13 | 1.00e-07 | 675,000× |
| 1e-6 | 6.94e-12 | 1.00e-06 | 144,000× |
| 1e-5 | 4.03e-11 | 2.37e-06 | 58,800× |
| 1e-4 | 1.70e-10 | 8.18e-07 | 4,800× |
| 1e-3 | 2.03e-09 | 5.49e-07 | 271× |
| 1e-2 | 9.54e-09 | 2.14e-06 | 224× |
| 5e-2 | 4.77e-08 | 3.05e-06 | 64× |
| 1e-1 | 9.54e-08 | 1.53e-06 | 16× |
| 1/4, 1/2 | 0 | 0 | exact in both |

The hull grid's advantage decays as `d·2^-17` down to `d = gap_step = 2^-33·(1+2^-16)`, below which
it stops (audit F-A22) — enormous within `1e-5` of an integer, still 16× at
`d = 0.1`, gone where `d = 1/2` is itself representable. posit32 is 2–4 orders of magnitude
behind A21 on every row of this table.

## 3. Special values — every required case

`results/v1.4/special_values.csv` (exact error per format) and `special.csv` (code table). The
inputs are exact decimals, not binary64 approximations of them.

| input | A21 v1.4 code | A21 abs err | binary32 abs err | posit32 abs err |
|---|---|---|---|---|
| `0` | `20000000` | 0 | 0 | 0 |
| `-0` | `A0000000` | 0 | 0 | 0 (posit has no -0) |
| `0.99` | `2FDF5C29` | 9.54e-09 | 9.54e-09 | 1.64e-09 |
| `0.999` | `2FDFEF9E` | 7.25e-08 | 1.29e-08 | 1.70e-09 |
| `0.999999` | `2FDFFFFC` | 4.63e-08 | 1.33e-08 | 1.62e-09 |
| `1` | `00400000` | 0 | 0 | 0 |
| `1.000001` | `004D0C6F` | **6.94e-12** | 4.63e-08 | 1.62e-09 |
| `1.0000001` | `0049AD7F` | **1.48e-13** | 1.92e-08 | 3.14e-09 |
| `1.00000001` | `00465799` | **7.93e-15** | 1.00e-08 | 2.55e-09 |
| `-0.999999` | `AFDFFFFC` | 4.63e-08 | 1.33e-08 | 1.62e-09 |
| `127.999999` | `1FF2F390` | **6.94e-12** | 1.00e-06 | 4.63e-08 |
| `128` | `30C00000` | 0 | 0 | 0 |
| `128.000001` | `30C00000` | 1.00e-06 | 1.00e-06 | 9.07e-07 |
| `3.4e38` | `3FDFF268` | 3.58e+31 | 4.79e+30 | 3.39e+38 (maxpos) |
| `1e-45` | `20000000` | 1.00e-45 | 4.01e-46 | 1.00e-45 (0) |
| `2e-147` | `20000000` | 2.00e-147 | 2.00e-147 | 2.00e-147 (0) |

Above 1 the hull ring wins by 3–6 orders of magnitude; below 1 it loses by 3–5× to both
binary32 and posit32. `128.000001` is the cliff: one ulp past the zone, A21 is back to its
21-bit BODY grid (`1e-06`).

Exact specials (all formats agree on ±0; A21 has ±INF and NaN):

| value | A21 v1.4 code | note |
|---|---|---|
| `+0` / `-0` | `20000000` / `A0000000` | `00000000`, `80000000`, `40000000`, `C0000000` also decode to zero |
| `+INF` / `-INF` | `3FE00000` / `BFE00000` | BODY `E = 0xFF`, `m = 0`; `3FE00001`…`3FFFFFFF` are legal non-canonical +INF |
| NaN | `7FFFFFFF` | class 11; every class-11 code decodes to NaN |
| smallest subnormal | `20000001` = 5.61e-45 | 4× larger than binary32's 1.40e-45 |
| largest finite | `3FDFFFFF` = 3.403e38 | same as binary32 |
| smallest normal | `20200000` = 1.18e-38 | |

`3.4e38` costs A21 3.6e31 absolute error: with a 21-bit significand the value is not
representable, while binary32 is exact there (4.8e30 error comes from the binary64 input
rounding of `3.4e38` itself). That is the price of the narrower significand.

## 4. Speed — native C, same arrays, 2^20 values, median of 7

`results/v1.4/speed.csv`. The encode/decode/arith columns are ns per operation; `×` is the
ratio to binary32 in the same binary.

| op | binary32 | A21 v1.4 | × | A21 v1.3 | Q16.16 | posit32 es=2 |
|---|---|---|---|---|---|---|
| encode | 0.92 | 44.24 | **48.4×** | 44.05 | 3.87 | 6.87 |
| decode | 0.89 | 8.00 | **9.0×** | 8.05 | 0.89 | 3.58 |
| add | 0.89 | 64.99 | **73.2×** | 64.61 | 3.86 | 19.76 |
| sub | 0.89 | 63.73 | 71.9× | 64.14 | 3.55 | 20.05 |
| mul | 0.89 | 64.61 | 72.3× | 64.23 | 3.89 | 22.99 |
| div | 0.97 | 44.61 | 46.2× | 46.70 | 4.37 | 28.74 |
| dot | 2.66 | 30.23 | 11.3× | 32.74 | 9.31 | 24.73 |
| accumulate | 2.67 | 25.10 | 9.4× | 26.77 | 9.27 | 24.14 |

* v1.4 costs the same as v1.3 on every row (same encoder; only two codes changed).
* `add`/`sub`/`mul` are slow because they are *encoded* arithmetic (decode → operate →
  re-encode), not hardware operations. Q16.16 at 3.9 ns is integer add + clamp.
* The format is 9–73× slower than binary32 in software. Nothing here is a hardware claim: a
  format that needs an encoder in front of every operation cannot beat a format the CPU
  implements in one instruction.
* The AVX2 decode kernel exists (`csrc/bench3_avx2.c`, 8 codes/iteration, bit-exact) but is
  still ~1 order of magnitude behind `vcvtps2pd`.

## 5. Storage

| format | bits/value | 1e6 values | note |
|---|---|---|---|
| binary32 / A21 v1.4 / posit32 / Q16.16 | 32 | 4.0 MB | identical |
| binary64 | 64 | 8.0 MB | |

**No storage is saved by BZT.** At the same 32 bits A21 carries a 21-bit significand, i.e. 3
bits fewer than binary32, and 32-bit storage in a neural network is what posit and binary32 also
cost.

## 6. ML workloads — where A21 helps and where it hurts

`results/v1.4/ml.csv`, `storage` = error from storing tensors in the format, `arithmetic` = the
same workload computed in the format.

| workload | A21 v1.4 storage | binary32 storage | A21 arithmetic | binary32 arithmetic |
|---|---|---|---|---|
| dot (gaussian) | 7.79e-08 | 3.41e-07 | 2.66e-06 | — |
| dot (prices) | 1.36e-07 | 7.29e-07 | 2.80e-06 | — |
| grad_accum | 8.33e-08 | 7.24e-07 | 8.54e-06 | — |
| matmul 32×32 | **1.30e-03** | 4.73e-05 | 3.67e-05 | — |
| mlp forward | **8.11e-04** | 4.09e-05 | 1.15e-03 | 6.54e-05 |
| softmax | 2.26e-07 | 7.45e-07 | 5.05e-07 | 7.63e-07 |

Reading:

* A21 **storage** beats binary32 on data that stays in `[1,128)` (softmax outputs, price
  vectors, gradients near 1) and loses badly once values leave the zone (matmul 27×,
  MLP 20× worse) — and a matmul's products leave it immediately.
* A21 **arithmetic** is worse than binary32 in every workload measured, because every operation
  pays a 21-bit re-rounding plus a class decision.
* Verdict: **do not store neural-network weights or activations in A21.** The format is a
  candidate for exact-ish decimal/integer-adjacent *data* (prices, tick sizes, ledger amounts),
  not for tensor math.

## 7. Where the format wins, stated plainly

| claim | verdict | evidence |
|---|---|---|
| Lower absolute error in `[1,128)` than binary32 | **true**, 32× | §2.2 |
| Lower median error near integers | **true**, 676,000× | §2.3 |
| Lower relative error everywhere | **false**, 4× worse below 1 and above 128 | §2.5 |
| Higher precision than binary32 | **false** (21 < 24 significand bits) | §1 |
| Saves memory | **false** (32 bits) | §5 |
| Faster than binary32 | **false** (9–73× slower) | §4 |
| Better than posit32 on relative error | **false** except near integers | §2.1–2.3 |
| Exact ordering without binary64 | **true** | §8 |
| Total decode, no invalid codes, ±INF/NaN/±0 | **true** | `exhaustive_v14.csv` |
| Useful for ML tensors | **false** | §6 |

## 8. Ordering and total decode

`results/v1.4/ordering.csv`:

| check | A21 v1.4 | A21 v1.3 hybrid | A21 v1.3 plain |
|---|---|---|---|
| within-class code order = value order | 0 violations | 0 | 0 |
| encode monotone (100k pairs) | 0 | 0 | 0 |
| canonical round-trip (100k) | 0 | 0 | 0 |
| decode total on random codes | 0 crashes | 0 | 0 |
| `order_key` cross-class inversions | 4 | 4 | 2 |
| `sort_key` value order | **0 violations** | n/a | n/a |
| adjacent pairs binary64 cannot separate | 17,498, all ordered correctly | n/a | n/a |

`order_key` is a within-class key; sorting a mixed code stream with it produces inversions
(F-A2 in `docs/AUDIT_v1.3.1.md`). Use `sort_key` for value order.

Exhaustive decode of all 2^32 codes, both formats: `results/v1.4/exhaustive_v14.csv`. All
counters sum to exactly 2^32, 0 value-losing duplicates, 0 unexplained non-canonical codes.

## 9. Reproduce

```bash
make -C csrc                      # C reference, selftests, benches
python3 -m pytest tests -q        # 100+ unit and parity tests

python3 benchmarks/v14_accuracy.py     # accuracy.csv, accuracy_by_binade.csv, accuracy_by_gap.csv
python3 benchmarks/v14_special.py      # special.csv, special_values.csv, oracle_check.csv
python3 benchmarks/v14_ordering.py     # ordering.csv
python3 benchmarks/v14_speed.py        # speed.csv, speed_env.txt   (needs `make -C csrc`)
python3 benchmarks/v14_ml.py           # ml.csv                     (needs numpy)

# exhaustive, ~2 min per shard on 4 cores:
for i in 0 1 2 3; do csrc/build/exhaustive --format a21h14 --shard $i 4 --stride 1; done
```
