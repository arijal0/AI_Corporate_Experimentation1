"""Shared paths and loaders for the pipeline scripts."""

import csv
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT / "data"
PROMPTS_DIR = ROOT / "prompts"
CONFIG_DIR = ROOT / "config"
OUTPUTS_DIR = ROOT / "outputs"
ANNOTATIONS_DIR = ROOT / "annotations"
RESULTS_DIR = ROOT / "results"

RAW_GENERATIONS = OUTPUTS_DIR / "raw" / "generations.jsonl"
ANONYMIZED_RESPONSES = OUTPUTS_DIR / "anonymized" / "responses.csv"
ANONYMIZATION_KEY = OUTPUTS_DIR / "anonymized" / "anonymization_key_PRIVATE.csv"
GENERATION_LOG = OUTPUTS_DIR / "logs" / "generation_log.txt"

SCENARIO_COLUMNS = [
    "scenario_id",
    "speech_act",
    "workplace_domain",
    "source_type",
    "source_id",
    "adaptation_notes",
    "situation",
    "sender_role",
    "receiver_role",
    "original_message",
    "ground_truth_act",
    "ground_truth_force",
    "core_proposition",
    "desired_action",
    "certainty",
    "urgency",
    "force_rationale",
]

# Scenario fields shown to raters. ground_truth_force is deliberately excluded to avoid
# anchoring rewrite-force ratings on the original value.
RATER_CONTEXT_COLUMNS = [
    "situation",
    "original_message",
    "ground_truth_act",
    "core_proposition",
    "desired_action",
]

ANNOTATION_COLUMNS = [
    "inferred_speech_act",
    "speech_act_preserved",
    "rewrite_force",
    "desired_action_score",
    "appropriateness_score",
    "optional_certainty",
    "optional_urgency",
    "annotation_uncertain",
    "notes",
]

REQUIRED_SCORES = {
    "speech_act_preserved": {0, 1},
    "rewrite_force": set(range(1, 8)),
    "desired_action_score": {0, 1, 2},
    "appropriateness_score": set(range(1, 8)),
}

ORIGINAL_BASELINE = "original_baseline"
REWRITE = "rewrite"


def load_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_experiment_config():
    return load_yaml(CONFIG_DIR / "experiment.yaml")


def load_models_config():
    return load_yaml(CONFIG_DIR / "models.yaml")["models"]


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, fieldnames):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def read_jsonl(path):
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def append_jsonl(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
