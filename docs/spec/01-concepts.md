# Concepts

| Term | Meaning |
|---|---|
| Event | Something that happened, with its own identifier, time and scope. Several records may refer to it. |
| Record | One entry of the ledger: content, origin, source, event, owner, weight, posture, parents, time. |
| Receipt | A signature, made outside the agent process, over a tool call and its result. |
| Lived Degree | How much a record was lived by this agent, for one event. A number in [0, 1]. |
| Claim | One atomic first-person assertion: subject, action, object, outcome, polarity, quantity, time, hedge. |
| Support | A claim is supported when lived, unrevoked records entail it, the exact checks pass and none contradicts it. |
| Revocation | A new signed record saying that a source or record can no longer be relied upon. Nothing is erased. |
| Hearsay | Anything received from another speaker or agent. It is `reported` for the receiver. |
| Consolidation | Optional offline summarising and hypothesising over records. It never creates livedness. |

## Layers

1. Attestation
2. Ledger
3. Provenance algebra
4. Revocation
5. Temporal horizon and retrieval
6. Autobiographical Gate
7. Consolidation (optional)

## Temporal horizon

- **Retention**: each lived event keeps a weight that decays with elapsed time, `w(d) = 2^(-d/h)`.
- **Primal impression**: the event being processed now.
- **Protention**: an expectation, recorded as `hypothetical`. Surprise is its difference from what then arrives.

This is a functional model inspired by Husserl's account of time-consciousness. It makes no claim that an agent
has experience in the phenomenal sense.

### Measures

- **Biographical density**: `D(t) = sum of w(t - t_e)` over the distinct events `e` the agent observed.
- **Subject continuity**: agreement between reruns of an agent with its own history, minus agreement between
  that agent and the same model given a swapped history. Controls: shuffled order, history as plain text.

## Consolidation is opt-in

Consolidation may call a model, and with a paid API that costs money. Therefore:

- It is **off by default**. The core never makes a model call for it.
- `pip` cannot ask questions while installing, so consent is asked by `flk init` or given in code.
- Turning it on requires a spending limit and shows an estimate first.
- It runs in batches, only over new records, and may use a smaller model than the agent's.
