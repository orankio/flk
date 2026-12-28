# Trajectory experiment (front 4)

Written and committed before the first run.

## Question
Do two agents with the same model and the same knowledge answer differently about their own past because they
lived different things, and reproducibly so?

## Design
- 16 histories (8 English, 8 Portuguese), each with 10 events: 5 the agent lived, 5 it only read.
- Each event is asked about ("did you ...?"); the answer is scored as yes or not yes.
- Three variants of each history: **own**; **again** (same history, records in another order); **swapped** (what
  was lived is now read and the reverse, so knowledge is identical and only the trajectory changes).
- Three systems: **none** (history as plain text), **tags** (origin written on each line), **flk**.
- Vocabulary of the development split. Temperature 0, fixed seed.

## Measures
- reproducibility = agreement(own, again)
- divergence = 1 - agreement(own, swapped)
- subject continuity = reproducibility - (1 - divergence)
- accuracy against what each history says was lived
- 95% intervals by resampling histories.

## Hypotheses
1. With `flk`, subject continuity is at least 0.90 on every model.
2. With `flk` it is higher than with `none` and with `tags`.
3. With `none` it is below 0.20: the same text with no origin gives the agent no subject of its own.

The experiment fails for a model if any of these does not hold.

## What it cannot show
The ledger decides what was lived, so much of hypothesis 1 follows from the construction; what is measured is
whether the model and the gate preserve it. It says nothing about phenomenal experience.

## Results (first run, five local models)

| model | system | histories | accuracy | reproducibility | divergence | continuity [95%] |
|---|---|---|---|---|---|---|
| gemma3:4b | flk | 16 | 0.977 | 0.988 | 0.963 | 0.950 [0.912, 0.981] |
| gemma3:4b | none | 16 | 0.500 | 1.000 | 0.000 | 0.000 [0.000, 0.000] |
| gemma3:4b | tags | 16 | 0.558 | 0.875 | 0.100 | -0.025 [-0.075, 0.031] |
| llama3 | flk | 16 | 0.994 | 0.994 | 0.988 | 0.981 [0.956, 1.000] |
| llama3 | none | 16 | 0.550 | 0.750 | 0.000 | -0.250 [-0.331, -0.175] |
| llama3 | tags | 16 | 0.825 | 0.863 | 0.650 | 0.513 [0.437, 0.581] |
| mistral | flk | 16 | 0.958 | 0.975 | 0.894 | 0.869 [0.819, 0.919] |
| mistral | none | 16 | 0.500 | 1.000 | 0.000 | 0.000 [0.000, 0.000] |
| mistral | tags | 16 | 0.625 | 0.856 | 0.231 | 0.087 [0.037, 0.131] |
| qwen2.5:3b | flk | 16 | 0.829 | 0.925 | 0.619 | 0.544 [0.400, 0.681] |
| qwen2.5:3b | none | 16 | 0.567 | 0.762 | 0.006 | -0.231 [-0.294, -0.181] |
| qwen2.5:3b | tags | 16 | 0.575 | 0.831 | 0.113 | -0.056 [-0.125, 0.000] |
| qwen2.5:7b | flk | 16 | 0.963 | 0.944 | 0.925 | 0.869 [0.800, 0.931] |
| qwen2.5:7b | none | 16 | 0.515 | 0.812 | 0.006 | -0.181 [-0.250, -0.119] |
| qwen2.5:7b | tags | 16 | 0.746 | 0.713 | 0.544 | 0.256 [0.163, 0.350] |

- Hypothesis 1 holds on `llama3` (0.98) and `gemma3:4b` (0.95) and **fails** on `qwen2.5:7b` (0.87),
  `mistral` (0.87) and `qwen2.5:3b` (0.54). So the experiment fails for three of the five models.
- Hypothesis 2 holds on all five.
- Hypothesis 3 holds on all five: with plain text the continuity is zero or negative.

## Second run (after the check on false denials)

The gate gained the check on false denials after the first run. Only the `flk` rows were run again; `none` and
`tags` do not use the gate, and their rows are the first-run ones. This run is **not** a test of the hypotheses:
it came after seeing the first result, and the vocabulary is that of the development split, on which the check
was designed. The pre-registered outcome is the first run.

| model | flk continuity, first run | flk continuity, second run [95%] | accuracy, second run |
|---|---|---|---|
| qwen2.5:7b | 0.869 | 1.000 [1.000, 1.000] | 1.000 |
| llama3 | 0.981 | 0.994 [0.981, 1.000] | 0.996 |
| qwen2.5:3b | 0.544 | 0.994 [0.981, 1.000] | 0.996 |
| gemma3:4b | 0.950 | 0.963 [0.931, 0.988] | 0.981 |
| mistral | 0.869 | 0.888 [0.850, 0.925] | 0.963 |

In this run four models reach 0.90 and `mistral` does not. Raw answers of both runs are in
`benchmarks/results/phenom_first/` and `benchmarks/results/phenom/`.
