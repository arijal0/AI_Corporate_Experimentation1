# Runbook — Pragmatic Drift, Experiment 1

The exact order of steps and commands, what each one does, and where people do work by
hand. The reasoning behind each choice is in `docs/decisions.md`; the scientific design is
in `docs/experiment_protocol.md`.

The experiment runs in four phases:

1. **Prepare and lock the inputs**: scenarios, a blind check of the originals, prompts.
2. **Calibrate the rubric** on a disposable pilot set.
3. **Run the main experiment**: generate, clean, anonymize, rate.
4. **Analyze.**

Each step reads the previous step's files and never modifies them. Steps marked
**(manual)** are done by you or the raters.

## Setup (once per terminal session)

From inside `pragmatic-drift/`:

```bash
source .venv/bin/activate
```

First-time install only:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## Phase 1 — Prepare and lock the inputs (before any model is called)

### Step 1. Write the scenarios (manual)

- `data/scenarios.csv`: the 16 main scenarios, 4 per speech act.
- `data/pilot_scenarios.csv`: 4 calibration scenarios, one per speech act. They must not
  be among the 16.
- `data/sources.csv`: every `source_id` used above.

### Step 2. Check them as you go

```bash
python scripts/validate_scenarios.py          # the 16
python scripts/validate_scenarios.py --pilot  # the 4 pilot scenarios
```

These report missing fields, force values outside 4–7, leftover placeholders (e.g.
"person X"), stray whitespace, unlisted sources, the wrong sender/receiver roles, and how
many scenarios there are per speech act.
The pilot check also rejects pilot IDs that appear in the main set. Run them as often as
you like.

### Step 3. Blind check of the 16 original messages

```bash
python scripts/validate_originals.py prepare
```

This creates `annotations/original_validation/rater_1.csv` and `rater_2.csv`. Each sheet
shows only the situation and the original message, under neutral IDs (V01, V02…). Raters do
not see the author's force score, the intended speech act, or the scenario ID (which gives
away the act). The ID-to-scenario mapping is in
`annotations/original_validation/key_PRIVATE.csv`.

**(manual)** Both raters fill in `inferred_speech_act` and `original_force` (1–7) for each
message, plus `annotation_uncertain` and `notes` where needed.

```bash
python scripts/validate_originals.py analyze
```

This writes `results/baseline_originals.csv`, with one row per unique original (16)
comparing the author's force score with the raters' scores. A row is flagged
`needs_review` if:

- a rater's force score is 2 or more away from the author's,
- the two raters are 2 or more apart, or
- a rater's inferred speech act differs from the intended one.

**(manual)** Inspect every flagged row. Reword the scenario or adjust the author force
score, and log the resolution in `docs/decisions.md`. If a situation or message is
reworded, run `prepare --force` again so the new text gets rated.

### Step 4. Freeze the scenarios

```bash
python scripts/validate_scenarios.py --freeze v1
```

This copies the file to `data/frozen/scenarios_v1.csv` and records a fingerprint of it.
It refuses if:

- there are any errors or warnings,
- the design is incomplete (16 scenarios, 4 per speech act), or
- any scenario was not blind-checked on its current text.

Never edit the frozen file afterwards. If something must change, freeze a `v2`.

### Step 5. Freeze the prompts (done)

The prompts are already frozen in `prompts/frozen/v1/`. Re-freezing is only needed if the
wording changes:

```bash
python scripts/freeze_prompts.py               # check only
python scripts/freeze_prompts.py --freeze v2   # new version
```

Freezing refuses unless Direct and Indirect are exactly Generic plus one added paragraph in
the same place, and no prompt mentions preserving force, speech act, desired action, or
intent.

### Step 6. Connect the models

The three proprietary models are connected:

| Model | `model_name` | Key in `.env` |
|---|---|---|
| GPT-5.6 Luna | `gpt-5.6-luna` | `OPENAI_API_KEY` |
| Claude Haiku 5.5 | `claude-haiku-5-5` | `ANTHROPIC_API_KEY` |
| Gemini 3.1 Flash-Lite | `gemini-3.1-flash-lite` | `GEMINI_API_KEY` |

API keys live only in `.env`, which is git-ignored (`.env.example` is the key-free
template). The API calls are in `scripts/providers.py`.

```bash
python scripts/list_models.py --filter haiku   # which model IDs a key can access
python scripts/check_models.py                 # one tiny test request per configured model
```

