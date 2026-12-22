# Mutation testing summary

**9/9 mutants killed** (tests per mutant: T3_SameBankConflictTest, T4_RespStallTest, T5_FairnessTest, T6_ResetMidTrafficTest, T9_MappingAliasTest, T10_RandomTest; seed 1)

| Mutant | Injected bug | Killed | Failing tests | Checkers that fired |
|---|---|---|---|---|
| `BUG_ARB_NO_ROTATE` (4x4) | Arbiter pointer never moves (fixed priority, starvation) | YES | 5/6 | AST_NO_STARVATION, CHK_ARB |
| `BUG_ARB_SKIP` (4x4) | Arbiter pointer skips the winner's neighbour (subtle unfairness) | YES | 5/6 | AST_NO_STARVATION, CHK_ARB |
| `BUG_ARB_DOUBLE` (4x4) | Arbiter can grant two clients in one cycle | YES | 5/6 | AST_GNT_ONEHOT, AST_NO_STARVATION, CHK_DATA, CHK_ARB |
| `BUG_RESP_NOHOLD` (4x4) | Response data not held while the client stalls | YES | 4/6 | AST_RESP_STABLE, CHK_STABLE, CHK_DATA |
| `BUG_READY_NO_STALL` (4x4) | Request accepted while previous response is stalled | YES | 6/6 | AST_ONE_OUTSTANDING, AST_RESP_STABLE, CHK_SPUR, CHK_ARB, CHK_PERF, CHK_DRAIN |
| `BUG_MAP_ALIAS` (4x4_xor) | XOR mapping drops a row bit, two addresses alias | YES | 6/6 | CHK_DATA |
| `BUG_PERF_CONFLICT` (4x4) | Conflict counter only watches bank 0 | YES | 3/6 | CHK_PERF |
| `BUG_PERF_STALL` (4x4) | Stall counter also counts responses taken in the same cycle | YES | 6/6 | CHK_PERF |
| `BUG_ACCEPT_IN_RESET` (4x4) | Requests can be accepted while reset is asserted | YES | 1/6 | AST_NO_ACCEPT_IN_RESET, CHK_ARB, CHK_DATA |
