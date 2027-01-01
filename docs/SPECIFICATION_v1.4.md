# BZT-A21 v1.4 — specification

**Status:** implemented (`bzt_ce32/v14.py`, `csrc/bzt_fast.c::bf_encode_v14` / `bf_decode_v14` /
`bf_cmp_v14`), tested (`tests/test_v14_format.py`, `tests/test_v14_sortkey.py`,
`tests/test_v14_parity.py`), swept exhaustively (`results/v1.4/exhaustive_v14.csv`).

**What v1.4 is.** The same 32-bit word, the same three grids, the same 21-bit significand as
BZT-A21H v1.3 — with **one meaning per code**. v1.3 overloaded class `10`: it was the uniform
ring for every payload *except* payload zero, which was ±INF. v1.4 removes the exception and
moves ±INF to the code BODY already reserves for it. No value set changes, no bit is added or
removed, no accuracy changes: only two codes change meaning, and every class becomes a pure
statement about the bit pattern.

---

## 1. Bit layout

One 32-bit word, big-endian bit numbering (bit 31 = sign):

```
 bit 31 30 29 | 28 … 21 | 20 … 0
      s   c  c |    E     |   m         class 01  BODY          (finite; E = 0xFF -> ±INF)
      s   c  c |    n     |    r        class 00  RING_HULL     (n != 0 canonical)
      s   c  c |    n     |    r        class 10  RING_UNIFORM  (every payload legal)
      s   c  c |  payload (29 bits)     class 11  NaN
```

| field | bits | width | meaning |
|---|---|---|---|
| `s` | 31 | 1 | sign; `1` = negative |
| `c` | 30..29 | 2 | class |
| `E` | 28..21 | 8 | BODY scale, bias 127, `E = 255` reserved for ±INF |
| `m` | 20..0 | 21 | BODY significand (explicit, no hidden bit) |
| `n` | 28..22 | 7 | RING nucleus (integer part, 1..127 canonical) |
| `r` | 21..0 | 22 | RING residual code |

Bit-budget identities (machine-checked in `tests/test_bit_budget.py`):

```
1 + 2 + E + M = 32      ->  E = 8, M = 21
1 + 2 + N + F = 32      ->  N = 7, F = 22
M = 29 - E,  F = 29 - N
```

`21` is the **significand budget inside the 32-bit word**, not a word length. P24 (`1 + 8 + 23 =
32`, 24-bit effective precision) is the IEEE control format of the same 32 bits; `1 + 2 + 8 + 24
= 35` shows the two budgets are alternatives, not halves.

## 2. Class semantics — the complete table

| `c` | name | payload | decoded value | canonical? |
|---|---|---|---|---|
| `00` | RING_HULL | `n = 0` | `±u(r)`, `u ∈ [0,1)` | no (BODY or the uniform grid owns it) |
| `00` | RING_HULL | `1 ≤ n ≤ 127` | `±(n + u(r))` | yes when the hull grid is the nearest candidate |
| `00` | RING_HULL | `n ≥ 128` | impossible: `n` is 7 bits | — |
| `01` | BODY | `E = 0`, `m = 0` | `±0` | **yes** (the only canonical zero) |
| `01` | BODY | `E = 0`, `m ≠ 0` | `±m·2^-147` (subnormal) | yes when nearest |
| `01` | BODY | `1 ≤ E ≤ 254` | `±(2^21 + m)·2^(E-148)` | yes when nearest |
| `01` | BODY | `E = 255`, `m = 0` | **`±INF`** | **yes** (canonical infinity) |
| `01` | BODY | `E = 255`, `m ≠ 0` | `±INF` | no (legal, never emitted) |
| `10` | RING_UNIFORM | any payload | `±(n + r/2^22)` | yes when the uniform grid is nearest |
| `11` | NaN | any payload | NaN | only `0x7FFFFFFF` |

There is **no reserved code**: `decode` is total, every one of the 2^32 words has exactly one
value. "Reserved" here means *reserved for a special value*, not "invalid".

### 2.1 Canonical codes

