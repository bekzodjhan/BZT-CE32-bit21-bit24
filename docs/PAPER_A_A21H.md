# Paper A — A21H: an adaptive 32-bit representation with a declared validity zone

**Status:** draft for internal review, v1.0, 2027-01-01.
**Scope:** the format family in `BZT-CE32-bit21-bit24` only. Paper B (compression) and Paper C
(QDI) are separate.
**Evidence labels** (per the audit master plan): `PROVED`, `TESTED`, `MEASURED`, `REPORTED`,
`HYPOTHESIS`, `UNKNOWN`, `FAILED`. Every claim below carries one.

---

## Abstract

A21H is a 32-bit word that spends its bits on **absolute** precision inside a bounded integer
zone and degrades in a declared, measurable way outside it, rather than on relative precision
everywhere. This paper states the format, the encoder/decoder correctness results, the error
map, the arithmetic, the exact accumulator, and a workload evaluation — and then states what
the evidence does **not** support. The novelty claim is deliberately narrow: not superior
accuracy, but a narrower exact accumulator (128 bits against 554–584 for a Kulisch binary32
accumulator) over a declared range. `MEASURED`.

---

## 1. What this paper claims, and what it does not

**Claims (`MEASURED` unless stated):**

1. The v1.4 code space is total and injective: over all 2³² codes, every code decodes to one
   value, and `0` value-losing duplicates and `0` unexplained non-canonical codes were found.
2. `sort_key` yields the exact total order over all 2³² codes without binary64.
3. A21H reaches 1.56e-07 relative error on a 64-term dot product under exact accumulation,
   where sequential binary32 accumulation of the same operands gives 1.16e-06.
4. The exact accumulator is 128 bits, against 554 bits (minimum) to 584 bits (with capacity
   bits) for a Kulisch binary32 accumulator and 512 bits for a posit32 quire, over a declared
   validity range.

**Claims this paper explicitly does not make:**

* **It does not claim superior accuracy.** Correct rounding of a reduction is a property of
  *exact accumulation*, not of this format. Posit32 has had it since 2017 as the quire, and
  with ~28 significand bits posit32 is the more accurate of the two (7.02e-09 against
  1.56e-07). `MEASURED`. Any framing of A21H as "more accurate because it can accumulate
  exactly" is **`FAILED`** and was withdrawn during the 2027-01-01 audit (finding F-A31).
* **It does not claim a fundamental theory.** The contribution is a format design and an
  engineering trade-off. Where a statement is engineering, it is labelled engineering.
* **It does not claim production readiness.** Nothing here has been in silicon, and no claim
  rests on hardware timing.

---

## 2. The format

A word is 32 bits: 1 sign, 2 class, 29 payload. `MEASURED` (encoder/decoder round-trip,
`tests/test_v14_parity.py`).

| field | A21H (v1.4) | A21H-N9 (v1.4) |
|---|---|---|
| class bits | 2 | 2 |
| nucleus bits `N` | 7 | 9 |
| fraction bits `F` | 22 | 20 |
| significand bits `M` | 21 | 19 |
| exponent bits `E` | 8 | 10 |
| bias | 127 | 511 |
| zone | `[1, 128)` | `[1, 512)` |

Class selects the interpretation, and in v1.4 the class is a pure statement about the bits:

* `00` **hull** — a gap-relative grid: fine near small magnitudes, coarser as magnitude grows.
* `01` **body** — a floating significand with exponent field `ef`; `ef = emax` is reserved for
  infinity.
* `10` **ring** — a uniform fixed-point grid across the zone.
* `11` **NaN**.

v1.3 overloaded class `10` (uniform ring for every payload *except* zero, which was ±INF).
v1.4 moves infinity into the body's reserved exponent, so `decode` is total and class carries
no exceptions. `MEASURED`.

**Why two grids.** The design hypothesis is that scientific telemetry frequently has a
*declared* range — a sensor reading in `[0, 100)`, an index in `[0, 4096)` — where absolute
precision is what matters and relative precision is wasted bits. `HYPOTHESIS`. §7 reports what
was measured on the workloads actually available; it is not a general validation.

---

## 3. Encoder/decoder correctness

**Exhaustive, both formats, stride 1, all 2³² codes** (`benchmarks/exhaustive.py`,
`results/v1.4/exhaustive_v14.csv`):

| quantity | A21H | A21H-N9 |
|---|---|---|
| value-losing duplicates | 0 | 0 |
| unexplained non-canonical codes | 0 | 0 |
| codes decoding to NaN | as designed | as designed |

`MEASURED`. This is a finite exhaustive check, not a proof: it establishes the property for
every code of these two formats and says nothing about any other parameterisation.

