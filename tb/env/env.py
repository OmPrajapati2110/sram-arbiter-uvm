"""UVM environment: N client agents + bus monitor + scoreboard + coverage."""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge
from pyuvm import ConfigDB, uvm_env

from .agent import ClientAgent
from .bus import CLK_PERIOD_NS, PinBus
from .cov_collector import CoverageCollector
from .items import StimKnobs
from .monitor import BusMonitor
from .scoreboard import Scoreboard


class ScratchpadEnv(uvm_env):
    def build_phase(self):
        self.cfg = ConfigDB().get(self, "", "cfg")
        self.bus = ConfigDB().get(self, "", "bus")
        self.knobs = [StimKnobs() for _ in range(self.cfg.n_clients)]
        self.agents = []
        for i in range(self.cfg.n_clients):
            ConfigDB().set(self, f"agent{i}*", "idx", i)
            ConfigDB().set(self, f"agent{i}*", "knobs", self.knobs[i])
            self.agents.append(ClientAgent(f"agent{i}", self))
        self.monitor = BusMonitor("monitor", self)
        self.scoreboard = Scoreboard("scoreboard", self)
        self.coverage = CoverageCollector("coverage", self)

    def connect_phase(self):
        self.monitor.ap.connect(self.scoreboard.analysis_export)
        self.monitor.ap.connect(self.coverage.analysis_export)

    # ------------------------------------------------------------ utilities
    async def start_clock_and_reset(self, cycles=5):
        dut = self.bus.dut
        cocotb.start_soon(Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start())
        dut.rst_n.value = 0
        await ClockCycles(dut.clk, cycles)
        dut.rst_n.value = 1
        await RisingEdge(dut.clk)

    async def pulse_reset(self, cycles=3):
        dut = self.bus.dut
        dut.rst_n.value = 0
        await ClockCycles(dut.clk, cycles)
        dut.rst_n.value = 1

    def set_knobs(self, **kw):
        for k in self.knobs:
            for key, v in kw.items():
                setattr(k, key, v)

    async def drain(self, max_cycles=200):
        for a in self.agents:
            a.responder.force_ready = True
            a.responder._burst = 0
        dut = self.bus.dut
        for _ in range(max_cycles):
            await RisingEdge(dut.clk)
            if not any(self.bus.valid) and not any(self.scoreboard.expect):
                break
        await ClockCycles(dut.clk, 3)
        for a in self.agents:
            a.responder.force_ready = False
