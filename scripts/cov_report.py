#!/usr/bin/env python3
"""Merge functional-coverage JSON files (union of hits) and render a report.

  python3 scripts/cov_report.py results/regression/full/runs/4x4__*/func_cov.json
"""
import json
import sys


def merge_cov(files):
    merged = None
    for f in files:
        d = json.load(open(f))
        if merged is None:
            merged = {"group": d["group"], "points": {}, "runs": 0}
        merged["runs"] += 1
        for name, cp in d["points"].items():
            dst = merged["points"].setdefault(name, {"desc": cp["desc"], "hits": {}})
            for b, h in cp["hits"].items():
                dst["hits"][b] = dst["hits"].get(b, 0) + h
    if merged:
        tot = sum(len(cp["hits"]) for cp in merged["points"].values())
        hit = sum(sum(1 for h in cp["hits"].values() if h) for cp in merged["points"].values())
        merged["percent"] = 100.0 * hit / tot if tot else 100.0
    return merged


def render_cov_md(title, m):
    if not m:
        return [f"### {title}", "", "No coverage data.", ""]
    out = [f"### {title}: {m['percent']:.1f}% ({m['runs']} runs)", "",
           "| Coverpoint | Bins hit | Holes | What it measures |", "|---|---|---|---|"]
    for name, cp in m["points"].items():
        hits = cp["hits"]
        holes = [b for b, h in hits.items() if not h]
        hole_s = ", ".join(holes[:5]) + (" ..." if len(holes) > 5 else "") if holes else "-"
        out.append(f"| {name} | {sum(1 for h in hits.values() if h)}/{len(hits)} | {hole_s} | {cp['desc']} |")
    out.append("")
    return out


if __name__ == "__main__":
    m = merge_cov(sys.argv[1:])
    print("\n".join(render_cov_md("merged", m)))