| value | code | note |
|---|---|---|
| `+0` | `0x20000000` | BODY, `E = 0`, `m = 0` |
| `-0` | `0xA0000000` | sign 1 of the same |
| `+INF` | `0x3FE00000` | BODY, `E = 0xFF`, `m = 0` |
| `-INF` | `0xBFE00000` | sign 1 of the same |
| NaN | `0x7FFFFFFF` | sign 0, class 11, payload all ones |
| smallest positive subnormal | `0x20000001` | `2^-147` |
| largest subnormal | `0x201FFFFF` | `(2^21-1)·2^-147` |
| smallest positive normal | `0x20200000` | `2^-126` |
| largest finite | `0x3FDFFFFF` | `(2^22-1)·2^106` ≈ 3.4028e38 |

Redundant encodings of zero (legal to decode, never emitted): `0x00000000`, `0x80000000`
(hull ring `n = 0`, `r = 0`), `0x40000000`, `0xC0000000` (uniform ring `n = 0`, `r = 0`). Six
codes decode to the two zeros; two are canonical.

## 3. Decode

```
decode(code):
  s = code >> 31;  c = (code >> 29) & 3;  payload = code & 0x1FFFFFFF
  c == 11 -> NaN
  c == 01 -> E = payload >> 21;  m = payload & 0x1FFFFF
            E == 255 -> s ? -INF : +INF
            E == 0   -> s ? -(m·2^-147) : +(m·2^-147)
            else     -> s ? -(2^21+m)·2^(E-148) : +(2^21+m)·2^(E-148)
  c == 00 -> n = payload >> 22;  r = payload & 0x3FFFFF;  value = ±(n + u_hull(r))
  c == 10 -> n = payload >> 22;  r = payload & 0x3FFFFF;  value = ±(n + u_unif(r))
```

Uniform grid: `u_unif(r) = r / 2^22` (step `2^-22`, half-step `2^-23`).

Hull grid (`K = 21`, `m2 = 16`):

```
side = r >> 21;  j = r & (2^21 - 1)
if side: j = (2^21 - 1) - j
g = 31 - (j >> 16);  m = j & (2^16 - 1)
d = 2^-(g+2) · (1 + m/2^16)
u_hull(r) = side ? 1 - d : d
```

`d` is the distance to the nearer integer: the grid is dense near `d → 0` and coarse near
`d → 1/2`, which is what makes near-integer inputs exact (§9).

## 4. Encode

```
encode(x):
  NaN          -> 0x7FFFFFFF
  ±INF         -> 0x3FE00000 | sign
  ±0           -> 0x20000000 | sign
  |x| > max    -> ±INF
  |x| < half of the smallest subnormal -> ±0     (underflow, F-13)
  otherwise:
    candidates = { BODY(x) }                          always
               ∪ { hull ring codes near x }           if 1 <= |x| < 128
               ∪ { uniform ring codes near x }        if 1 <= |x| < 128
    pick the candidate minimising |value - |x|| exactly, ties broken by
      (class rank RING_HULL < BODY < RING_UNIFORM, payload LSB, code)
```

The candidate set is exact: BODY is computed with round-half-to-even (`rne_scaled`), each ring
grid contributes its nearest code and the two neighbours on each side (`±2` codes, which covers
the asymmetric spacing at a binade edge), and every candidate's value is evaluated as an exact
`Fraction`. Nothing is compared through binary64.

### 4.1 Rounding rule

