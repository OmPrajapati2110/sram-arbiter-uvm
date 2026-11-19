"""Sequence item and constrained-random knobs.

Python has no `constraint` blocks, so randomize() implements the constraints
explicitly. The SystemVerilog equivalent is shown next to each rule.
"""
import random
from dataclasses import dataclass, field

from pyuvm import uvm_sequence_item

from .ref_model import bank_of


@dataclass
class StimKnobs:
    """Knobs that shape constrained-random traffic (one set per client)."""
    write_pct: int = 50            # constraint c_op { we dist {1 := write_pct, 0 := 100-write_pct}; }
    idle_prob: float = 0.2         # probability of idle cycles before a request
    idle_max: int = 3
    addr_mode: str = "uniform"     # uniform | hot_bank | window | same_addr | corners
    hot_bank: int = 0
    window_base: int = 0
    window_size: int = 16
    # Response backpressure (resp_ready) shaping
    resp_ready_prob: float = 0.8
    stall_burst_prob: float = 0.03 # chance to start a long stall
    stall_burst_max: int = 10


class ReqItem(uvm_sequence_item):
    def __init__(self, name="req_item"):
        super().__init__(name)
        self.we = 0
        self.addr = 0
        self.wdata = 0
        self.idle = 0
        # filled in by the driver
        self.accept_cycle = None

    def __str__(self):
        op = "WR" if self.we else "RD"
        return f"{op} addr=0x{self.addr:x} data=0x{self.wdata:x} idle={self.idle}"

    def randomize(self, cfg, k: StimKnobs):
        self.we = 1 if random.randrange(100) < k.write_pct else 0
        self.wdata = random.getrandbits(cfg.data_w)
        self.idle = random.randint(1, k.idle_max) if random.random() < k.idle_prob else 0
        self.addr = rand_addr(cfg, k)
        return self


def rand_addr(cfg, k: StimKnobs) -> int:
    words = cfg.words
    mode = k.addr_mode
    if mode == "uniform":                    # addr inside {[0:WORDS-1]}
        return random.randrange(words)
    if mode == "window":                     # small window -> lots of RAW/WAW reuse
        return (k.window_base + random.randrange(k.window_size)) % words
    if mode == "same_addr":
        return k.window_base % words
    if mode == "corners":                    # addr inside {0, 1, WORDS-2, WORDS-1}
        return random.choice([0, 1, words - 2, words - 1])
    if mode == "hot_bank":                   # bank_of(addr) == hot_bank
        while True:
            a = random.randrange(words)
            if bank_of(a, cfg.n_banks, cfg.map_mode) == k.hot_bank:
                return a
    raise ValueError(mode)
