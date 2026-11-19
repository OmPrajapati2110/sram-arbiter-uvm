#!/usr/bin/env python3
"""Plot the 32x32 warp bank-conflict study (measured in RTL by T12).

  python3 scripts/plot_study.py   -> docs/img/conflict_study.png + docs/conflict_study.md
Reads study.csv files written by T12 runs of the 32x32 and 32x32_xor configs.
"""
import csv
import glob
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BLUE, ORANGE = "#2a78d6", "#eb6834"      # categorical slots 1 and 2
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e6e5e1"


def load(cfg):
    pats = [f"results/regression/full/runs/{cfg}__T12_WarpConflictStudyTest__*/study.csv",
            f"results/runs/{cfg}_T12_WarpConflictStudyTest_*/study.csv"]
    for p in pats:
        files = sorted(glob.glob(str(ROOT / p)))
        if files:
            return {r["workload"]: r for r in csv.DictReader(open(files[0]))}
    raise SystemExit(f"no study.csv for {cfg}; run: python3 scripts/sim.py --cfg {cfg} "
                     f"--test T12_WarpConflictStudyTest")


def main():
    lin, xor = load("32x32"), load("32x32_xor")
    names = list(lin)
    lv = [int(lin[n]["measured_cycles"]) for n in names]
    xv = [int(xor[n]["measured_cycles"]) for n in names]
    fig, ax = plt.subplots(figsize=(11, 4.6), dpi=160)
    x = range(len(names))
    w = 0.38
    ax.bar([i - w / 2 - 0.01 for i in x], lv, w, color=BLUE, label="Linear mapping")
    ax.bar([i + w / 2 + 0.01 for i in x], xv, w, color=ORANGE, label="XOR swizzle")
    ax.set_xticks(list(x))
    ax.set_xticklabels([n.replace("_", " ") for n in names], rotation=35, ha="right", color=INK2, fontsize=9)
    ax.set_ylabel("Cycles per 32-thread batch", color=INK2)
    ax.set_title("Bank conflicts measured in RTL: 32 clients, 32 banks (1 = conflict-free, 32 = serialized)",
                 color=INK, fontsize=11, loc="left")
    ax.set_yticks([1, 4, 8, 16, 24, 32])
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    out = ROOT / "docs" / "img"
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "conflict_study.png")
    rows = ["| Workload | Linear (cycles) | XOR swizzle (cycles) |", "|---|---|---|"]
    rows += [f"| {n} | {a} | {b} |" for n, a, b in zip(names, lv, xv)]
    (ROOT / "docs" / "conflict_study.md").write_text(
        "# Bank-conflict study (measured in RTL, self-checked against the model)\n\n"
        + "\n".join(rows) + "\n")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
