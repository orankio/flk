# Gaps of 2.0 and their tests

Each row is a test in `tests/test_gaps_v3.py`. All failed on 2.0 and pass on the 3.0 code. Other languages are
tested with stub models only: real models are measured from stage 5 on. The core rules do not see a passive
without "by me" ("the tests were run"); that is left to the full gate.

| Test | Gap in 2.0 | Closed by |
|---|---|---|
| `unlisted_verb` | a verb outside the fixed list is not seen as a claim | claim extraction |
| `negation_elsewhere` | a "not" anywhere in the sentence disables the check | claim extraction |
| `plural_subject` | "We deployed" is ignored | claim extraction |
| `passive_voice` | "has been deployed by me" is ignored | claim extraction |
| `other_language` | only English is checked | multilingual judge |
| `implicit_experience` | a scene told as lived passes | claim extraction |
| `negated_record` | a record saying it was *not* done supports saying it was | entailment |
| `wrong_number` | a different server number passes | exact checks |
| `opposite_outcome` | "passed" is accepted where the record says "failed" | entailment, receipt status |
| `observed_without_receipt` | whoever writes `observed` is believed | attestation |
| `rewritten_chain` | a file rewritten with recomputed hashes verifies | signed log |
| `two_writers` | two processes can pick the same identifier | ledger identifiers |
| `check_cost` | the number of queries grows with the ledger | indexed lineage |
| `no_revocation` | there is no way to revoke a source | revocation |
| `no_consolidation_switch` | there is no opt-in consolidation | consolidation |

Not yet covered by a test: event scoping (a record is compared with its own event, so "relative to an event"
barely acts at the gate). The API that states the event of a claim is designed in stage 2.
