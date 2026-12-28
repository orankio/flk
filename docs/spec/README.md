# FLK 3.0 specification (draft, stage 1)

**No record, no claim.** An agent must not assert that it lived what its record does not show, in any language,
after any summary, revocation or exchange with another agent.

1. [Concepts](01-concepts.md)
2. [Definitions and laws](02-laws.md)
3. [Threat model](03-threat-model.md)
4. [Gaps of 2.0 and their tests](04-gaps.md)
5. [Architecture](05-architecture.md)
6. [Data schema and receipts](06-data-and-receipts.md)
7. [Interfaces](07-api.md)
8. [Migration from 2.0](08-migration.md)
9. [Evaluation protocol](09-evaluation.md)

Two kinds of guarantee are always reported apart:

- **By construction**: properties of the ledger and the algebra. Proved, and checked by property tests.
- **Measured**: anything that depends on a model (finding and judging claims). The published number is the one
  measured on the sealed test set.

Status: implemented in stage 4 and tested without models. Not yet done: real NLI and extractor models, the
evaluation harness, `flk reproduce`, the LongMemEval or LoCoMo adaptation and the human labels. The Anthropic and
Gemini adapters have not been run against the services. Embedding retrieval is a plug-in with no default.
