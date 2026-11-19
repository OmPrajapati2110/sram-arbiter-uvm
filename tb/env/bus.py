"""Pin-level access to the packed DUT ports.

All clients share packed vectors (req_valid[N-1:0], req_addr[N-1:0][A-1:0]...).
If every driver wrote its own bit directly, the last write in a timestep would
clobber the others. So drivers update per-client shadow values here and the
bus writes whole vectors.
"""
from cocotb.utils import get_sim_time

CLK_PERIOD_NS = 10


class PinBus:
    def __init__(self, dut, cfg):
        self.dut, self.cfg = dut, cfg
        n = cfg.n_clients
        self.valid = [0] * n
        self.we = [0] * n
        self.addr = [0] * n
        self.wdata = [0] * n
        self.resp_ready = [0] * n
        self.flush_req()
        self.flush_resp()

    @staticmethod
    def _pack(vals, width):
        v = 0
        for i, x in enumerate(vals):
            v |= (x & ((1 << width) - 1)) << (i * width)
        return v

    def flush_req(self):
        c, d = self.cfg, self.dut
        d.req_valid.value = self._pack(self.valid, 1)
        d.req_we.value = self._pack(self.we, 1)
        d.req_addr.value = self._pack(self.addr, c.addr_w)
        d.req_wdata.value = self._pack(self.wdata, c.data_w)

    def flush_resp(self):
        self.dut.resp_ready.value = self._pack(self.resp_ready, 1)

    def drive_req(self, i, valid, we=None, addr=None, wdata=None):
        self.valid[i] = valid
        if we is not None:
            self.we[i], self.addr[i], self.wdata[i] = we, addr, wdata
        self.flush_req()

    def drive_resp_ready(self, i, r):
        self.resp_ready[i] = r
        self.flush_resp()

    # ------------------------------------------------------------- sampling
    def bit(self, sig, i):
        return (int(sig.value) >> i) & 1

    @staticmethod
    def unpack(val, n, width):
        m = (1 << width) - 1
        return [(val >> (i * width)) & m for i in range(n)]

    @staticmethod
    def cycle_now():
        return int(get_sim_time(unit="ns")) // CLK_PERIOD_NS
