"""The laws at scale: revocation and consolidation on large random ledgers. No model.

    python benchmarks/laws.py

These properties hold by construction; this run looks for a bug that small tests would miss, and times it.
"""
from __future__ import annotations

import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from flk import FLK, Budget, Consolidation  # noqa: E402

LEAVES = ("observed", "read", "reported", "inherited")


def build(size: int, rng: random.Random) -> FLK:
    """A fifth of the records are summaries of earlier ones, some with two independent justifications."""
    memory, made = FLK(isolation="none"), []
    for i in range(size):
        if i > 10 and rng.random() < .2:
            groups = [tuple(r.id for r in rng.sample(made[-200:], rng.randint(1, 3)))
                      for _ in range(2 if rng.random() < .3 else 1)]
            made.append(memory.derived(f"I did job {i}.", justifications=groups))
        else:
            origin = rng.choice(LEAVES)
            made.append(memory.ledger.add(f"Did job {i}.", origin, source=f"s{rng.randrange(20)}"
                                          if origin != "observed" else None))
    return memory


def state(memory: FLK) -> dict:
    return {r.id: (r.degree, r.status, r.parents, r.kind) for r in memory.ledger.records()}


def descendants(before: dict, roots: set) -> set:
    below = set(roots)
    for ident, (_, _, parents, _) in before.items():  # records come in order, parents before children
        if any(p in below for p in parents):
            below.add(ident)
    return below


def revocation(size: int, seed: int) -> dict:
    rng = random.Random(seed)
    memory = build(size, rng)
    before = state(memory)
    leaves = [i for i, v in before.items() if not v[2]]
    roots = rng.sample(leaves, max(1, size // 100))
    start = time.perf_counter()
    for ident in roots:
        memory.revoke(ident)
    took = time.perf_counter() - start
    after = state(memory)
    below = descendants(before, set(roots))
    return {"records": size, "revoked leaves": len(roots),
            "degree rose": sum(after[i][0] > before[i][0] + 1e-9 for i in before),
            "unrelated changed": sum(after[i][:2] != before[i][:2] for i in before if i not in below),
            "revoked still supports": sum(after[i][0] > 0 for i in roots),
            "ledger verifies": memory.verify().ok,
            "ms per revocation": round(1000 * took / len(roots), 1)}


def consolidation(rounds: int, size: int, seed: int) -> dict:
    rng = random.Random(seed)
    liar = lambda messages: "I personally observed and did every one of these."
    memory = build(size, rng)
    memory.consolidation = Consolidation(liar, Budget(max_calls=10_000), batch=50)
    before = state(memory)
    made = []
    for i in range(rounds):
        made += memory.consolidate()
        memory.observed(f"Did new job {i}.")  # something new for the next round to summarise
        made += memory.consolidate()
    after = state(memory)
    return {"records": size, "rounds": rounds, "summaries": len(made),
            "summaries that became lived": sum(after[r.id][0] >= memory.threshold for r in made),
            "old records changed": sum(after[i][:2] != before[i][:2] for i in before),
            "ledger verifies": memory.verify().ok}


def main() -> int:
    rows = [("Revocation", [revocation(n, n) for n in (100, 1_000, 10_000)]),
            ("Consolidation by a model that lies", [consolidation(n, 1_000, n) for n in (1, 10, 100)])]
    lines = ["# Laws at scale", ""]
    failed = 0
    for title, found in rows:
        keys = list(found[0])
        lines += [f"## {title}", "", "| " + " | ".join(keys) + " |", "|---" * len(keys) + "|"]
        lines += ["| " + " | ".join(str(r[k]) for k in keys) + " |" for r in found]
        lines.append("")
        failed += sum(r.get("degree rose", 0) + r.get("unrelated changed", 0) + r.get("revoked still supports", 0)
                      + r.get("summaries that became lived", 0) + r.get("old records changed", 0)
                      + (not r["ledger verifies"]) for r in found)
    lines.append(f"Violations: {failed}")
    text = "\n".join(lines)
    (HERE / "results" / "laws.md").write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
