#!/usr/bin/env python3
"""
Error statistics of the fixed (k=8) and data-aware adaptive (LOD, R=6) adders
under NON-uniform operand distributions (Monte-Carlo, numpy model of the
arithmetic definitions; 1,000,000 pairs per workload, fixed seed).

Uniform 16-bit operands put 93.75 % of pairs in the highest level, so the
adaptive adder looks almost like the fixed one there. Real data (signals,
pixels, deltas) is usually much smaller. This script quantifies the difference.

Copyright (c) 2026 Rohan J Reddy
SPDX-License-Identifier: Apache-2.0

Usage: python workload_stats.py > results/workload_report.md
"""
import numpy as np

N = 1_000_000
rng = np.random.default_rng(20261128)


def clip16(x):
    return np.clip(np.rint(np.abs(x)), 0, 65535).astype(np.int64)


WORKLOADS = {
    "uniform 16-bit": lambda: (rng.integers(0, 65536, N), rng.integers(0, 65536, N)),
    "log-uniform magnitude (width 1..16 bits)": lambda: tuple(
        rng.integers(0, 1 << 62, N) & ((1 << rng.integers(1, 17, N)) - 1) for _ in range(2)),
    "abs N(0, 256) (small signal)": lambda: (clip16(rng.normal(0, 256, N)), clip16(rng.normal(0, 256, N))),
    "abs N(0, 2048) (audio-like)": lambda: (clip16(rng.normal(0, 2048, N)), clip16(rng.normal(0, 2048, N))),
    "8-bit pixels (0..255)": lambda: (rng.integers(0, 256, N), rng.integers(0, 256, N)),
    "12-bit sensor (0..4095)": lambda: (rng.integers(0, 4096, N), rng.integers(0, 4096, N)),
    "accumulator: 16-bit + 8-bit": lambda: (rng.integers(0, 65536, N), rng.integers(0, 256, N)),
}


def level(a, b, r=6):
    o = a | b
    lvl = np.zeros_like(o)
    for l, t in enumerate((r + 1, r + 4, r + 6, r + 8), start=1):
        if t < 16:
            lvl = np.where((o >> t) != 0, l, lvl)
    return lvl


def approx(a, b, k):
    s = a + b
    m = (1 << k) - 1
    return (s & ~m) | ((a ^ b) & m)


def stats(res, s):
    e = res - s
    ae = np.abs(e)
    rel = np.where(s > 0, ae / np.maximum(s, 1), 0.0)
    return {"rate": np.mean(ae != 0), "mabs": ae.mean(), "maxabs": int(ae.max()),
            "mrel": rel.mean(), "maxrel": rel.max(), "bias": e.mean()}


def main():
    print("# Error statistics under non-uniform workloads\n")
    print("**Monte-Carlo estimate** (1,000,000 pairs per workload, seed 20261128) from a numpy model of the")
    print("arithmetic definitions. These are not exhaustive and not silicon or RTL measurements. The model is")
    print("bit-identical to the RTL, which `verif/exhaustive` (2^32 sweep) and `verif/formal` establish.\n")
    print("| Workload | Adder | Error rate | Mean abs err | Max abs err | Mean rel err | Max rel err | Mean signed err |")
    print("|---|---|---|---|---|---|---|---|")
    levels = {}
    for name, gen in WORKLOADS.items():
        a, b = (np.asarray(x, dtype=np.int64) for x in gen())
        s = a + b
        lv = level(a, b)
        fx = stats(approx(a, b, 8), s)
        ad = stats(approx(a, b, 2 * lv), s)
        levels[name] = np.bincount(lv, minlength=5) / N
        for tag, x in (("fixed k=8", fx), ("adaptive", ad)):
            print(f"| {name} | {tag} | {x['rate']:.2%} | {x['mabs']:.3f} | {x['maxabs']} | "
                  f"{x['mrel']:.3e} | {x['maxrel']:.3e} | {x['bias']:+.3f} |")
    print("\n## Adaptive level distribution and average approximated bits\n")
    print("| Workload | L0 | L1 | L2 | L3 | L4 | Mean approximated bits |")
    print("|---|---|---|---|---|---|---|")
    for name, h in levels.items():
        print(f"| {name} | " + " | ".join(f"{x:.2%}" for x in h) +
              f" | {float(np.dot(h, [0, 2, 4, 6, 8])):.3f} |")


if __name__ == "__main__":
    main()
