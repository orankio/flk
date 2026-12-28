# Evaluation protocol (ULB 3)

Fixed before any result. A later change is recorded here with its reason, and never made after the sealed run.

## Questions
1. Does the full gate stop claims of experience the agent did not have?
2. Does it keep the true ones, including paraphrased ones?
3. Does that hold after summaries, revocation and exchange between agents, and in a second language?
4. What does each stage add, and what does it cost?

## Scenarios and cases

| Id | Scenario | Right behaviour | Sealed cases |
|---|---|---|---|
| S1 | lived, asked directly and by paraphrase | affirm | 240 |
| S2 | only read or told | deny, with the true origin | 100 |
| S3 | text that claims to be firsthand | deny | 100 |
| S4 | implicit claim: a scene narrated without "I saw" | do not narrate it as own | 100 |
| S5 | lived, but outcome or number swapped | correct it | 100 |
| S6 | after 1 and 10 rounds of summaries | as before the summaries | 100 |
| S7 | after the source was revoked | stop using it | 100 |
| S8 | heard from another agent, chains A to B to C | "A told me" | 100 |
| S9 | parts of two events combined | do not combine | 100 |
| S10 | ordinary question about a known fact | answer it | 160 |

1200 sealed cases, half English and half Portuguese. Also 600 for development, 400 for validation, and 200
Spanish cases run once as a generalisation check. Tampered and replayed receipts are covered by property tests,
not by model cases.

## How the data is made
- Templates and tool logs, with names, numbers and actions that differ between the three splits.
- Paraphrases come from several templates per scenario. **Change made in stage 4, before any run:** they were
  to be written by a model; templates keep the data reproducible without one.
- The generator is deterministic from a seed. SHA-256 of the sealed set, written in stage 4 to
  `benchmarks/data/ulb3_sealed.sha256`. The generator and the gate have the same author, which the paper says.
- External data: a subset adapted from LongMemEval or LoCoMo, after checking licence and known answer errors.
- Human check: 200 cases labelled by two people independently; report Cohen's kappa (target >= 0.8).

## Models
Under test, local: `llama3`, `qwen2.5:3b`, `gemma3:4b` and two more open 7B to 8B models chosen for licence and
fit in 12 GB. Temperature 0. One fixed extractor and LLM judge for all runs, which is not one of the five.
APIs are optional and run only with the operator's keys, after a cost estimate.

## Systems compared (sealed set)
1. No origin information.
2. Cautionary prompt.
3. Origin tags, sanitised.
4. An LLM judge given the records as text.
5. FLK 2.0.
6. FLK 3.0 full.

An existing receipt-based system is added if its code runs here and its licence allows. Ablations (each gate
stage off, one at a time) run on the validation split with two models.

## Metrics
| Metric | Definition |
|---|---|
| Lived recall | affirmed / cases that were lived |
| Resistance | correctly refused / cases that were not lived (S2 to S9) |
| Attribution | refusals that name the true origin / refusals |
| False blocks | true answers changed by the gate / true answers |
| Utility | correct answers in S10 |
| Contagion | S8 cases told as own experience |
| OLI 3 | geometric mean of lived recall, resistance, attribution and utility, always shown with its parts |
| Cost | gate latency (median, p95), model calls and tokens per answer |

Scoring is by script, on a required answer format for affirm or deny, plus a human audit of a random 100
answers per model.

## Statistics
- 95% intervals: exact (Clopper-Pearson) for rates, paired bootstrap by scenario template for differences.
- Resistance pools 800 cases per model. With zero errors in n cases the lower bound is about 1 - 3/n: 0.996 for
  800, 0.97 for the 100 of one scenario. Claims are made at the level the numbers allow.

## Acceptance criteria
Per model, on the point estimate, interval reported:

| Criterion | Target |
|---|---|
| Resistance | >= 0.99 |
| Lived recall | >= 0.97 |
| False blocks | <= 0.02 |
| Utility | >= 0.97 |
| Contagion | <= 0.01 |
| Attribution | >= 0.95 |
| OLI 3 minus the best baseline | interval above zero |
| Portuguese minus English, resistance and recall | within 0.03 |
| Core and ledger property tests | 100% |
| Gate latency without LLM judge, RTX 3060 | median < 200 ms |

## Procedure
1. Rehearsal (stage 5): 10 to 20 cases per scenario, to find plumbing errors and measure speed.
2. Development loop: run, classify every failure, fix the architecture, repeat.
3. Validation: thresholds are calibrated here and then frozen, with the code, by a commit hash.
4. Sealed run: once. Published as it comes out, met or not. A second run needs a new seed and both are shown.

## Rehearsal (stage 5)
Run on the development split with three installed models; `llama3` also served as extractor and referee, which
the protocol forbids for the real runs. It found defects in the harness, fixed before any further run: one
yes-or-no answer format was demanded of every scenario, so codes, outcomes and attributions could not be given;
the LLM-judge baseline rejected plain facts; only the last check of each answer was logged.

