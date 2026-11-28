#!/usr/bin/env python3
"""
Merge the binned exhaustive-sweep output of exhaustive_error.c and evaluate
candidate magnitude classifiers *exactly* over all 2^32 (A, B) pairs.

Copyright (c) 2026 Rohan J Reddy
SPDX-License-Identifier: Apache-2.0

Usage:  python analyze_policies.py [--json expected.json] part0.bin part1.bin ... > results/report.md

--json writes the exact integer statistics of the fixed (k=8) adder and of the
selected adaptive policy (LOD, r=6). verif/exhaustive/merge_stats.py compares
them against the Verilator RTL sweep.
"""
import sys
import numpy as np

NBIN, NLVL = 4096, 4
K = [0, 2, 4, 6, 8]                       # approximated low bits per level L0..L4
TOTAL = 1 << 32

bin_dt = np.dtype([
    ("cnt", "<u8"), ("nz", "<u8", NLVL), ("sum_err", "<i8", NLVL),
    ("sum_abs", "<u8", NLVL), ("sum_rel", "<f8", NLVL), ("max_rel", "<f8", NLVL),
    ("max_abs", "<u4", NLVL), ("pad", "<u4"),
], align=True)  # matches the C struct layout
assert bin_dt.itemsize == 192


def load(paths):
    acc = None
    for p in paths:
        d = np.fromfile(p, dtype=bin_dt).reshape(2, NBIN)
        if acc is None:
            acc = {f: d[f].astype(np.float64 if f in ("sum_rel", "max_rel") else np.int64)
                   for f in bin_dt.names}
        else:
            for f in bin_dt.names:
                if f.startswith("max"):
                    acc[f] = np.maximum(acc[f], d[f])
                else:
                    acc[f] = acc[f] + d[f]
    return acc  # each array shape (2, NBIN[, NLVL]); index 0 = (A|B), 1 = max(A,B)


def thresholds(policy, r):
    """Return T[1..4] (T[0] unused): level l is selected when key >= T[l]."""
    T = [0]
    for k in K[1:]:
        t = (2 ** k - 2) * 2 ** r          # conservative bound: |E| <= 2^k-2, S >= key
        if policy == "LOD":                # round up to a power of two -> OR of upper bits
            t = 1 << int(np.ceil(np.log2(t)))
        T.append(min(t, 1 << 16))          # >= 2^16 means "never selected"
    return T


def level_per_bin(T):
    lo = np.arange(NBIN) << 4              # smallest key value in each bin
    lvl = np.zeros(NBIN, dtype=int)
    for l in range(1, 5):
        assert T[l] % 16 == 0 or T[l] >= 1 << 16, "threshold must be a multiple of 16"
        lvl[lo >= T[l]] = l
    return lvl


def evaluate(acc, key, T):
    """key 0 -> classify on (A|B); key 1 -> classify on max(A,B)."""
    lvl = level_per_bin(T)
    res = {"cover": np.zeros(5), "nz": 0, "sum_abs": 0, "sum_err": 0, "sum_rel": 0.0,
           "max_rel": 0.0, "max_abs": 0, "per_level": []}
    for l in range(5):
        sel = lvl == l
        c = int(acc["cnt"][key][sel].sum())
        res["cover"][l] = c / TOTAL
        if l == 0 or c == 0:
            res["per_level"].append((l, c, 0, 0, 0.0, 0, 0.0, 0.0))
            continue
        j = l - 1
        nz = int(acc["nz"][key][sel, j].sum())
        sa = int(acc["sum_abs"][key][sel, j].sum())
        se = int(acc["sum_err"][key][sel, j].sum())
        sr = float(acc["sum_rel"][key][sel, j].sum())
        mr = float(acc["max_rel"][key][sel, j].max())
        ma = int(acc["max_abs"][key][sel, j].max())
        res["nz"] += nz; res["sum_abs"] += sa; res["sum_err"] += se; res["sum_rel"] += sr
        res["max_rel"] = max(res["max_rel"], mr); res["max_abs"] = max(res["max_abs"], ma)
        res["per_level"].append((l, c, nz, sa / c, sr / c, ma, mr, se / c))
    return res


def expected_stats(acc):
    """Exact integer statistics (plus float rel-error sums) for cross-checking the RTL."""
    def pack(key, sel, j):
        return {"cnt": int(acc["cnt"][key][sel].sum()),
                "nz": int(acc["nz"][key][sel, j].sum()),
                "sum_abs": int(acc["sum_abs"][key][sel, j].sum()),
                "sum_err": int(acc["sum_err"][key][sel, j].sum()),
                "max_abs": int(acc["max_abs"][key][sel, j].max()) if sel.any() else 0,
                "sum_rel": float(acc["sum_rel"][key][sel, j].sum()),
                "max_rel": float(acc["max_rel"][key][sel, j].max()) if sel.any() else 0.0}
    allbins = np.ones(NBIN, dtype=bool)
    out = {"fixed_k8": pack(0, allbins, 3), "adaptive_lod_r6": {}}
    lvl = level_per_bin(thresholds("LOD", 6))
    for l in range(5):
        sel = lvl == l
        if l == 0:
            out["adaptive_lod_r6"]["0"] = {"cnt": int(acc["cnt"][0][sel].sum()), "nz": 0, "sum_abs": 0,
                                           "sum_err": 0, "max_abs": 0, "sum_rel": 0.0, "max_rel": 0.0}
        else:
            out["adaptive_lod_r6"][str(l)] = pack(0, sel, l - 1)
    return out


