# Copyright (c) 2026 Rohan J Reddy
# SPDX-License-Identifier: Apache-2.0
#
# OpenROAD/OpenSTA analysis of one routed PPA build.
# Environment: LIB, ODB (routed database from LibreLane), SPEF, SDC, OUT, optionally VCD.
#   - register-to-register critical path (setup, max delay)
#   - power: vectorless (default activity) or VCD-annotated if VCD is set
read_db $::env(ODB)
read_liberty $::env(LIB)
read_spef $::env(SPEF)
read_sdc $::env(SDC)

if {[info exists ::env(VCD)] && $::env(VCD) ne ""} {
  read_vcd -scope tb/dut $::env(VCD)
  report_power -digits 9 > $::env(OUT).power.rpt
  report_power -instances [get_cells *] -digits 9 > $::env(OUT).inst.rpt
  catch {report_activity_annotation > $::env(OUT).annotation.rpt}
} else {
  report_power -digits 9 > $::env(OUT).power.rpt
  report_power -instances [get_cells *] -digits 9 > $::env(OUT).inst.rpt
  # instance -> cell master, to separate adder logic from flip-flops, clock
  # tree and the flow's timing-repair buffers
  set fh [open $::env(OUT).cells.txt w]
  foreach c [get_cells *] { puts $fh "[get_full_name $c] [get_property $c ref_name]" }
  close $fh
  report_checks -path_delay max -from [all_registers -clock_pins] -to [all_registers -data_pins] \
    -format full_clock_expanded -fields {slew cap fanout} -digits 4 > $::env(OUT).reg2reg.rpt
  report_checks -path_delay max -digits 4 > $::env(OUT).worst.rpt
}
exit
