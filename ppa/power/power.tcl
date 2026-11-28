# Copyright (c) 2026 Rohan J Reddy
# SPDX-License-Identifier: Apache-2.0
#
# OpenROAD/OpenSTA analysis of one routed PPA build.
# Environment: LIB, NETLIST, TOP, SPEF, SDC, OUT, and optionally VCD.
#   - register-to-register critical path (setup, max delay)
#   - power: vectorless (default activity) or VCD-annotated if VCD is set
read_liberty $::env(LIB)
read_verilog $::env(NETLIST)
link_design $::env(TOP)
read_spef $::env(SPEF)
read_sdc $::env(SDC)

if {[info exists ::env(VCD)] && $::env(VCD) ne ""} {
  read_vcd -scope tb/dut $::env(VCD)
  report_power -digits 9 > $::env(OUT).power.rpt
  catch {report_activity_annotation > $::env(OUT).annotation.rpt}
} else {
  report_power -digits 9 > $::env(OUT).power.rpt
  report_checks -path_delay max -from [all_registers -clock_pins] -to [all_registers -data_pins] \
    -format full_clock_expanded -fields {slew cap fanout} -digits 4 > $::env(OUT).reg2reg.rpt
  report_checks -path_delay max -digits 4 > $::env(OUT).worst.rpt
}
exit
