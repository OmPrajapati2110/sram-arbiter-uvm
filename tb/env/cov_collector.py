"""Functional coverage collector (the verification plan's coverage model).

Bins are sized from the configuration, so 2x2 and 32x32 runs each have their
own complete coverage model.
"""
from pyuvm import ConfigDB, uvm_subscriber

from .coverage import Coverpoint, Covergroup, Cross
from .ref_model import bank_of


def degree_bins(n):
    """Conflict-degree bins: 1, 2, 3-4, 5-8, ... up to n."""
    bins, lo = ["1"], 2
    while lo <= n:
        hi = min(2 * (lo - 1), n)
        bins.append(f"{lo}" if lo == hi else f"{lo}-{hi}")
        lo = hi + 1
    return bins


def bin_of(value, bins):
    for b in bins:
        if "-" in b:
            lo, hi = map(int, b.split("-"))
            if lo <= value <= hi:
                return b
        elif value == int(b.rstrip("+")) or (b.endswith("+") and value >= int(b[:-1])):
            return b
    return None


class CoverageCollector(uvm_subscriber):
    def build_phase(self):
        c = self.cfg = ConfigDB().get(self, "", "cfg")
        n, m = c.n_clients, c.n_banks
        g = self.cg = Covergroup(f"scratchpad_{c.name}")
        clients, banks = list(range(n)), list(range(m))
        g.add(Cross("access_cxbxop", clients, banks, ["RD", "WR"],
                    desc="every client reads and writes every bank"))
        self.deg_bins = degree_bins(n)
        g.add(Coverpoint("conflict_degree", self.deg_bins,
                         desc="number of clients fighting for one bank in a cycle"))
        self.wait_bins = ["0", "1"] + ([f"2-{n - 2}" if n > 4 else "2"] if n > 3 else []) + ([str(n - 1)] if n > 2 else [])
        g.add(Coverpoint("arb_wait", self.wait_bins,
                         desc="cycles a client waited for its grant (N-1 = worst case)"))
        self.stall_bins = ["0", "1", "2-5", "6+"]
        g.add(Coverpoint("resp_stall", self.stall_bins, desc="response backpressure length"))
        par = [str(k) for k in range(1, min(n, m) + 1)]
        g.add(Coverpoint("parallel_accepts", par, desc="requests accepted in the same cycle"))
        g.add(Cross("b2b_accept", clients, ["yes"], desc="client accepted two cycles in a row"))
        g.add(Cross("drain_and_issue", clients, ["yes"], desc="response drained and new request accepted same cycle"))
        g.add(Coverpoint("hazard", ["RAW_next_cycle", "WAW_next_cycle", "WAR_next_cycle"],
                         desc="same address touched in consecutive cycles"))
        g.add(Coverpoint("addr_corner", ["addr_0", "addr_max"], desc="address extremes"))
        g.add(Coverpoint("reset", ["reset_idle", "reset_with_pending_resp"], desc="reset scenarios"))

        self._wait = [0] * n
        self._stall = [0] * n
        self._prev_acc = [0] * n
        self._prev_ops = {}       # addr -> 'RD'/'WR' accepted last cycle
        self._prev_resp_valid = False

    def write(self, s):
        c, g, n = self.cfg, self.cg, self.cfg.n_clients
        if not s.rst_n:
            g["reset"].sample("reset_with_pending_resp" if self._prev_resp_valid else "reset_idle")
            self._wait = [0] * n
            self._stall = [0] * n
            self._prev_acc = [0] * n
            self._prev_ops = {}
            self._prev_resp_valid = False
            return
        self._prev_resp_valid = any(s.resp_valid)

        eligible = [s.req_valid[i] and (not s.resp_valid[i] or s.resp_ready[i]) for i in range(n)]
        counts = {}
        for i in range(n):
            if eligible[i]:
                b = bank_of(s.req_addr[i], c.n_banks, c.map_mode)
                counts[b] = counts.get(b, 0) + 1
        for v in counts.values():
            g["conflict_degree"].sample(bin_of(v, self.deg_bins))

        ops_now, n_acc = {}, 0
        for i in range(n):
            acc = s.req_valid[i] and s.req_ready[i]
            if acc:
                n_acc += 1
                a, op = s.req_addr[i], ("WR" if s.req_we[i] else "RD")
                g["access_cxbxop"].sample((i, bank_of(a, c.n_banks, c.map_mode), op))
                g["arb_wait"].sample(bin_of(self._wait[i], self.wait_bins))
                if self._prev_acc[i]:
                    g["b2b_accept"].sample((i, "yes"))
                if s.resp_valid[i] and s.resp_ready[i]:
                    g["drain_and_issue"].sample((i, "yes"))
                if a == 0:
                    g["addr_corner"].sample("addr_0")
                if a == c.words - 1:
                    g["addr_corner"].sample("addr_max")
                prev = self._prev_ops.get(a)
                if prev == "WR":
                    g["hazard"].sample("RAW_next_cycle" if op == "RD" else "WAW_next_cycle")
                elif prev == "RD" and op == "WR":
                    g["hazard"].sample("WAR_next_cycle")
                ops_now[a] = op
                self._wait[i] = 0
            elif eligible[i]:
                self._wait[i] += 1
            self._prev_acc[i] = acc

            if s.resp_valid[i] and not s.resp_ready[i]:
                self._stall[i] += 1
            elif s.resp_valid[i] and s.resp_ready[i]:
                st = self._stall[i]
                g["resp_stall"].sample("6+" if st >= 6 else bin_of(st, self.stall_bins))
                self._stall[i] = 0
        if n_acc:
            g["parallel_accepts"].sample(str(n_acc))
        self._prev_ops = ops_now
