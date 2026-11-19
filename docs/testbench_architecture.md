# Testbench architecture

```
                         uvm_test (T1..T13)  -- picks sequences, knobs, checks
                                |
                         ScratchpadEnv
   +------------------+---------+----------+----------------------+
   | ClientAgent x N  |   BusMonitor       |  Scoreboard          |  CoverageCollector
   |  sequencer       |   (all ports,      |  + reference model   |  (functional coverage,
   |  ClientDriver ---+--> one snapshot  --+--> RR arbiter model  |   JSON per run, merged
   |  RespReadyDriver |    per cycle)      |    memory model      |   by the regression)
   +--------+---------+                    +----------------------+
            |  PinBus (packs per-client values into the DUT's packed vectors)
            v
    scratchpad_top  <-- bind --  scratchpad_sva (11 assertions, 6 covers)
```

## Components (tb/env/)

| File | UVM role | What it does |
|---|---|---|
| `items.py` | `uvm_sequence_item` + knobs | request item; `randomize()` implements the constraints (SV equivalents in comments) |
| `sequences.py` | sequences, virtual sequence | `RandomSeq`, `DirectedSeq`, `WarpBatchSeq` (all clients issue in the same cycle) |
| `agent.py` | agent, driver | `ClientDriver` obeys valid/ready; `RespReadyDriver` creates backpressure and stall bursts |
| `monitor.py` | monitor | samples every port once per cycle after the edge settles (`ReadOnly`) |
| `scoreboard.py` | scoreboard | 7 checker families (CHK_ARB, DATA, SPUR, LAT, STABLE, PERF, DRAIN) |
| `ref_model.py` | predictor | mapping, round-robin arbiter model, memory model, conflict-degree model |
| `cov_collector.py`, `coverage.py` | coverage | covergroup / coverpoint / cross in Python, sized to the config |
| `bus.py` | (interface) | the "virtual interface": all pin access goes through here |

## Design decisions worth explaining in an interview

* **One bus monitor instead of one per agent.** Predicting arbitration needs every
  client's request in the same cycle. Per-agent monitors would need a merge
  stage; one monitor is simpler and still feeds the scoreboard and coverage
  through an analysis port.
* **The scoreboard predicts `req_ready` exactly**, not just data. That is what
  catches subtle arbiter bugs (`BUG_ARB_SKIP`) that never corrupt data.
* **Preload.** Real SRAM powers up with garbage, so random tests first write every
  word through the front door. After that every read is data-checked
  (`unknown_reads=0` in the logs).
* **Sampling discipline.** Drivers change inputs right after a rising edge; the
  monitor samples in the `ReadOnly` phase of the same time step, so it sees the
  settled values that the next edge will act on. No races.
* **Why pyuvm and not SystemVerilog UVM.** Open-source simulators cannot run SV
  UVM well. pyuvm implements the same IEEE 1800.2 class library (phases, factory,
  ConfigDB, TLM analysis ports, sequencers) in Python, so the structure maps 1:1
  to an SV UVM bench. Porting to VCS/Xcelium is mostly syntax.
