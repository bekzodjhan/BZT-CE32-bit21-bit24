# BZT-CE32 — design proposal v1 (for approval)

Status: **proposal, nothing implemented from it yet.** Everything marked "(measured)" already
exists in this repository and is backed by a CSV; everything marked "(planned)" does not exist.

---

## 0. Separation of the four projects

| project | where it lives | what it is | this proposal |
|---|---|---|---|
| **BZT-CE32** | this directory (`bzt_ce32/`, `csrc/`, `tests/`, `results/`) | the 32-bit numeric format | the subject |
| **BZT-R32** | `../bench/formats.py` | special-purpose format on `[0,1]` only | **untouched**, kept as its own format |
| **BZT-P** | `../bztp/` (`codec.py`, `vpredict.py`) | predictive *compression* codec | **untouched**, never imported by `bzt_ce32` |
| **BZT-X-QDI** | `../bztx/adaptive.py` | earlier adaptive experiment | reference only, untouched |

No file outside `BZT-CE32/` is modified by this project. A `bzt_ce32` import of `bztp` or
`bench.formats` does not exist and will not be added.

---

## 1. Goals and explicit non-goals

Goals: maximum absolute accuracy for values that are near integers (market prices), a 32-bit
code, total decode over all 2^32 codes, exact accumulation, and measurements that survive
scrutiny against binary32, posit32 and Q16.16.

Non-goals, stated now so they cannot be read as claims later: no compression, no fewer bits
than binary32, no claim to be "better than float32" in general, no claim of hardware speed.
`P24` is deliberately **not** a new format — it is IEEE-754 binary32, and the specification says
so in its first line.

---

## 2. Format P24 — exact binary32 (the reference member)

```
 bit  31   30 … 23   22 … 0
      s     e (8)      f (23)
```

Normal: `v = (-1)^s · 2^(e-127) · (1 + f/2^23)`, `1 <= e <= 254`
Subnormal: `v = (-1)^s · 2^-126 · f/2^23`, `e = 0`, `f != 0`
Zero: `e = 0, f = 0` → `±0` (sign preserved)
Infinity: `e = 255, f = 0` → `±∞`
NaN: `e = 255, f != 0` → NaN (canonical `0x7FC00000`, all payloads decode to NaN)

Rounding: RNE on the 24-bit significand. Overflow → `±∞`; underflow → subnormal, then `±0`.
Exponent range `[-126, 127]`, max finite `(2-2^-23)·2^127`, min subnormal `2^-149`.

Claim: **bit-identical to IEEE-754 binary32 for every one of the 2^32 codes** (measured:
`results/accuracy.csv` p24 rows, `results/speed_fair.csv`).

---

## 3. Format A21 — the adaptive member (headline)

### 3.1 Layout (32 bits)

```
 bit  31   30 29   28 … 21       20 … 0
      s     class   payload
```

| class | name | payload interpretation |
|---|---|---|
| `00` | **RING, hull grid** | `n` (7 bits, integer part) ‖ `r` (22 bits, residual code) |
| `01` | **BODY** | `e` (8 bits, scale) ‖ `f` (21 bits, significand) |
| `10` | **RING, uniform grid** (payload `0` = `+∞`/`-∞`) | same 7‖22 split, `u(r) = r/2^22` |
| `11` | NaN (canonical `0x7FFFFFFF`) | — |

The variant with two ring grids is called **A21H**; plain **A21** uses class `01` for the ring
and keeps `10` as infinity. A21H is the recommendation because it dominates both plain grids
(measured: `results/near_integer_by_gap.csv`, 12/12 rows best or equal-best).

### 3.2 Decode (total over 2^32 codes)

```
RING  (class 00): v = (-1)^s · ( n + u_hull(r) )
RING  (class 10): v = (-1)^s · ( n + r·2^-22 ),  payload = 0 → ±∞
BODY  (class 01): e = 255            → ±∞
                  e = 0              → (-1)^s · f·2^-147            (subnormal)
                  else               → (-1)^s · 2^(e-127)·(1+f/2^21)
NaN   (class 11): NaN
```

`u_hull(r)`: `K = 21`, `side = r >> 21`, `j = r & (2^21-1)`, `side = 1` mirrors `j`,
`g = 31 - (j >> 16)`, `m = j & (2^16-1)`, `u = 2^-(g+2)·(1 + m/2^16)` — a gap-relative grid
with 32 binades, finest `2^-49`, finest-usable `2^-33`.

### 3.3 RING self-sufficiency (the requirement that the ring must hold the whole number)

The ring must not store "only the residual". In this design a ring code carries:

* the **sign** — 1 bit,
* the **integer part** `n` — 7 bits, stored explicitly, `1 <= n <= 127`,
* the **residual** `u` — 22 bits.

So `|x| = n + u` is rebuilt from the code alone. The invariants, each checkable by machine:

* **R1 (no context)** `decode(code)` is a function of its own 32 bits only; there is no hidden
  exponent field and no dependence on a neighbouring code.
