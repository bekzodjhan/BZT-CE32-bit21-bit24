# Review of the existing BZT work — findings

Scope: every BZT artefact in `bekzodjhan/Bekzodjon-Teoriyasi` (checked out as the parent
directory of this package) plus the handoff document `BZT-CE32_tadqiqot_handoff.docx`.
Nothing was deleted. The two files this review leans on most are copied verbatim into
`archive/` with their provenance.

## 1. What was read

| path | what it is | state |
|---|---|---|
| `v2-yadro-halqa/bzt3/ring.py` | the "nucleus–ring" codec in its most complete form (integer nucleus + decimal ring depth + ring mantissa) | readable, 137 tests green |
| `v2-yadro-halqa/bzt2/`, `v2-yadro-halqa/tests/` | earlier V2 form and its tests | green (8) |
| `codecs/bzt30.py`, `codecs/bztl.py`, `codecs/__init__.py` | V3-era codecs with the 0.9 ring trigger | green (14) |
| `bench/formats.py` | float32 / posit8/16/32 reference codecs used for the repo's own benchmarks | green (15) |
| `bztx/` (audit.py, mathcheck.py, countertests.py, rate_distortion.py, …) | the repository's own audit suite | green (42) |
| `impl/` (bcodec.py, bpack.c, compare.py, …) | C-assisted BZT implementation | green (58) |
| `BZT-CE32_tadqiqot_handoff.docx` | the research handoff: V2/V3 history, the 0.900001 → 0.9 defect, §5.6 cancellation table, the A21/A22/A23 idea | claims partially reproducible, see §4 |

Total prior-art tests re-run before touching anything: **137 passed**
(15 + 8 + 14 + 42 + 58), 0 failed. The old code is therefore not broken; it is *unproven*
where it matters.

## 2. Defects found (each has an executable test in `tests/test_prior_art_bugs.py`)

### F-01 — `bench/formats.py::posit_encode` destroys the sign of negative posits
> **Status 2026-12-28: fixed upstream.** The current `bekzodjhan/Bekzodjon-Teoriyasi` main
> negates the input before encoding, so the sign survives. The same encoder still saturates
> every *underflow* to `maxpos` (our finding F-A10), so `bzt_ce32/posit.py` remains the
> comparison baseline. The text below is the state at the time of this audit.
`encode` builds the word as `sign | regime | …` and then shifts left by `nbits`, pushing the
sign bit out of the 32-bit word: `posit_encode(-1.0)` returns a value `>= 2^32` and
`posit_decode` of it returns `+1.0`. Every negative posit measurement produced with that
function is wrong. Also unshifted: `posit_encode(1.0, 32, 2) == 0x40000000`, so positive
values are correct and the repo's positive-value benchmarks stand.
**Fixed in this work** by writing an independent posit32 decoder (`bzt_ce32/posit.py`) and
validating it against the published posit8/posit16 tables
(`tests/test_posit_vectors.py`), not against the broken function.

### F-02 — the handoff document's `-1e-7` bound violation does not reproduce
The document (§5.6) reports `error 1.0e-16 > bound 5.0e-17` for `-0.0000001`. Against the
archived `v2-yadro-halqa/bzt3/ring.py` the value encodes as `(-1, RING, k=6, m=1e6)` and
decodes to `-1e-7` with an error of `4.5e-24` — inside the bound. The numbers in the
document came from a local V3 file that is **not** in the repository, so they cannot be
verified and must not be quoted as measurements.

### F-03 — `ring.bits()` ignores both the ring and the nucleus, so the "ring bits shrink" test is vacuous
`tests/test_bzt3.py::test_ring_bits_shrink` asserts that deeper ring codes report fewer bits.
`bits()` counts 1 + 4 + ring-mantissa bits and never looks at the ring index or the nucleus,
so the assertion holds for *every* input. It proves nothing. It also ignores the nucleus
width: `encode(2^40 + 0.999)` reports 49 bits while the nucleus alone needs 41.

### F-04 — the ring bound is unreachable when the nucleus is large
`max_abs_error` promises `0.5 * 10^-(p+k+1)`, which for `n = 1e9, k = 6` is `5e-14`; the
decoder materialises a binary64 whose ulp at `1e9` is `1.19e-7`. A binary64 input cannot
even carry a residual that small (`101 - 1e-15 == 101.0`). This is the same defect the
repository's own `bztx/mathcheck.py` reports as M4/M5 — it was known, and it is the reason
the new design stores the residual in its **own field** instead of recomputing `1 - f`.

### F-05 — the documented V2 layout cannot store `1.0000001`
The document's V2 (`1 sign + 16 nucleus + 5 ring + 10 mantissa`) spends 10 bits on the
decimal fraction, so the fraction grid is ~1e-3: `1.0` and `1.0000001` produce the same
code. Reconstructed from §7 of the document (the file itself is not in the repo) and
asserted in `tests/test_prior_art_bugs.py`.

