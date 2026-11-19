"""Testbench configuration.

Widths are read from the DUT ports so the testbench can never disagree with the
RTL. N_BANKS and MAP_MODE are not visible on the ports, so the runner passes
them through environment variables (SP_BANKS, SP_MAP).
"""
import os
from dataclasses import dataclass


@dataclass
class TbConfig:
    n_clients: int
    n_banks: int
    addr_w: int
    data_w: int
    map_mode: int  # 0 = linear, 1 = XOR swizzle

    @property
    def words(self) -> int:
        return 1 << self.addr_w

    @property
    def bank_w(self) -> int:
        return max(self.n_banks.bit_length() - 1, 0)

    @property
    def name(self) -> str:
        mode = "xor" if self.map_mode else "lin"
        return f"{self.n_clients}x{self.n_banks}_w{self.words}_{mode}"

    @classmethod
    def from_dut(cls, dut) -> "TbConfig":
        n = len(dut.req_valid)
        return cls(
            n_clients=n,
            n_banks=int(os.environ.get("SP_BANKS", "4")),
            addr_w=len(dut.req_addr) // n,
            data_w=len(dut.resp_rdata) // n,
            map_mode=int(os.environ.get("SP_MAP", "0")),
        )