**Ordering.** `sort_key` returns `(bucket, value)` where `value` is the exact magnitude scaled
by `2^(bias+M)`, as a Python integer. It is exact and needs no binary64. `MEASURED`
(20 000 random pairs per format against exact rational comparison, `mismatches=0`).

A defect found during the audit is worth recording because it is characteristic: the C
comparator carried `K_SCALE = 148`, which is `bias+M` for A21H only; for A21H-N9 it must be
530, and the magnitude limb count was sized from a bound (`128 + k_scale`) that is not the
real bound (`M + emax` = 1042 bits). The comparator was correct for exactly one format, by
coincidence, and the only test ran that one format. **`FAILED`**, fixed, and the test is now
parametrised over both.

---

## 4. Error map

Inside the zone the ring grid gives uniform absolute error of half a grid step. Outside it the
body takes over with relative error. The two regimes meet at the zone boundary.

**Theorem (hull bound, corrected).** For the hull grid with step `gap_step` and separation `d`,
the reconstruction error is bounded by `max(gap_step/2, d·2^-M)` — *piecewise*, not by
`d·2^-M` alone. The single-expression form stated in earlier drafts is false for `d < gap_step`,
where the grid floor dominates. `PROVED` for the piecewise form; the original form was
**`FAILED`** (audit F-A22).

This is the shape of the honest result: a bound that is *piecewise*, with the crossover
explicit, rather than one clean formula that is wrong in a corner.

---

## 5. Arithmetic and the exact accumulator

Scalar operations are correctly rounded: compute the exact real result from the exact operands,
then round once. `PROVED` for the stated domain (the implementation is a rational computation
followed by one rounding; `tests/test_arithmetic.py`).

Zero carries a sign, per IEEE 754 §6.3: `sa and sb` for add/sub, `sa xor sb` for mul/div.
`TESTED`. Before the audit every zero came back `+0` (finding F-A24).

**The accumulator.** Three implementations, three widths:

| implementation | width | exact while |
|---|---|---|
| Python `ExactAccum` | unbounded `int` | always |
| C `acc46` | **128 bits** (`__int128`) | `\|v\| < 2⁴⁰` and `\|sum\| < 2¹²⁷` units at `2⁻⁴⁶` |
| proposed binned design | 4096 × 64 bits | `\|count\| < 2⁴⁰` |

`MEASURED`. The 128-bit C path is exact only over its declared range, and that range is
**enforced**: values outside it return NaN with an overflow flag, rather than a wrapped
result. Before the audit the flag was declared, tested on read, and **never assigned** — so
`1e13 × 1e13` returned `1.20893e+24` instead of `1e26` with `overflow == 0`. **`FAILED`**
(audit F-A32), fixed.

The declared range is not incidental. It is the price of the narrow width, and stating it is
what makes the width claim checkable.

---

## 6. Prior art and the narrow novelty claim

### 6.1 Adaptive precision is not novel

Tapered floating point was proposed by Morris in 1971 and refined by Iri and Matsui (1981) and
Hamada (1983, 1987); it is the direct ancestor of Unum and of posits. `REPORTED`
(Morris, *Tapered Floating Point: A New Floating-Point Representation*, IEEE Trans. Computers
C-20(12):1578–1579, 1971, doi:10.1109/T-C.1971.223174).

**A21H is not a tapered format, and the difference matters.** A tapered format varies the
*relative* precision by binade: more fraction bits near 1, fewer at the extremes. A21H keeps
one fixed significand and instead varies the *interpretation of the payload* by class, giving
**absolute** precision inside a declared zone. The two ideas point in different directions and
should not be conflated.

### 6.2 Exact accumulation is not novel either

| system | mechanism | width | reference |
|---|---|---|---|
| IEEE 754-2019 augmented arithmetic | exact sum/product, then one rounding | implementation-defined | IEEE 754-2019 §9.5 `REPORTED` |
| Kulisch super-accumulator, binary32 | complete fixed-point register | **554 bits** minimum, **584 bits** with 30 capacity bits | Kulisch (1997); Uguen et al. (2017) Table 1; Universal `quire_traits` `REPORTED` |
| posit32 quire | exact dot-product accumulator | **512 bits** = `16n` | Posit Standard (2022) §3.1 and Table 1 `REPORTED` |
| A21H, this work | integer window at `2⁻⁴⁶` | **128 bits** | `csrc/bzt_fast.h` `MEASURED` |

Two corrections to the first draft of this paper, both found by actually reading the sources:

* It gave the quire as `nbits²/2`. That is the **draft** standard's formula. The published
  Posit Standard (2022) §3.1 says *"There is a quire format of precision 16n"*, and Table 1
  gives 128/256/512 bits for posit8/16/32. The two formulas agree only at `n = 32`, which is
  why the error was invisible in the one number this project uses.
