"""pyuvm tests for the banked scratchpad.

Each class is one UVM test and one cocotb test. IDs (T1..T12) match
docs/verification_plan.md. Select with COCOTB_TEST_FILTER or the regression
script; configuration comes from the runner (see scripts/sim.py).
"""
import csv
import os
import random

import cocotb
from cocotb.triggers import ClockCycles, RisingEdge
from pyuvm import ConfigDB, test, uvm_test

from env.bus import PinBus
from env.config import TbConfig
from env.env import ScratchpadEnv
from env.ref_model import bank_of, conflict_degree
from env.sequences import DirectedSeq, RandomSeq, WarpBatchSeq, run_parallel, warp_workloads


def n_items(default=200):
    return int(os.environ.get("N_ITEMS", default))


class BaseTest(uvm_test):
    """Builds the env, resets, runs stimulus(), drains, then checks."""

    def build_phase(self):
        dut = cocotb.top
        self.cfg = TbConfig.from_dut(dut)
        self.bus = PinBus(dut, self.cfg)
        ConfigDB().set(None, "*", "cfg", self.cfg)
        ConfigDB().set(None, "*", "bus", self.bus)
        self.env = ScratchpadEnv("env", self)
        self.test_errors = []

    async def run_phase(self):
        self.raise_objection()
        self.logger.info(f"config {self.cfg.name}, seed {cocotb.RANDOM_SEED}")
        await self.env.start_clock_and_reset()
        if self.PRELOAD:
            await self.preload()
        await self.stimulus()
        await self.env.drain()
        self.post_drain_checks()
        self.drop_objection()

    # Real SRAM powers up with garbage, so reads of never-written words cannot
    # be checked. Tests with PRELOAD write every word first (front door, all
    # clients in parallel) so that every later read is data-checked.
    PRELOAD = False

    async def preload(self):
        n, w, mask = self.cfg.n_clients, self.cfg.words, (1 << self.cfg.data_w) - 1
        await self.run_on({i: DirectedSeq(f"pre{i}", [(1, a, random.getrandbits(32) & mask, 0)
                                                     for a in range(i, w, n)]) for i in range(n)})

    async def stimulus(self):
        raise NotImplementedError

    def post_drain_checks(self):
        pass

    # helpers -------------------------------------------------------------
    def agent(self, i):
        return self.env.agents[i]

    async def run_on(self, per_client_seqs):
        await run_parallel([(s, self.agent(i).seqr) for i, s in per_client_seqs.items()])

    def fail(self, msg):
        self.test_errors.append(msg)
        self.logger.error(msg)

    def bank_addrs(self, bank, count):
        """`count` distinct addresses that all map to `bank`."""
        out = [a for a in range(self.cfg.words)
               if bank_of(a, self.cfg.n_banks, self.cfg.map_mode) == bank]
        return out[:count]

    # end of test ---------------------------------------------------------
    def check_phase(self):
        self.env.scoreboard.check_drain()

    def report_phase(self):
        sb, cov = self.env.scoreboard, self.env.coverage
        for line in sb.report_lines() + cov.cg.summary_lines():
            self.logger.info(line)
        out = os.environ.get("COV_OUT")
        if out:
            cov.cg.save(out, {"test": type(self).__name__, "seed": cocotb.RANDOM_SEED,
                              "cfg": self.cfg.name})

    def final_phase(self):
        errs = len(self.env.scoreboard.errors) + len(self.test_errors)
        assert errs == 0, f"{errs} checker error(s); first: " + str(
            (self.env.scoreboard.errors + self.test_errors)[0])


# =============================================================================
# Directed tests
# =============================================================================
@test()
class T1_SmokeTest(BaseTest):
    """Single client writes then reads back a handful of addresses."""

    async def stimulus(self):
        addrs = random.sample(range(self.cfg.words), min(8, self.cfg.words))
        ops = [(1, a, random.getrandbits(self.cfg.data_w), 0) for a in addrs]
        ops += [(0, a, 0, 0) for a in addrs]
        self.n_addrs = len(addrs)
        await DirectedSeq("smoke", ops).start(self.agent(0).seqr)

    def post_drain_checks(self):
        if self.env.scoreboard.stats["checked_reads"] != self.n_addrs:
            self.fail("smoke: not every read was checked")


@test()
class T2_ParallelBanksTest(BaseTest):
    """Clients hitting different banks are all accepted in the same cycle."""

    async def stimulus(self):
        k = min(self.cfg.n_clients, self.cfg.n_banks)
        seqs = {i: DirectedSeq(f"p{i}", [(1, self.bank_addrs(i, 1)[0], 0x100 + i, 0)]) for i in range(k)}
        await self.run_on(seqs)
        cycles = {self.agent(i).driver.last_accept_cycle for i in range(k)}
        if len(cycles) != 1:
            self.fail(f"parallel banks: accepts spread over cycles {sorted(cycles)}")


