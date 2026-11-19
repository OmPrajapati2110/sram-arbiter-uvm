#!/usr/bin/env bash
# Arbiter area / logic-depth scaling with Yosys (generic gates, no liberty).
# Writes synth/results.md.
set -e
cd "$(dirname "$0")"
echo "| N | Cells | Flip-flops | Longest path (gates) |" > results.md
echo "|---|---|---|---|" >> results.md
for n in 2 4 8 16 32; do
  log=$(yosys -p "read_verilog -sv ../rtl/rr_arbiter.sv; chparam -set N $n rr_arbiter; synth -top rr_arbiter -flatten; abc -g AND,NAND,OR,NOR,XOR,XNOR,MUX; opt_clean; stat; ltp -noff" 2>&1)
  cells=$(echo "$log" | grep "Number of cells" | tail -1 | awk '{print $NF}')
  ffs=$(echo "$log" | grep -E '[$]_DFF' | tail -1 | awk '{print $NF}')
  ltp=$(echo "$log" | grep -m1 "Longest topological path" | grep -oE "length=[0-9]+" | cut -d= -f2)
  echo "| $n | $cells | $ffs | $ltp |" >> results.md
done
cat results.md
