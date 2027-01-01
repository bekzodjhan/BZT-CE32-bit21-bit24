/* BZT-CE32 v1.4 native self-test.
 *
 *   selftest_v14 < vectors.txt          # E/D records from csrc/gen_vectors_v14.py
 *   selftest_v14 --cmp < pairs.txt      # P <a> <b> <expected -1|0|1> from tests/test_v14_parity.py
 *
 * The vectors are produced by the normative Python implementation, so a mismatch here means
 * the C path and the Python path disagree. The `--cmp` mode checks the exact comparator
 * against `bzt_ce32.v14.sort_key`.
 */
#include "bzt_fast.h"

#include <math.h>
#include <stdio.h>
#include <string.h>

static const afmt A21H_N9 = {"a21h14_n9", 10, 19, 9, 20, 0, 5, 511, 1023};

static const afmt *by_name(const char *n)
{
    if (!strcmp(n, "a21h14")) return &BZT_A21H;
    if (!strcmp(n, "a21h14_n9")) return &A21H_N9;
    return NULL;
}

static double bits_to_double(unsigned long long b)
{
    double d;
    memcpy(&d, &b, 8);
    return d;
}

static int same_double(double a, double b)
{
    if (isnan(a) && isnan(b)) return 1;
    if (a == 0.0 && b == 0.0) return signbit(a) == signbit(b);
    return a == b;
}

int main(int argc, char **argv)
{
    if (argc > 1 && (!strcmp(argv[1], "--cmp") || !strcmp(argv[1], "--cmp-n9"))) {
        const afmt *cf = strcmp(argv[1], "--cmp-n9") ? &BZT_A21H : &BZT_A21H_N9;
        char kind;
        unsigned a, b;
        int want, n = 0, bad = 0;
        while (scanf(" %c %x %x %d", &kind, &a, &b, &want) == 4) {
            if (kind != 'P') { fprintf(stderr, "bad record %c\n", kind); return 2; }
            int got = bf_cmp_v14(cf, a, b);
            int g2 = bf_cmp_v14(cf, b, a);
            n++;
            if (got != want || g2 != -want) {
                if (bad < 10)
                    fprintf(stderr, "[cmp] %08x %08x want %d got %d (antisym %d)\n",
                            a, b, want, got, g2);
                bad++;
            }
        }
        printf("cmp: pairs=%d mismatches=%d\n", n, bad);
        return bad ? 1 : 0;
    }

    char kind, name[32];
    unsigned long long first, second;
    long nenc = 0, ndec = 0, bad = 0, ncanon = 0;
    while (scanf(" %c %31s %llx %llx", &kind, name, &first, &second) == 4) {
        const afmt *f = by_name(name);
        if (!f) { fprintf(stderr, "unknown format %s\n", name); return 2; }
        if (kind == 'E') {
            double x = bits_to_double(first);
            unsigned want = (unsigned)second;
            unsigned got = bf_encode_v14(f, x);
            nenc++;
            if (got != want) {
                if (bad < 10)
                    fprintf(stderr, "[enc] %s x=%.17g want %08x got %08x\n", name, x, want, got);
                bad++;
                continue;
            }
            /* every emitted code must decode back to itself */
            double v = bf_decode_v14(f, want);
            unsigned back = bf_encode_v14(f, v);
            ncanon++;
            if (back != want && !(v == 0.0 && (back | 0x80000000u) == (want | 0x80000000u))) {
                if (bad < 10)
                    fprintf(stderr, "[canon] %s code=%08x v=%.17g back=%08x\n", name, want, v, back);
                bad++;
            }
        } else if (kind == 'D') {
            unsigned code = (unsigned)first;
            double want = bits_to_double(second);
            double got = bf_decode_v14(f, code);
            ndec++;
            if (!same_double(got, want)) {
                if (bad < 10)
                    fprintf(stderr, "[dec] %s code=%08x want %.17g got %.17g\n",
                            name, code, want, got);
                bad++;
            }
        } else {
            fprintf(stderr, "unknown record %c\n", kind);
            return 2;
        }
    }
    printf("vectors: encode=%ld decode=%ld canonical=%ld mismatches=%ld\n",
           nenc, ndec, ncanon, bad);
    return bad ? 1 : 0;
}
