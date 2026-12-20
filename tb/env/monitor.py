"""Bus monitor: one snapshot of every port per clock cycle.

A single monitor sees all clients in the same cycle, which the scoreboard needs
to predict arbitration exactly (who should win each bank this cycle).
"""
from dataclasses import dataclass
from typing import List

from cocotb.triggers import ReadOnly, RisingEdge
from pyuvm import ConfigDB, uvm_analysis_port, uvm_monitor


@dataclass
class CycleSample:
    cycle: int
    rst_n: int
    req_valid: List[int]
    req_ready: List[int]
    req_we: List[int]
    req_addr: List[int]
    req_wdata: List[int]
    resp_valid: List[int]
    resp_ready: List[int]
    resp_rdata: List[int]
    perf_accepts: int
    perf_conflict_cycles: int
    perf_resp_stall_cycles: int


class BusMonitor(uvm_monitor):
    def build_phase(self):
        self.ap = uvm_analysis_port("ap", self)
        self.bus = ConfigDB().get(self, "", "bus")
        self.cfg = ConfigDB().get(self, "", "cfg")
        self.cycle = 0

    async def run_phase(self):
        d, c, u = self.bus.dut, self.cfg, self.bus.unpack
        n = c.n_clients
        while True:
            await RisingEdge(d.clk)
            await ReadOnly()
            self.cycle = self.bus.cycle_now()
            s = CycleSample(
                cycle=self.cycle,
                rst_n=int(d.rst_n.value),
                req_valid=u(int(d.req_valid.value), n, 1),
                req_ready=u(int(d.req_ready.value), n, 1),
                req_we=u(int(d.req_we.value), n, 1),
                req_addr=u(int(d.req_addr.value), n, c.addr_w),
                req_wdata=u(int(d.req_wdata.value), n, c.data_w),
                resp_valid=u(int(d.resp_valid.value), n, 1),
                resp_ready=u(int(d.resp_ready.value), n, 1),
                resp_rdata=u(int(d.resp_rdata.value), n, c.data_w),
                perf_accepts=int(d.perf_accepts.value),
                perf_conflict_cycles=int(d.perf_conflict_cycles.value),
                perf_resp_stall_cycles=int(d.perf_resp_stall_cycles.value),
            )
            self.ap.write(s)
