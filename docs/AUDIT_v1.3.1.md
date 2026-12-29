# Audit v1.3.1 — bit budget, class-10 semantics, ordering, naming

Status: **read-only audit, nothing changed, nothing pushed.** Every number below was produced by
a command listed in §7 during this audit; nothing is copied from an earlier report without a
fresh reproduction.

**Qisqacha (uz):** bit budjeti to'g'ri — har bir layout aynan 32 bit (1+2+E+M = 1+2+N+F = 32).
Lekin `class = 10` uchun **kod va spetsifikatsiya bir-biriga zid**: SPEC §2/§5/§7 "class 10 —
har qanday payload uchun ±INF" deydi, kod (A21H) esa "payload 0 = ±INF, qolgani uniform RING"
deydi — bu 1 073 741 822 kod uchun ikki xil ma'no. Qo'shimcha: `order_key` A21H uchun qiymat
tartibini saqlamaydi (o'lchandi: 4 inversiya), README'ning "zona ichida har binadda 4x-16x
yaxshi" degan da'vosi binade 0 da noto'g'ri (4x **yomon**), va README'dagi "0 canonicality
defects" iborasi asosiy formatni (A21H) qamramaydi (A21H da 205 783 040 qonuniy dublikat kod
bor). Batafsil: §3, taklif qilinayotgan yangi bit xaritasi: §4.

---

## 1. Bit budget — what "21" and "24" are (measured from the code, not from prose)

Every layout is a partition of exactly 32 bits. `s` = sign, `c` = class, `E` = stored scale,
`M` = stored significand, `N` = nucleus bits, `F` = ring-code bits.

| format | `s` | `c` | `E` | core (`M`) | sum | RING: `n` \| `r` | sum | significand |
|---|---|---|---|---|---|---|---|---|
| **BZT-A21H** (N=7) | 1 (31) | 2 (30..29) | 8 (28..21) | **21** (20..0) | **32** | 7 (28..22) \| 22 (21..0) | **32** | 21 bits, no implicit bit |
| BZT-A21H N=9 | 1 | 2 | 10 (28..19) | 19 (18..0) | 32 | 9 \| 20 | 32 | 19 |
| BZT-A22 | 1 | 2 | 7 (28..22) | 22 (21..0) | 32 | 6 \| 23 | 32 | 22 |
| BZT-A23 | 1 | 2 | 6 (28..23) | 23 (22..0) | 32 | 5 \| 24 | 32 | 23 |
| **BZT-P24** | 1 (31) | — | 8 (30..23) | 23 (22..0) | 32 | — | — | **24** (23 stored + 1 implicit) |

Two identities generate the table (`tests/test_bit_budget.py`, 42 tests):

```
with a 2-bit class field :  M = 29 - E          (E=8 -> 21, E=7 -> 22, E=6 -> 23)
IEEE, implicit bit, no class:  significand = 32 - E   (E=8 -> 24)
RING nucleus + ring      :  N + F = 29          (N=7 -> F=22, N=9 -> F=20)
```

Consequence: **21 and 24 are two alternative budgets for the same eight scale bits**, not two
halves of one word (`1 + 2 + 8 + 24 = 35 > 32`). The family pays exactly three significand bits
against binary32: one implicit leading bit plus two class bits.

Total-word-length formats of 21 or 24 bits: **none exist** in this repository or in the older
ones. `grep -rn "21-bit\|24-bit\|NBITS = 21\|NBITS = 24"` over the old monorepo matches only
prose about the 24-bit *relative precision of a residual* (`bztx/bzt_float.py`,
`bench/test_formats.py`), never a word length. Nothing therefore needs renaming as a separate
experiment; if such a format is ever added, it must be named `BZT-W21` / `BZT-W24` (W = word
length) and kept out of the CE32 registry.

## 2. The `class = 10` conflict — confirmed, with line numbers

`class = 10` has **two incompatible normative descriptions**, and the code implements a third
reading for the plain formats and the hybrid reading for A21H.

