#!/usr/bin/env python3
"""Build and run one simulation (Verilator + cocotb + pyuvm).

Examples
  python3 scripts/sim.py --cfg 4x4 --test T10_RandomTest --seed 7
  python3 scripts/sim.py --cfg 32x32_xor --test T12_WarpConflictStudyTest --waves
  python3 scripts/sim.py --cfg 4x4 --test T5_FairnessTest --bug BUG_ARB_NO_ROTATE
"""
import argparse
import os
import shutil
import sys
from pathlib import Path

from cocotb_tools.runner import get_runner

ROOT = Path(__file__).resolve().parent.parent
# the cocotb test module and the env package live in tb/
sys.path.insert(0, str(ROOT / "tb"))

# name -> RTL parameters
CONFIGS = {
    "2x2":       dict(N_CLIENTS=2,  N_BANKS=2,  WORDS=64,   MAP_MODE=0),
    "2x2_xor":   dict(N_CLIENTS=2,  N_BANKS=2,  WORDS=64,   MAP_MODE=1),
    "4x4":       dict(N_CLIENTS=4,  N_BANKS=4,  WORDS=256,  MAP_MODE=0),
    "4x4_xor":   dict(N_CLIENTS=4,  N_BANKS=4,  WORDS=256,  MAP_MODE=1),
    "8x4":       dict(N_CLIENTS=8,  N_BANKS=4,  WORDS=256,  MAP_MODE=0),
    "8x8_xor":   dict(N_CLIENTS=8,  N_BANKS=8,  WORDS=512,  MAP_MODE=1),
    "3x2":       dict(N_CLIENTS=3,  N_BANKS=2,  WORDS=64,   MAP_MODE=0),
    "32x32":     dict(N_CLIENTS=32, N_BANKS=32, WORDS=4096, MAP_MODE=0),
    "32x32_xor": dict(N_CLIENTS=32, N_BANKS=32, WORDS=4096, MAP_MODE=1),
}

RTL = ["rtl/bank_mapper.sv", "rtl/rr_arbiter.sv", "rtl/sram_bank.sv",
       "rtl/resp_slot.sv", "rtl/scratchpad_top.sv", "sva/scratchpad_sva.sv"]


def build_dir(cfg, bug=None, coverage=False):
    tag = cfg + (f"_{bug}" if bug else "") + ("_cov" if coverage else "")
    return ROOT / "sim_build" / tag


def build(cfg, bug=None, coverage=False, waves=False):
    params = CONFIGS[cfg]
    args = ["--assert", "-Wno-fatal", "-Wno-DECLFILENAME", "-Wno-SYNCASYNCNET",
            "-Wno-UNUSEDSIGNAL", "-Wno-WIDTHEXPAND", "-Wno-WIDTHTRUNC",
            "--x-assign", "unique", "--x-initial", "unique"]
    if coverage:
        args += ["--coverage-line", "--coverage-toggle", "--coverage-user"]
    if waves:
        args += ["--trace-fst", "--trace-structs"]
    runner = get_runner("verilator")
    runner.build(
        sources=[ROOT / f for f in RTL],
        hdl_toplevel="scratchpad_top",
        parameters=params,
        defines={bug: 1} if bug else {},
        build_args=args,
        build_dir=build_dir(cfg, bug, coverage),
        always=False,
        waves=waves,
        log_file=build_dir(cfg, bug, coverage) / "build.log",
    )
    return runner


def run(cfg, test, seed, bug=None, coverage=False, waves=False, out_dir=None, n_items=None,
        extra_plusargs=()):
    params = CONFIGS[cfg]
    runner = build(cfg, bug, coverage, waves)
    out_dir = Path(out_dir or ROOT / "results" / "runs" / f"{cfg}_{test}_{seed}")
    out_dir.mkdir(parents=True, exist_ok=True)
    env = {
        "SP_BANKS": str(params["N_BANKS"]),
        "SP_MAP": str(params["MAP_MODE"]),
        "COV_OUT": str(out_dir / "func_cov.json"),
        "STUDY_OUT": str(out_dir / "study.csv"),
    }
    if n_items:
        env["N_ITEMS"] = str(n_items)
    plusargs = list(extra_plusargs)
    if coverage:
        plusargs.append(f"+verilator+coverage+file+{out_dir / 'code_cov.dat'}")
    for stale in ("results.xml", "func_cov.json", "study.csv"):
        (out_dir / stale).unlink(missing_ok=True)
    xml = runner.test(
        test_module="test_scratchpad",
        hdl_toplevel="scratchpad_top",
        testcase=test,
        seed=seed,
        extra_env=env,
        plusargs=plusargs,
        waves=waves,
        build_dir=build_dir(cfg, bug, coverage),
        test_dir=out_dir,
        results_xml=str(out_dir / "results.xml"),
        log_file=out_dir / "sim.log",
    )
    return out_dir, xml


def passed(out_dir: Path) -> bool:
    from xml.etree import ElementTree as ET
    xml = out_dir / "results.xml"
    if not xml.exists():
        return False
    root = ET.parse(xml).getroot()
    cases = list(root.iter("testcase"))
    return bool(cases) and not any(c.find("failure") is not None or c.find("error") is not None
                                   for c in cases)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cfg", default="4x4", choices=CONFIGS)
    ap.add_argument("--test", default="T10_RandomTest")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--bug", default=None, help="bug-injection define, e.g. BUG_ARB_NO_ROTATE")
    ap.add_argument("--coverage", action="store_true", help="Verilator code coverage")
    ap.add_argument("--waves", action="store_true", help="dump FST waveform")
    ap.add_argument("--items", type=int, default=None, help="items per client for random tests")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    try:
        out, _ = run(a.cfg, a.test, a.seed, a.bug, a.coverage, a.waves, a.out, a.items)
    except Exception:   # simulator exited non-zero (e.g. an SVA $stop)
        out = Path(a.out) if a.out else ROOT / "results" / "runs" / f"{a.cfg}_{a.test}_{a.seed}"
    ok = out is not None and passed(out)
    print(f"{'PASS' if ok else 'FAIL'}  {a.cfg} {a.test} seed={a.seed}  log: {out}/sim.log")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
