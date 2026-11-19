# Design specification: banked scratchpad

## Parameters

| Parameter | Meaning | Verified values |
|---|---|---|
| `N_CLIENTS` | request ports | 2, 3, 4, 8, 32 |
| `N_BANKS` | single-port SRAM banks (power of 2) | 2, 4, 8, 32 |
| `WORDS` | total 32-bit words (power of 2) | 64, 256, 512, 4096 |
| `MAP_MODE` | 0 = linear, 1 = XOR swizzle | 0, 1 |

Mapping, with `B = log2(N_BANKS)`: linear `bank = addr[B-1:0]`; XOR
`bank = addr[B-1:0] ^ addr[2B-1:B]`; in both modes `row = addr[A-1:B]`.

## Interface (per client i, packed vectors)

| Signal | Dir | Description |
|---|---|---|
| `req_valid[i]`, `req_ready[i]` | in, out | request handshake |
| `req_we[i]`, `req_addr[i]`, `req_wdata[i]` | in | 1 = write; word address; write data |
| `resp_valid[i]`, `resp_ready[i]` | out, in | response handshake |
| `resp_rdata[i]` | out | read data, 0 for write acknowledgements |
| `perf_accepts`, `perf_conflict_cycles`, `perf_resp_stall_cycles` | out | saturating 32-bit counters |

## Behavior contract

1. A request transfers on a rising edge where `req_valid && req_ready`.
2. One outstanding request per client. A client is *eligible* when
   `req_valid && (!resp_valid || resp_ready)`, so it can issue in the same cycle
   its previous response drains (1 request/cycle/client at best).
3. Each bank grants at most one eligible client per cycle, round-robin
   (search starts just above the last winner). The arbiter is work-conserving.
4. Every accepted request gets exactly one response, in the next cycle unless
   the client stalls. Writes respond with `rdata = 0`.
5. While `resp_valid && !resp_ready`, `resp_valid` and `resp_rdata` hold.
6. The client must hold `req_valid` and its payload stable until accepted.
7. Nothing is accepted while `rst_n` is low. Reset clears pending responses,
   arbiter pointers and counters, not memory contents.
8. A read accepted after a write to the same address returns the new data.
9. Reads of never-written words return undefined data (real SRAM).
