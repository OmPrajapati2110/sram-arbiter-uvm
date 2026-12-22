"""Scoreboard: cycle-accurate checking against the reference model.

Every cycle it checks:
  CHK_ARB     req_ready equals the round-robin model's prediction, per bank
  CHK_DATA    each response's rdata equals the model (reads) or 0 (writes)
  CHK_SPUR    no response without an accepted request
  CHK_LAT     an accepted request shows resp_valid in the next cycle
  CHK_STABLE  resp_rdata holds while resp_valid && !resp_ready
  CHK_PERF    perf_accepts / perf_conflict_cycles / perf_resp_stall_cycles match the model's counts
  CHK_DRAIN   nothing is left outstanding at end of test
"""
from collections import deque

from pyuvm import ConfigDB, uvm_subscriber

from .ref_model import MemoryModel, RRArbiterModel, bank_of


class Scoreboard(uvm_subscriber):
    MAX_PRINT = 20

    def build_phase(self):
        self.cfg = ConfigDB().get(self, "", "cfg")
        n, m = self.cfg.n_clients, self.cfg.n_banks
        self.mem = MemoryModel()
        self.arb = [RRArbiterModel(n) for _ in range(m)]
        self.expect = [deque() for _ in range(n)]   # (data or None, accept_cycle, is_read)
        self.prev = None
        self.errors = []
        self.stats = dict(accepts=0, reads=0, writes=0, checked_reads=0,
                          unknown_reads=0, responses=0, conflict_cycles=0,
                          stall_cycles=0, arb_checks=0, resets=0)
        self._perf_accepts = 0
        self._perf_conflicts = 0
        self._perf_stalls = 0

    # -------------------------------------------------------------- helpers
    def err(self, chk, msg):
        self.errors.append((chk, msg))
        if len(self.errors) <= self.MAX_PRINT:
            self.logger.error(f"{chk}: {msg}")

    def _reset(self):
        for q in self.expect:
            q.clear()
        for a in self.arb:
            a.reset()
        self._perf_accepts = 0
        self._perf_conflicts = 0
        self._perf_stalls = 0

    # ---------------------------------------------------------------- write
    def write(self, s):
        c = self.cfg
        n = c.n_clients
        p = self.prev
        self.prev = s
        if not s.rst_n:
            if p is None or p.rst_n:
                self.stats["resets"] += 1
            self._reset()
            if any(s.req_ready):
                self.err("CHK_ARB", f"cycle {s.cycle}: req_ready during reset")
            return

        # 1) perf counters reflect everything before this cycle
        if s.perf_accepts != self._perf_accepts:
            self.err("CHK_PERF", f"cycle {s.cycle}: perf_accepts={s.perf_accepts} model={self._perf_accepts}")
            self._perf_accepts = s.perf_accepts       # resync, report once
        if s.perf_conflict_cycles != self._perf_conflicts:
            self.err("CHK_PERF", f"cycle {s.cycle}: perf_conflict_cycles={s.perf_conflict_cycles} model={self._perf_conflicts}")
            self._perf_conflicts = s.perf_conflict_cycles
        if s.perf_resp_stall_cycles != self._perf_stalls:
            self.err("CHK_PERF", f"cycle {s.cycle}: perf_resp_stall_cycles={s.perf_resp_stall_cycles} "
                     f"model={self._perf_stalls}")
            self._perf_stalls = s.perf_resp_stall_cycles

        # 2) responses: stability, latency, data
        for i in range(n):
            if p is not None and p.rst_n and p.resp_valid[i] and not p.resp_ready[i]:
                if not s.resp_valid[i] or s.resp_rdata[i] != p.resp_rdata[i]:
                    self.err("CHK_STABLE", f"cycle {s.cycle} client {i}: response changed under stall "
                             f"(0x{p.resp_rdata[i]:x} -> valid={s.resp_valid[i]} 0x{s.resp_rdata[i]:x})")
            if p is not None and p.rst_n and p.req_valid[i] and p.req_ready[i] and not s.resp_valid[i]:
                self.err("CHK_LAT", f"cycle {s.cycle} client {i}: no resp_valid one cycle after accept")
            if s.resp_valid[i] and s.resp_ready[i]:
                self.stats["responses"] += 1
                if not self.expect[i]:
                    self.err("CHK_SPUR", f"cycle {s.cycle} client {i}: response with nothing outstanding")
                    continue
                exp, acc_cyc, is_rd = self.expect[i].popleft()
                if exp is None:
                    self.stats["unknown_reads"] += 1
                elif s.resp_rdata[i] != exp:
                    self.err("CHK_DATA", f"cycle {s.cycle} client {i}: rdata=0x{s.resp_rdata[i]:x} "
                             f"expected=0x{exp:x} (accepted cycle {acc_cyc})")
                elif is_rd:
                    self.stats["checked_reads"] += 1
        if any(s.resp_valid[i] and not s.resp_ready[i] for i in range(n)):
            self._perf_stalls += 1                    # counted at the next edge, like the RTL
            self.stats["stall_cycles"] += 1

        # 3) arbitration prediction
        eligible = [s.req_valid[i] and (not s.resp_valid[i] or s.resp_ready[i]) for i in range(n)]
        per_bank = {}
        for i in range(n):
            if eligible[i]:
                per_bank.setdefault(bank_of(s.req_addr[i], c.n_banks, c.map_mode), set()).add(i)
        predicted = [0] * n
        conflict = False
        for b, reqs in per_bank.items():
            if len(reqs) > 1:
                conflict = True
            w = self.arb[b].pick(reqs)
            predicted[w] = 1
            self.arb[b].update(w)
        self.stats["arb_checks"] += 1
        if predicted != list(s.req_ready):
            self.err("CHK_ARB", f"cycle {s.cycle}: req_ready={s.req_ready} predicted={predicted} "
                     f"valid={s.req_valid} addr={[hex(a) for a in s.req_addr]}")
        if conflict:
            self._perf_conflicts += 1
            self.stats["conflict_cycles"] += 1

        # 4) accepts -> update the model (different banks, so order is irrelevant)
        for i in range(n):
            if s.req_valid[i] and s.req_ready[i]:
                self.stats["accepts"] += 1
                self._perf_accepts += 1
                if len(self.expect[i]) >= 1:
                    self.err("CHK_SPUR", f"cycle {s.cycle} client {i}: accepted with a response still outstanding")
                a = s.req_addr[i]
                if s.req_we[i]:
                    self.stats["writes"] += 1
                    self.expect[i].append((0, s.cycle, False))
                    self.mem.write(a, s.req_wdata[i])
                else:
                    self.stats["reads"] += 1
                    self.expect[i].append((self.mem.read(a), s.cycle, True))

    # ---------------------------------------------------------------- end
    def check_drain(self):
        for i, q in enumerate(self.expect):
            if q:
                self.err("CHK_DRAIN", f"client {i}: {len(q)} response(s) never returned")

    def report_lines(self):
        st = self.stats
        return [
            f"Scoreboard: accepts={st['accepts']} (rd={st['reads']} wr={st['writes']}) "
            f"responses={st['responses']} checked_reads={st['checked_reads']} "
            f"unknown_reads={st['unknown_reads']} conflict_cycles={st['conflict_cycles']} "
            f"stall_cycles={st['stall_cycles']} "
            f"arb_checks={st['arb_checks']} resets={st['resets']} ERRORS={len(self.errors)}",
        ]
