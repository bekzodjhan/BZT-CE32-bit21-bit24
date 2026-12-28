/* AVX2 decode kernel for BZT-A21-fix, measured against the scalar path and a hardware cast.
 *
 * Build (the baseline f32 loop is compiled with the same flags, so both get vectorisation):
 *     gcc -O2 -mavx2 -std=c11 -I. -o build/bench3 bench3_avx2.c bzt_fast.c bzt.c -lm
 *
 * The kernel is 8-wide. A block whose 8 codes are all RING (the market-data case) takes the
 * short path: value = n + r * 2^-22 with two integer-to-double conversions. Any other block
 * falls back to the scalar decoder, so the kernel is total over the 2^32 code space and its
 * output is verified bit-for-bit against the scalar path before it is timed.
 */
#define _POSIX_C_SOURCE 200809L
#include <immintrin.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "bzt_fast.h"

#define NCODES (1 << 20)
#define REPS 7
#define MAXR 32

static double now_ns(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1e9 + (double)ts.tv_nsec;
}

static uint64_t rng_state = 0x9E3779B97F4A7C15ull;
static uint64_t splitmix64(void)
{
    uint64_t z = (rng_state += 0x9E3779B97F4A7C15ull);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return z ^ (z >> 31);
}

/* ---------------------------------------------------------------- kernels */

static void decode_scalar(const uint32_t *c, double *out, long n)
{
    for (long i = 0; i < n; i++) out[i] = bf_decode(&BZT_A21_FIX, c[i]);
}

static void decode_f32(const uint32_t *c, double *out, long n)
{
    const float *f = (const float *)c;
    for (long i = 0; i < n; i++) out[i] = (double)f[i];
}

static inline __m128i lo32(__m256i x)
{
    const __m256i idx = _mm256_setr_epi32(0, 2, 4, 6, 0, 0, 0, 0);
    return _mm256_castsi256_si128(_mm256_permutevar8x32_epi32(x, idx));
}

/* value of 4 RING codes: n + r * 2^-22, sign applied at the end */
static inline __m256d ring4(const uint32_t *c)
{
    __m256i v = _mm256_cvtepu32_epi64(_mm_loadu_si128((const __m128i *)c));
    __m256i pay = _mm256_and_si256(v, _mm256_set1_epi64x(0x1FFFFFFF));
    __m256i n = _mm256_srli_epi64(pay, 22);
    __m256i r = _mm256_and_si256(pay, _mm256_set1_epi64x(0x3FFFFF));
    __m256d dn = _mm256_cvtepi32_pd(lo32(n));
    __m256d dr = _mm256_cvtepi32_pd(lo32(r));
    __m256d val = _mm256_add_pd(dn, _mm256_mul_pd(dr, _mm256_set1_pd(0x1p-22)));
    __m256i sign = _mm256_slli_epi64(_mm256_and_si256(_mm256_srli_epi64(v, 31),
                                                     _mm256_set1_epi64x(1)), 63);
    return _mm256_castsi256_pd(_mm256_xor_si256(_mm256_castpd_si256(val), sign));
}

static void decode_avx2(const uint32_t *c, double *out, long n)
{
    long i = 0;
    for (; i + 8 <= n; i += 8) {
        uint32_t cls0 = (c[i] >> 29) & 3u, cls1 = (c[i + 1] >> 29) & 3u;
        uint32_t cls2 = (c[i + 2] >> 29) & 3u, cls3 = (c[i + 3] >> 29) & 3u;
        uint32_t cls4 = (c[i + 4] >> 29) & 3u, cls5 = (c[i + 5] >> 29) & 3u;
        uint32_t cls6 = (c[i + 6] >> 29) & 3u, cls7 = (c[i + 7] >> 29) & 3u;
        if ((cls0 | cls1 | cls2 | cls3 | cls4 | cls5 | cls6 | cls7) == 0u) {
            _mm256_storeu_pd(out + i, ring4(c + i));
            _mm256_storeu_pd(out + i + 4, ring4(c + i + 4));
        } else {
            for (int k = 0; k < 8; k++) out[i + k] = bf_decode(&BZT_A21_FIX, c[i + k]);
        }
    }
    for (; i < n; i++) out[i] = bf_decode(&BZT_A21_FIX, c[i]);
}

