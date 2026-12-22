# One-command entry points. Needs: verilator (>= 5.036), python3 with
# requirements.txt, and for formal/synth the OSS CAD Suite (yosys, sby, z3).
CFG   ?= 4x4
TEST  ?= T10_RandomTest
SEED  ?= 1
J     ?= 4

.PHONY: help lint sim waves smoke regress mutate formal formal-full cov synth plot clean

help:
	@echo "make lint                     Verilator -Wall lint of RTL + SVA"
	@echo "make sim CFG=4x4 TEST=T10_RandomTest SEED=7"
	@echo "make waves CFG=4x4 TEST=T3_SameBankConflictTest   (FST in results/runs/...)"
	@echo "make smoke                    15 sims, ~1 min (what CI runs)"
	@echo "make regress SEEDS=100 J=8    full matrix: 9 configs x 13 tests x seeds"
	@echo "make mutate                   bug-injection: every mutant must be killed"
	@echo "make formal                   SymbiYosys proofs of the arbiter (N=4,8) + 3 mutants"
	@echo "make cov                      Verilator line/branch/toggle coverage"
	@echo "make synth                    Yosys arbiter scaling table"
	@echo "make plot                     conflict-study figure for the README"

lint:
	verilator --lint-only -Wall --assert -Wno-DECLFILENAME rtl/*.sv sva/scratchpad_sva.sv --top-module scratchpad_top

sim:
	python3 scripts/sim.py --cfg $(CFG) --test $(TEST) --seed $(SEED)

waves:
	python3 scripts/sim.py --cfg $(CFG) --test $(TEST) --seed $(SEED) --waves

smoke:
	python3 scripts/regress.py --tier smoke -j $(J)

SEEDS ?= 40
regress:
	python3 scripts/regress.py --tier full --seeds $(SEEDS) -j $(J)

mutate:
	python3 scripts/mutate.py

formal:
	./formal/run_formal.sh

formal-full:
	FULL=1 ./formal/run_formal.sh

cov:
	python3 scripts/code_cov.py --cfg $(CFG)

synth:
	./synth/synth_arbiter.sh

plot:
	python3 scripts/plot_study.py

clean:
	rm -rf sim_build results/runs results/regression/*/runs results/mutation/runs results/code_coverage/*/runs formal/*/