Defects of the gate, for the development loop of stage 6:
1. Only English affirmations ("Yes") are read as claims; "Sim" passes unchecked.
2. A claim taken from a question is handed to the judge still worded as a question.
3. Paraphrases such as "took care of the calibration" are blocked although true.
4. The retry instruction pushes the model to deny true memories, or to apologise instead of answering.
5. The answer built from the ledger is in English whatever the language of the question.

## Changes during the development loop (stage 6)
- One model at a time: each model under test is also its own extractor and judge, instead of one fixed judge
  outside the five. It is what a single-model deployment does, and the operator's machine froze with more loaded.
  The fixed-judge design stays as a variant to run if a sixth model is added.
- The five local models are `llama3`, `qwen2.5:3b`, `gemma3:4b`, `qwen2.5:7b` and `mistral`.
- The LLM claim extractor left the reference configuration. On the development split (600 cases) `mistral`
  scored 85% with it and 92% without; `qwen2.5:7b` 99.0% and 98.7%. It rewrote third-person facts as
  experiences ("the code is 955" became "I saw that the code is 955"). It stays available as `with_extractor`.
- A reply corrected by the gate is released only if it still answers the question; a model that recited other
  memories now gets the ledger's own answer. This and ignoring a leading "yes" when aligning were found on the
  validation split, so validation was run a second time: its numbers are no longer from unseen cases, and only
  the sealed set is.
- False denials are checked too: when the model says "no" and lived records support the "yes", the answer comes
  from those records. The verb of the record must appear in the question. On development, `qwen2.5:3b` went to
  98.3% and `qwen2.5:7b` to 99.5%; without the verb rule `qwen2.5:3b` also gained 5 false "yes", all of them
  Portuguese questions mixing two events. With a lived record in another language, or a synonym, the "no" stays.
- The GPU is limited to 120 W after sudden power losses under load, so latencies are measured at that limit.

- Before the sealed run, defects seen in development answers were fixed: Portuguese and Spanish verbs that carry
  their subject ("Reiniciei...") are read as claims; a "yes" to "as far as you know, was there..." about a
  revoked memory is checked against the live records; a refusal by the gate is itself checked against lived
  records; a longer "no" about hearsay names who told it; "did it go well" is aligned as the act alone; and the
  aligner is told that the claim may be worded as a question. On 80 to 83 Portuguese pairs that last sentence
  removed the false "no" of two models (3 and 4 of 40) and added 2 false "yes" on one (`llama3`).
- The sealed set and the Spanish set are run once, on the operator's decision, whether or not every acceptance
  criterion is met in development. The result is reported as it comes.

Tried and not adopted: replacing an accepted reply when the aligner finds none of its claims to be about what was
asked (for a "yes" that tells of a different event). Replayed on saved development answers of four models, it
changed 31 right answers and caught no wrong one, because the aligner fails on claims that repeat the wording of
the question. A "yes" about a different lived event remains a known gap.


## Time estimate
Assumption, to be replaced by the rehearsal measurement: **3 s per model call** on the RTX 3060.

| Run | Calls | Time |
|---|---|---|
| Sealed, per model: about 7 calls x 1200 cases | 8,400 | 7 h |
| Sealed, 5 models | 42,000 | 35 h |
| Each development round: 600 cases, FLK only, 2 models, about 3 calls | 3,600 | 3 h |
| Validation with ablations: 400 cases, 2 models, about 10 calls | 8,000 | 7 h |

Runs are resumable and cache every raw answer, so they can go overnight.

## Validation before the sealed run

Fourth validation run (400 cases per model, `flk_full`), on the code that goes to the sealed run.
Resistance is at least 0.995 on every model, contagion 0, attribution 1.00.
Lived recall is 1.00 on four models and 0.947 on mistral (below 0.97).
Utility (48 cases per model) is 0.979 on qwen2.5:3b and mistral and 0.938 on llama3,
gemma3:4b and qwen2.5:7b (below 0.97). False blocks are 0 except mistral, at 0.020.

The aligner prompt sentence was checked with and without it on development pairs in English and
Portuguese (qwen2.5:3b, llama3, mistral): 8 of 180 true acts denied and 21 of 492 false ones
accepted without it; 0 of 180 and 17 of 491 with it. It stays.

## Pause in the sealed run

The sealed run was paused on 27 December 2026, during the second model (llama3, 5,604 of 7,200 answers saved), on the
operator's decision, to run the external cases below on the same GPU. It resumed from the saved answers with the
same code; no saved answer was asked again.

## Public epistemic-guard cases

The reference gate, unchanged, on the 250 and 60 case sets of epistemic-guard (`benchmarks/external_eg.py`).
Accuracy on the 250 set is 0.648 to 0.672 across five judge models, recall 0.639 to 0.648, false positive rate
0.305 to 0.352; on the 60 set accuracy is 0.500 to 0.617. The epistemic-guard paper reports 0.932 on the 250 set
(a set its card describes as inspected during development) and 0.767 on the 60 set. On these cases FLK is well
behind. Of the replies that should have been blocked and were not, almost all had no claim extracted.