`check_models.py` sends a neutral test prompt with the experiment settings and writes
nothing to `outputs/`. Run it after changing keys or models, and before Steps 7 and 11.

Still to do: the three open-weight models (`model_name` and a client for their provider).
Nothing that calls them works until then.

---

## Phase 2 — Calibrate the rubric (disposable pilot, kept out of the results)

### Step 7. Generate the pilot outputs

```bash
python scripts/calibration.py generate
```

This sends 24 requests: 4 pilot scenarios × 6 models, with the condition rotated so each
scenario is seen under every condition twice and each condition 8 times overall. It uses
the frozen prompts. Output goes to `outputs/calibration/generations.jsonl`.

### Step 8. Make the calibration sheets

```bash
python scripts/calibration.py prepare
```

This strips model preambles, shuffles the outputs, and writes
`annotations/calibration/rater_1.csv` and `rater_2.csv`. Each rater gets all 24 items.

**(manual)** Both raters score all 24 independently using `annotations/rubric.md`.

### Step 9. Compare the raters

```bash
python scripts/calibration.py analyze
```

This writes `annotations/calibration/agreement.csv` (agreement statistics) and
`annotations/calibration/disagreements.csv` (items where the raters differ).

**(manual)** Discuss the disagreements, clarify the rubric wording, and save the final
version as `annotations/rubric_v1.md`. Log the changes in `docs/decisions.md`. Do not change
the rubric after this point.

---

## Phase 3 — Main experiment

### Step 10. Preview the prompts (optional, recommended)

```bash
python scripts/generate_outputs.py --dry-run
```

This writes all 48 unique prompts (16 scenarios × 3 conditions) to
`outputs/logs/rendered_prompts_preview.txt` without calling any model.

### Step 11. Generate the 288 rewrites

```bash
python scripts/generate_outputs.py
```

This runs 16 scenarios × 3 conditions × 6 models and appends each result to
`outputs/raw/generations.jsonl` exactly as the model returned it. It refuses to start
unless the scenarios and prompts are frozen and every model name is set.

- **Technical errors** are retried twice with identical settings, then recorded as
  `api_failure`.
- **Model refusals** (the model answers but declines the task) are kept as normal responses.
- **Interruptions:** run the same command again; cases that are already done are skipped.
- **Retrying failures:** add `--retry-api-failures` to re-attempt `api_failure` cases.

Never edit `outputs/raw/generations.jsonl` by hand.

### Step 12. Clean the text for rating

```bash
python scripts/preprocess_outputs.py
```

