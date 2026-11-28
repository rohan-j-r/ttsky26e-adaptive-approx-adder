// Copyright (c) 2026 Rohan J Reddy
// SPDX-License-Identifier: Apache-2.0
//
// Exhaustive RTL verification of the arithmetic cores: every (A, B) pair in
// [A_first, A_last] x [0, 65535] is applied to the Verilated RTL and compared
// bit-exactly with an independent C++ reference:
//
//   exact    : {COUT,SUM} == A + B
//   fixed    : == (S & ~0xFF) | ((A ^ B) & 0xFF)
//   adaptive : LEVEL == lod_level(A | B) and SUM == approx(A, B, 2*LEVEL)
//
// Error statistics are accumulated per architecture x level x magnitude class
// (class = msb(A|B)+1, 0 when A|B == 0) and written to a text file that
// merge_stats.py combines and cross-checks against the C analysis model.
//
// Usage: exh_sim <A_first> <A_last> <out.txt>

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <memory>

#include "Vexh_top.h"
#include "verilated.h"

namespace {

struct Acc {
    uint64_t cnt = 0, nz = 0, sum_abs = 0;
    int64_t sum_err = 0;
    double sum_rel = 0.0, max_rel = 0.0;
    uint32_t max_abs = 0;
};

constexpr int NARCH = 2;    // 0 = fixed k=8, 1 = adaptive
constexpr int NLVL = 5;
constexpr int NCLS = 17;
Acc acc[NARCH][NLVL][NCLS];

inline int msb(uint32_t x) { return x ? 31 - __builtin_clz(x) : -1; }

// Independent formulation of the LOD classifier (leading-one position).
inline int ref_level(uint32_t o) {
    const int m = msb(o);
    return m >= 14 ? 4 : m >= 12 ? 3 : m >= 10 ? 2 : m >= 7 ? 1 : 0;
}

inline uint32_t ref_approx(uint32_t a, uint32_t b, int k) {
    const uint32_t s = a + b, m = (1u << k) - 1u;
    return (s & ~m) | ((a ^ b) & m);
}

inline void account(Acc& x, uint32_t got, uint32_t s) {
    const int e = static_cast<int>(got) - static_cast<int>(s);
    x.cnt++;
    if (e) {
        const uint32_t ae = static_cast<uint32_t>(e < 0 ? -e : e);
        const double r = ae * (1.0 / static_cast<double>(s));  // same formula as the C model
        x.nz++;
        x.sum_err += e;
        x.sum_abs += ae;
        x.sum_rel += r;
        if (r > x.max_rel) x.max_rel = r;
        if (ae > x.max_abs) x.max_abs = ae;
    }
}

}  // namespace

int main(int argc, char** argv) {
    if (argc != 4) {
        std::fprintf(stderr, "usage: %s A_first A_last out.txt\n", argv[0]);
        return 2;
    }
    const uint32_t a0 = std::strtoul(argv[1], nullptr, 0);
    const uint32_t a1 = std::strtoul(argv[2], nullptr, 0);

    auto ctx = std::make_unique<VerilatedContext>();
    auto top = std::make_unique<Vexh_top>(ctx.get());

    uint64_t pairs = 0, mism = 0;
    for (uint32_t a = a0; a <= a1; a++) {
        for (uint32_t b = 0; b < 65536u; b++) {
            top->a = a;
            top->b = b;
            top->eval();
            pairs++;

            const uint32_t s = a + b;
            const uint32_t ex = top->s_ex | (static_cast<uint32_t>(top->c_ex) << 16);
            const uint32_t fx = top->s_fx | (static_cast<uint32_t>(top->c_fx) << 16);
            const uint32_t ad = top->s_ad | (static_cast<uint32_t>(top->c_ad) << 16);
            const int lvl = top->l_ad;
            const int rl = ref_level(a | b);
            const bool ok = ex == s && fx == ref_approx(a, b, 8) && lvl == rl &&
                            ad == ref_approx(a, b, 2 * rl);
            if (!ok) {
                if (mism < 20)
                    std::fprintf(stderr,
                                 "MISMATCH A=%#06x B=%#06x ex=%#07x fx=%#07x ad=%#07x lvl=%d "
                                 "(ref s=%#07x fx=%#07x ad=%#07x lvl=%d)\n",
                                 a, b, ex, fx, ad, lvl, s, ref_approx(a, b, 8),
                                 ref_approx(a, b, 2 * rl), rl);
                mism++;
            }
            const int cls = msb(a | b) + 1;
            account(acc[0][4][cls], fx, s);
            account(acc[1][rl][cls], ad, s);
        }
    }
    top->final();

    FILE* f = std::fopen(argv[3], "w");
    if (!f) {
        std::perror("fopen");
        return 1;
    }
    std::fprintf(f, "pairs %llu mismatches %llu\n", static_cast<unsigned long long>(pairs),
                 static_cast<unsigned long long>(mism));
    for (int ar = 0; ar < NARCH; ar++)
        for (int l = 0; l < NLVL; l++)
            for (int c = 0; c < NCLS; c++) {
                const Acc& x = acc[ar][l][c];
                if (!x.cnt) continue;
                std::fprintf(f, "%d %d %d %llu %llu %lld %llu %u %.17g %.17g\n", ar, l, c,
                             static_cast<unsigned long long>(x.cnt),
                             static_cast<unsigned long long>(x.nz),
                             static_cast<long long>(x.sum_err),
                             static_cast<unsigned long long>(x.sum_abs), x.max_abs, x.sum_rel,
                             x.max_rel);
            }
    std::fclose(f);
    std::fprintf(stderr, "A in [%u, %u]: %llu pairs, %llu mismatches\n", a0, a1,
                 static_cast<unsigned long long>(pairs), static_cast<unsigned long long>(mism));
    return mism ? 1 : 0;
}
