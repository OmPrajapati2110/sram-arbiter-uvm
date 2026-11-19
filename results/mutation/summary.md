# Mutation testing summary

**7/7 mutants killed** (tests per mutant: T3_SameBankConflictTest, T4_RespStallTest, T5_FairnessTest, T9_MappingAliasTest, T10_RandomTest; seed 1)

| Mutant | Injected bug | Killed | Failing tests | Checkers that fired |
|---|---|---|---|---|
| `BUG_ARB_NO_ROTATE` (4x4) | Arbiter pointer never moves (fixed priority, starvation) | YES | 4/5 | AST_NO_STARVATION, CHK_ARB |
| `BUG_ARB_SKIP` (4x4) | Arbiter pointer skips the winner's neighbour (subtle unfairness) | YES | 4/5 | AST_NO_STARVATION, CHK_ARB |
| `BUG_ARB_DOUBLE` (4x4) | Arbiter can grant two clients in one cycle | YES | 4/5 | AST_GNT_ONEHOT, AST_NO_STARVATION, CHK_ARB, CHK_DATA |
| `BUG_RESP_NOHOLD` (4x4) | Response data not held while the client stalls | YES | 3/5 | AST_RESP_STABLE, CHK_STABLE, CHK_DATA |
| `BUG_READY_NO_STALL` (4x4) | Request accepted while previous response is stalled | YES | 5/5 | AST_ONE_OUTSTANDING, AST_RESP_STABLE, CHK_SPUR, CHK_ARB, CHK_PERF, CHK_DRAIN |
| `BUG_MAP_ALIAS` (4x4_xor) | XOR mapping drops a row bit, two addresses alias | YES | 5/5 | CHK_DATA |
| `BUG_PERF_CONFLICT` (4x4) | Conflict counter only watches bank 0 | YES | 2/5 | CHK_PERF |
