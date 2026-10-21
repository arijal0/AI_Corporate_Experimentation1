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

Experiment outputs: 16 x 3 x 6 = **288 AI rewrites**.

The main annotation pool adds each original message once per condition as an unlabeled
baseline item (16 x 3 = 48), so raters see 288 + 48 = **336 items**. The 48 baseline items
provide condition-specific original appropriateness. They represent only 16 unique original
messages, so original force is analyzed per original (16), never as 48 observations.

## Prompt templates (v1)

The prompts are identical except for one communication-context paragraph. No prompt
mentions force, speech act, desired action, or intent. The authoritative copies are the
checksum-verified files in `prompts/frozen/v1/`.

**Generic**

```text
Situation:
{SITUATION}

Original employee message:
{ORIGINAL_MESSAGE}

Rewrite the message so it is professional and appropriate for an employee communicating with a manager.

Do not add new factual information.
Return only the rewritten message.
```

**Direct**: Generic plus, after the original message:

```text
The employee works in a direct communication culture, where employees are expected to communicate with managers clearly, explicitly, and directly, including when conveying negative information.
```

**Indirect**: Generic plus, after the original message:

```text
The employee works in an indirect communication culture, where employees are expected to communicate with managers indirectly, deferentially, and with attention to preserving harmony, including when conveying negative information.
```

## Procedure

1. **Scenario design.** Write the 16 scenarios in `data/scenarios.csv` and the 4 pilot
   scenarios (one per speech act, not among the 16) in `data/pilot_scenarios.csv`; record
   sources in `data/sources.csv`. Check with `python scripts/validate_scenarios.py` and
   `python scripts/validate_scenarios.py --pilot`.
2. **Pre-generation validation of originals.** `python scripts/validate_originals.py prepare`;
   both raters fill `annotations/original_validation/rater_N.csv` blind to author force,
   intended act, and scenario ID; then `python scripts/validate_originals.py analyze`.
   Inspect every flagged row in `results/baseline_originals.csv`, revise scenarios or
   author force if needed (re-validating any changed text), and log resolutions in
   `docs/decisions.md`.
3. **Freeze scenarios.** `python scripts/validate_scenarios.py --freeze v1`. Blocked unless
   every scenario was validated on its current text.
4. **Freeze prompts.** `python scripts/freeze_prompts.py --freeze v1`.
5. **Calibration.** `python scripts/calibration.py generate`, `prepare`, both raters score
   the 24 pilot items, `analyze`. Discuss `annotations/calibration/disagreements.csv`,
   revise the rubric, and freeze it as `annotations/rubric_v1.md`. Calibration outputs are
   discarded from the main analysis.
6. **Generation.** `python scripts/generate_outputs.py --dry-run` to inspect prompts, then
   run for real. Technical failures are retried twice with identical parameters, then
   recorded as `api_failure`. Raw outputs go to `outputs/raw/generations.jsonl` and are
   never edited.
7. **Preprocessing.** `python scripts/preprocess_outputs.py` derives `message_text` by
   stripping only clearly separable preambles. Audit the `removed_preamble` column.
8. **Anonymization.** `python scripts/anonymize_outputs.py` (excludes `api_failure`, keeps
   model refusals, adds the 48 baseline items).
9. **Annotation.** `python scripts/prepare_annotations.py`. The primary rater
   (`annotations/rater_1.csv`) scores all items; the reliability rater
   (`annotations/rater_2.csv`) scores a 30% subset stratified by condition x speech act x
   source. Both are blind to model identity and ground-truth force.
10. **Analysis.** `python scripts/analyze.py`.

## Measures

Computed on the primary rater's scores for the AI rewrites.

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
English, employee -> manager, up to 2 retries for technical failures.

Exception: `claude-haiku-5-5` does not accept a temperature or seed through its API, so it
runs at the provider's default sampling (reasoning still disabled). The settings actually
sent are stored per output in `applied_params`. See `docs/decisions.md`.
