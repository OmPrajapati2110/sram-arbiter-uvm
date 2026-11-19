"""Golden reference model, written independently of the RTL.

* bank_of / row_of : the address mapping (linear or XOR swizzle)
* RRArbiterModel   : cycle-accurate round-robin arbiter, used to predict
                     req_ready exactly every cycle
* MemoryModel      : the architectural memory state

Unwritten words read back as None (unknown) because real SRAM is not reset;
the scoreboard counts those reads but does not compare their data.
"""
from typing import Optional


def bank_of(addr: int, n_banks: int, map_mode: int) -> int:
    if n_banks == 1:
        return 0
    b = n_banks.bit_length() - 1
    lo = addr & (n_banks - 1)
    if map_mode == 1:
        return lo ^ ((addr >> b) & (n_banks - 1))
    return lo


def row_of(addr: int, n_banks: int) -> int:
    return addr >> (n_banks.bit_length() - 1)


class RRArbiterModel:
    """Round-robin: search starts just above the last winner, then wraps."""

    def __init__(self, n: int):
        self.n = n
        self.last = -1  # reset: client 0 has top priority

    def reset(self):
        self.last = -1

    def pick(self, requesters: set) -> Optional[int]:
        if not requesters:
            return None
        for k in range(1, self.n + 1):
            cand = (self.last + k) % self.n
            if cand in requesters:
                return cand
        return None

    def update(self, winner: Optional[int]):
        if winner is not None:
            self.last = winner


class MemoryModel:
    def __init__(self):
        self.mem = {}

    def write(self, addr: int, data: int):
        self.mem[addr] = data

    def read(self, addr: int) -> Optional[int]:
        return self.mem.get(addr)


def conflict_degree(addrs, n_banks: int, map_mode: int) -> int:
    """Cycles for a warp-style batch: the worst bank's request count."""
    counts = {}
    for a in addrs:
        k = bank_of(a, n_banks, map_mode)
        counts[k] = counts.get(k, 0) + 1
    return max(counts.values())