* **R2 (canonical round trip)** for every canonical ring code, `encode(decode(code)) == code`
  — verified on all 2^32 codes of every format (`results/exhaustive.csv`, defects = 0).
* **R3 (integer part never lost)** `n` is stored, not inferred from a binade field; therefore
  the reconstruction of the integer part cannot fail, including at the zone boundary.
* **R4 (zone boundary)** ring codes exist only for `1 <= |x| < 128`. `|x| >= 128` is BODY, so
  no ring code can be misread as a different integer. `n = 0` codes (2^22 per sign) are legal
  but **non-canonical**: they decode to `u in [0,1)` and the encoder never emits them
  (counted as `ring_zero` in the verifier).
* **R5 (no truncation at 127/128)** the encode of `127.9999999` is a ring code with `n = 127`;
  the encode of `128.4` is BODY. The boundary is exact and tested.

The rejected alternative — storing only `u` and deriving `n` from a bias/exponent field — is
rejected because it would need extra bits (a second exponent field for ring codes), would make
`decode` context-dependent for subnormal-adjacent values, and would break R2 for `n` at the
zone edge. This is where the author's "core–halo" idea is kept (the halo/residual is finer than
the body) and where it is corrected (the core/integer is stored, not implied).

### 3.4 Encode (normative rule)

```
E(x) = argmin over candidates C = {BODY, RING_hull(n0), RING_hull(n0+1),
                                  RING_uniform(n0), RING_uniform(n0+1)}
       of |x - value(c)|, compared as exact dyadic rationals,
       ties: class rank 00 < 01 < 10 < 11, then even code, then smaller code
```

`n0 = floor(|x|)`. Rounding inside a grid is RNE (ties to the even grid index). The rule is
executable in integer arithmetic only: the C fast path (`csrc/bzt_fast.c`) is bit-identical to
the Python `Fraction` reference on 1.6e6 random doubles (measured).

### 3.5 Error bounds (proved, not sampled — `results/worst_case.csv`)

| candidate | sup abs error for `|x| in [1,128)` | sup relative |
|---|---|---|
| BODY inside zone | `2^-16` (worst binade `[64,128)`) | `2^-22` |
| RING hull | `2^-19` (attained at `d → 1/2`) | `2^-17` |
| RING uniform | `2^-23` | `2^-17` |
| **A21H** | **`2^-23`** | **`2^-17`** |

A21H therefore has the pointwise bound `err(n+d) <= min(2^-23, max(d·2^-17, gap_step/2))`
with `gap_step = 2^-33·(1+2^-16)` (audit F-A22): a flat `2^-23`
ceiling over the whole zone. Against binary32's half-ulp that is **2× worse in `[1,2)`**
(`2^-24`), equal in `[2,4)`, and **32× better in `[64,128)`** (`2^-18`) — stated as it is, not
as a blanket win. At `d = 1e-7` it is `1.5e-13` where binary32 and posit32 both give `1.0e-7`.

### 3.6 Special values, and the whole 2^32 code space (measured)

| region | count per sign | decode |
|---|---|---|
| canonical finite | 1,052,770,303 (2,105,540,606 both signs) | finite, round-trips exactly |
| of which finer than binary64 | 35,651,584 | finite, canonical, value needs > 53 bits (L-3) |
| `BODY|0` (`0x20000000`, `0xa0000000`) | 1 | `±0` — legal, redundant, never emitted (L-5) |
| `+∞` / `-∞` | 1 | `±∞` |
| NaN payloads | 536,870,912 | NaN |
| `ring_zero` (`n = 0`) | 4,194,304 | `u in [0,1)`, legal, non-canonical |
| `body_in_zone` | 14,680,064 | finite, non-canonical duplicates of ring values |
| `reserved_body` (`e = 255` inside BODY) | 2,097,152 | `±∞` |

`+0`, `-0`, `+∞`, `-∞`, NaN, smallest subnormal `2^-147`, largest subnormal, smallest normal
`2^-126`, largest finite `(2-2^-21)·2^127`, overflow → `±∞`, underflow → `±0`: all pinned by
`tests/test_special_values.py` and counted exhaustively.

### 3.6b Golden vectors (verified against the implementation today)

| code | meaning | decodes to |
|---|---|---|
| `0x00000000` | `+0` | `+0` |
| `0x80000000` | `-0` | `-0` (exact zero, sign in the code; `decode_f64` gives `-0.0`) |
| `0x20000000` | redundant `BODY` zero | `+0` (never emitted, L-5) |
| `0x20000001` | smallest subnormal | `2^-147 = 5.605e-45` |
| `0x20200000` | smallest normal | `2^-126 = 1.1755e-38` |
| `0x3FDFFFFF` | largest finite | `(2 - 2^-21)·2^127 = 3.40282286e38` |
| `0x3FFFFFFF` | `BODY` with `e = 255` (reserved) | `+inf` |
| `0x40000000` | class 10, payload 0 | `+inf` |
| `0xC0000000` | class 10, payload 0, sign 1 | `-inf` |
| `0x7FFFFFFF` | canonical NaN | NaN |
| `0x00000001` | ring with `n = 0` (non-canonical) | `1.164e-10` |
| `0x141C5909` | ring `n = 80`, hull residual | `80.042118549346924` |

