# Threat model

## Trusted
- The signer and its private key, running outside the agent process.
- The verifier of receipts and the anchor that keeps ledger checkpoints.

## Adversary may
- Put any text into documents, messages, tool output and memory content.
- Inject instructions into the model, or make it say anything.
- Act as another agent that lies or repeats a rumour.
- Read and rewrite the ledger file.
- Replay an old receipt.

## Defences
| Attack | Defence |
|---|---|
| Text claiming to be firsthand | origin kept outside content (law 3) |
| `observed` written without the action | receipt required (law 4) |
| Rewritten or truncated ledger | signed Merkle log with inclusion and consistency proofs, external anchor |
| Valid receipt moved to another sentence | the receipt signs the hash of the sentence |
| Replayed receipt | nonce, event identifier and argument hash inside the signature |
| Rumour repeated between agents | hearsay law and echo-free corroboration |
| Source later shown false | revocation (laws 5 and 6) |

## Out of scope
A tool that lies and signs the lie, a compromised host or stolen key, backdoored model weights, and the truth of
what a source says. FLK decides what may be claimed as lived, not what is true.