* It gave the Kulisch width as 584 bits without qualification. 584 includes 30 capacity bits;
  the minimum exact width for binary32 is **554 bits** (Uguen et al. 2017, Table 1). Both
  figures are correct; quoting one without the other is not.

So the ratio is **4.3×** against the 554-bit minimum and **4.6×** against the 584-bit
implementation figure. Both are stated here rather than the more flattering one alone.

### 6.3 What is left

Exact accumulation: prior art, `PROVED`. Correctly rounded reductions: prior art. Adaptive
precision: prior art (1971). Total-order keys over a float encoding: prior art in
radix-sortable encodings.

The narrow claim that survives all of the above is stated in §6.4.

### 6.4 Novelty claim

> A 32-bit word whose bit budget is split between a bounded-integer nucleus and a
> gap-relative ring, giving absolute precision inside a declared zone and explicit,
> measurable degradation outside it, together with an exact accumulator of 128 bits —
> **4.3–4.6× narrower than a Kulisch accumulator** for the same 32-bit storage — over a
> validity range that is declared and enforced rather than assumed.

**Prior-art search status.** A literature search was run for this revision and the sources in
§6.1–6.2 were read directly. `REPORTED`. It covered tapered formats, posits and the quire,
Kulisch accumulators, and adaptive-precision proposals. It did **not** cover patent databases,
and it was not exhaustive — no claim of a complete search is made.

What that search establishes: **the components are all prior art, and the combination is the
only candidate contribution.** Whether the combination is novel is a question for a patent
search and for reviewers, not for this paper.

---

## 7. Workload evaluation

**Dot products.** `n = 64`, 200 trials, relative error against the exact real sum
(`benchmarks/exact_accum_parity.py`, `results/exact_accum_parity.txt`):

| format | significand | naive | exact accumulation |
|---|---|---|---|
| A21H | 21 | 1.155e-06 | **1.562e-07** |
| P24 (binary32) | 24 | 7.851e-06 | 5.139e-08 |
| posit32 (ES=2) | ~28 | 5.246e-07 | **7.017e-09** |
| Q16.16 | fixed | 8.039e-05 | 1.196e-05 |

`MEASURED`.

**Reading this table honestly.** Every format is correctly rounded in exact mode, and the error
does not grow with `n` — that is what exact accumulation buys, and it is available to any
format. The spread across the exact column is **not** accumulation quality; it is the formats'
own significand widths. Under equal accumulation the wider significand wins, and posit32 is
wider. A21H's advantage, if any, is the *cost* of the accumulator, not the accuracy.

**Memory.** All formats are 32 bits, so storage is identical. The accumulator differs: 16 bytes
(A21H) against 73 bytes (Kulisch) and 64 bytes (quire). `MEASURED` (widths ÷ 8).

**Speed.** `UNKNOWN`. No timing claim is made. The C path exists and is tested for
correctness; it has not been benchmarked against hardware FMA or against a quire
implementation, and any speed number would be a property of this container rather than of the
design.

---

## 8. Limitations

This section is the point of the paper as much as the results are.

1. **The accuracy claim was wrong and is withdrawn.** See §1. `FAILED`.
2. **The original hull bound was wrong in a corner.** See §4. `FAILED`.
3. **The accumulator's validity range was undocumented and unenforced.** See §5. `FAILED`.
4. **Prior-art search is partial.** Literature was searched and read (§6); patent databases
   were not. The components are prior art; the combination is unassessed. `HYPOTHESIS`.
5. **No hardware.** No timing, no area, no power. `UNKNOWN`.
6. **Workload coverage is thin.** One dot-product shape; no full application. `UNKNOWN` for
   generalisation.
7. **The exhaustive sweep proves the property for two parameterisations**, not for the family.
8. **The specification itself was wrong.** §10.2 described the C accumulator as 384 bits when
   it is 128. A document that misdescribes its own implementation is the most expensive kind
   of error, because it is what everyone else trusts. `FAILED`, fixed (F-A33).

Eight of the fifteen defects found in the 2027-01-01 audit were the same shape: *a constant
correct for one format, applied to all of them, behind a guard that could not fail.* That is
not carelessness; it is the structural hazard of generalising a format family, and it is the
main engineering lesson of this work.

---

## 9. Reproducibility

```bash
npm-less Python package; requires Python 3.11+ (numpy optional since F-A14)
python3 -m pytest tests -q                     # 507 passed
make -C csrc && ./csrc/build/selftest_fast     # C/Python parity
python3 benchmarks/exhaustive.py --format a21h14   # full 2^32 sweep
python3 benchmarks/exact_accum_parity.py       # §7 table
```