* **BODY**: round to nearest, ties to even (the significand's LSB is even).
* **RING**: round to nearest code, ties to the code with an even payload LSB.
* **Across classes**: on an exact tie the lower class rank wins (hull, then BODY, then uniform).

The rule is nearest-with-even-ties everywhere, which is IEEE's rule; v1.3 broke ties by "lower
code" inside the ring grids, which is biased by half an ulp on exact midpoints.

## 5. Subnormals, overflow, underflow

* Subnormals: `E = 0`, `m ∈ [1, 2^21-1]`, values `m·2^-147`. The smallest positive value is
  `2^-147 = 5.605e-45`, four times binary32's `2^-149`, because the subnormal step follows the
  21-bit BODY significand.
* Underflow (measured): `2^-149`, `2^-148` → `+0` (the latter is the tie between `0` and
  `2^-147` and rounds to the even payload, i.e. zero); `2^-147` → `20000001`;
  `3·2^-148 = 1.5·2^-147` → `20000002` (tie to the even payload).
* Overflow (measured): `(2^22-1)·2^106` is max finite; `max + 0.4·ulp` still rounds to max
  finite; `max + 0.5·ulp` is the tie and rounds to the even significand, which is the reserved
  `E = 0xFF`, i.e. `±INF`; anything larger is `±INF`.
* `±INF` is a value, not an error state: arithmetic that overflows returns `±INF`, which is why
  the canonical infinity has a fixed code.

## 6. Signed zero

`+0` and `-0` are distinct codes and distinct values in the total order (`sort_key(-0) <
sort_key(+0)`), but they compare equal numerically, exactly as in IEEE-754. The encoder emits
`-0` only for a negative input that rounds to zero or for the exact value `-0`.

## 7. Duplicates and canonicality

Two grids and BODY overlap inside the zone, so many values have more than one code. Measured
over all 2^32 codes (`results/v1.4/exhaustive_v14.csv`, both formats, stride 1):

| counter | A21 (N=7) | A21 N=9 |
|---|---|---|
| codes swept | 4,294,967,296 | 4,294,967,296 |
| canonical (encode∘decode is the identity) | 2,893,807,616 | 2,932,801,536 |
| duplicate but value-preserving | 205,783,040 | 202,440,704 |
| **value-losing duplicates** | **0** | **0** |
| redundant zero codes (`n = 0`, `r = 0`) | 16,777,216 | 4,194,304 |
| BODY codes inside the zone | 29,360,128 | 9,437,184 |
| reserved BODY exponent (`E = 0xFF`) | 4,194,304 | 1,048,576 |
| NaN codes | 1,073,741,824 | 1,073,741,824 |
| exact value finer than binary64 (L-3) | 71,303,168 | 71,303,168 |
| uniform-ring codes | 1,073,741,824 | 1,073,741,824 |

The counters sum to exactly 2^32 for both formats, and every duplicate decodes to a value whose
canonical code is of lower class rank. **Distinct finite values: 2,965,110,783** (canonical +
below-binary64, minus the second zero) — 69.3 % of binary32's 4,278,190,080.

## 8. Ordering

* `sort_key(code)` — the **value** order over all 2^32 codes, exact, no binary64:

```
bucket: -INF=0 < negative finite=1 < -0=2 < +0=3 < positive finite=4 < +INF=5 < NaN=6
key   = (bucket, ±mag)      mag = |value| · 2^148   (an exact integer, < 2^276)
```

Every finite value is a multiple of `2^-148`, so the scaling is exact; negatives are keyed by
`-mag` so that the most negative sorts first. Verified: 100,000 canonical codes sort in exact
value order with 0 violations, including 17,498 adjacent pairs that binary64 cannot separate
(`results/v1.4/ordering.csv`).

* `order_key(code)` — the order **inside one class** only. It is the IEEE-style
  sign-magnitude transform; it is *not* a value order across classes, because BODY owns two
  disjoint ranges (`[0,1)` and `[2^127, ∞)`). Sorting a v1.3 or v1.4 code stream by `order_key`
  produces 2 inversions for A21 and 4 for the hybrids (`results/v1.4/ordering.csv`,
  `order_key_inversions`). Use `sort_key` for value order.

## 9. Error bounds

| regime | bound | proof |
|---|---|---|
| BODY, `1 ≤ E ≤ 254` | `|err| ≤ 2^-22·|x|` | 21-bit significand, half-ulp |
| BODY subnormal | `|err| ≤ 2^-148` | half of the `2^-147` step |
| uniform ring | `|err| ≤ 2^-23` | step `2^-22`, half-step |
| hull ring, `d ≥ gap_step` | `|err| ≤ d·2^-17`, `d = ` distance to the nearer integer | per gap binade `g = 0..31`: `half-spacing / d = 2^-17` |
| hull ring, `d < gap_step` | `|err| ≤ gap_step/2` | **hole**: `r = 0` is reserved for the exact zero offset, so the finest binade starts at `gap_step = 2^-33·(1 + 2^-16)` and not at `2^-33`; below it the exact integer comes from BODY (F-A22) |
| **hybrid, in zone** | `|err| ≤ 2^-23` | `min(2^-23, max(d·2^-17, gap_step/2))` with `gap_step = 2^-(2^hull_s+1)·(1 + 2^-(F-1-hull_s))` |
| hybrid, outside | `|err| ≤ 2^-22·|x|` | BODY only |

The hull row is **piecewise, not a single law**: `d·2^-17` vanishes with `d`, but only down to
`gap_step`. Below `gap_step` the hull grid has a hole of width `gap_step` between the exact
integer and the first reachable offset, and the encoder falls back to BODY, so the error is
bounded by `gap_step/2` and **does not shrink further**. For A21 that is `2^-34·(1+2^-16)`
≈ 5.82e-11, and it is attained at `d = gap_step/2` (`tests/test_boundaries.py::
test_ring_bound_is_tight_at_the_gap_step`). The bound as a single expression is
`max(d·2^-17, gap_step/2)`.

Consequences, measured (`results/v1.4/accuracy_by_binade.csv`): inside the zone the relative
error is `2^-23` at `[1,2)` — **4× worse than binary32** — and improves to `2^-25`/`2^-27` at
`[8,32)`/`[32,128)`; outside the zone it is `2^-22` relative, i.e. 4× worse than binary32
everywhere. The format buys near-integer exactness and in-zone absolute precision, not uniform
relative precision.

## 10. Conformance

```bash
python3 -m pytest tests/test_v14_format.py tests/test_v14_sortkey.py tests/test_v14_parity.py -q
make -C csrc build/selftest_v14 && python3 csrc/gen_vectors_v14.py | csrc/build/selftest_v14
csrc/build/exhaustive --format a21h14 --shard 0 4 --stride 1     # and shards 1..3
```

The mandatory list (all classes, all reserved exponents, ±INF, NaN, ±0, normals, subnormals,
overflow, underflow, ring boundaries, BODY/RING transitions, rounding boundaries, round-trip,
canonicality) is covered case by case in `tests/test_v14_format.py`.

### 10.1 Special-value codes are a function of the payload split

The special codes are **not** universal constants. They follow from `E` and `M`:

| quantity | definition | `a21h14` (E=8, M=21) | `a21h14_n9` (E=10, M=19) |
|---|---|---|---|
| `+INF` | `BODY<<29 \| (e_max << M)` | `0x3FE00000` | `0x3FF80000` |
| `-INF` | `SIGN \| +INF` | `0xBFE00000` | `0xBFF80000` |
| `NaN` | `0x7FFFFFFF` (sign bit free) | `0x7FFFFFFF` | `0x7FFFFFFF` |
| `+0` / `-0` | `BODY<<29`, sign optional | `0x20000000` / `0xA0000000` | same |

`e_max = 2^E - 1`. Writing `0x3FE00000` into an `a21h14_n9` word does **not** produce
infinity: it decodes to `1.6759759912428246e+126`, a finite value (audit F-A22c). Any
implementation, in any language, must compute the code from the split it is encoding.

`correctly_rounded` (§10 of `SPECIFICATION.md`) therefore takes its special codes from the
format object, never from a literal (audit F-A22b). Formats with no infinity (`Q16.16`,
posit32) are outside the operator contract and must raise rather than return a finite code.

**Ordering (F-A23).** `sort_key(code, fmt=A21H14)` scales the exact magnitude by
`2**fmt.k_scale`, where `k_scale = bias + M` — 148 for `a21h14`, 530 for `a21h14_n9`. The
module constant `K_SCALE = 148` is the default split's value only; using it for another split
made every `a21h14_n9` subnormal raise and made the default-split key silently wrong.
The key is only meaningful for codes of the format that owns them: the same 32-bit word has
different values under different splits, so `fmt` must be passed explicitly for any split
other than `a21h14`. The C `bf_cmp_v14` still carries `V14_K_SCALE 148` and five 64-bit
limbs (320 bits); an `a21h14_n9` key needs 658 bits, so the C comparator remains
default-split-only (F-A23b).

## 11. What v1.4 does *not* claim

* Not a new precision: the significand is still 21 bits, so `2^-22` relative outside the zone.
* Not faster: measured 48× binary32 on encode, 9× on decode, ~72× on add/mul (native C, §7 of
  `FORMATS.md`) — the same as v1.3, because only two codes changed.
* Not a wider range: `[2^-147, 3.4e38]`, identical to v1.3.
* Not the best format for relative error: binary32 wins everywhere outside the zone and at the
  bottom of it; posit32 wins on relative error in `[-1,1]` at the cost of range.
