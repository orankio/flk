# Interfaces

```python
memory = FLK("agent.db",
             trust=Trust().add(public_key),   # naming a key turns receipts on
             helper=model,                    # fills the model-backed parts of the gate
             mode="strict",            # strict | balanced | audit
             threshold=1.0,
             extractor=None, judge=None,
             consolidation=None)       # off

# writing
memory.observed(text, receipt=receipt, event=None)   # with receipts on: none valid -> unverified
memory.read(text, source=...)
memory.reported(text, by=...)
memory.derived(text, parents=[a, b])                 # or justifications=[[a, b], [c]]
memory.receive(message)                              # hearsay from another agent
run = memory.tool(function)                          # local level: runs, signs and records

# asking
answer = memory.check(question, model)
answer.text, answer.allowed, answer.verdicts         # claim, status, evidence ids, deciding stage

# correcting
report = memory.revoke(record_or_source, reason=..., by=...)
memory.regenerate(report, model)

# optional
memory.estimate_consolidation()
memory.consolidate(model, budget=Budget(max_cost=..., max_calls=...))

# auditing
memory.checkpoint(); memory.verify()                 # verify returns a report with the isolation level
```

Verdict status is one of `supported`, `unsupported`, `contradicted`, `unverified`.

## Plug-ins

| Protocol | Signature |
|---|---|
| `Extractor` | `(question, answer) -> list[Claim]` |
| `Judge` | `(premise, claim) -> (label, score)` |
| `Retriever` | `(claim, records) -> ranked records` |
| `Signer` | `(payload) -> (key_id, signature)` |
| `Model` | `(messages) -> text` (unchanged from 2.0) |

`Claim` has: subject, action, object, outcome, polarity, quantity, time, hedge, and the span of the answer it
came from, so that only that span is repaired.
