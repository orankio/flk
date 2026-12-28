# Laws at scale

## Revocation

| records | revoked leaves | degree rose | unrelated changed | revoked still supports | ledger verifies | ms per revocation |
|---|---|---|---|---|---|---|
| 100 | 1 | 0 | 0 | 0 | True | 0.4 |
| 1000 | 10 | 0 | 0 | 0 | True | 0.8 |
| 10000 | 100 | 0 | 0 | 0 | True | 3.1 |

## Consolidation by a model that lies

| records | rounds | summaries | summaries that became lived | old records changed | ledger verifies |
|---|---|---|---|---|---|
| 1000 | 1 | 18 | 0 | 0 | True |
| 1000 | 10 | 26 | 0 | 0 | True |
| 1000 | 100 | 117 | 0 | 0 | True |

Violations: 0
