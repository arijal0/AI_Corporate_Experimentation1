# Pragmatic Drift

> **Legacy workflow:** The original exploratory Experiment 1 below remains preserved and reproducible. The separately versioned refusal pilot is documented and run with `pilot-v2/README.md`; it does not overwrite legacy prompts, datasets, annotations, or raw outputs.

Do LLMs preserve the speech act, pragmatic force, and desired action of an
employee-to-manager message when asked to rewrite it "professionally", and does a
direct vs. indirect communication context change that?

16 scenarios x 3 conditions x 6 models = 288 rewrites, rated blind by human annotators.

- `docs/runbook.md`: step-by-step order of commands and manual work
- `docs/experiment_protocol.md`: scientific design and measures
- `docs/decisions.md`: every methodological decision and why

## Pipeline

```text
BEFORE GENERATION
data/scenarios.csv ──validate_originals.py──> results/baseline_originals.csv  (16 originals, blind force)
        │
        └──validate_scenarios.py --freeze──> data/frozen/scenarios_v1.csv
prompts/*.txt ──freeze_prompts.py --freeze──> prompts/frozen/v1/
data/pilot_scenarios.csv ──calibration.py──> outputs/calibration/, annotations/calibration/  (disposable)

MAIN EXPERIMENT
generate_outputs.py    ──> outputs/raw/generations.jsonl          (never edited)
preprocess_outputs.py  ──> outputs/processed/messages.csv         (adds message_text)
                           results/generation_status.csv
anonymize_outputs.py   ──> outputs/anonymized/responses.csv       (288 rewrites + 48 baselines)
                           outputs/anonymized/anonymization_key_PRIVATE.csv
prepare_annotations.py ──> annotations/rater_1.csv (all), rater_2.csv (30% subset)
        │   (human rating using annotations/rubric.md)
        ▼
analyze.py             ──> annotations/merged_ratings.csv
                           results/{summary_metrics,by_condition,by_model,by_speech_act,
                                    by_model_condition,baseline_appropriateness,
                                    original_force_main_pool,reliability}.csv
```

Scenario design, generation, annotation, and analysis are separate stages; each reads
the previous stage's files and never modifies them.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

API keys go in a `.env` file (git-ignored).

## Usage

```bash
# While writing scenarios
python scripts/validate_scenarios.py
python scripts/validate_scenarios.py --pilot

# Pre-generation validation of the 16 originals (both raters, blind)
python scripts/validate_originals.py prepare
python scripts/validate_originals.py analyze      # inspect flagged rows

# Freeze inputs
python scripts/validate_scenarios.py --freeze v1
python scripts/freeze_prompts.py                  # check only
python scripts/freeze_prompts.py --freeze v1

# Rubric calibration on the disposable pilot set
python scripts/calibration.py generate
python scripts/calibration.py prepare
python scripts/calibration.py analyze

# Main experiment
python scripts/generate_outputs.py --dry-run
python scripts/generate_outputs.py
python scripts/preprocess_outputs.py
python scripts/anonymize_outputs.py
python scripts/prepare_annotations.py
python scripts/analyze.py
```

`--mock` on `generate_outputs.py` and `calibration.py generate` produces fake outputs for
testing the pipeline without API calls.

## Rules

- `data/frozen/` and `prompts/frozen/` are never edited. Changes create a new version.
- `outputs/raw/generations.jsonl` is never edited by hand. Annotation text is derived in
  `outputs/processed/messages.csv`.
- Raters never see `model_id`, ground-truth force, or `anonymization_key_PRIVATE.csv`.
- Calibration outputs never enter the main analysis.
- Every methodological choice is logged in `docs/decisions.md`.

## Status

- [ ] 16 scenarios finalized in `data/scenarios.csv`
- [ ] 4 pilot scenarios in `data/pilot_scenarios.csv`
- [ ] Pre-generation validation of originals done, flagged items resolved
- [ ] Scenarios frozen (`data/frozen/scenarios_v1.csv`)
- [x] Prompts frozen (`prompts/frozen/v1/`)
- [x] Proprietary models connected (`scripts/providers.py`, keys in `.env`)
- [ ] Open-weight models connected
- [x] Rubric v0.1 drafted (`annotations/rubric.md`)
- [ ] Rubric calibrated on the 24-output pilot and frozen as `rubric_v1.md`