| where | file:line | says |
|---|---|---|
| normative class table | `SPECIFICATION.md:44-46` | `10` = **INF**, "signed infinity" — for every payload |
| special values | `SPECIFICATION.md:202-203` | `+INF = 0x40000000`, "`c=10`, payload zero" |
| total decode contract | `SPECIFICATION.md:237` | "INF, payload != 0 → ±INF, no — canonical INF is payload 0" |
| README table | `README.md:33` | "class field selects the grid (00 = hull ring, **10 = uniform ring**)" |
| README diagram | `README.md:41-45` | "`s 10 0 …` class 10 = ±Infinity" (unlabelled: this is plain A21, not A21H) |
| Python, hybrid | `bzt_ce32/a21.py:263` | "class 00 = hull ring, 01 = BODY, **10 = uniform ring (payload 0 = infinity)**, 11 = NaN" |
| C, hybrid | `csrc/bzt_fast.c:62` | payload 0 → ±INF, otherwise decode as the uniform ring |
| C, plain | `csrc/bzt.c:62` | `cls == BZT_INF → ±INF` (any payload) |
| C enum name | `csrc/bzt.h:24` | `BZT_INF = 2` — misnomer for hybrids |

Measured divergence (`decode` of the same code, this audit):

| code | class | A21H (primary) | A21 / A21-fix / A22 / A23 | SPEC §2/§5/§7 |
|---|---|---|---|---|
| `0x40000000` | 10 | +INF | +INF | +INF ✓ |
| `0x40000001` | 10 | 2.384185791015625e-07 | +INF (non-canonical) | +INF (non-canonical) |
| `0x40400000` | 10 | **1.0** | +INF (non-canonical) | +INF (non-canonical) |

So **2 · (2^29 − 1) = 1,073,741,822 codes** carry two different meanings depending on which
document or which function you read. An implementer who follows SPEC §2–§7 builds a format that
is not the measured one: with class 10 = INF only, A21H loses its uniform grid entirely and the
in-zone bound degrades from `2^-23` to the hull bound `d·2^-17` (up to 7.6e-6 relative).

Is decoding still total and unambiguous *in the code*? Yes — the carve-out is on the payload, so
`decode` is a function (`0x40000000` is INF, everything else in class 10 is a ring value). The
exhaustive sweep confirms no code raises and no value is produced twice *within* a class. The
defect is normative (two documents, two formats), not a decoder ambiguity.

Consequence that is *not* documented anywhere: the carve-out puts INF **inside** the numeric run
of class 10, so `order_key` — the documented sort key — is not value-monotone (§3).

## 3. Ordering: `order_key` and the "(class rank, key)" recipe are not value order

`bzt_ce32/a21.py:249` says: "Value-monotone unsigned key (§8). Works for any of the A-formats."
`SPECIFICATION.md:272` says: "…is monotone in value **within a class**, so a sort by
`(class rank, key)` is exact."

The second clause does not follow from the first, and it contradicts Proposition 2 three lines
above it (BODY owns `[0,1) ∪ [2^N, inf)`). Measured on a 150,291-code sample (200k random codes
plus the 12 boundary codes, `order_key` sort):

| format | inversions | example |
|---|---|---|
| A21 (plain) | 2 | `0xA0000000` (−0) before `0x9FFFFBE4` (−127.99); `0x1FFF9C1A` (127.99) before `0x20000000` (+0) |
| **A21H** | **4** | the two above **plus** `0x40000000` (+INF) before `0x40000001` (2.4e-7) and `0xC0000001` (−2.4e-7) before `0xC0000000` (−INF) |

`(class rank, key)` gives the same 4 inversions. So **no bit-order recipe in the repository
orders A21H codes by value**; a numeric sort must decode first (or use a 64-bit composite key
built from the decoded value). The two A21H-specific inversions are exactly the INF carve-out of
§2; the other two are Proposition 2 and are inherent to the ring zone.

Why the exhaustive sweep reports "0 monotonicity violations": it checks monotonicity *per class*
and skips the reserved INF code (`csrc/exhaustive.c:75-90`), and the Python sample of 200k codes
essentially never contains `0x40000000` (probability 1 in 5.4e8). The claim is true as stated
("within a class, excluding reserved codes"); it must not be read as "codes sort by value".