### F-06 — the three V3 variants described in the document do not exist in the repository
`V3a 1|3|6|12|10`, `V3 1|4|6|11|10`, `V3b 1|5|6|10|10` appear only in the document. The
repository's `codecs/` has the 0.9-trigger decimal codec, which is a different design.

## 3. What the old designs got right (kept in the new specification)

1. **The nucleus matters.** Storing the integer part and a residual gives an absolute error
   that does not grow with magnitude. This is the one idea worth keeping, and §4.4 of
   `SPECIFICATION.md` proves why an alternative (residual only) cannot work.
2. **A graph of error against the gap** rather than a single number — the new
   `results/near_integer_by_gap.csv` is the same question answered with exact arithmetic.
3. **An honest audit culture**: `bztx/audit.py` and `mathcheck.py` already check error
   bounds against measured values, and they already found F-04. The new package keeps that
   discipline (every bound in `SPECIFICATION.md` has a test).

## 4. Reproducibility audit of the handoff document

| document claim | reproducible here? | measured |
|---|---|---|
| `-1e-7` breaks its bound (1.0e-16 > 5.0e-17) | **no** | 4.5e-24, inside the bound (F-02) |
| `0.900001` encodes identically to `0.9` | **no code to run** (V3 file absent) | layout argument only (F-06) |
| `123.456` loses 12 decimal digits | **partially** | the 10-bit ring mantissa does quantise the fraction to ~1e-3 (F-05) |
| "ring bits shrink for deeper rings" | **vacuous** | `bits()` ignores the ring (F-03) |
| the integer part is preserved without cost | **no** | the 16-bit nucleus caps at 65535, and at `1e9` the residual is unreachable (F-04, F-05) |
| V2/V3 exist as described | **no** | only V2 (`bzt2/`) and the 0.9 codec are in the repo (F-06) |

Consequence for this project: **none of the document's accuracy numbers were reused.** All
numbers in `results/` were produced by the scripts in `benchmarks/` on this machine, with
exact rational arithmetic as the reference (`docs/design-decisions.md` D-1).

## 5. Things deliberately *not* done

* No old file was edited or deleted. The old suites still pass (137 tests).
* No claim is made that the old code is "wrong" as a whole: it is unproven in the places
  listed above, and F-01 is a plain coding bug in a benchmark helper, not in the codec.
* No attempt was made to reverse-engineer the missing V3 file from the document's tables;
  that would have produced a straw man to compare against.

---

## Second iteration (0.2.0) — defects found while building the fast path

### F-07 — the reference encoder compared rounded differences, so ties were resolved wrongly

`bzt.c` used `fabs(a - v)` on doubles to choose between the BODY and ring candidates. Two
candidates can decode to the *same* double while having different exact errors, so the
comparison became a coin flip decided by parity. Reproductions (all four now agree with the
exact `Fraction` reference):

```
x = 74.000000000098709   old: 0x12800002   exact: 0x12800001   (r = 1 has the smaller error)
x = 105.00000000014143   old: 0x1A4036FE   exact: 0x1A403700   (the value is exactly representable!)
x = 61.000000000159737   old: 0x0F405F43   exact: 0x0F405F44
```

Scale: 4,760 of 1.6e6 random in-zone values were affected. Fixed by comparing exact dyadic
residues with 128-bit integer arithmetic (`err_cmp` in `csrc/bzt.c`, residue arithmetic in
`csrc/bzt_fast.c`), and `results/exhaustive.csv` was regenerated: **0 non-canonical codes**
over all 4 x 2^32 codes, where the old build reported 4,760-class errors on sampled codes.

### F-08 — underflow returned `BODY|0` instead of the canonical zero

For an underflowing value (`|x|` below the smallest subnormal of A22/A23) `af_encode`
returned `(BODY << 29) | 0 = 0x20000000`, which decodes to `+0` but is *not* the canonical
zero code and breaks `encode(decode(c)) == c`. Fixed: underflow returns `0x00000000`
(`0x80000000` for negative). Found by the C fast-path self-test, which compares two
independent implementations over 1.6e6 values.

### F-09 — the "BZT is faster" hypothesis does not survive a fair measurement

The first iteration compared a Python `Decimal` prototype against a C float32 cast and
reported "34x slower". A fair comparison (same process, same compiler, same arrays, warmed
up, median of 7 repetitions, `results/speed_fair.csv`) says:

* encode: float32 0.89 ns, posit32 6.93 ns, A21-fix 8.34 ns, A21H 42.2 ns;
* decode: float32 0.89 ns, posit32 3.60 ns, A21-fix 3.67 ns, A21H 8.60 ns;
* exact dot: **A21 `acc46` 3.57 ns and exactly 0 error**, posit32 5.96 ns (5.4e-14),
  Kulisch on float32 28.1 ns (exact), float32 sequential 0.89 ns (6.9e-6).

