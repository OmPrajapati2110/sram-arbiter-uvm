#!/usr/bin/env python3
"""Mutation testing: prove the testbench catches real bugs.

Each mutant is the clean RTL plus one `define that injects a realistic bug
(see the BUG_* hooks in rtl/). A mutant is KILLED when at least one test fails.
The report lists which checkers fired (scoreboard CHK_*, SVA AST_*), which
shows that every checker earns its place.

  python3 scripts/mutate.py            # writes results/mutation/summary.md
"""
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sim  # noqa: E402

ROOT = sim.ROOT
TESTS = ["T3_SameBankConflictTest", "T4_RespStallTest", "T5_FairnessTest",
         "T6_ResetMidTrafficTest", "T9_MappingAliasTest", "T10_RandomTest"]
MUTANTS = [
    ("BUG_ARB_NO_ROTATE",  "4x4",     "Arbiter pointer never moves (fixed priority, starvation)"),
    ("BUG_ARB_SKIP",       "4x4",     "Arbiter pointer skips the winner's neighbour (subtle unfairness)"),
    ("BUG_ARB_DOUBLE",     "4x4",     "Arbiter can grant two clients in one cycle"),
    ("BUG_RESP_NOHOLD",    "4x4",     "Response data not held while the client stalls"),
    ("BUG_READY_NO_STALL", "4x4",     "Request accepted while previous response is stalled"),
    ("BUG_MAP_ALIAS",      "4x4_xor", "XOR mapping drops a row bit, two addresses alias"),
    ("BUG_PERF_CONFLICT",  "4x4",     "Conflict counter only watches bank 0"),
    ("BUG_PERF_STALL",     "4x4",     "Stall counter also counts responses taken in the same cycle"),
    ("BUG_ACCEPT_IN_RESET", "4x4",    "Requests can be accepted while reset is asserted"),
]
PAT = re.compile(r"\b(CHK_[A-Z]+|AST_[A-Z_]+)\b")


def run_mutant(bug, cfg):
    sim.build(cfg, bug=bug)
    fired, failed = Counter(), []
    for t in TESTS:
        out = ROOT / "results" / "mutation" / "runs" / f"{bug}__{t}"
        try:
            sim.run(cfg, t, 1, bug=bug, out_dir=out, n_items=60,
                    extra_plusargs=["+verilator+error+limit+100000"])
        except Exception:
            pass
        if not sim.passed(out):
            failed.append(t)
        log = (out / "sim.log").read_text(errors="ignore") if (out / "sim.log").exists() else ""
        for m in PAT.findall(log):
            fired[m] += 1
    return bug, cfg, failed, fired


def main():
    sim.build("4x4")
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(lambda m: run_mutant(m[0], m[1]), MUTANTS))
    desc = {m[0]: m[2] for m in MUTANTS}
    killed = sum(1 for _, _, f, _ in res if f)
    lines = ["# Mutation testing summary", "",
             f"**{killed}/{len(res)} mutants killed** (tests per mutant: {', '.join(TESTS)}; seed 1)", "",
             "| Mutant | Injected bug | Killed | Failing tests | Checkers that fired |",
             "|---|---|---|---|---|"]
    for bug, cfg, failed, fired in res:
        chk = ", ".join(f"{k}" for k, _ in fired.most_common()) or "-"
        lines.append(f"| `{bug}` ({cfg}) | {desc[bug]} | {'YES' if failed else '**NO**'} | "
                     f"{len(failed)}/{len(TESTS)} | {chk} |")
    out = ROOT / "results" / "mutation" / "summary.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    sys.exit(0 if killed == len(res) else 1)


if __name__ == "__main__":
    main()