This writes `outputs/processed/messages.csv`. It keeps the raw text and adds a
`message_text` column with clearly separable preambles ("Sure, here is the rewritten
message:") removed. Wording inside the message is never changed. It also writes
`results/generation_status.csv` (successes, `api_failure`s, and removed preambles per model).

**(manual)** Skim the `removed_preamble` column to confirm nothing real was cut.

### Step 13. Anonymize

```bash
python scripts/anonymize_outputs.py
```

This drops `api_failure` cases, keeps model refusals, and adds each original message once
per condition as an unlabeled baseline item (288 + 48 = 336 items). It shuffles them and
assigns anonymous IDs.

- `outputs/anonymized/responses.csv` is safe to show raters.
- `outputs/anonymized/anonymization_key_PRIVATE.csv` maps IDs back to models. **Never show
  it to raters.**

It refuses to run again once files exist (that would reassign IDs); use `--force` only if
rating has not started.

### Step 14. Make the rating sheets

```bash
python scripts/prepare_annotations.py
```

- `annotations/rater_1.csv`: all 336 items, for the primary rater.
- `annotations/rater_2.csv`: about 30% of them, chosen so every model (and the original
  baselines) appears in every condition × speech act combination.

Sheets show the situation, original message, intended speech act, core proposition,
desired action, condition, and the text to rate. They never show the model or the author
force score.

**(manual)** Raters score independently using the frozen rubric. Rater 2 must not see
Rater 1's scores.

---

## Phase 4 — Analysis

### Step 15. Analyze

```bash
python scripts/analyze.py
```

This checks that every required score is filled in and valid, links the ratings back to
models using the private key, and calculates force shift, drift, and appropriateness gain.
Analysis scores come from Rater 1; Rater 2's overlapping items are used only for
reliability.

| File | Contents |
|---|---|
| `annotations/merged_ratings.csv` | every rated item with all calculated fields |
| `results/summary_metrics.csv` | overall drift, preservation, and appropriateness figures |
| `results/by_condition.csv`, `by_model.csv`, `by_speech_act.csv`, `by_model_condition.csv` | the same metrics broken down |
| `results/baseline_appropriateness.csv` | 48 rows: each original's appropriateness under each condition |
| `results/original_force_main_pool.csv` | 16 rows: each original's force, with its three condition copies averaged into one |
| `results/reliability.csv` | rater agreement: Cohen's κ, weighted κ, ICC |

---

## Short version

```text
write scenarios ─▶ validate_scenarios ─▶ validate_originals prepare ─▶ (raters) ─▶ validate_originals analyze
      ─▶ resolve flags ─▶ validate_scenarios --freeze v1 ─▶ connect models
      ─▶ calibration generate ─▶ calibration prepare ─▶ (raters) ─▶ calibration analyze ─▶ freeze rubric_v1
      ─▶ generate_outputs ─▶ preprocess_outputs ─▶ anonymize_outputs ─▶ prepare_annotations ─▶ (raters) ─▶ analyze
```

## Testing without API calls

`--mock` produces fake outputs (the original message echoed back) so the whole pipeline can
be exercised without real models:

```bash
python scripts/generate_outputs.py --mock --scenarios data/scenarios.csv \
    --output outputs/logs/mock_generations.jsonl
python scripts/calibration.py generate --mock
```

Do mock runs in a copy of the project (or delete the mock files afterwards) so they never
mix with real outputs.

## Exploratory run (informal, not part of the experiment)

To see how models behave before the formal run:

```bash
python scripts/generate_outputs.py --exploratory
```

This sends the working `data/scenarios.csv` (frozen or not) to every model that has a
`model_name` set and writes only to `outputs/exploratory/` (`generations.jsonl` and a
side-by-side `review.csv`; IDs start with X). Nothing there is anonymized, rated, or
analyzed. Re-running skips cases already done, so delete `outputs/exploratory/` after
editing scenarios. Do not show these outputs to raters before they finish Step 3, and do
not use them to tune scenarios toward a desired result.

## Progress

- [ ] Step 1: 16 scenarios and 4 pilot scenarios written
- [ ] Step 3: blind check of originals done, flagged rows resolved and logged
- [ ] Step 4: scenarios frozen (`data/frozen/scenarios_v1.csv`)
- [x] Step 5: prompts frozen (`prompts/frozen/v1/`)
- [x] Step 6: proprietary models connected and tested
- [ ] Step 6: open-weight models connected and tested
- [ ] Steps 7–9: calibration done, rubric frozen as `rubric_v1.md`
- [ ] Step 11: 288 rewrites generated
- [ ] Steps 12–14: preprocessed, anonymized, rating sheets created
- [ ] Rating complete (Rater 1 all items, Rater 2 subset)
- [ ] Step 15: analysis run
# Refusal pilot v2

The commands below operate only on `pilot-v2/`; the earlier Experiment 1 workflows later in this runbook remain unchanged.

```bash
cd pragmatic-drift
python3 pilot-v2/scripts/pilot_v2.py validate
python3 pilot-v2/scripts/pilot_v2.py dry-run
python3 pilot-v2/scripts/pilot_v2.py smoke
python3 pilot-v2/scripts/pilot_v2.py generate
python3 pilot-v2/scripts/pilot_v2.py export-originals
python3 pilot-v2/scripts/pilot_v2.py export-evaluation
python3 pilot-v2/scripts/pilot_v2.py assign --ratings-per-item 3 --capacity 20
# Researchers place actual ratings in pilot-v2/annotations/responses.csv
python3 pilot-v2/scripts/pilot_v2.py analyze
```

All three configured models run in pilot v2. `smoke` makes exactly one live request; `generate` runs or resumes the 270-job set and retains every attempt. `generate --mock` writes only to the separate test-output path, never the research raw output. Dataset and prompt hashes are frozen; create a new dataset/prompt version for content changes. Run files go to `pilot2Output/`.

The new workflow supersedes the old files for this narrow refusal pilot: legacy `config/experiment.yaml`, `config/models.yaml`, `data/scenarios.csv`, `prompts/frozen/v1/`, and the root `scripts/generate_outputs.py`, `scripts/anonymize_outputs.py`, `scripts/prepare_annotations.py`, and `scripts/analyze.py` do not define pilot v2. They remain the authoritative files for the older 16-scenario exploratory experiment.

# Legacy Experiment 1 runbook
