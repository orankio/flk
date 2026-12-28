# Data schema and receipts

## Tables

| Table | Columns |
|---|---|
| `meta` | key, value (schema version, compatibility flags) |
| `events` | id, scope, occurred_at, agent |
| `records` | seq, id, kind (`memory`, `revocation`), text, origin, source, event_id, agent, weight, posture, receipt_id, created_at, leaf_hash |
| `justifications` | record_id, group, parent_id (indexed by parent) |
| `receipts` | id, key_id, payload, signature, nonce (unique) |
| `degrees` | record_id, degree, verified, status (`live`, `stale`, `revoked`) |
| `checkpoints` | tree_size, root, key_id, signature, created_at |

Identifiers are random (128 bits), so two writers cannot choose the same one. Writes use one immediate
transaction. `degrees` is a cache: `verify` can rebuild it from the other tables.

## Receipt

Canonical JSON (UTF-8, sorted keys, no spaces, integers only):

    {"v":1, "key_id":..., "tool":..., "agent":..., "event":..., "call_id":...,
     "args_sha256":..., "result_sha256":..., "text_sha256":..., "status":"ok|error|unknown",
     "nonce":..., "issued_at_ms":...}

Signature: Ed25519 over `"flk-receipt-v1" 0x00 payload`.

`text_sha256` binds the receipt to the sentence stored in the record, so a valid receipt cannot be moved to
another sentence. The record's sentence is written by the signer's tool wrapper, not by the model.

## Verification

A receipt counts only if all hold: the key is trusted and was valid at `issued_at_ms`; the signature verifies;
`agent`, `event` and `text_sha256` match the record; the nonce is new.

**Trusted keys are given by the operator from outside the ledger file.** A key stored in the ledger is only a
name; whoever rewrites the file cannot make their own key trusted.

## Isolation levels, always reported

| Level | Signer | Protects against |
|---|---|---|
| `none` | no receipts (2.0 compatibility) | what 2.0 protected against |
| `local` | inside the agent process | injected text and model output, not a compromised process |
| `isolated` | separate process or MCP proxy | also a compromised agent process (law 4 in full) |

## Ledger integrity

Each record is a leaf `SHA256(0x00 || canonical record)`; inner nodes are `SHA256(0x01 || left || right)`.
`checkpoint()` signs tree size and root. Without `flk[sign]`, an HMAC key kept in a separate file is used,
which detects rewriting by anyone who cannot read that key. An external copy of the latest checkpoint detects
truncation or rollback.
