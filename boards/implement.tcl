# From repository root: vivado -mode batch -source boards/implement.tcl -tclargs board.tcl
if {$argc != 1} { error "Supply one board configuration Tcl file" }
source [lindex $argv 0]
foreach key {part top wrapper xdc} {
  if {![info exists $key]} {error "Missing $key in board configuration"}
}
file mkdir results/implementation
read_verilog rtl/apogee.v
read_verilog -sv $wrapper
read_xdc $xdc
synth_design -top $top -part $part
opt_design
place_design
route_design
report_utilization -file results/implementation/utilization.rpt
report_timing_summary -report_unconstrained -file results/implementation/timing.rpt
report_drc -file results/implementation/drc.rpt
write_checkpoint -force results/implementation/routed.dcp
# Deliberately no programming operation. Review timing, DRC and all physical IO first.
