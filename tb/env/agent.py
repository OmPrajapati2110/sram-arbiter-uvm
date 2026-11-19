"""Per-client UVM agent: sequencer + request driver + response-ready driver."""
import random

import cocotb
from cocotb.triggers import ReadOnly, RisingEdge
from pyuvm import ConfigDB, uvm_agent, uvm_component, uvm_driver, uvm_sequencer

from .items import StimKnobs


class ClientDriver(uvm_driver):
    """Drives one client's request channel and obeys the valid/ready rules:
    raise valid without waiting for ready, hold the payload stable until the
    handshake, then drop valid (or present the next item back to back)."""

    def build_phase(self):
        self.idx = ConfigDB().get(self, "", "idx")
        self.bus = ConfigDB().get(self, "", "bus")
        self.last_accept_cycle = None
        self.n_sent = 0

    async def run_phase(self):
        dut = self.bus.dut
        while True:
            item = await self.seq_item_port.get_next_item()
            for _ in range(item.idle):
                await RisingEdge(dut.clk)
            self.bus.drive_req(self.idx, 1, item.we, item.addr, item.wdata)
            while True:
                await ReadOnly()
                accepted = self.bus.bit(dut.req_ready, self.idx) == 1
                cyc = self.bus.cycle_now()
                await RisingEdge(dut.clk)
                if accepted:
                    break
            self.bus.drive_req(self.idx, 0)
            item.accept_cycle = self.last_accept_cycle = cyc
            self.n_sent += 1
            self.seq_item_port.item_done()


class RespReadyDriver(uvm_component):
    """Drives resp_ready (backpressure). Random by default, with occasional
    long stall bursts; `force_ready` drains everything at the end of a test."""

    def build_phase(self):
        self.idx = ConfigDB().get(self, "", "idx")
        self.bus = ConfigDB().get(self, "", "bus")
        self.knobs: StimKnobs = ConfigDB().get(self, "", "knobs")
        self.force_ready = False
        self._burst = 0

    async def run_phase(self):
        dut = self.bus.dut
        while True:
            await RisingEdge(dut.clk)
            k = self.knobs
            if self.force_ready:
                r = 1
            elif self._burst > 0:
                self._burst -= 1
                r = 0
            elif random.random() < k.stall_burst_prob:
                self._burst = random.randint(2, k.stall_burst_max)
                r = 0
            else:
                r = 1 if random.random() < k.resp_ready_prob else 0
            self.bus.drive_resp_ready(self.idx, r)


class ClientAgent(uvm_agent):
    def build_phase(self):
        self.seqr = uvm_sequencer("seqr", self)
        self.driver = ClientDriver("driver", self)
        self.responder = RespReadyDriver("responder", self)

    def connect_phase(self):
        self.driver.seq_item_port.connect(self.seqr.seq_item_export)
