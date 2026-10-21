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

---

## Pending

- Exact wording of the direct and indirect context sentences (current text in
  `prompts/` is a draft).
- Exact model IDs for `config/models.yaml`.
- Whether raters should see the `condition` column (it may bias force ratings).
- How to aggregate disagreeing raters (currently: average numeric scores; full action
  preservation requires all raters to give 2). Consider adjudication instead.
- Inter-rater reliability statistic (e.g. Krippendorff's alpha, weighted kappa).
- How to handle model preambles and failed generations in analysis.
