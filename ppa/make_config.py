#!/usr/bin/env python3
"""
Write the LibreLane configuration for one PPA build.

All three builds share EXACTLY the same settings: the Tiny Tapeout template's
src/config.json (density, clock, hold margins, margins, PDN, CTS, linter, ...)
plus the values tt-support-tools adds for a sky130A 1x1 tile (DIE_AREA,
RT_MAX_LAYER, power pin names). The only differences are DESIGN_NAME and the
wrapper source file. No TT pin template is used, because the wrappers do not
have the TT pin interface. IO pins are placed by LibreLane's default placer.

Copyright (c) 2026 Rohan J Reddy
SPDX-License-Identifier: Apache-2.0

Usage: python ppa/make_config.py <exact|fixed|adaptive> <out_dir> [SYNTH_STRATEGY]

SYNTH_STRATEGY defaults to the tapeout setting ("AREA 0"). "DELAY 0" is the timing-driven
control experiment.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE_SOURCES = ["carry_chain.sv", "exact_adder.sv", "approx_adder.sv",
                "adaptive_classifier.sv", "adaptive_adder.sv"]


def load_tt_config():
    # src/config.json uses repeated "//" comment keys; json.load keeps the last
    # one, so drop them.
    with open(os.path.join(ROOT, "src", "config.json")) as fh:
        cfg = json.load(fh)
    return {k: v for k, v in cfg.items() if k != "//"}


def main(arch, out_dir, strategy="AREA 0"):
    os.makedirs(out_dir, exist_ok=True)
    cfg = load_tt_config()
    cfg.update({
        "DESIGN_NAME": f"ppa_{arch}",
        "VERILOG_FILES": [os.path.relpath(os.path.join(ROOT, "src", f), out_dir).replace(os.sep, "/")
                          for f in CORE_SOURCES] +
                         [os.path.relpath(os.path.join(ROOT, "ppa", "rtl", f"ppa_{arch}.sv"), out_dir).replace(os.sep, "/")],
        # tt-support-tools values for a sky130A 1x1 tile
        "DIE_AREA": [0, 0, 161.00, 111.52],
        "VDD_PIN": "VPWR",
        "GND_PIN": "VGND",
        "RT_MAX_LAYER": "met4",
        "SYNTH_STRATEGY": strategy,
    })
    cfg["VERILOG_FILES"] = ["dir::" + f for f in cfg["VERILOG_FILES"]]
    with open(os.path.join(out_dir, "config.json"), "w") as fh:
        json.dump(cfg, fh, indent=2)
    print(json.dumps(cfg, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:4])