So the format loses on scalar encode/decode and wins only on exact accumulation. That is the
claim the repository now makes, and it is the one the CSVs support.

### F-10 — BZT is measurably the wrong format for machine learning

`benchmarks/ml_workloads.py` (results in `results/ml.csv`) runs the same data through every
format. On ordinary tensor data A21H is worse than both float32 and posit32:

| workload | float32 | posit32 es=2 | A21H | A21 |
|---|---|---|---|---|
| dot (n=4096, N(0,1) x N(0,1)) | 3.4e-7 | 7.9e-9 | 7.8e-8 | 2.1e-8 |
| matmul 64x64 | 9.4e-5 | 5.8e-6 | 1.3e-4 | 1.3e-4 |
| softmax 64x512 | 1.3e-6 | 7.0e-8 | 2.2e-7 | 3.4e-6 |
| MLP forward | 3.9e-4 | 3.1e-5 | 1.2e-3 | 3.6e-3 |
| gradient accumulation | 6.9e-8 | 3.6e-9 | 4.0e-8 | 4.0e-8 |
| dot of prices x quantities | 7.3e-7 | 5.9e-10 | 1.4e-7 | 9.8e-8 |

The mechanism is structural, not a bug: ML activations and weights sit in `[-1,1]`, which is
BODY, where A21H has 21 significand bits against binary32's 23 and posit32's 28 or so. The
ring never fires because tensor values are not near integers. Where BZT does win is the
price-shaped dot product: the price operand is represented to 2e-10 relative, and `acc46` makes
the accumulation exact. Conclusion recorded in the README: a market-data format.

### F-11 — a vectorised decoder reaches 1.7x of a hardware cast, but only on homogeneous data

`csrc/bench3_avx2.c` decodes 8 codes at a time; a block whose codes are all RING (market data
in the zone) takes an integer-only path (`n + r * 2^-22`), anything else falls back to the
scalar decoder, and the whole kernel is verified bit-for-bit against the scalar path over 2^21
codes of each kind. Measured in one binary, both paths compiled `-mavx2`:

| kernel | ns/value |
|---|---|
| scalar A21-fix, ring data | 5.55 |
| AVX2 A21-fix, ring data | **0.50** (11x) |
| float32 widening, auto-vectorised | 0.31 |
| AVX2 A21-fix, random codes of all classes | 10.2 (no gain over 9.6 scalar) |

So the honest speed claim is narrow: with SIMD and homogeneous in-zone data a software decoder
is within 1.7x of the hardware cast, and it degrades to parity when classes are mixed.

### F-12 — the "0 non-canonical" claim was stride-limited, and the true number is 2 *redundant* zeros

The exhaustive verifier used to sample canonicality every 61st code (`--stride 61`) for speed,
which skipped exactly the two codes where encode(decode(c)) != c. Running with `--stride 1`
over all 2^32 codes of every format finds them:

```
a21: non-canonical code 20000000 (value 0 -> 00000000)
a21: non-canonical code a0000000 (value -0 -> 80000000)
```

They are `BODY` with `scale = 0` and `significand = 0`, i.e. the subnormal encoding of zero,
which is unavoidable once zero has no class of its own. The encoder emits the canonical zero,
so the code space has 2 redundant codes per 2^32 (one per sign). Resolution: the verifier now
counts them in a separate `redundant_zero` column and asserts it is exactly 2, the claim is
restated as "0 canonicality defects, 2 redundant zeros", and the limitation is written down as
SPEC §9 L-5. The lesson is recorded because it is general: a sampled verifier must say which
codes it skipped, or it will certify the two it never looked at.

Running every code also exposed a second verifier defect, in A23: 56 codes were reported
non-canonical, e.g.

```
a23: non-canonical code 0403ffff (value 4.0000000002328306 -> 04040000)
```

In exact arithmetic those codes *are* canonical (`A23.encode_frac(A23.decode_frac(0x0403FFFF))
== 0x0403FFFF`, pinned by `test_a23_deep_ring_codes_are_canonical_in_exact_arithmetic`). Their
exact values need 54 bits, so the `double` the verifier decoded to is a *different* real number
than the code's value — a below-double-resolution case (L-3). The verifier's heuristic
(`gap < 2^(e-34)`) only covered the A21/A22 geometry; it is now an exact bit-span test
(`highest bit of the nucleus` to `lowest bit of u` must fit in 53 bits), and all four formats
report `noncanonical = 0, redundant_zero = 2` over every one of the 2^32 codes.

---

# v1 pass (1.3.0) — the approved configuration, and four defects it exposed

