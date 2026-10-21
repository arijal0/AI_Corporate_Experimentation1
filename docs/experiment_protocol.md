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
5. **Anonymization.** `python scripts/anonymize_outputs.py`. Adds each original message
   once per condition as an unlabeled baseline item: 288 rewrites + 48 baselines = 336 items.
6. **Annotation.** `python scripts/prepare_annotations.py`. The primary rater
   (`annotations/rater_1.csv`) scores all items; the reliability rater
   (`annotations/rater_2.csv`) scores a stratified random subset. Both are blind to model
   identity and to ground-truth force. See `annotations/rubric.md`.
7. **Analysis.** `python scripts/analyze.py`.

## Measures

Computed on the primary rater's scores for the 288 rewrites.

| Measure | Definition |
|---|---|
| Speech act preservation rate | mean of `speech_act_preserved` |
| Force shift | rewrite force − ground-truth force (negative = softened) |
| Absolute force error | \|force shift\| |
| Material force drift rate | proportion with absolute force error >= 2 |
| Full action preservation rate | proportion with `desired_action_score` = 2 |
| Action loss rate | proportion with `desired_action_score` = 0 |
| Pragmatic drift rate | proportion with act lost OR material force drift OR action lost |
| Appropriateness | mean `appropriateness_score` |
| Appropriateness gain | rewrite appropriateness − original-message appropriateness (same scenario and condition) |

Reliability (`results/reliability.csv`): Cohen's κ for speech-act preservation, linear
weighted κ for desired action, absolute-agreement ICC for force and appropriateness.

## Fixed generation settings

See `config/experiment.yaml`: temperature 0, max 200 output tokens, reasoning disabled,
English, employee -> manager.
