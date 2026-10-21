# Pragmatic Drift

Do LLMs preserve the speech act, pragmatic force, and desired action of an
employee-to-manager message when asked to rewrite it "professionally", and does a
direct vs. indirect communication context change that?

16 scenarios x 3 conditions x 6 models = 288 rewrites, rated blind by human annotators.

## Pipeline

```text
data/scenarios.csv ──freeze──> data/frozen/scenarios_v1.csv
        │
        ▼  prompts/{generic,direct,indirect}.txt  x  config/models.yaml
scripts/generate_outputs.py   ──> outputs/raw/generations.jsonl     (never edit)
        │
scripts/anonymize_outputs.py  ──> outputs/anonymized/responses.csv
                                  outputs/anonymized/anonymization_key_PRIVATE.csv
        │
scripts/prepare_annotations.py ─> annotations/rater_1.csv, rater_2.csv
        │   (human rating using annotations/rubric.md)
        ▼
scripts/analyze.py            ──> annotations/merged_ratings.csv
                                  results/{summary_metrics,by_condition,by_model,by_speech_act}.csv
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

# When all 16 are final
python scripts/validate_scenarios.py --freeze v1

# Inspect every rendered prompt without calling any API
python scripts/generate_outputs.py --dry-run

# Test the whole pipeline end-to-end with fake outputs
python scripts/generate_outputs.py --mock --scenarios data/scenarios.csv \
    --output outputs/logs/mock_generations.jsonl

# Real run (requires frozen scenarios + model_name set in config/models.yaml)
python scripts/generate_outputs.py
python scripts/anonymize_outputs.py
python scripts/prepare_annotations.py --raters 2
python scripts/analyze.py
```

## Rules

- `data/frozen/` files are never edited. Changes create a new version (`scenarios_v2.csv`).
- `outputs/raw/generations.jsonl` is never edited by hand. Cleaned text goes in a separate file.
- Raters never see `model_id` or `anonymization_key_PRIVATE.csv`.
- Every methodological choice is logged in `docs/decisions.md`.

## Status

- [ ] 16 scenarios finalized in `data/scenarios.csv`
- [ ] Rubric finalized (`annotations/rubric.md`, especially force anchors)
- [ ] Direct / indirect prompt wording finalized
- [ ] Exact model IDs in `config/models.yaml`
- [ ] Provider clients implemented in `scripts/generate_outputs.py`
