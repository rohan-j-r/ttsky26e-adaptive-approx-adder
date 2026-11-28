/*
 * Exhaustive error characterisation of the lower-k-sum-bit approximate adder.
 *
 * Copyright (c) 2026 Rohan J Reddy
 * SPDX-License-Identifier: Apache-2.0
 *
 * Model (identical to the RTL definition):
 *   P = A ^ B, exact carries C[i], exact S = A + B (17 bits)
 *   approx(k) = (S & ~mask_k) | (P & mask_k),  mask_k = (1<<k)-1
 *   E_k       = approx(k) - S   (signed; only the low k bits can differ)
 *
 * Levels: L0 k=0 (exact), L1 k=2, L2 k=4, L3 k=6, L4 k=8.
 *
 * Every one of the 2^32 (A,B) pairs is visited.  Statistics are binned by
 *   - bin_or  = (A | B) >> 4     (4096 bins)
 *   - bin_max = max(A, B) >> 4   (4096 bins)
 * so that any classifier whose thresholds are multiples of 16 and that is a
 * function of (A|B) or of max(A,B) can be evaluated *exactly* afterwards by
 * analysis/analyze_policies.py, without re-running the 2^32 sweep.
 *
 * Usage: exhaustive_error <A_first> <A_last> <out.bin>
 * (run several processes over disjoint A ranges and merge the outputs)
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>

#define NBIN   4096
#define NLVL   4                 /* L1..L4 (L0 has zero error by definition) */

static const int K[NLVL] = {2, 4, 6, 8};

typedef struct {
    uint64_t cnt;                /* pairs in bin                          */
    uint64_t nz[NLVL];           /* pairs with E != 0                     */
    int64_t  sum_err[NLVL];      /* sum of signed error                   */
    uint64_t sum_abs[NLVL];      /* sum of |E|                            */
    double   sum_rel[NLVL];      /* sum of |E|/S  (S>0)                   */
    double   max_rel[NLVL];      /* max |E|/S                             */
    uint32_t max_abs[NLVL];      /* max |E|                               */
    uint32_t pad;
} bin_t;

static bin_t bor[NBIN], bmx[NBIN];

static void acc(bin_t *b, const int e[NLVL], double inv_s)
{
    int l;
    for (l = 0; l < NLVL; l++) {
        int ae = e[l] < 0 ? -e[l] : e[l];
        if (ae) {
            double r = ae * inv_s;
            b->nz[l]++;
            b->sum_err[l] += e[l];
            b->sum_abs[l] += (uint32_t)ae;
            b->sum_rel[l] += r;
            if (r > b->max_rel[l]) b->max_rel[l] = r;
            if ((uint32_t)ae > b->max_abs[l]) b->max_abs[l] = (uint32_t)ae;
        }
    }
}

int main(int argc, char **argv)
{
    uint32_t a0, a1, a, b;
    FILE *f;
    if (argc != 4) {
        fprintf(stderr, "usage: %s A_first A_last out.bin\n", argv[0]);
        return 2;
    }
    a0 = (uint32_t)strtoul(argv[1], 0, 0);
    a1 = (uint32_t)strtoul(argv[2], 0, 0);
    memset(bor, 0, sizeof bor);
    memset(bmx, 0, sizeof bmx);

    for (a = a0; a <= a1; a++) {
        for (b = 0; b < 65536u; b++) {
            uint32_t p = a ^ b;
            uint32_t s = a + b;
            int e[NLVL], l;
            uint32_t io = (a | b) >> 4;
            uint32_t im = (a > b ? a : b) >> 4;
            double inv_s = s ? 1.0 / (double)s : 0.0;
            for (l = 0; l < NLVL; l++) {
                uint32_t m = (1u << K[l]) - 1u;
                e[l] = (int)(p & m) - (int)(s & m);
            }
            bor[io].cnt++;
            bmx[im].cnt++;
            if (s) {                       /* A=B=0 -> E=0 for all levels */
                acc(&bor[io], e, inv_s);
                acc(&bmx[im], e, inv_s);
            }
        }
    }

    f = fopen(argv[3], "wb");
    if (!f) { perror("fopen"); return 1; }
    fwrite(bor, sizeof(bin_t), NBIN, f);
    fwrite(bmx, sizeof(bin_t), NBIN, f);
    fclose(f);
    fprintf(stderr, "sizeof(bin_t)=%u\n", (unsigned)sizeof(bin_t));
    return 0;
}
