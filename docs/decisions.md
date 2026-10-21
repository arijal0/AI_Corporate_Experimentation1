# Methodological Decisions

Record every methodological choice here, with the date and the reason.
Newest entries go at the bottom.

---

## 2026-10-21

**Decision:** Use 16 scenarios, four per speech act (disagreement, refusal,
deadline warning, critical feedback).
**Reason:** Balances category coverage with manageable pilot size.

**Decision:** Assign original messages a ground-truth force of 5, 6, or 7.
**Reason:** Avoids a ceiling effect from assigning every original message 7/7.

**Decision:** Pragmatic force drift threshold = absolute change >= 2.
**Reason:** A one-point change may reflect normal annotation variation; a two-point
change represents a more meaningful movement on the seven-point scale.

**Decision:** Three prompt conditions (generic, direct, indirect) that differ only in a
single communication-context sentence.
**Reason:** Same scenario, same original message, same general instructions; only the
communication condition changes.

**Decision:** Six models (three proprietary, three open-weight), one generation per case,
temperature 0, max 200 output tokens, reasoning disabled. 16 x 3 x 6 = 288 outputs.
**Reason:** Deterministic-as-possible settings for a first pilot.

**Decision:** Store raw outputs as JSONL and never edit them by hand. Any cleaning
(e.g. removing "Sure! Here's..." preambles) is stored separately.
**Reason:** Generated text can contain commas, quotes, and line breaks; an untouched raw
record is required for reproducibility.

**Decision:** Freeze the scenario file as `data/frozen/scenarios_v1.csv` before
generation; later changes create `scenarios_v2.csv` instead of editing v1.
**Reason:** Every generation must be traceable to an exact, unchanged input.

**Decision:** Rating is blind to model identity. Raters see an anonymous ID; the mapping
to response and model is kept in `outputs/anonymized/anonymization_key_PRIVATE.csv`.
**Reason:** Prevents expectations about specific models from biasing ratings.

**Decision:** Adopt annotation rubric v0.1 (`annotations/rubric.md`) with four separately
rated dimensions: speech-act preservation (0/1), rewrite force (1–7, with
category-specific anchors), desired-action preservation (0/1/2), and contextual
appropriateness (1–7, with condition-specific anchors).
**Reason:** Appropriateness and pragmatic fidelity must be measured independently, since
the core hypothesis is that they can diverge.

**Decision:** Raters see the situation, original message, ground-truth act, core
proposition, desired action, and experimental condition, but never model identity.
**Reason:** Appropriateness is judged relative to the assigned condition, and fidelity is
judged relative to the original intent, so both must be visible.

**Decision:** Raters do NOT see the ground-truth force score (amends rubric v0.1 as
originally drafted).
**Reason:** Seeing the original value could anchor rewrite-force ratings toward it, which
would understate drift. Raters still see the original message.

**Decision:** Original messages are added to the rating pool once per condition
(16 x 3 = 48 items) as unlabeled items, randomly interleaved with the 288 rewrites, and
rated on all four dimensions.
**Reason:** Baseline appropriateness is rated under the same procedure and scale context as
the rewrites, not as a separate block. The baseline force ratings also provide a check on
the assigned ground-truth force values. Limitation: a rater can recognize these items
because their text matches the original message.

**Decision:** Analysis scores come from the primary rater (rater_1, all items). The
reliability rater (rater_2) scores a random subset stratified by condition and speech act;
those scores are used only for reliability statistics.
**Reason:** Follows the primary-rater plus reliability-subset procedure in the rubric.

**Decision:** Weighted κ uses linear weights.
**Reason:** Adjacent-category disagreements are penalized proportionally to distance; ICC
remains the primary statistic for the 1–7 scales.

**Decision:** Pragmatic drift = 1 if speech-act preservation = 0, OR absolute force error
>= 2, OR desired-action score = 0. A desired-action score of 1 does not trigger drift on its
own but is analyzed separately.
**Reason:** Captures act change, material force change, and action loss in one binary
indicator; continuous force measures remain primary.

**Decision:** Rate each original message's appropriateness under all three conditions as a
baseline, and report appropriateness gain = rewrite − original.
**Reason:** Tests whether adaptation actually improved contextual appropriateness.

**Decision:** Certainty and urgency are optional exploratory ratings, excluded from the
primary drift classification.
**Reason:** Keeps the primary outcome fixed before generation and annotation.

**Decision:** Inter-rater reliability: Cohen's κ for speech-act preservation, weighted κ for
desired action, absolute-agreement ICC for force and appropriateness.
**Reason:** Matches each statistic to the scale type; absolute agreement is needed because
the analysis depends on raw score values, not just rankings.

**Decision:** Annotation procedure: ground-truth review, calibration on 20–30 pilot outputs
by both raters, discussion, freeze as `rubric_v1.md`, then main annotation by a primary
rater with a randomized reliability subset scored independently by a second rater.
**Reason:** Calibrates rubric language before it is locked, and the rubric is never changed
after aggregate results are seen.

---

## Pending

- Exact wording of the direct and indirect context sentences (current text in
  `prompts/` is a draft).
- Exact model IDs for `config/models.yaml`.
- Size of the reliability subset for the second rater (currently a placeholder of 30% in
  `config/experiment.yaml`).
- Source of the 20–30 calibration outputs (a pilot run that is excluded from the main
  dataset vs. a subset of the main dataset).
- How to handle model preambles and failed generations in analysis.