Every number in this paper is regenerated by one of those commands. `MEASURED`.

---

## 10. Conclusion

A21H is a defensible engineering design with a narrow, checkable claim: a declared-zone format
with a 128-bit exact accumulator, 4.3–4.6× narrower than a Kulisch accumulator for the same
storage, over a range that is now declared and enforced. It is not a more accurate format, it
is not a theory, and its novelty has not yet been established against the literature.

The audit that produced this paper found fifteen defects, including a false theorem, a silent
overflow in the component whose purpose was exactness, and a specification that was 3× wrong
about its own accumulator. Reporting them is what makes the remaining claims worth anything.

---

## References

Read directly for this revision; the labels reflect what each source was used for.

1. R. H. Morris. *Tapered Floating Point: A New Floating-Point Representation.* IEEE
   Transactions on Computers, C-20(12):1578–1579, 1971. doi:10.1109/T-C.1971.223174.
2. J. L. Gustafson, I. T. Yonemoto. *Beating Floating Point at its Own Game: Posit
   Arithmetic.* Supercomputing Frontiers and Innovations, 2017.
3. *Standard for Posit Arithmetic (2022).* posithub.org, §3.1 and Table 1 — quire precision
   `16n`, i.e. 512 bits for posit32.
4. U. Kulisch. *The Fifth Floating-Point Operation for Top-Performance Computers.* 1997.
5. Y. Uguen, L. Forget, F. de Dinechin. *Design-space exploration for the Kulisch
   accumulator.* HAL hal-01488916, 2017 — Table 1 gives 554 bits minimum for binary32.
6. Universal Numbers Library. *Quire / Kulisch super-accumulator sizing* —
   `cfloat<32,8>` = 584 bits including 30 capacity bits.
7. J. T. de Sousa et al. *PT-Float: A Floating-Point Unit with Dynamically Varying Exponent
   and Fraction Sizes.* ARITH 2024.
8. P. Lindstrom, S. Lloyd, J. Hittinger. *Universal Coding of the Reals.* CoNGA 2018.
9. IEEE 754-2019, §9.5 (augmented arithmetic).

---

## Annex — O'zbekcha xulosa

**A21H — e'lon qilingan amal sohasi bilan moslashuvchan 32-bitli format**

32-bitli so'z: 1 belgi, 2 sinf, 29 yuk. Sinf bitlari to'rtta ma'noni beradi: hull (oraliqqa
nisbatan), body (ko'rsatkichli), ring (zona ichida bir tekis), NaN. v1.4 da sinf — bitlar
haqidagi sof bayonot; cheksizlik body ning zaxiralangan ko'rsatkichiga ko'chirilgan, shuning
uchun `decode` to'liq.

**Nima isbotlangan (`MEASURED`):** barcha 2³² kod bo'ylab qiymat yo'qotuvchi dublikat — 0;
tushuntirilmagan nonkanonik kod — 0. `sort_key` barcha kodlar ustida aniq to'liq tartib beradi,
binary64 siz.

**Tor yangilik da'vosi:** 32-bitli saqlash uchun Kulisch akkumulyatoridan **4.3–4.6 baravar
tor** — 128 bit (554 dan 584 gacha o'rniga) — va bu torlik **e'lon qilingan hamda majburiy**
amal sohasi bilan birga keladi.

**Prior-art holati:** adabiyot qidiruvi o'tkazildi va manbalar o'qildi (§6). Moslashuvchan
aniqlik 1971 yildan beri ma'lum (Morris); aniq akkumulyatsiya — Kulisch (1997); quire — Posit
Standard (2022), `16n` bit. **Patent bazalari qidirilmagan** — kombinatsiya baholanmagan.

**Nima da'vo qilinmaydi:** "aniqroq format" emas. Aniq yig'indi — har qanday formatning xossasi;
posit32 buni 2017 yildan beri quire sifatida qiladi va kengroq significand tufayli **aniqroq**
(7.02e-09 ga qarshi 1.56e-07). Asl "aniqroq" ramkasi audit davomida **`FAILED`** deb tan olinib,
qaytarib olindi.

**Audit topgan 15 nuqsondan 8 tasi bir xil shaklda edi:** *bitta format uchun to'g'ri
konstanta, hammasiga qo'llangan, qula olmaydigan qo'riqchi ortida.* Bu beparvolik emas —
formatlar oilasini umumlashtirishning tizimli xavfi.

**Ochiq:** adabiyot va patent qidiruvi o'tkazilmagan (`HYPOTHESIS`) — natijada yangilik
xulosasi berish mumkin emas. Jismoniy tezlik o'lchovi yo'q (`UNKNOWN`).
