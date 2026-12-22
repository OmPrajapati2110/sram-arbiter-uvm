# Running on a Mac (Apple Silicon)

1. Install OSS CAD Suite (Verilator >= 5.036, Yosys, SymbiYosys, z3). Download the
   newest `darwin-arm64` release from https://github.com/YosysHQ/oss-cad-suite-build/releases, then:
   ```bash
   cd ~/Downloads
   tar -xzf oss-cad-suite-darwin-arm64-*.tgz -C ~
   xattr -dr com.apple.quarantine ~/oss-cad-suite
   source ~/oss-cad-suite/environment
   verilator --version     # must be 5.036 or newer (cocotb 2.x requirement)
   ```
   If `make` or a C++ compiler is missing: `xcode-select --install`.
   Homebrew alternative: `brew install verilator yosys` (check the Verilator version).
2. Python environment:
   ```bash
   git clone https://github.com/OmPrajapati2110/sram-arbiter-uvm.git ~/sram-arbiter-uvm
   cd ~/sram-arbiter-uvm
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Run:
   ```bash
   make lint
   make sim CFG=4x4 TEST=T10_RandomTest SEED=7
   make smoke
   make waves CFG=4x4 TEST=T3_SameBankConflictTest   # FST in results/runs/4x4_T3_SameBankConflictTest_1/
   make mutate
   make formal
   ```
4. Waveforms: open the `.fst` in Surfer (https://surfer-project.org) or GTKWave.
5. In every new terminal: `source ~/oss-cad-suite/environment && source .venv/bin/activate`.

Note: this flow was verified on Linux (Verilator 5.040 and 5.054, cocotb 2.1.0, pyuvm 5.0.0).
It has not been run on macOS yet. If a step fails, please open an issue at
https://github.com/OmPrajapati2110/sram-arbiter-uvm/issues with the command and the error.
