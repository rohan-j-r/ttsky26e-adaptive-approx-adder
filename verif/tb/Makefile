# Self-checking SystemVerilog testbench for the arithmetic cores.
#   make        -> compile with Icarus Verilog (-g2012) and run
SRC := ../../src
RTL := $(SRC)/carry_chain.sv $(SRC)/exact_adder.sv $(SRC)/approx_adder.sv \
       $(SRC)/adaptive_classifier.sv $(SRC)/adaptive_adder.sv

all: run

tb_adders.vvp: tb_adders.sv $(RTL)
	iverilog -g2012 -Wall -o $@ -s tb_adders $(RTL) tb_adders.sv

run: tb_adders.vvp
	vvp -n tb_adders.vvp | tee tb_adders.log
	@grep -q "TB_RESULT: PASS" tb_adders.log

clean:
	rm -f tb_adders.vvp tb_adders.log

.PHONY: all run clean