Reproduce with `python3 -c "import bzt_ce32.a21 as m; print(m.A21.decode_frac(0x141C5909))"`.

### 3.7 Alternatives measured and why they lose (`results/split_sweep.csv`)

| E | M | N | F | zone | uniform floor | BODY rel | max finite |
|---|---|---|---|---|---|---|---|
| 6 | 23 | 5 | 24 | 32 | 2.98e-8 | 5.96e-8 | 4.3e9 |
| 7 | 22 | 6 | 23 | 64 | 5.96e-8 | 1.19e-7 | 1.8e19 |
| **8** | **21** | **7** | **22** | **128** | **1.19e-7** | **2.38e-7** | **3.4e38** |
| 9 | 20 | 8 | 21 | 256 | 2.38e-7 | 4.77e-7 | 1.2e77 |
| 10 | 19 | 9 | 20 | 512 | 4.77e-7 | 9.54e-7 | 1.3e154 |

`E = 8` is the accuracy optimum among the splits that cover binary32's exponent range; A22/A23
are the `E = 7/6` points and are kept as measured alternatives, not as recommendations.

---

## 4. Arithmetic model

* Reference: exact `Fraction`, one rounding at the end → **correctly rounded** add, subtract,
  multiply, divide for every format (exists: `bzt_ce32/arithmetic.py`, measured).
* In-format arithmetic (round after every operation) is measured separately — that is the
  "arithmetic quality" number, and it is worse, as it must be.
* Exact dot: `acc46` = integer accumulation of `A_i·B_i` on the `2^-23` grid, one final
  rounding. Exact, order-independent, 3.57 ns/term (measured). For P24 the analogue is a
  Kulisch accumulator (28.1 ns/term).
* NaN/Inf propagation and signed-zero results: IEEE rules, tabulated and tested per operation.

---

## 5. Memory / information accounting (no compression claim)

Every code is 32 bits in every format. Distinct finite values (measured exhaustively, both
signs, canonical codes plus the below-double-resolution codes):
binary32 4,278,190,082; A21/A21H 2,105,540,606 (49%); A22 ~2.07e9; A23 ~2.01e9.
A21H spends 2 codeword bits on the class, so it holds **fewer** distinct values than binary32
while holding a finer grid where the application needs it. Stated as a trade-off, not a gain.
Footnote: `results/exhaustive.csv` reports 2,034,237,438 *checked* + 71,303,168 below-double
codes as the two parts of the canonical set.

---

## 6. Measurement plan for v1 (items 7–9 of the brief)

New, isolated namespace — **no existing CSV is overwritten**:

```
benchmarks/v1_inputs.py         one shared input set: uniform, log-uniform, near-int,
                                boundary, adversarial, all-2^32-code sample, per-binade
benchmarks/v1_accuracy.py    -> results/ce32_v1/accuracy.csv
benchmarks/v1_special.py     -> results/ce32_v1/special.csv
benchmarks/v1_speed.py       -> results/ce32_v1/speed.csv        (encode, decode, add, sub,
                                                                  mul, div, dot, accumulate)
benchmarks/v1_memory.py      -> results/ce32_v1/memory.csv       (distinct values, codes/value)
results/ce32_v1/REPORT.md       numbers + interpretation, cross-referenced to the CSVs
```

Every table compares **the same inputs** across `float32, posit32 es=2, Q16.16, P24, A21,
A21H, A22, A23`, and every row carries its accuracy next to its speed.

---

## 7. What is done and what is not (no overclaiming)

Done and measured: SPEC §1–§9 (all four formats + baselines), `bzt_ce32/` exact reference,
`csrc/` reference and fast paths (bit-identical), 262 tests, exhaustive 4×2^32 verification,
fair speed table, proved worst-case table, split sweep, SIMD decoder prototype, ML verdict.

Not done: the unified v1 input harness and namespaced CSVs (§6), the in-format
add/sub/mul/div speed table for all five formats, the memory table, an AVX2 *encoder*, posit16,
hardware estimates, and a formal proof of R1–R5 beyond the exhaustive machine check.

---

## 8. Decisions requested

1. **Headline format**: A21H (class selects the ring grid) — or plain A21? Recommend A21H.
2. **Zone width**: keep `N = 7` (`[1,128)`) — or add an `N = 9` variant (`[1,512)`, floor
   `4.77e-7`) as a secondary option? Recommend keeping `N = 7` as the format and reporting
   `N = 9` only as a measured alternative.
3. **P24's role**: keep it as the binary32 oracle (recommended) rather than presenting it as a
   new format.
4. **Results namespace**: `results/ce32_v1/` for every new number, old CSVs untouched.
5. **Version control**: the 1.2.0 deep-analysis work is currently **uncommitted** in the working
   tree on branch `bzt-ce32-research`. Commit it as 1.2.0 first, or hold it and start v1 on a
   new branch `bzt-ce32-v1`?