/* ---------------------------------------------------------------- harness */

static int cmp_d(double a, double b)
{
    uint64_t x, y;
    memcpy(&x, &a, 8);
    memcpy(&y, &b, 8);
    if (isnan(a) && isnan(b)) return 1;
    return x == y;
}

static double median(double *v, int n)
{
    for (int i = 1; i < n; i++) {
        double k = v[i];
        int j = i - 1;
        while (j >= 0 && v[j] > k) { v[j + 1] = v[j]; j--; }
        v[j + 1] = k;
    }
    return v[n / 2];
}

int main(int argc, char **argv)
{
    static uint32_t codes[NCODES], ring_codes[NCODES], f32src[NCODES];
    static double out_ref[NCODES], out_test[NCODES];
    double t[MAXR];

    for (long i = 0; i < NCODES; i++) codes[i] = (uint32_t)splitmix64();
    for (long i = 0; i < NCODES; i++) {
        /* in-zone market data: uniform-grid ring codes, both signs */
        uint32_t n = 1 + (uint32_t)(splitmix64() % 127);
        uint32_t r = (uint32_t)(splitmix64() & 0x3FFFFF);
        ring_codes[i] = ((uint32_t)(splitmix64() & 1) << 31) | (n << 22) | r;
    }
    for (long i = 0; i < NCODES; i++) {
        float f = (float)((double)(int64_t)(splitmix64() % 20001) / 100.0 - 100.0);
        memcpy(&f32src[i], &f, 4);
    }

    struct { const char *name; const uint32_t *src; void (*fn)(const uint32_t *, double *, long); }
    kernels[] = {
        {"scalar_a21_fix", codes, decode_scalar},
        {"avx2_a21_fix", codes, decode_avx2},
        {"f32_cast", f32src, decode_f32},
        {"scalar_a21_fix_ring", ring_codes, decode_scalar},
        {"avx2_a21_fix_ring", ring_codes, decode_avx2},
    };

    /* correctness first: the AVX2 kernel must reproduce the scalar output bit for bit */
    decode_scalar(codes, out_ref, NCODES);
    decode_avx2(codes, out_test, NCODES);
    long bad = 0;
    for (long i = 0; i < NCODES; i++) if (!cmp_d(out_ref[i], out_test[i])) bad++;
    decode_scalar(ring_codes, out_ref, NCODES);
    decode_avx2(ring_codes, out_test, NCODES);
    long bad_ring = 0;
    for (long i = 0; i < NCODES; i++) if (!cmp_d(out_ref[i], out_test[i])) bad_ring++;
    if (!(argc > 1 && strcmp(argv[1], "--csv") == 0))
        printf("verify: random codes mismatches=%ld of %d; ring codes mismatches=%ld of %d\n",
               bad, NCODES, bad_ring, NCODES);
    if (bad || bad_ring) return 1;

    int csv = argc > 1 && strcmp(argv[1], "--csv") == 0;
    if (csv) printf("kernel,ns_per_value\n");
    else printf("%-22s %10s\n", "kernel", "ns/value");
    for (size_t k = 0; k < sizeof kernels / sizeof kernels[0]; k++) {
        volatile double sink = 0;
        kernels[k].fn(kernels[k].src, out_test, NCODES);          /* warm-up */
        for (int r = 0; r < REPS; r++) {
            double t0 = now_ns();
            kernels[k].fn(kernels[k].src, out_test, NCODES);
            double t1 = now_ns();
            t[r] = (t1 - t0) / (double)NCODES;
            sink += out_test[r];
        }
        if (csv) printf("%s,%.3f\n", kernels[k].name, median(t, REPS));
        else printf("%-22s %10.3f\n", kernels[k].name, median(t, REPS));
        (void)sink;
    }
    return 0;
}