## 4. Proposed bit map (v1.4) — move INF into BODY, free class 10

Nothing in the bit *budget* changes; only the meaning of two codes. `INF` moves to the code
BODY already reserves for it (SPEC §3 already says `Efield == E_MAX → ±INF`).

```
class 00  RING, hull grid        s | 00 | n(7) | r(22)      n != 0
class 01  BODY                   s | 01 | E(8) | m(21)      E != 0xFF  -> finite
                                 s | 01 | 0xFF | m(21)      m == 0 -> ±INF (canonical)
                                                            m != 0 -> ±INF (non-canonical)
class 10  RING, uniform grid     s | 10 | n(7) | r(22)      every payload; n = 0 is a
                                                            redundant zero (decoder only)
class 11  NaN                    s | 11 | payload           canonical 0x7FFFFFFF
```

| | v1.3 (today) | v1.4 (proposed) |
|---|---|---|
| `+INF` | `0x40000000` (class 10, payload 0) | `0x3FE00000` (class 01, `E=0xFF`, `m=0`) |
| `−INF` | `0xC0000000` | `0xBFE00000` |
| class 10 semantics | uniform ring **except** payload 0 | uniform ring, no exception |
| `order_key` inversions (A21H) | 4 | 2 (only Proposition 2's inherent ones) |
| codes that change meaning | — | 2 (the two INF codes) + 2 (class-10 payload 0 become redundant ±0) |
| distinct finite values | 2,965,110,783 | 2,965,110,783 (+2 redundant zeros are not values) |
| bit budget | 32 | 32 (unchanged) |

Mathematical reasons:

1. `Efield = 0xFF` is already reserved and already decodes to INF in every plain format
   (`SPECIFICATION.md:76`, `:234`), and `csrc/exhaustive.c` already counts those codes (2 x 2^21 =
   4,194,304 for N=7) as `reserved_body`. Moving INF there costs nothing: the slot is dead either way.
2. With INF out of class 10, class 10 is a pure grid selector, so
   "`c` selects the grid" is true without an exception, and the `BZT_INF` enum name becomes
   correct again (`BZT_RING_HULL / BZT_BODY / BZT_RING_UNIFORM / BZT_NAN`).
3. Ordering: INF then sits at the top of BODY, exactly as in binary32, where `order_key` is
   already monotone for it. The two hybrid-only inversions disappear; the two Proposition-2
   inversions remain and stay documented as an inherent limitation.
4. It matches the IEEE model a reader already knows: `E = all ones` means INF, not "a separate
   class". No new special-value machinery.

Cost / risk:

* `+INF`/`−INF` change code (breaking for any stored data; needs a version bump and a fresh
  exhaustive sweep — 25 min).
* The reserved-BODY rule must decide `m != 0`: v1.3 decodes every `E=0xFF` as INF; v1.4 should
  decode `m != 0` as NaN (binary32 convention) or keep INF. This is a choice, not a consequence.
* Everything else (accuracy, speed, distinct-value count, memory) is unchanged by construction —
  but that has to be *re-measured*, not assumed.

Rejected alternatives:

* Put INF in the NaN class (`class 11`, payload 0). Works, but then ±INF is indistinguishable
  from NaN in the class field, and a sort cannot place it; strictly worse than §4.
* Keep INF in class 10 and fix only the documents. Cheapest, but leaves the class field
  overloaded ("grid selector, except…") and keeps `order_key` wrong for the primary format.

## 5. Other findings

| id | severity | file:line | finding |
|---|---|---|---|
| **F-A1** | **critical (normative)** | `SPECIFICATION.md:44-46,202,237` vs `README.md:33`, `bzt_ce32/a21.py:263`, `csrc/bzt_fast.c:62` | `class 10` has two meanings; 1,073,741,822 codes affected (§2) |
| **F-A2** | **high (API)** | `bzt_ce32/a21.py:249`, `SPECIFICATION.md:272` | `order_key` / `(class rank, key)` are not value order; 4 inversions measured for A21H (§3) |
| **F-A3** | **medium (claim)** | `README.md:33` | "inside `[1,128)` it beats binary32 by 4x-16x per binade" — at binade 0 (`[1,2)`) it is 8.67e-8 vs 2.17e-8, i.e. **4x worse**; parity at 1-2; 4x better at 3-4; 16x better at 5-6; 4x worse again at 7 (outside the zone). `REPORT.md:174-179` states this correctly, the README does not. |
| **F-A4** | **medium (claim)** | `README.md:244-247`, `REPORT.md:299` | "0 canonicality defects … four adaptive formats" — the sweep now covers six formats, and the two hybrids have **205,783,040** (A21H) and **202,440,704** (N=9) legal duplicate codes (`REPORT.md:277` reports the count, the headline sentence excludes the primary format) |
| **F-A5** | low (hygiene) | `results/exhaustive.csv` vs `results/ce32_v1/exhaustive_v1.csv` | two artifacts with similar names: the first is a stale 4-format stride-61 file without the hybrids or the `ring_uniform` column; the second is the real one (6 formats, stride 1). `SPECIFICATION.md:577` cites the second, `AGENTS.md:42` too — the stale file invites the wrong citation. |
| **F-A6** | low (naming) | `csrc/bzt.h:24` | enum `BZT_INF = 2` is the uniform-ring class in hybrids |
| **F-A7** | low (docs) | `README.md:41-45` | the bit-layout diagram is unlabelled (it is plain A21) and sits next to the A21H table; the reader cannot tell which format it shows |
| **F-A8** | low (naming) | `bzt_ce32/v1.py`, docs | names mix format (`a21h`), regime (`a21_fix`), parameter set (`a22`) and role (`p24_oracle`) |

### 5.1 Proposed naming (no code change yet)

| current | proposed public name | what it is |
|---|---|---|
| `a21h` | **BZT-A21** (default configuration `A21H`) | the format: 32-bit, 21-bit significand, class field selects the grid |
| `a21_fix` | **BZT-A21-fix** (regime) | A21 with the uniform grid only — a coding regime, not a format |
| `a21` (hull) | **BZT-A21-hull** (regime) | A21 with the hull grid only |
| `a21h_n9` | **BZT-A21-N9** (parameter variant) | E=10, M=19, zone `[1,512)` — measured alternative |
| `a22`, `a23` | **BZT-A22**, **BZT-A23** (parameter variants) | E=7/M=22, E=6/M=23 |
| `p24_oracle` | **BZT-P24** (control) | IEEE binary32, the oracle |
| `posit32_es2`, `q16.16` | unchanged (baselines) | third-party-shaped references |

Rule: a *format* is a bit map; a *regime* is a fixed choice inside one bit map; a *variant* is a
different parameter set of the same machine; an *oracle* is not a BZT format at all.

## 6. Verification performed in this audit (fresh, all commands re-run)

| check | command | result |
|---|---|---|
| unit/integration tests | `python3 -m pytest tests -q` | **319 passed** |
| accuracy (exact `Fraction` reference) | `python3 benchmarks/v1_accuracy.py` | 70 + 273 + 12 rows; CSVs **byte-identical** to the committed ones |
| special values (±0, ±INF, NaN, subnormals, overflow, underflow) | `python3 benchmarks/v1_special.py` | 140 rows; `special.csv`, `oracle_check.csv` **byte-identical**; P24 decode/encode mismatches **0 / 0** |
| ordering / roundtrip / random codes | `python3 benchmarks/v1_ordering.py` | `ordering.csv` **byte-identical**; roundtrip and random-code violations 0 |
| ML workloads | `python3 benchmarks/ml_workloads.py` | `ml.csv` **byte-identical** |
| speed | `python3 benchmarks/v1_speed.py` | re-measured on this host (AMD EPYC 9B14, 4 vCPU, gcc 14.2.0, `-O2`): encode 45.9x, decode 9.7x, add 72.0x, mul 70.3x, div 46.1x, dot 12.3x, accumulate 10.3x slower than binary32 — the committed `speed.csv` (46.1x/9.7x/72.1x/72.0x/48.5x/12.4x/10.2x) is confirmed within ~2 % |
| exhaustive, all 2^32 codes, hybrids | `csrc/build/exhaustive --format a21h --shard i 4` (4 shards, twice) | canonical 2,893,807,614; **noncanonical 205,783,040**; redundant zero 2; reserved body 4,194,304; NaN 1,073,741,824; uniform-ring codes 1,073,741,822 — **identical to `results/ce32_v1/exhaustive_v1.csv`** |
| exhaustive, N=9 | same, `--format a21h_n9` | canonical 2,932,801,534; noncanonical 202,440,704 — identical to the stored CSV |
| Python vs C | `csrc/build/selftest`, `selftest_fast`, `selftest_v1` (run by CI on 10f274b) | 16,040 + 1.6e6 vectors and 263,886 + 4,030 hybrid vectors, **0 mismatches** |
| CI | GitHub Actions run on `10f274b` | python 3.11 ✓, python 3.13 ✓, C ✓ |

Reference quality: the accuracy benchmark uses **exact rational arithmetic** (`Fraction`), not
binary64 and not Decimal — every input is an exact rational and every error is the exact
difference. That is stronger than the Decimal/MPFR requirement for these inputs; there is no
binary64 rounding anywhere before the CSV is written.

Not re-measured in this audit (and therefore not re-asserted here): the 2^32 sweep of the four
plain formats (the stored CSV reproduces for the hybrids, which is the part that changed), the
`acc46` vs Kulisch timing, and the AVX2 kernel numbers. They were measured in 1.3.0 and are
reproducible with `make -C csrc check` and `csrc/build/bench3`.

## 7. Commands used

```bash
python3 -m pytest tests -q
python3 benchmarks/v1_accuracy.py
python3 benchmarks/v1_special.py
python3 benchmarks/v1_ordering.py
python3 benchmarks/ml_workloads.py
python3 benchmarks/v1_speed.py
csrc/build/exhaustive --format a21h    --shard 0 4   # and shards 1..3
csrc/build/exhaustive --format a21h_n9 --shard 0 4
md5sum -c /tmp/before.md5              # proves the CSVs reproduce byte-for-byte
```

## 8. Decisions requested before any change

1. **F-A1 / §4**: adopt the v1.4 map (INF in BODY's reserved exponent, class 10 = pure uniform
   ring)? This changes the two INF codes and requires a re-run of the exhaustive sweep.
2. **F-A1 alt**: keep the v1.3 code and fix only the documents (SPEC §2/§5/§7 rewritten to the
   hybrid reading, diagram split into "plain A21" and "A21H")?
3. **F-A2**: add `sort_key(code)` that returns a value-ordered composite (decodes when the
   regime is ambiguous) and mark `order_key` as within-class only?
4. **F-A3 / F-A4**: rewrite the two README sentences with the measured numbers above?
5. **F-A5**: delete `results/exhaustive.csv` or rename it `exhaustive_legacy_4fmt_stride61.csv`?
6. **F-A8**: adopt the naming table in §5.1 (public names) while keeping the module-level
   identifiers as they are, or rename the identifiers too?

---

## 9. Resolution status — v1.4.0 (added after implementation)

| id | status | evidence |
|---|---|---|
| **F-A1** class-10 overload | **fixed** | v1.4: class `10` is the uniform ring for *every* payload; ±INF lives at BODY `E=0xFF` (`0x3FE00000`). Code: `bzt_ce32/v14.py`, `csrc/bzt_fast.c::bf_encode_v14/bf_decode_v14`. Exhaustive: `results/v1.4/exhaustive_v14.csv` — `inf_payload = 0`, `reserved_body = 4,194,304` (= 2^22, all decoding to ±INF). `SPECIFICATION.md` §class table now carries a "superseded for A21H" note. |
| **F-A2** `order_key` is not value order | **fixed at the API level** | `bzt_ce32/v14.py::sort_key` returns `(bucket, ±mag)` with `mag = |v|·2^148`, an exact integer; the C twin is `bf_cmp_v14`. Measured: 0 violations over 100,000 canonical codes, including 17,498 adjacent pairs binary64 cannot separate (`results/v1.4/ordering.csv`). `order_key` remains as a within-class key and its 2/4 inversions are recorded in the same CSV. |
| **F-A3** README binade claim | **fixed** | README §1 row now states the measured per-binade ratios: 4× worse on `[0.25,2)`, parity on `[2,8)`, 4×/16× better on `[8,32)`/`[32,128)`, 4× worse above 128 (`docs/FORMAT_COMPARISON.md` §2.5). |
| **F-A4** "0 canonicality defects" headline | **fixed** | Headline now reports duplicates explicitly: 205,783,040 (N=7) and 202,440,704 (N=9) legal duplicates, **0 value-losing** (`value_lost` column, stride 1, all 2^32 codes). |
| **F-A5** stale `results/exhaustive.csv` | **fixed** | renamed `results/exhaustive_legacy_4fmt_stride61.csv`; `results/README.md` explains which file is authoritative. |
| **F-A6** `BZT_INF = 2` | **fixed for v1.4** | `csrc/bzt.h` gained `BZT_RING_UNIFORM`; `BZT_INF` stays for the v1.3 path only. |
| **F-A7** unlabelled bit diagram | **open** | `SPECIFICATION_v1.4.md` §1 has a labelled diagram; the README §1 ASCII diagram is still plain A21 and is labelled as such in the table row but not in the diagram itself. |
| **F-A8** mixed naming | **partially fixed** | docs adopt the *format / regime / variant / oracle* rule; module and registry identifiers unchanged (renaming would invalidate every CSV key). |
| **F-A9** "smallest subnormal is 2^-148" | **not a defect** | `SPECIFICATION.md:96,509` already said `2^-147`; v1.4 states `2^-147 = 5.605e-45` with the measured underflow/overflow boundaries. |
| **F-A10** posit32 underflow encoded as `maxpos` | **fixed (new finding)** | `bzt_ce32/posit.py` `fb < 0` branch returned `sign | maxpos` for *every* underflow, so `1e-45` became `1.33e36` (error `1.3e36`, relative error `1.9e84` in the boundary dataset). Negative underflow then produced `0x80000000` = NaR. Now rounds to the nearest of `{0, minpos, …}` with ties to the even code, and negative zero encodes as `+0`. Regression test: `tests/test_posit_vectors.py::test_underflow_rounds_towards_zero_not_to_maxpos`. All posit numbers in `results/v1.4/` are post-fix. |
| **F-A11** float results read as overflow | **fixed (new finding)** | `measure()` in the accuracy scripts treated any `float` return as ±INF, so posit32's `+0` (returned as `float 0.0`) was counted as overflow instead of as a zero result; the special-values table printed `inf` for it. Fixed in `benchmarks/v14_*.py`. **The v1.3 CSVs in `results/ce32_v1/` still carry this artefact** (it only shifts posit rows on datasets that contain values posit flushes to zero); they were left untouched as the v1.3 record. |
| **F-A12** C comparator disagreed with Python | **fixed (new finding)** | `v14_mag_shift` shifted a 128-bit value left by up to 63 bits, silently dropping the top bits (14 wrong answers per 20,000 pairs), and the negative bucket was compared without inverting (2,769 wrong per 20,000). Both found by `tests/test_v14_parity.py` and fixed; the test now replays 20,000 pairs against `sort_key` with 0 mismatches. |

### Still open after v1.4

1. **F-A7** (README diagram) — cosmetic, no measurement depends on it.
2. **F-A8** (identifier names) — deferred to a breaking release; the mapping table in §5.1 is the
   contract until then.
3. **v1.3 CSVs** keep F-A11's posit artefact; v1.4 numbers supersede them for any posit claim.
4. No hardware path exists for encode/decode/arith; every speed number is software.