@test()
class T3_SameBankConflictTest(BaseTest):
    """All clients write the same bank: serialized, one per cycle, in RR order."""

    async def stimulus(self):
        n = self.cfg.n_clients
        addrs = self.bank_addrs(0, n)
        seqs = {i: DirectedSeq(f"c{i}", [(1, addrs[i], 11 * (i + 1), 0), (0, addrs[i], 0, 2)])
                for i in range(n)}
        start = self.bus.cycle_now()
        await self.run_on(seqs)
        firsts = [seqs[i].items[0].accept_cycle - start for i in range(n)]
        if sorted(firsts) != list(range(n)) or firsts != sorted(firsts):
            self.fail(f"same-bank: expected accept offsets 0..{n - 1} in client order, got {firsts}")


@test()
class T4_RespStallTest(BaseTest):
    """Heavy response backpressure with long stall bursts."""
    PRELOAD = True

    async def stimulus(self):
        self.env.set_knobs(resp_ready_prob=0.3, stall_burst_prob=0.15, stall_burst_max=12,
                           addr_mode="window", window_size=4 * self.cfg.n_banks)
        await self.run_on({i: RandomSeq(f"r{i}", self.cfg, self.env.knobs[i], n_items(60))
                           for i in range(self.cfg.n_clients)})


