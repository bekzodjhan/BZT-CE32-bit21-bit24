/* v1 integration test: the C hybrid encoder/decoder against the Python reference.

    python3 gen_vectors_v1.py | build/selftest_v1

Records (see gen_vectors_v1.py):
    E <format> <bits of the input double> <expected code>
    D <format> <code> <bits of the expected double>

Covers both the headline N=7 format and the N=9 alternative. On top of the vectors it checks
the two invariants that do not need Python: decode(encode(x)) is within the proven bound, and
encode(decode(c)) is canonical for every code it produces.
*/
#include "bzt.h"
#include "bzt_fast.h"

#include <math.h>
#include <stdio.h>
#include <string.h>

/* the N=9 alternative: same machine, E=10 M=19 N=9 F=20, bias 511, emax 1023 */
static const afmt A21H_N9 = {"a21h_n9", 10, 19, 9, 20, 0, 5, 511, 1023};

static const afmt *by_name(const char *n)
{
    if (!strcmp(n, "a21h")) return &BZT_A21H;
    if (!strcmp(n, "a21h_n9")) return &A21H_N9;
    return NULL;
}

static unsigned long long rng_state = 0x9E3779B97F4A7C15ull;
static double urand(void)
{
    rng_state ^= rng_state << 13;
    rng_state ^= rng_state >> 7;
    rng_state ^= rng_state << 17;
    return (double)(rng_state >> 11) / 9007199254740992.0;
}

static int same_double(double a, double b)
{
    if (isnan(a) && isnan(b)) return 1;
    return memcmp(&a, &b, 8) == 0;
}

int main(void)
{
    long nenc = 0, ndec = 0, bad = 0;
    char kind, name[32];
    unsigned long long first, second, bits;
    unsigned code;
    while (scanf(" %c %31s %llx %llx", &kind, name, &first, &second) == 4) {
        const afmt *f = by_name(name);
        if (!f) { fprintf(stderr, "unknown format %s\n", name); return 2; }
        /* E: <input bits> <code>   D: <code> <expected bits> */
        bits = (kind == 'E') ? first : second;
        code = (unsigned)((kind == 'E') ? second : first);
        if (kind == 'E') {
            double x;
            memcpy(&x, &bits, 8);
            unsigned got = bf_encode_hybrid(f, x);
            if (got != code) {
                if (bad < 10)
                    fprintf(stderr, "[enc] %s x=%.17g want %08x got %08x\n", name, x, code, got);
                bad++;
            }
            nenc++;
        } else if (kind == 'D') {
            double want, got = bf_decode_hybrid(f, (uint32_t)code);
            memcpy(&want, &bits, 8);
            if (!same_double(want, got)) {
                if (bad < 10)
                    fprintf(stderr, "[dec] %s code=%08x want %.17g got %.17g\n",
                            name, code, want, got);
                bad++;
            }
            ndec++;
        } else {
            fprintf(stderr, "unknown record %c\n", kind);
            return 2;
        }
    }
    printf("vectors: encode=%ld decode=%ld mismatches=%ld\n", nenc, ndec, bad);

    /* invariant pass: no Python needed, uses the proven bounds */
    long ninv = 0, nbad = 0;
    const afmt *fm[2] = {&BZT_A21H, &A21H_N9};
    for (int k = 0; k < 2; k++) {
        const afmt *f = fm[k];
        double rel_bound = ldexp(1.0, -(f->F + 1) + 1);   /* 2 * uniform floor, generous */
        for (long i = 0; i < 500000; i++) {
            double e = (urand() * 2.0 - 1.0) * 1e4;
            if (urand() < 0.3) e = (urand() * 2.0 - 1.0) * ldexp(1.0, (int)(urand() * 300) - 150);
            uint32_t c = bf_encode_hybrid(f, e);
            double d = bf_decode_hybrid(f, c);
            uint32_t c2 = bf_encode_hybrid(f, d);
            if (isnan(d)) { nbad++; continue; }
            if (isfinite(d) && c2 != c) {
                if (nbad < 10)
                    fprintf(stderr, "[canon] %s x=%.17g code=%08x re=%08x\n", f->name, e, c, c2);
                nbad++;
            }
            /* the relative bound only applies where BODY is normal: below 2^-126 the
             * format is in its subnormal range, where the step is absolute (SPEC §3) */
            if (isfinite(d) && e != 0.0 && isfinite(e) && fabs(e) >= ldexp(1.0, -126)) {
                double rel = fabs(d - e) / fabs(e);
                if (rel > rel_bound && fabs(e) < 1e30) {
                    if (nbad < 10)
                        fprintf(stderr, "[bound] %s x=%.17g d=%.17g rel=%.3e\n", f->name, e, d, rel);
                    nbad++;
                }
            }
            ninv++;
        }
    }
    printf("invariants: checked=%ld violations=%ld\n", ninv, nbad);
    return (bad || nbad) ? 1 : 0;
}
