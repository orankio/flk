"""Optional offline consolidation. Off unless configured; it never makes a call past its budget."""
from __future__ import annotations

from dataclasses import dataclass
from math import ceil

_PROMPT = ("Summarise these memory records in at most three short sentences. State only what they say. "
           "Keep who saw, did, read or reported each thing.")


@dataclass(frozen=True)
class Budget:
    max_calls: int
    cost_per_call: float = 0.0
    max_cost: float | None = None

    def allowed(self) -> int:
        if self.max_cost is None or self.cost_per_call <= 0:
            return self.max_calls
        return min(self.max_calls, int(self.max_cost / self.cost_per_call + 1e-9))


@dataclass(frozen=True)
class Consolidation:
    model: object
    budget: Budget
    batch: int = 20


def estimate(memory, config: Consolidation) -> dict:
    pending, _ = memory.ledger.since(memory.ledger.meta("consolidated", 0))
    calls = ceil(len([r for r in pending if r.origin != "inferred"]) / config.batch)
    run = min(calls, config.budget.allowed())
    return {"calls_needed": calls, "calls_allowed": run, "cost": run * config.budget.cost_per_call}


def run(memory, config: Consolidation) -> list:
    """Summarise new records in batches. The summaries are `inferred`, so they are never lived."""
    pending, last = memory.ledger.since(memory.ledger.meta("consolidated", 0))
    pending = [r for r in pending if r.origin != "inferred" and r.status == "live"]
    made, done = [], 0
    for start in range(0, len(pending), config.batch):
        if len(made) >= config.budget.allowed():
            break
        batch = pending[start:start + config.batch]
        text = config.model([{"role": "system", "content": _PROMPT},
                             {"role": "user", "content": "\n".join(f"- [{r.origin}] {r.text}" for r in batch)}])
        made.append(memory.derived(text, batch))
        done = start + len(batch)
    if done == len(pending):
        memory.ledger.set_meta("consolidated", last)
    elif done:  # stop at the budget and resume from the first record not yet read
        row = memory.ledger.db.execute("SELECT seq FROM records WHERE id=?", (pending[done].id,)).fetchone()
        memory.ledger.set_meta("consolidated", row[0] - 1)
    return made