@test()
class T5_FairnessTest(BaseTest):
    """All clients hammer bank 0; grant counts may differ by at most 1."""
    PRELOAD = True

    async def stimulus(self):
        n = self.cfg.n_clients
        self.env.set_knobs(addr_mode="hot_bank", hot_bank=0, idle_prob=0.0,
                           resp_ready_prob=1.0, stall_burst_prob=0.0)
        items = n_items(100)
        base = [self.agent(i).driver.n_sent for i in range(n)]   # exclude the preload
        tasks = [cocotb.start_soon(RandomSeq(f"h{i}", self.cfg, self.env.knobs[i], items)
                                   .start(self.agent(i).seqr)) for i in range(n)]
        window = max(items * n // 2, n)
        await ClockCycles(self.bus.dut.clk, window)
        counts = [self.agent(i).driver.n_sent - base[i] for i in range(n)]
        for t in tasks:
            await t
        self.logger.info(f"grant counts over {window} cycles: {counts}")
        if max(counts) - min(counts) > 1:
            self.fail(f"fairness: grant counts differ by more than 1: {counts}")


@test()
class T6_ResetMidTrafficTest(BaseTest):
    """Random traffic with resets injected while responses are pending."""
    PRELOAD = True

    async def stimulus(self):
        self.env.set_knobs(addr_mode="window", window_size=8 * self.cfg.n_banks,
                           resp_ready_prob=0.5)
        tasks = [cocotb.start_soon(RandomSeq(f"r{i}", self.cfg, self.env.knobs[i], n_items(80))
                                   .start(self.agent(i).seqr)) for i in range(self.cfg.n_clients)]
        for _ in range(3):
            await ClockCycles(self.bus.dut.clk, random.randint(20, 60))
            await RisingEdge(self.bus.dut.clk)
            await self.env.pulse_reset(random.randint(1, 4))
        for t in tasks:
            await t


@test()
class T7_HazardTest(BaseTest):
    """RAW / WAW / WAR on a tiny address window, back-to-back."""
    PRELOAD = True

    async def stimulus(self):
        self.env.set_knobs(addr_mode="window", window_size=max(2, self.cfg.n_banks // 2),
                           idle_prob=0.05, resp_ready_prob=0.95, stall_burst_prob=0.0)
        await self.run_on({i: RandomSeq(f"h{i}", self.cfg, self.env.knobs[i], n_items(80))
                           for i in range(self.cfg.n_clients)})


@test()
class T8_AddrCornersTest(BaseTest):
    """Address extremes from every client."""
    PRELOAD = True

    async def stimulus(self):
        self.env.set_knobs(addr_mode="corners", idle_prob=0.3)
        await self.run_on({i: RandomSeq(f"c{i}", self.cfg, self.env.knobs[i], n_items(40))
                           for i in range(self.cfg.n_clients)})


@test()
class T9_MappingAliasTest(BaseTest):
    """Write a unique value to every address, then read all back: any
    aliasing in the bank mapping shows up as a data mismatch."""

    async def stimulus(self):
        n, w = self.cfg.n_clients, self.cfg.words
        wr = {i: DirectedSeq(f"w{i}", [(1, a, (a * 0x9E3779B1) & ((1 << self.cfg.data_w) - 1), 0)
                                       for a in range(i, w, n)]) for i in range(n)}
        await self.run_on(wr)
        rd = {i: DirectedSeq(f"r{i}", [(0, a, 0, 0) for a in range((i + 1) % n, w, n)]) for i in range(n)}
        await self.run_on(rd)

    def post_drain_checks(self):
        if self.env.scoreboard.stats["unknown_reads"]:
            self.fail("mapping: some reads returned unknown data")


# =============================================================================
# Constrained-random tests
# =============================================================================
PROFILES = {
    "uniform":  dict(addr_mode="uniform"),
    "window":   dict(addr_mode="window"),
    "hot_bank": dict(addr_mode="hot_bank"),
    "corners":  dict(addr_mode="corners"),
}


@test()
class T10_RandomTest(BaseTest):
    """Each client gets a random traffic profile, write mix and backpressure."""
    PRELOAD = True

    async def stimulus(self):
        c = self.cfg
        for k in self.env.knobs:
            prof = random.choice(list(PROFILES))
            for key, v in PROFILES[prof].items():
                setattr(k, key, v)
            k.write_pct = random.choice([10, 50, 90])
            k.idle_prob = random.choice([0.0, 0.2, 0.6])
            k.resp_ready_prob = random.choice([0.3, 0.8, 1.0])
            k.stall_burst_prob = random.choice([0.0, 0.05])
            k.hot_bank = random.randrange(c.n_banks)
            k.window_base = random.randrange(c.words)
            k.window_size = random.choice([2, 8, 4 * c.n_banks])
        await self.run_on({i: RandomSeq(f"r{i}", c, self.env.knobs[i], n_items())
                           for i in range(c.n_clients)})


@test()
class T11_StressTest(BaseTest):
    """Everyone on one hot bank, no idles, aggressive backpressure."""
    PRELOAD = True

    async def stimulus(self):
        self.env.set_knobs(addr_mode="hot_bank", hot_bank=random.randrange(self.cfg.n_banks),
                           idle_prob=0.0, resp_ready_prob=0.6, stall_burst_prob=0.05)
        await self.run_on({i: RandomSeq(f"s{i}", self.cfg, self.env.knobs[i], n_items(100))
                           for i in range(self.cfg.n_clients)})


# =============================================================================
# Performance test: GPU warp-style bank-conflict study (self-checking)
# =============================================================================
@test()
class T12_WarpConflictStudyTest(BaseTest):
    """Each 'instruction', every client issues one address in the same cycle.
    Measured cycles per batch must equal the analytical conflict degree."""
    PRELOAD = True

    async def stimulus(self):
        c = self.cfg
        self.env.set_knobs(resp_ready_prob=1.0, stall_burst_prob=0.0)
        await self.env.drain()          # no stalls left over from the preload
        await RisingEdge(self.bus.dut.clk)
        rows = []
        for name, addrs in warp_workloads(c).items():
            seq = WarpBatchSeq(f"warp_{name}", self.env, addrs)
            await seq.start()
            pred = conflict_degree(addrs, c.n_banks, c.map_mode)
            rows.append(dict(cfg=c.name, map=("xor" if c.map_mode else "linear"),
                             workload=name, measured_cycles=seq.cycles, predicted_cycles=pred))
            self.logger.info(f"{name:<14} measured={seq.cycles:>3} predicted={pred:>3}")
            if seq.cycles != pred:
                self.fail(f"warp {name}: measured {seq.cycles} cycles, model predicts {pred}")
        out = os.environ.get("STUDY_OUT")
        if out:
            with open(out, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)


# =============================================================================
# Coverage closure (added after the first full regression showed holes)
# =============================================================================
@test()
class T13_CoverageClosureTest(BaseTest):
    """Targets the holes random stimulus leaves at large N x M:
    1) every client reads and writes every bank (access cross)
    2) exactly k requests accepted in one cycle, for every k (parallel_accepts)"""
    PRELOAD = True

    async def stimulus(self):
        c = self.cfg
        n, m = c.n_clients, c.n_banks
        self.env.set_knobs(resp_ready_prob=1.0, stall_burst_prob=0.0)
        await self.env.drain()
        await RisingEdge(self.bus.dut.clk)
        # 1) client i visits bank (i + j) % m at step j -> no two clients collide
        per_bank = {b: self.bank_addrs(b, n) for b in range(m)}
        seqs = {}
        for i in range(n):
            ops = []
            for j in range(m):
                a = per_bank[(i + j) % m][i % len(per_bank[(i + j) % m])]
                ops += [(1, a, random.getrandbits(c.data_w), 0), (0, a, 0, 0)]
            seqs[i] = DirectedSeq(f"x{i}", ops)
        await self.run_on(seqs)
        # 2) k clients, k distinct banks, same cycle
        for k in range(1, min(n, m) + 1):
            seq = WarpBatchSeq(f"par{k}", self.env, [per_bank[b][0] for b in range(k)])
            await seq.start()
            if seq.cycles != 1:
                self.fail(f"closure: {k} distinct-bank requests took {seq.cycles} cycles")
