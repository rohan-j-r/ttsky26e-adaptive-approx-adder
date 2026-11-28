# Error statistics under non-uniform workloads

**Monte-Carlo estimate** (1,000,000 pairs per workload, seed 20261128) from a numpy model of the
arithmetic definitions. These are not exhaustive and not silicon or RTL measurements. The model is
bit-identical to the RTL, which `verif/exhaustive` (2^32 sweep) and `verif/formal` establish.

| Workload | Adder | Error rate | Mean abs err | Max abs err | Mean rel err | Max rel err | Mean signed err |
|---|---|---|---|---|---|---|---|
| uniform 16-bit | fixed k=8 | 86.63% | 73.951 | 254 | 1.561e-03 | 9.720e-01 | -0.032 |
| uniform 16-bit | adaptive | 85.89% | 70.398 | 254 | 1.247e-03 | 1.466e-02 | -0.024 |
| log-uniform magnitude (width 1..16 bits) | fixed k=8 | 68.22% | 37.095 | 254 | 7.311e-02 | 1.000e+00 | -1.250 |
| log-uniform magnitude (width 1..16 bits) | adaptive | 40.12% | 11.330 | 254 | 1.145e-03 | 1.538e-02 | +0.081 |
| abs N(0, 256) (small signal) | fixed k=8 | 85.18% | 66.280 | 254 | 2.021e-01 | 1.000e+00 | -2.980 |
| abs N(0, 256) (small signal) | adaptive | 21.41% | 0.429 | 14 | 1.129e-03 | 1.538e-02 | +0.001 |
| abs N(0, 2048) (audio-like) | fixed k=8 | 86.37% | 72.976 | 254 | 3.380e-02 | 1.000e+00 | -0.101 |
| abs N(0, 2048) (audio-like) | adaptive | 54.42% | 4.651 | 62 | 1.389e-03 | 1.538e-02 | +0.006 |
| 8-bit pixels (0..255) | fixed k=8 | 86.71% | 73.939 | 254 | 2.974e-01 | 1.000e+00 | -0.006 |
| 8-bit pixels (0..255) | adaptive | 18.77% | 0.375 | 2 | 1.357e-03 | 1.538e-02 | +0.000 |
| 12-bit sensor (0..4095) | fixed k=8 | 86.71% | 74.048 | 254 | 2.428e-02 | 1.000e+00 | -0.056 |
| 12-bit sensor (0..4095) | adaptive | 55.71% | 3.719 | 14 | 1.036e-03 | 1.538e-02 | -0.006 |
| accumulator: 16-bit + 8-bit | fixed k=8 | 86.59% | 73.834 | 254 | 6.898e-03 | 1.000e+00 | +0.215 |
| accumulator: 16-bit + 8-bit | adaptive | 82.32% | 58.950 | 254 | 2.019e-03 | 1.526e-02 | +0.128 |

## Adaptive level distribution and average approximated bits

| Workload | L0 | L1 | L2 | L3 | L4 | Mean approximated bits |
|---|---|---|---|---|---|---|
| uniform 16-bit | 0.00% | 0.02% | 0.37% | 5.84% | 93.77% | 7.867 |
| log-uniform magnitude (width 1..16 bits) | 25.00% | 22.18% | 18.19% | 19.63% | 15.00% | 3.549 |
| abs N(0, 256) (small signal) | 14.54% | 85.45% | 0.01% | 0.00% | 0.00% | 1.709 |
| abs N(0, 2048) (audio-like) | 0.24% | 14.45% | 76.40% | 8.90% | 0.00% | 3.879 |
| 8-bit pixels (0..255) | 25.02% | 74.98% | 0.00% | 0.00% | 0.00% | 1.500 |
| 12-bit sensor (0..4095) | 0.10% | 6.20% | 93.71% | 0.00% | 0.00% | 3.872 |
| accumulator: 16-bit + 8-bit | 0.09% | 1.47% | 4.69% | 18.76% | 74.99% | 7.342 |