The v1 brief fixed the configuration (A21H with N=7 as the format, N=9 as a measured
alternative, P24 demoted to the binary32 oracle) and asked for the special-value, accuracy,
speed, memory and monotonicity evidence to be regenerated as one self-contained set in
`results/ce32_v1/`. Writing that evidence found four defects, three of them in code that the
1.1/1.2 passes had already declared verified.

### F-13 — the Python hybrid encoder returned +inf for every input that underflows

```python
A21H.encode_frac(Fraction(1, 2**148))   # 1.1.0/1.2.0: 0x40000000 (+inf)
                                        # 1.3.0:       0x00000000 (+0)
```

`HybridFormat.encode_frac` built its candidate list and, when the list came back empty,
answered `sign | CANON_INF`. The list is empty in exactly one case: BODY rounded the input to
zero (underflow), because `_candidates` deliberately drops a BODY candidate whose value is 0.
So every input below 2^-148 became infinity — a silent, catastrophic direction error, and one
that also made the Python reference disagree with the C fast path (which was right). Fixed by
asking `_body` directly: `None` means overflow, an empty candidate list means underflow.
Pinned by `test_underflow_goes_to_signed_zero_not_infinity`.

Why the 1.2.0 sweep missed it: the vector generator (`csrc/gen_vectors.py`) only emitted
values in `[-200, 200]` and never emitted a single vector for `a21h` at all — the hybrid
encoder had never been compared against Python over a vector file. Both gaps are closed:
`csrc/gen_vectors_v1.py` covers 2^-160 to 2^308, both configurations, and every class.

### F-14 — the hybrid `decode_f64` dropped the sign of zero

`Fraction` has no signed zero, so `float(decode_frac(0x80000000))` is `+0.0`. `AdaptiveFormat`
already restored the sign from the code; `HybridFormat.decode_f64` did not, so `-0` decoded as
`+0` on the float-facing API. Fixed the same way. Pinned by
`test_signed_zero_is_preserved_end_to_end`.

### F-15 — the A21H distinct-value count in the 1.2.0 notes was 2.7x too high

The notes claimed 8,296,333,050 finite values (4,148,166,525 per sign). The exhaustive sweep
in `results/ce32_v1/exhaustive_v1.csv` gives **2,965,110,783** (1,482,555,391 per sign) —
i.e. A21H holds about **69 % of binary32's 4,278,190,080 distinct finite values**, not 97 %.
The sweep's accounting closes exactly over all 2^32 codes: 2,893,807,614 canonical +
205,783,040 duplicate (uniform ring values the hull grid also reaches) + 29,360,128 BODY codes
in the zone + 16,777,214 ring n=0 + 71,303,168 below binary64 + 4,194,304 reserved BODY +
1,073,741,824 NaN + 2 zeros + 2 infinities = 4,294,967,296.
The old figure came from an analytic count that charged the ring payload space twice (the two
ring classes share values wherever the hull grid lands on the uniform grid) and never checked
the sum against an enumeration. The enumeration is the truth; the analytic estimate is gone.
This changes the story in one direction only, and it is the unflattering one: A21H buys its
near-integer precision with 31 % of the value set, and the v1 report states it in those terms.

### F-16 — the C hybrid encoder replaced exact hull codes with a neighbour

```c
if (maybe_h) {
    double e2 = fe;                          /* BUG: the *uniform* grid's error */
    uint32_t r2 = ring_refine(&hull, a, rh, &e2);
    if (e2 < fe) { rh = r2; he = e2; }
}
```

`ring_refine` improves a candidate over its neighbourhood and is seeded with the error to beat.
Seeding it with the *uniform* candidate's error (instead of the hull candidate's own error)
meant that whenever the hull code was exact (`err = 0`) but flagged "maybe" (the residual sits
on a binade edge, `m == 0` or `m == 2^m2 - 1`), a strictly worse neighbour could win:

```
x = 16 + 2^-32   Python: 0x04010000 (err 0)      C, 1.2.0: 0x0400ffff (err 3.5e-15)
```

It is a one-word fix, but it had been shipping since 1.1.0 because no test ever fed the
encoder an *exact grid point*. The exhaustive sweep found it (1,371 non-canonical codes in the
first shard), and `csrc/gen_vectors_v1.py` now emits 263,886 vectors of which ~260,000 are
exact grid points; the pre-fix binary fails 1,371 of them, the fixed one fails none. All
earlier C-path accuracy numbers (ML workloads, AVX2 kernel) are therefore slightly
*pessimistic*, never optimistic: the bug only ever chose a worse code.

### L-6 — the v1 speed harness must call its kernels directly

Measuring through a function pointer per value adds ~2.6 ns to every row and flattens the
differences that matter (it made a hardware float32 encode look like 3.5 ns instead of 0.9 ns).
`csrc/bench_v1.c` expands one kernel set per format with an X-macro so the compiler can inline
the encoder; the report's ratios are taken from that build.