def main(argv):
    json_path = None
    if argv and argv[0] == "--json":
        json_path, argv = argv[1], argv[2:]
    paths = argv
    acc = load(paths)
    if json_path:
        import json
        with open(json_path, "w") as fh:
            json.dump(expected_stats(acc), fh, indent=1)
    assert int(acc["cnt"][0].sum()) == TOTAL and int(acc["cnt"][1].sum()) == TOTAL
    out = print

    out("# Exhaustive error analysis (all 2^32 operand pairs)\n")
    out("Generated by `analysis/analyze_policies.py` from `analysis/exhaustive_error.c`.\n")

    # ---- 1. fixed approximation levels over the whole input space -------------------
    out("## 1. Fixed approximation level applied to every input pair\n")
    out("| Level | k (approx bits) | Bound 2^k-2 | Max abs err | Error rate | Mean abs err | Mean signed err | Mean rel err | Max rel err |")
    out("|---|---|---|---|---|---|---|---|---|")
    out("| L0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |")
    for j in range(NLVL):
        k = K[j + 1]
        nz = acc["nz"][0][:, j].sum(); sa = acc["sum_abs"][0][:, j].sum()
        se = acc["sum_err"][0][:, j].sum(); sr = acc["sum_rel"][0][:, j].sum()
        out(f"| L{j+1} | {k} | {2**k-2} | {acc['max_abs'][0][:, j].max()} | {nz/TOTAL:.4%} | "
            f"{sa/TOTAL:.4f} | {se/TOTAL:+.4f} | {sr/TOTAL:.3e} | {acc['max_rel'][0][:, j].max():.4f} |")
    out("")

    # ---- 2. relative error versus magnitude class (leading one of A|B) ------------
    out("## 2. Worst-case relative error vs. magnitude class m = msb(A|B)\n")
    out("Absolute error depends only on the low k bits; relative error falls with magnitude.\n")
    out("| m | (A\\|B) range | pairs | L1 max rel | L2 max rel | L3 max rel | L4 max rel | L4 mean rel |")
    out("|---|---|---|---|---|---|---|---|")
    lo = np.arange(NBIN) << 4
    for m in range(4, 16):
        sel = (lo >= (1 << m)) & (lo < (1 << (m + 1)))
        c = acc["cnt"][0][sel].sum()
        mr = [acc["max_rel"][0][sel, j].max() for j in range(NLVL)]
        mean4 = acc["sum_rel"][0][sel, 3].sum() / c
        out(f"| {m} | [{1<<m}, {(1<<(m+1))-1}] | {c} | " +
            " | ".join(f"{x:.2e}" for x in mr) + f" | {mean4:.2e} |")
    out("")

    # ---- 3. classifier comparison --------------------------------------------------
    out("## 3. Classifier comparison (policy guarantees max rel err <= 2^-r)\n")
    out("* **LOD**  : thresholds rounded up to powers of two on (A|B) -> pure OR of upper bits.")
    out("* **MAXCMP**: max(A,B) >= T, T = (2^k-2)*2^r, i.e. (A>=T)|(B>=T): two constant comparators per level.")
    out("* **ORCMP** : (A|B) >= T, same T; valid because A+B >= A|B >= max(A,B). One constant comparator per level.\n")
    out("| r | policy | T1,T2,T3,T4 | cover L0/L1/L2/L3/L4 | approx bits (mean) | error rate | mean abs err | mean rel err | max rel err (measured) | bound 2^-r |")
    out("|---|---|---|---|---|---|---|---|---|---|")
    for r in range(3, 9):
        for pol, key in (("LOD", 0), ("MAXCMP", 1), ("ORCMP", 0)):
            T = thresholds(pol, r)
            res = evaluate(acc, key, T)
            mean_bits = float(np.dot(res["cover"], K))
            out(f"| {r} | {pol} | {','.join(map(str, T[1:]))} | "
                + "/".join(f"{c:.3f}" for c in res["cover"]) +
                f" | {mean_bits:.3f} | {res['nz']/TOTAL:.4%} | {res['sum_abs']/TOTAL:.3f} | "
                f"{res['sum_rel']/TOTAL:.3e} | {res['max_rel']:.3e} | {2.0**-r:.3e} |")
    out("")

    # ---- 4. per-class statistics of the chosen design -----------------------------
    for pol, key, r in (("ORCMP", 0, 6), ("LOD", 0, 6)):
        T = thresholds(pol, r)
        res = evaluate(acc, key, T)
        out(f"## 4. Per-level statistics: {pol}, r = {r}, thresholds {T[1:]}\n")
        out("| Level | k | pairs | coverage | error rate in class | mean abs err | mean signed err | max abs err | mean rel err | max rel err |")
        out("|---|---|---|---|---|---|---|---|---|---|")
        for (l, c, nz, mabs, mrel, maxa, maxr, mse) in res["per_level"]:
            rate = nz / c if c else 0
            out(f"| L{l} | {K[l]} | {c} | {c/TOTAL:.4%} | {rate:.4%} | {mabs:.4f} | {mse:+.4f} | {maxa} | {mrel:.3e} | {maxr:.3e} |")
        out("")


if __name__ == "__main__":
    main(sys.argv[1:])
