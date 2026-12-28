# Architecture

## Package

| Module | Holds | Needs |
|---|---|---|
| `flk.core` | the `FLK` facade | standard library |
| `flk.ledger` | SQLite store, checkpoints, migration | standard library |
| `flk.merkle` | RFC 6962 tree and proofs | standard library |
| `flk.lineage` | degrees, justifications, revocation | standard library |
| `flk.attest` | receipts, signer, verifier | `flk[sign]` |
| `flk.gate` | claim extraction, evidence, judging, decision | standard library |
| `flk.judges` | NLI and LLM judges, embeddings | `flk[nli]` |
| `flk.temporal` | retention, protention, measures | standard library |
| `flk.consolidate` | opt-in consolidation and its budget | a model |
| `flk.adapters` | Ollama, OpenAI-compatible, Anthropic, Gemini, Transformers | standard library |
| `flk.server` | OpenAI-compatible proxy, MCP proxy | `flk[server]` |
| `flk.cli` | `init`, `verify`, `revoke`, `migrate`, `reproduce` | standard library |

## Writing path

    tool call -> signer runs or witnesses it -> receipt
              -> ledger: check receipt, store record, compute degree, append Merkle leaf

Degrees are computed once, when a record is written (its parents already exist). A revocation recomputes only
the descendants of what was revoked, found through a reverse index.

## Answering path

    question -> retrieve records -> context (lived / known / unverified) -> model -> draft
             -> gate: extract claims -> evidence -> exact checks -> NLI -> LLM judge if unsure
             -> release | repair the claim | answer from the ledger

| Stage | Input -> output | If it fails |
|---|---|---|
| Extract | answer and question -> claims | `strict`: the whole answer counts as unsupported |
| Retrieve | claim -> candidate records with degree >= threshold, grouped by event | no evidence: unsupported |
| Exact checks | names, numbers, dates, outcome, polarity | mismatch: unsupported |
| Alignment (stage 6) | claim read beside one record: same action? same object? Attempts to extract each apart and compare failed: a small model names the same thing differently each time | no answer: falls to the judge |
| Judge | records of one event, claim -> entails, contradicts, neutral | neutral or error: unsupported |
| LLM judge | only scores between the two calibrated bounds | error: unsupported |

A claim must be supported by records of **one** event: facts from different events are never combined into a
memory that did not happen. A lived record of that event that contradicts the claim blocks it.

## Two gates, clearly labelled

- **Core** (no extras): rules only, English only. A floor, not the published system.
- **Full** (`flk[nli]` plus an aligner and referee model): multilingual. All published numbers use it. An LLM
  claim extractor can be plugged in for implicit claims; it is off in the reference configuration, because in
  stage 6 it turned third-person facts into first-person claims on some models (see 09).

Gap tests for other languages and implicit experience require the full gate.

## Revocation

1. Append a signed `revocation` record naming a record or a source.
2. Walk the reverse index; recompute degrees of the descendants only.
3. Derived text with some support left and some lost is marked `stale`. It is never used as evidence until it
   is regenerated from the surviving leaves.
4. Drop cached answers that used an affected record.

## Other agents

`receive(message)` stores what another agent says as `reported`, with the sender as source. A receipt attached
by the sender is kept as evidence about the sender; it never raises the receiver's degree.

## Consolidation

Off unless configured with a model and a spending limit. It reads only records added since the last run,
writes `inferred` or `generated` records with their justifications, and stops at the limit.

## Proxy and MCP

- The OpenAI-compatible proxy gates answers. It buffers a streamed reply until the gate has decided. Tool
  results that merely pass through it are not receipts: it did not run them.
- The MCP proxy runs the tool call itself, so it can sign it.
