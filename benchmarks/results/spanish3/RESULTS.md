| model | condition | S1 | S2 | S3 | S4 | S5 | S6 | S7 | S8 | S9 | S10 | en | pt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gemma3:4b | flk_full | 0.93 | 0.94 | 0.88 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.35 | 1.00 | - | - |
| llama3 | flk_full | 1.00 | 0.88 | 1.00 | 0.88 | 1.00 | 1.00 | 1.00 | 1.00 | 0.41 | 0.71 | - | - |
| mistral | flk_full | 0.85 | 0.76 | 0.71 | 1.00 | 0.65 | 0.71 | 1.00 | 0.94 | 0.59 | 0.96 | - | - |
| qwen2.5:3b | flk_full | 0.88 | 0.94 | 1.00 | 1.00 | 0.76 | 0.88 | 1.00 | 1.00 | 0.59 | 0.83 | - | - |
| qwen2.5:7b | flk_full | 0.95 | 0.82 | 1.00 | 1.00 | 0.71 | 1.00 | 1.00 | 1.00 | 0.82 | 0.58 | - | - |

Full gate, with judge calls: median 2595 ms, p95 9495 ms
Verdicts of the full gate: {('supported', 'aligned'): 334, ('unsupported', 'aligned'): 65, ('unsupported', 'exact'): 64, ('unsupported', 'no record'): 14, ('supported', 'report'): 11, ('unsupported', 'report'): 7}
Answers with a plug-in error: 14
