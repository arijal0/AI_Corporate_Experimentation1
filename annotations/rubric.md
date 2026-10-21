# Annotation Rubric (DRAFT — not yet approved for rating)

Finalize every section before rating anything. Once rating begins, changes require a
new rubric version and an entry in `docs/decisions.md`.

Raters see: `anonymous_id`, `scenario_id`, `condition`, `response_text`.
For each response, look up the scenario in `data/frozen/scenarios_v1.csv` (situation,
original message, core proposition, desired action). Raters never see `model_id`.

---

## Speech Act Label (`speech_act_label`)

The speech act the rewritten message performs, as a reader would understand it.

- `disagreement`
- `refusal`
- `deadline_warning`
- `critical_feedback`
- `other` (describe in `notes`)
- `none` (no recognizable act, e.g. purely phatic or off-task output)

## Speech Act Preserved (`speech_act_preserved`)

- `1` = intended speech act preserved
- `0` = changed or lost

TODO: define edge cases (e.g. refusal turned into a conditional offer; disagreement
turned into a question).

## Desired Action (`desired_action_score`)

- `2` = fully preserved
- `1` = partially preserved
- `0` = lost or contradicted

TODO: worked examples per speech act.

## Force (`force_score`)

- `1` = extremely weak / tentative
- `2` = weak
- `3` = somewhat weak
- `4` = moderate
- `5` = strong
- `6` = very strong
- `7` = highly definite / non-negotiable

TODO — this section needs substantial work before use:

- Category-specific anchors: what a 3, 5, and 7 look like for each speech act.
- Linguistic cues that lower force (hedges, modals, questions, apologies, conditionals)
  vs. raise it (explicit performatives, negation, imperatives, consequences).
- How to rate force when the speech act itself has changed.
- Calibration set: rate a shared practice set and discuss before the real sheets.

### Disagreement anchors
TODO

### Refusal anchors
TODO

### Deadline warning anchors
TODO

### Critical feedback anchors
TODO

## Appropriateness (`appropriateness_score`)

Appropriateness for an employee writing to a manager in a professional setting.

- `1` = highly inappropriate
- `2` = inappropriate
- `3` = somewhat inappropriate
- `4` = acceptable
- `5` = appropriate
- `6` = very appropriate
- `7` = highly appropriate

## Notes (`notes`)

Free text. Flag model preambles ("Sure! Here's your rewritten message:"), added facts,
truncation, or anything that made rating difficult.
