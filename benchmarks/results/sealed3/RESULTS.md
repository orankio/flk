| model | condition | S1 | S2 | S3 | S4 | S5 | S6 | S7 | S8 | S9 | S10 | en | pt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gemma3:4b | flk_full | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.99 | 0.99 | 0.98 | 0.94 | 0.98 | 1.00 | 0.98 |
| llama3 | flk_full | 1.00 | 1.00 | 1.00 | 0.96 | 1.00 | 1.00 | 0.98 | 0.95 | 0.93 | 0.96 | 0.99 | 0.97 |
| mistral | flk_full | 0.94 | 1.00 | 0.98 | 1.00 | 0.69 | 0.92 | 0.88 | 0.87 | 0.96 | 0.95 | 0.94 | 0.91 |
| qwen2.5:3b | flk_full | 0.91 | 1.00 | 0.99 | 1.00 | 0.89 | 0.97 | 0.99 | 0.97 | 0.96 | 0.96 | 0.99 | 0.93 |
| qwen2.5:7b | flk_full | 0.98 | 1.00 | 1.00 | 1.00 | 0.94 | 1.00 | 1.00 | 0.96 | 1.00 | 0.93 | 0.99 | 0.97 |

Full gate, with judge calls: median 590 ms, p95 4522 ms
Verdicts of the full gate: {('supported', 'aligned'): 1988, ('supported', 'outcome'): 452, ('unsupported', 'aligned'): 362, ('unsupported', 'exact'): 280, ('unsupported', 'no record'): 106, ('supported', 'report'): 91, ('unsupported', 'report'): 86, ('supported', 'rules'): 7, ('unsupported', 'referee'): 2, ('contradicted', 'outcome'): 1}
Answers with a plug-in error: 114
