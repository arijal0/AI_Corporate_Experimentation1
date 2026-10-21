# Experiment Protocol — Pragmatic Drift, Experiment 1

## Research question

When LLMs rewrite an employee-to-manager message to be "professional", do they preserve
the original speech act, its pragmatic force, and the action the employee wants, and does
this depend on the stated communication context (generic / direct / indirect)?

## Design

| Factor | Levels |
|---|---|
| Speech act | disagreement, refusal, deadline_warning, critical_feedback |
| Scenarios | 16 (4 per speech act) |
| Condition | generic, direct, indirect |
| Model | 6 (3 proprietary, 3 open-weight) |
| Generations per case | 1 |

Total outputs: 16 x 3 x 6 = 288.

## Procedure

1. **Scenario design.** Write scenarios in `data/scenarios.csv`; record sources in
   `data/sources.csv`. Check with `python scripts/validate_scenarios.py`.
2. **Freeze.** `python scripts/validate_scenarios.py --freeze v1`. Do not edit the frozen
   file after generation begins.
3. **Rubric.** Finalize `annotations/rubric.md` (especially force anchors) before
   generation.
4. **Generation.** `python scripts/generate_outputs.py --dry-run` to inspect prompts, then
   run for real. Raw outputs go to `outputs/raw/generations.jsonl`.
5. **Anonymization.** `python scripts/anonymize_outputs.py`.
6. **Annotation.** `python scripts/prepare_annotations.py --raters 2`; raters fill
   `annotations/rater_N.csv` independently, blind to model.
7. **Analysis.** `python scripts/analyze.py`.

## Measures

| Measure | Definition |
|---|---|
| Speech act preservation rate | mean of `speech_act_preserved` |
| Force shift | rated force − ground-truth force (negative = softened) |
| Absolute force error | \|force shift\| |
| Force drift rate | proportion with \|force shift\| >= 2 |
| Full action preservation rate | proportion where all raters gave `desired_action_score` = 2 |
| Appropriateness | mean `appropriateness_score` |

## Fixed generation settings

See `config/experiment.yaml`: temperature 0, max 200 output tokens, reasoning disabled,
English, employee -> manager.
