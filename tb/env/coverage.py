"""A small functional-coverage library (SystemVerilog covergroup ideas in Python).

Covergroup -> Coverpoints with named bins (and crosses, built as coverpoints
whose bins are tuples). Each bin has a goal of 1 hit. Results are saved as JSON
per test run and merged across a regression by scripts/cov_report.py.
"""
import json
from itertools import product


class Coverpoint:
    def __init__(self, name: str, bins, desc: str = ""):
        self.name = name
        self.desc = desc
        self.hits = {str(b): 0 for b in bins}

    def sample(self, b):
        key = str(b)
        if key in self.hits:
            self.hits[key] += 1

    @property
    def covered(self) -> int:
        return sum(1 for v in self.hits.values() if v > 0)

    @property
    def total(self) -> int:
        return len(self.hits)

    def holes(self):
        return [k for k, v in self.hits.items() if v == 0]


class Cross(Coverpoint):
    def __init__(self, name: str, *axes, desc: str = ""):
        super().__init__(name, list(product(*axes)), desc)


class Covergroup:
    def __init__(self, name: str):
        self.name = name
        self.points = {}

    def add(self, cp: Coverpoint) -> Coverpoint:
        self.points[cp.name] = cp
        return cp

    def __getitem__(self, name):
        return self.points[name]

    def percent(self) -> float:
        tot = sum(cp.total for cp in self.points.values())
        cov = sum(cp.covered for cp in self.points.values())
        return 100.0 * cov / tot if tot else 100.0

    def to_dict(self) -> dict:
        return {
            "group": self.name,
            "points": {
                n: {"desc": cp.desc, "hits": cp.hits} for n, cp in self.points.items()
            },
        }

    def save(self, path: str, meta: dict):
        with open(path, "w") as f:
            json.dump({"meta": meta, **self.to_dict()}, f, indent=1)

    def summary_lines(self):
        out = [f"Functional coverage [{self.name}]: {self.percent():.1f}%"]
        for n, cp in self.points.items():
            line = f"  {n:<24} {cp.covered:>4}/{cp.total:<4}"
            holes = cp.holes()
            if holes:
                line += "  holes: " + ", ".join(holes[:6]) + (" ..." if len(holes) > 6 else "")
            out.append(line)
        return out
