# NOTICE — the posit32 rows in this directory are artefacts

**Read this before quoting any posit32 number from `results/ce32_v1/`.**

Two defects, both found and fixed after these files were written:

* **F-A10** — `bzt_ce32/posit.py` (the baseline encoder used to produce these CSVs) returned
  `maxpos` for **every** underflow instead of rounding to zero or `minpos`. A value of `1e-45`
  therefore encoded as `1.33e36`.
* **F-A11** — `measure()` in the accuracy scripts treated any `float` return as ±INF, so
  posit32's `+0` (returned as `float 0.0`) was counted as *overflow* instead of as a zero
  result, and the special-values table printed `inf` for it.

Consequences visible in this directory:

| file | row | value | why it is wrong |
|---|---|---|---|
| `accuracy.csv` | `boundary` / `posit32_es2` | `max_rel = 1.942669e+84` | underflow → `maxpos` (F-A10) |
| `accuracy.csv` | `boundary` / `posit32_es2` | `n_used = 24`, `overflow = 1` | posit's `+0` counted as overflow (F-A11) |

The A21, A21H, P24 and Q16.16 rows are unaffected (none of them returns a bare `float` from
`decode`, and none was produced with the posit encoder).

**Authoritative numbers:** `results/v1.4/` — regenerated after both fixes, with the same input
sets. Where the two disagree for posit32, `results/v1.4/` is correct.

The files here are kept unchanged as the v1.3 record (see finding F-A19 in
`docs/AUDIT_v1.4.md`); they are history, not evidence about posit32.
