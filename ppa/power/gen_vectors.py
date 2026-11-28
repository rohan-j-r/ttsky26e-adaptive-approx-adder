#!/usr/bin/env python3
"""
Write operand-vector files (one 32-bit hex word {A,B} per line) for the
gate-level switching-activity simulations. The same seeded vectors are used
for all three architectures.

Copyright (c) 2026 Rohan J Reddy
SPDX-License-Identifier: Apache-2.0

Usage: python gen_vectors.py <out_dir> [n_vectors]
"""
import os
import sys

import numpy as np

WORKLOADS = {
    "uniform16": lambda r, n: (r.integers(0, 65536, n), r.integers(0, 65536, n)),
    "pixels8":   lambda r, n: (r.integers(0, 256, n), r.integers(0, 256, n)),
    "small256":  lambda r, n: tuple(np.clip(np.rint(np.abs(r.normal(0, 256, n))), 0, 65535) for _ in range(2)),
    "audio2048": lambda r, n: tuple(np.clip(np.rint(np.abs(r.normal(0, 2048, n))), 0, 65535) for _ in range(2)),
}


def main(out_dir, n):
    os.makedirs(out_dir, exist_ok=True)
    for i, (name, gen) in enumerate(WORKLOADS.items()):
        rng = np.random.default_rng(1000 + i)
        a, b = (np.asarray(x, dtype=np.int64) for x in gen(rng, n))
        with open(os.path.join(out_dir, f"{name}.hex"), "w") as fh:
            for x, y in zip(a, b):
                fh.write(f"{(int(x) << 16) | int(y):08x}\n")
    print(" ".join(WORKLOADS))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 4000)
