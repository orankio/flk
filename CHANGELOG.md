# Changelog

## 3.0.0 (unreleased)

- `flk demo`, `flk --version`, type hints marked with `py.typed`, `flk[all]`.
- Signed receipts, Merkle log, revocation, claims supported per event, stricter gate with model plug-ins,
  opt-in consolidation, hearsay, OpenAI-compatible and MCP proxies, `flk` command, ULB 3 generator.
- Gate: a sentence-by-sentence model reading for replies positively detected as neither English nor
  Portuguese, with exact checks by code; Spanish measured on new cases, other languages probed only.
- Receipts are required once a trusted key is given, or with `isolation="local"` or `"isolated"`;
  without either, `observed` is believed as in 2.0.
- Breaking: new ledger schema (`flk migrate`).

## 2.0.0
- First packaged release: ledger, lineage algebra, context builder, Autobiographical Gate, adapters.
- ULB 2 benchmark with an attacker who knows the memory layout.
- A neural variant was explored earlier and is not part of this release.
