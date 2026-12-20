#!/usr/bin/env python3
"""Verilator code coverage (line + toggle + SVA cover points) for one config.

  python3 scripts/code_cov.py --cfg 4x4
Writes results/code_coverage/<cfg>/ (merged .dat, annotated sources, summary.md).
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import regress  # noqa: E402
import sim  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cfg", default="4x4")
    ap.add_argument("--seeds", type=int, default=3)
    a = ap.parse_args()
    out = sim.ROOT / "results" / "code_coverage" / a.cfg
    out.mkdir(parents=True, exist_ok=True)
    dats = []
    tests = [(t, 1) for t in regress.DIRECTED] + [(t, s) for t in regress.RANDOM for s in range(1, a.seeds + 1)]
    for t, s in tests:
        d = out / "runs" / f"{t}_{s}"
        try:
            sim.run(a.cfg, t, s, coverage=True, out_dir=d)
        except Exception:
            print(f"FAIL {t} {s}")
        if (d / "code_cov.dat").exists():
            dats.append(str(d / "code_cov.dat"))
    merged = out / "merged.dat"
    subprocess.run(["verilator_coverage", "--write", str(merged)] + dats, check=True)
    ann = out / "annotated"
    r = subprocess.run(["verilator_coverage", "--annotate", str(ann), "--annotate-min", "1", str(merged)],
                       capture_output=True, text=True, check=True)
    # Per-type totals from the merged data
    totals = {}
    for line in open(merged, errors="ignore"):
        m = re.match(r"C '(.*)' (\d+)", line)
        if not m:
            continue
        key, cnt = m.group(1), int(m.group(2))
        page = re.search(r"\x01page\x02v_([a-z]+)", key)
        typ = page.group(1) if page else "other"
        h, t = totals.get(typ, (0, 0))
        totals[typ] = (h + (cnt > 0), t + 1)
    lines = [f"# Code coverage ({a.cfg}, {len(dats)} runs)", "",
             "| Type | Covered | Total | % |", "|---|---|---|---|"]
    for typ, (h, t) in sorted(totals.items()):
        lines.append(f"| {typ} | {h} | {t} | {100.0 * h / t:.1f}% |")
    report = r.stdout.strip().replace(str(sim.ROOT) + "/", "")   # keep the summary free of local paths
    lines += ["", "verilator_coverage summary:", "", "```", report, "```", "",
              f"Annotated sources: `{ann.relative_to(sim.ROOT)}` (lines marked `%` were never hit)."]
    (out / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
