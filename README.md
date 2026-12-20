# Banked Scratchpad Memory (SRAM arbiter): design and verification

A parameterized N-client, M-bank SRAM scratchpad (the structure of GPU shared
memory) with per-bank round-robin arbitration and valid/ready backpressure,
**verified like a production block**: a UVM testbench, SVA, cycle-accurate
reference model, functional coverage closure, mutation testing, formal proof,
and CI. Everything runs on free tools: the UVM testbench is written in Python
with [pyuvm](https://github.com/pyuvm/pyuvm) on [cocotb](https://www.cocotb.org),
and the RTL and SVA are simulated with Verilator.

![Bank-conflict study](docs/img/conflict_study.png)

## Results at a glance

| Evidence | Result |
|---|---|
| Full regression | **1,520 / 1,520 simulations pass**: 9 configs x 13 tests, up to 100 seeds each ([summary](results/regression/full/summary.md)) |
| Functional coverage | **100% in every configuration**, merged across seeds (first run: 99.4% at 32x32, closed with T13, see [before](results/regression/full_run1_before_closure.md)) |
| Mutation testing | **9 / 9 injected bugs caught**, each by named checkers ([table](results/mutation/summary.md)) |
| Formal (SymbiYosys) | Arbiter one-hot, no grant without request, work-conserving, **no starvation (wait < N)**: proved for N = 4, 8 (k-induction) and N = 16 (PDR); cover run non-vacuous; all three arbiter mutants fail as expected |
| Code coverage (4x4) | every RTL line and branch hit except one waived point, the `perf_accepts` saturation branch (needs 2^32 accepts): 53/54 line points in Verilator 5.054, which counts branches as lines; 91.8% toggle (perf-counter high bits); 100% SVA covers ([summary](results/code_coverage/4x4/summary.md)) |
| Performance self-check | measured cycles == analytical model for all 16 warp workloads, both mappings ([table](docs/conflict_study.md)) |
| Bugs found and logged | 9 (1 RTL spec issue, 5 testbench, 1 coverage, 2 tooling): [bug log](docs/bug_log.md) |

Key finding of the study: XOR swizzling turns the 32-way column read into 1 cycle,
but makes the classic padded layout (stride 33) 32-way and stride 31 31-way.
Neither mapping wins everywhere.

## What is in the repo

| Path | Contents |
|---|---|
| `rtl/` | `scratchpad_top`, `rr_arbiter`, `bank_mapper`, `sram_bank`, `resp_slot` (+ `BUG_*` injection hooks) |
| `sva/scratchpad_sva.sv` | 11 assertions + 6 covers, attached with `bind` |
| `tb/env/` | pyuvm environment: agents, drivers, monitor, scoreboard, reference model, coverage |
| `tb/test_scratchpad.py` | 13 tests (T1-T13) |
| `scripts/` | `sim.py` (one run), `regress.py`, `mutate.py`, `code_cov.py`, `cov_report.py`, `plot_study.py` |
| `formal/` | SymbiYosys proofs of the arbiter, cover check, formal mutants |
| `synth/` | Yosys arbiter area / depth scaling |
| `docs/` | [spec](docs/spec.md), [verification plan](docs/verification_plan.md), [testbench architecture](docs/testbench_architecture.md), [bug log](docs/bug_log.md), [conflict study](docs/conflict_study.md), [interview guide](docs/interview_guide.md), [run on Mac](docs/run_on_mac.md) |
| `.github/workflows/ci.yml` | lint + smoke + mutation + formal on every push; full regression nightly |

## Quick start (macOS Apple Silicon or Linux)

```bash
git clone https://github.com/OmPrajapati2110/sram-arbiter-uvm.git && cd sram-arbiter-uvm
# 1. Tools: OSS CAD Suite (Verilator >= 5.036, Yosys, SymbiYosys, z3)
#    https://github.com/YosysHQ/oss-cad-suite-build/releases  (darwin-arm64)
source <oss-cad-suite>/environment
# 2. Python
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
# 3. Run
make lint
make sim CFG=4x4 TEST=T10_RandomTest SEED=7
make waves CFG=4x4 TEST=T3_SameBankConflictTest   # then open the .fst in Surfer/GTKWave
make smoke          # ~1 min
make regress SEEDS=100 J=8
make mutate
make formal
make cov
```

Configs: `2x2, 2x2_xor, 3x2, 4x4, 4x4_xor, 8x4, 8x8_xor, 32x32, 32x32_xor`
(clients x banks; `_xor` = XOR swizzle). Defined in `scripts/sim.py`.

## Verification approach (short version)

1. **Spec first** ([docs/spec.md](docs/spec.md)): 9 numbered rules; every rule
   maps to checkers, coverage and tests in the [verification plan](docs/verification_plan.md).
2. **Reference model predicts every cycle**, not just data: which client each
   bank grants, latency, and the perf counters.
3. **SVA bound to the DUT** checks protocol rules in every simulation.
4. **Coverage-driven**: coverage merged per configuration; the first full
   regression showed holes at 32x32, closed with a targeted test (T13).
5. **Checkers are tested**: 9 realistic injected bugs, all caught.
6. **Formal** proves arbiter starvation freedom for all input sequences
   (N = 4, 8, 16), with a cover run and three mutants to rule out vacuous proofs.

## Limitations (stated honestly)

* One outstanding request per client; in-order responses.
* Behavioral SRAM, no ECC, no byte enables.
* Formal covers the arbiter only (open-source Yosys cannot parse the top's packed
  2-D ports); the top is covered by simulation + SVA.
* Synthesis numbers are generic-gate counts and logic depth from Yosys, not timing.

## License

MIT. See [LICENSE](LICENSE).
