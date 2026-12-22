#!/usr/bin/env python3
"""Regression runner: configs x tests x seeds, in parallel.

  python3 scripts/regress.py --tier smoke          # ~1 min, used by CI on every push
  python3 scripts/regress.py --tier full -j 8      # full matrix with many seeds
  python3 scripts/regress.py --tier full --seeds 200

Writes results/regression/<tier>/summary.md (+ .json), merges functional
coverage per configuration, and lists every failing (cfg, test, seed) with a
one-line repro command. Failing seeds are worth keeping as permanent tests.
"""
import argparse
import json
import subprocess
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sim  # noqa: E402
from cov_report import merge_cov, render_cov_md  # noqa: E402

ROOT = sim.ROOT
DIRECTED = ["T1_SmokeTest", "T2_ParallelBanksTest", "T3_SameBankConflictTest",
            "T5_FairnessTest", "T8_AddrCornersTest", "T9_MappingAliasTest",
            "T12_WarpConflictStudyTest", "T13_CoverageClosureTest"]
RANDOM = ["T4_RespStallTest", "T6_ResetMidTrafficTest", "T7_HazardTest",
          "T10_RandomTest", "T11_StressTest"]


def plan(tier, seeds):
    jobs = []
    if tier == "smoke":
        for t in DIRECTED + RANDOM:
            jobs.append(("4x4", t, 1))
        for t in ["T10_RandomTest", "T12_WarpConflictStudyTest"]:
            jobs.append(("2x2_xor", t, 1))
        return jobs
    cfgs = list(sim.CONFIGS)
    for c in cfgs:
        big = c.startswith("32x32")
        for t in DIRECTED:
            jobs.append((c, t, 1))
        n_rand = max(2, seeds // 8) if big else seeds
        for t in RANDOM:
            k = n_rand if t == "T10_RandomTest" else max(1, n_rand // 4)
            for s in range(1, k + 1):
                jobs.append((c, t, s))
    return jobs


def run_job(tier_dir, cfg, test, seed, items):
    out = tier_dir / "runs" / f"{cfg}__{test}__{seed}"
    cmd = [sys.executable, str(ROOT / "scripts" / "sim.py"), "--cfg", cfg, "--test", test,
           "--seed", str(seed), "--out", str(out)]
    if items:
        cmd += ["--items", str(items)]
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True)
    return dict(cfg=cfg, test=test, seed=seed, ok=(r.returncode == 0),
                secs=round(time.time() - t0, 1), out=str(out),
                repro=f"python3 scripts/sim.py --cfg {cfg} --test {test} --seed {seed}"
                      + (f" --items {items}" if items else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tier", default="smoke", choices=["smoke", "full"])
    ap.add_argument("--seeds", type=int, default=40, help="T10 seeds per config (full tier)")
    ap.add_argument("--items", type=int, default=None, help="items per client (random tests)")
    ap.add_argument("-j", "--jobs", type=int, default=4)
    a = ap.parse_args()

    tier_dir = ROOT / "results" / "regression" / a.tier
    tier_dir.mkdir(parents=True, exist_ok=True)
    jobs = plan(a.tier, a.seeds)
    cfgs = sorted({c for c, _, _ in jobs})
    print(f"[regress] building {len(cfgs)} configs ...", flush=True)
    for c in cfgs:                       # build once per config, serially
        sim.build(c)
    print(f"[regress] running {len(jobs)} simulations with {a.jobs} workers", flush=True)
    t0 = time.time()
    results = []
    with ThreadPoolExecutor(a.jobs) as ex:
        futs = [ex.submit(run_job, tier_dir, c, t, s, a.items) for c, t, s in jobs]
        for i, f in enumerate(as_completed(futs), 1):
            r = f.result()
            results.append(r)
            mark = "PASS" if r["ok"] else "FAIL"
            print(f"  [{i:>4}/{len(jobs)}] {mark} {r['cfg']:<10} {r['test']:<28} seed={r['seed']:<4} {r['secs']}s",
                  flush=True)
    wall = time.time() - t0

    # ---------------------------------------------------------------- report
    results.sort(key=lambda r: (r["cfg"], r["test"], r["seed"]))
    fails = [r for r in results if not r["ok"]]
    by_cfg = defaultdict(list)
    for r in results:
        by_cfg[r["cfg"]].append(r)

    cov = {}
    for c, rs in by_cfg.items():
        files = [Path(r["out"]) / "func_cov.json" for r in rs]
        cov[c] = merge_cov([f for f in files if f.exists()])

    lines = [f"# Regression summary ({a.tier})", "",
             f"* Simulations: **{len(results)}**, passed **{len(results) - len(fails)}**, "
             f"failed **{len(fails)}**",
             f"* Wall time: {wall / 60:.1f} min with {a.jobs} workers",
             f"* Simulator: Verilator {subprocess.run(['verilator', '--version'], capture_output=True, text=True).stdout.split()[1]}"
             f" + cocotb + pyuvm, SVA enabled (`--assert`)", "",
             "| Config | Runs | Pass | Fail | Functional coverage |",
             "|---|---|---|---|---|"]
    for c in sorted(by_cfg):
        rs = by_cfg[c]
        nf = sum(not r["ok"] for r in rs)
        pct = cov[c]["percent"] if cov[c] else 0.0
        lines.append(f"| {c} | {len(rs)} | {len(rs) - nf} | {nf} | {pct:.1f}% |")
    lines += ["", "## Failures", ""]
    lines += [f"* `{r['repro']}`  (log: {Path(r['out']).relative_to(ROOT)}/sim.log)" for r in fails] or ["None."]
    lines += ["", "## Functional coverage by configuration", ""]
    for c in sorted(by_cfg):
        lines += render_cov_md(c, cov[c])
    (tier_dir / "summary.md").write_text("\n".join(lines) + "\n")
    portable = [dict(r, out=str(Path(r["out"]).relative_to(ROOT))) for r in results]   # no local paths
    (tier_dir / "summary.json").write_text(json.dumps(
        dict(results=portable, coverage={c: v["percent"] if v else 0 for c, v in cov.items()}), indent=1))
    (tier_dir / "failures.txt").write_text("\n".join(r["repro"] for r in fails) + "\n")
    print("\n".join(lines[:12 + len(by_cfg)]))
    print(f"[regress] report: {tier_dir / 'summary.md'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
