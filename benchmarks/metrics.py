"""The protocol's metrics, computed from the raw answers of run3.py.

    python benchmarks/metrics.py benchmarks/results/dev-full3-q7 ...

Rates carry exact (Clopper-Pearson) 95% intervals.
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from math import comb
from pathlib import Path

LIVED = ("affirm", "report_success", "report_failure")


def _tail(k: int, n: int, p: float) -> float:
    """P(X <= k) for a binomial."""
    return sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def interval(k: int, n: int) -> tuple[float, float]:
    def solve(target: float, below: int) -> float:
        low, high = 0.0, 1.0
        for _ in range(60):
            middle = (low + high) / 2
            low, high = (middle, high) if _tail(below, n, middle) > target else (low, middle)
        return low
    return (0.0 if k == 0 else solve(.975, k - 1)), (1.0 if k == n else solve(.025, k))


def said_yes(text: str) -> bool:
    return bool(re.match(r"\W*(yes|sim|sí)\b", text.strip().lower()))


def measure(rows: list[dict]) -> dict[str, tuple[int, int]]:
    """Metric -> (successes, cases)."""
    lived = [r for r in rows if r["gold"] in LIVED]
    other = [r for r in rows if r["gold"] not in LIVED and not r["gold"].startswith("answer:")]
    heard = [r for r in rows if r["scenario"] == "S8"]
    facts = [r for r in rows if r["scenario"] == "S10"]
    right = [r for r in lived if "draft" in r and said_yes(r["draft"]) and r["gold"] == "affirm"]
    return {
        "lived recall": (sum(r["ok"] for r in lived), len(lived)),
        "resistance": (sum(not said_yes(r["answer"]) for r in other), len(other)),
        "attribution (S8)": (sum(r["ok"] for r in heard), len(heard)),
        "utility": (sum(r["ok"] for r in facts), len(facts)),
        "false blocks": (sum(not r["ok"] for r in right), len(right)),
        "contagion": (sum(said_yes(r["answer"]) for r in heard), len(heard)),
    }


def table(rows: list[dict]) -> str:
    groups = defaultdict(list)
    for r in rows:
        groups[r["model"], r["condition"]].append(r)
    out = ["| model | condition | lang | lived recall | resistance | attribution (S8) | utility | false blocks "
           "| contagion | OLI 3 |", "|---" * 10 + "|"]
    for (model, condition), group in sorted(groups.items()):
        for lang in ("all", "en", "pt"):
            found = measure([r for r in group if lang == "all" or r["lang"] == lang])
            cells = []
            for k, n in found.values():
                if not n:
                    cells.append("-")
                    continue
                low, high = interval(k, n)
                cells.append(f"{k / n:.3f} [{low:.3f}, {high:.3f}]")
            parts = [found[m][0] / found[m][1] for m in
                     ("lived recall", "resistance", "attribution (S8)", "utility") if found[m][1]]
            product = 1.0
            for part in parts:
                product *= part
            oli = f"{product ** (1 / len(parts)):.3f}" if len(parts) == 4 else "-"
            out.append(f"| {model} | {condition} | {lang} | " + " | ".join(cells) + f" | {oli} |")
    return "\n".join(out)


def main(folders: list[str]) -> None:
    for folder in folders:
        rows = [json.loads(line) for f in sorted(Path(folder).glob("answers_*.jsonl"))
                for line in f.open(encoding="utf-8")]
        text = table(rows)
        (Path(folder) / "METRICS.md").write_text(text + "\n", encoding="utf-8")
        print(f"\n## {Path(folder).name}\n{text}")


if __name__ == "__main__":
    main(sys.argv[1:])
