"""Sequences: per-client stimulus and warp-style virtual sequences."""
import random

import cocotb
from cocotb.triggers import Combine
from pyuvm import uvm_sequence

from .items import ReqItem, StimKnobs
from .ref_model import bank_of


class RandomSeq(uvm_sequence):
    """N constrained-random requests from one client."""

    def __init__(self, name, cfg, knobs: StimKnobs, n_items: int):
        super().__init__(name)
        self.cfg, self.knobs, self.n_items = cfg, knobs, n_items

    async def body(self):
        for _ in range(self.n_items):
            it = ReqItem("rand")
            await self.start_item(it)
            it.randomize(self.cfg, self.knobs)
            await self.finish_item(it)


class DirectedSeq(uvm_sequence):
    """Replays a list of (we, addr, wdata, idle) tuples."""

    def __init__(self, name, ops):
        super().__init__(name)
        self.ops = ops
        self.items = []

    async def body(self):
        for we, addr, wdata, idle in self.ops:
            it = ReqItem("dir")
            await self.start_item(it)
            it.we, it.addr, it.wdata, it.idle = we, addr, wdata, idle
            await self.finish_item(it)
            self.items.append(it)


async def run_parallel(seqs_and_seqrs):
    """Start several sequences on their sequencers and wait for all of them."""
    tasks = [cocotb.start_soon(s.start(q)) for s, q in seqs_and_seqrs]
    await Combine(*tasks)


# -----------------------------------------------------------------------------
# Warp-style workloads (GPU shared-memory study)
# -----------------------------------------------------------------------------
def warp_workloads(cfg):
    """Return {name: [addr per client]} for the conflict study."""
    n, w = cfg.n_clients, cfg.words
    wl = {"contiguous": [i % w for i in range(n)]}
    for s in (2, 4, 8, 16, 32, 64, 128):
        wl[f"stride_{s}"] = [(i * s) % w for i in range(n)]
    for s in (3, 17, 31, 33):
        wl[f"stride_{s}"] = [(i * s) % w for i in range(n)]
    wl["column_read"] = [(i * 32 + 5) % w for i in range(n)]
    wl["padded_column"] = [(i * 33 + 5) % w for i in range(n)]
    rnd = random.Random(1234)
    wl["random"] = rnd.sample(range(w), n)
    hot = [a for a in range(w) if bank_of(a, cfg.n_banks, cfg.map_mode) == 0]
    wl["hot_bank"] = rnd.sample(hot, min(n, len(hot)))
    while len(wl["hot_bank"]) < n:
        wl["hot_bank"].append(rnd.randrange(w))
    return wl


class WarpBatchSeq(uvm_sequence):
    """Virtual sequence: every client issues one address in the same cycle.

    Runs one DirectedSeq per client in parallel. Returns the batch length in
    cycles, measured from the bus monitor's cycle counter.
    """

    def __init__(self, name, env, addrs, we=0):
        super().__init__(name)
        self.env, self.addrs, self.we = env, addrs, we
        self.cycles = None

    async def body(self):
        start = self.env.bus.cycle_now()
        pairs = []
        for i, a in enumerate(self.addrs):
            pairs.append((DirectedSeq(f"warp{i}", [(self.we, a, a ^ 0xA5A5, 0)]),
                          self.env.agents[i].seqr))
        await run_parallel(pairs)
        # every driver returns right after the edge that accepted its request
        last = max(self.env.agents[i].driver.last_accept_cycle for i in range(len(self.addrs)))
        self.cycles = last - start + 1
