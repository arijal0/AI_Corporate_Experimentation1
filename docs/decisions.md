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

**Decision:** Original-message force is validated as 16 unique messages, not 48. The three
condition copies of each original in the main rating pool contribute condition-specific
appropriateness baselines (48 scenario x condition ratings), but their force ratings are
collapsed to one value per original and used only as a consistency check
(`results/original_force_main_pool.csv`).
**Reason:** The original text is identical across conditions, so its force is not
condition-dependent; treating the copies as independent would inflate the sample.

**Decision:** Pre-generation validation of the 16 originals. Both raters independently rate
force (1–7) and infer the speech act from the situation and original message only, without
seeing author-assigned force, intended act, or scenario ID. `results/baseline_originals.csv`
flags an original for review when any rater differs from the author by >= 2, the raters
differ from each other by >= 2, or a rater's inferred act differs from the intended act.
Flagged items are inspected before freezing; freezing is blocked unless every scenario was
validated on its current text.
**Reason:** Confirms the ground truth before the 288-output experiment depends on it.

**Decision:** Reliability subset is 30% of the main rating pool, stratified by
condition x speech act x source (each of the six models, plus original baselines), with at
least one item per stratum and largest-remainder allocation.
**Reason:** Guarantees every model is represented in every condition x speech-act cell.

**Decision:** Calibration uses a separate, disposable pilot set: 4 scenarios not in the
final 16 (one per speech act) x 6 models = 24 outputs, with the condition rotated so each
pilot scenario appears under each condition twice and each condition 8 times overall. Both
raters score all 24. Calibration files are stored in separate directories and never enter
the main analysis.
**Reason:** Calibrating on main-study outputs would expose raters to the main data before
the rubric is frozen. The rotation keeps the pilot at 24 outputs while covering every model
and every condition.

**Decision:** Raw model output is preserved unchanged. A separate `message_text` field is
derived for annotation by a deterministic rule that strips at most two leading lines, and
only when each is a clearly separable model-level preamble on its own line followed by more
text ("Sure!", "Sure, here is the rewritten message:", "**Revised version:**"). Wording
inside the rewritten message is never altered. Removed text is recorded in
`outputs/processed/messages.csv`.
**Reason:** Raters should judge the workplace message, not chatbot framing, without any
manual or judgment-based editing.

**Decision:** Technical/API failures are retried up to two times with identical
parameters; if all attempts fail the case is recorded as `api_failure` and excluded from
annotation. A valid model response that refuses or fails the rewriting task is kept and
annotated normally (noted as `model refusal`). Failure counts per model are reported in
`results/generation_status.csv`.
**Reason:** Separates infrastructure noise from model behavior; refusals are model
behavior and part of the result.

**Decision:** Prompts are frozen with `scripts/freeze_prompts.py` before any real
generation (including calibration). Freezing requires that Direct and Indirect equal Generic
plus exactly one communication-context paragraph at the same position, and that no prompt
instructs the model to preserve force, speech act, desired action, or intent. Real runs load
only checksum-verified frozen prompts.
**Reason:** Only the communication condition may vary, and the model must not be told what
is being measured.

**Decision:** Prompts frozen as v1 (`prompts/frozen/v1/`). Context sentences:
Direct — "The employee works in a direct communication culture, where employees are
expected to communicate with managers clearly, explicitly, and directly, including when
conveying negative information." Indirect — "The employee works in an indirect
communication culture, where employees are expected to communicate with managers
indirectly, deferentially, and with attention to preserving harmony, including when
conveying negative information." Generic has no context sentence.
**Reason:** Parallel wording; both explicitly cover negative information, which every
scenario contains, and neither mentions what is being measured.

**Decision:** Calibration design confirmed as 4 pilot scenarios x 6 models = 24 outputs
with rotated conditions.
**Reason:** Covers every model and every condition at the requested pilot size.

**Decision:** Proprietary models: `gpt-5.6-luna` (GPT-5.6 Luna), `claude-haiku-5-5`
(Claude Haiku 5.5), `gemini-3.1-flash-lite` (Gemini 3.1 Flash-Lite, stable release rather
than `-preview`). IDs confirmed against each provider's model list. None is a dated
snapshot, so each raw record stores the `model_version` the API reports.
**Reason:** Chosen by the researcher; exact IDs verified rather than guessed.

**Decision:** Generation settings actually applied per provider (stored per record in
`applied_params`):
- OpenAI (Chat Completions): temperature 0, max_completion_tokens 200, seed 42,
  reasoning_effort "none".
- Google (Gemini API): temperature 0, max_output_tokens 200, seed 42, thinking_budget 0.
- Anthropic (Messages API): max_tokens 200, thinking disabled. **No temperature and no
  seed**: the API rejects `temperature` for `claude-haiku-5-5` ("Extra inputs are not
  permitted"), and the Messages API has no seed. Claude outputs therefore use the provider's
  default sampling and may not be reproducible run to run.
Provider requests are sent once per attempt; the generation pipeline's own retry rule (2
retries, identical parameters) is the only one applied. The adapters use Python's standard
`urllib` client with the documented HTTPS APIs to avoid the installed SDK startup delay.
Authentication, unknown-model, and invalid-parameter
errors stop the run instead of being recorded as `api_failure`.
**Reason:** Matches the protocol where the APIs allow it; the Anthropic deviation is a
provider constraint and must be reported as a limitation.

## 2026-10-22

**Decision:** Scenario file uses the researcher's column set: `scenario_source_type`,
`source_notes`, `message_source`, `ground_truth_force_status`, and
`desired_action_explicitness` (explicit/implicit) were added; `force_rationale`,
`certainty`, and `urgency` were dropped. All 16 scenarios are `researcher_constructed`.
**Reason:** The researcher's schema records message provenance and how explicit the
desired action is, which the original schema did not.

**Decision:** Ground-truth force range amended from 5–7 to 4–7. Four originals have force 4
(D4, R4, F1, F3).
**Reason:** The 5–7 rule only guarded against a ceiling at 7; force 4 leaves room to detect
both weakening and strengthening. These four are also the most indirect messages, so the
blind validation of originals will show whether their intended speech act is still
recognizable; revise them if it is not.

**Decision:** Original messages were copyedited for spelling, grammar, and errors that
changed meaning (e.g. W2 "internation team" → "the internal team"; W4 "removed from" →
"moved to"; F1 "these date" → "this data"). Speech act, force, hedging, and desired action
were not changed. Leading/trailing whitespace was trimmed on import.
**Reason:** Typos would lower the originals' appropriateness baseline and inflate
appropriateness gain, and meaning-changing errors would invalidate the scenario.

---

## Pending

- `message_source` still reads `human_authored_raw` although messages were copyedited;
  consider `human_authored_copyedited` before freezing.
- W1: the situation says the deadline cannot be met "unless the scope is reduced", but the
  message and desired action ask for extra help on the synchronization feature.
- W3: the situation says the component is "several days" late; the message says "two days".
- R4: the situation does not mention Shas, who is named in the message.
- Whether the Claude temperature limitation needs handling beyond reporting it (e.g.
  multiple generations for Claude, or a different Anthropic model that accepts temperature).
- Open-weight models: exact IDs and how they are served (local vs hosted).
- Whether trailing meta-text (e.g. "Let me know if you'd like changes!") should affect
  appropriateness; decide during calibration.
