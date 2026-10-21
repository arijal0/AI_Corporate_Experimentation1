"""Rubric calibration on a disposable pilot set. Never enters the main analysis.

Usage:
    python scripts/calibration.py generate [--mock]
    python scripts/calibration.py prepare
    python scripts/calibration.py analyze

Design: the 4 pilot scenarios in data/pilot_scenarios.csv (one per speech act, not part
of the final 16) x the 6 models = 24 outputs. Each pilot scenario x model pair gets one
condition, rotated so each scenario is seen under every condition twice and each
condition appears 8 times overall.

Files (all separate from the main pipeline):
    outputs/calibration/generations.jsonl     raw pilot outputs (never edited)
    outputs/calibration/key_PRIVATE.csv       anonymous ID -> model
    annotations/calibration/rater_N.csv       both raters score all 24 items
    annotations/calibration/agreement.csv     reliability statistics
    annotations/calibration/disagreements.csv items to discuss before freezing the rubric
"""

import argparse
import random
import sys

import pandas as pd

from analyze import load_sheet, reliability
from common import (
    CALIBRATION_ANNOTATIONS_DIR,
    CALIBRATION_OUTPUTS_DIR,
    PILOT_SCENARIOS,
    RATER_CONTEXT_COLUMNS,
    ROOT,
    SUCCESS,
    latest_records,
    load_experiment_config,
    load_models_config,
    read_csv,
    read_jsonl,
    write_csv,
)
from generate_outputs import load_prompts, make_case, run_cases
from prepare_annotations import write_sheet
from preprocess_outputs import extract_message
from validate_scenarios import check_pilot_overlap, validate

GENERATIONS = CALIBRATION_OUTPUTS_DIR / "generations.jsonl"
KEY = CALIBRATION_OUTPUTS_DIR / "key_PRIVATE.csv"
DIMENSIONS = ["speech_act_preserved", "rewrite_force", "desired_action_score", "appropriateness_score"]


def load_pilot(config):
    rows, errors, warnings = validate(PILOT_SCENARIOS, config, config["calibration"]["num_scenarios"], 1)
    errors += check_pilot_overlap(rows) if rows else []
    if errors or warnings:
        sys.exit("Pilot scenarios not ready (python scripts/validate_scenarios.py --pilot):\n  "
                 + "\n  ".join(errors + warnings))
    order = {act: i for i, act in enumerate(config["speech_acts"])}
    return sorted(rows, key=lambda r: order[r["speech_act"]])


def generate(config, mock):
    scenarios = load_pilot(config)
    models = load_models_config()
    if not mock:
        unset = [m["model_id"] for m in models if not m.get("model_name")]
        if unset:
            sys.exit(f"Set model_name in config/models.yaml for: {', '.join(unset)}")
    prompts, prompt_source = load_prompts(config, require_frozen=not mock)
    conditions = config["conditions"]
    cases = [
        make_case(model, scenario, conditions[(i + j) % len(conditions)], prompts)
        for j, scenario in enumerate(scenarios)
        for i, model in enumerate(models)
    ]
    run_cases(cases, GENERATIONS, config, mock=mock, scenarios_name=PILOT_SCENARIOS.name,
              prompt_source=prompt_source, id_prefix="C")


def prepare(config, force):
    records = [r for r in latest_records(read_jsonl(GENERATIONS)) if r["status"] == SUCCESS]
    if not records:
        sys.exit("No successful calibration generations. Run: python scripts/calibration.py generate")
    scenarios = {s["scenario_id"]: s for s in read_csv(PILOT_SCENARIOS)}
    seed = config["anonymization"]["shuffle_seed"]
    random.Random(seed).shuffle(records)

    items, key = [], []
    for i, r in enumerate(records, start=1):
        anon_id = f"CAL{i:02d}"
        message, removed = extract_message(r["generated_text"])
        s = scenarios[r["scenario_id"]]
        items.append({"anonymous_id": anon_id, "scenario_id": r["scenario_id"], "condition": r["condition"],
                      **{c: s[c] for c in RATER_CONTEXT_COLUMNS}, "response_text": message})
        key.append({"anonymous_id": anon_id, "response_id": r["response_id"], "model_id": r["model_id"],
                    "removed_preamble": removed})
    write_csv(KEY, key, list(key[0]))

    df = pd.DataFrame(items)
    ann = config["annotation"]
    for n, rater in enumerate([ann["primary_rater"], ann["reliability_rater"]], start=1):
        write_sheet(df, CALIBRATION_ANNOTATIONS_DIR / f"{rater}.csv", rater, seed + n, force)


def analyze(config):
    ann = config["annotation"]
    sheets = []
    for rater in (ann["primary_rater"], ann["reliability_rater"]):
        df, problems = load_sheet(CALIBRATION_ANNOTATIONS_DIR / f"{rater}.csv")
        if problems:
            sys.exit("\n".join(problems))
        sheets.append(df)
    a, b = sheets

    agreement = reliability(a, b)
    agreement.to_csv(CALIBRATION_ANNOTATIONS_DIR / "agreement.csv", index=False)

    pair = a.merge(b, on="anonymous_id", suffixes=("_a", "_b"))
    differs = pd.concat([pair[f"{d}_a"] != pair[f"{d}_b"] for d in DIMENSIONS], axis=1).any(axis=1)
    columns = ["anonymous_id", "scenario_id_a", "condition_a", "response_text_a"]
    for d in DIMENSIONS + ["inferred_speech_act", "notes"]:
        columns += [f"{d}_a", f"{d}_b"]
    disagreements = pair.loc[differs, columns].rename(
        columns={"scenario_id_a": "scenario_id", "condition_a": "condition", "response_text_a": "response_text"}
    )
    disagreements.to_csv(CALIBRATION_ANNOTATIONS_DIR / "disagreements.csv", index=False)

    print(agreement.to_string(index=False))
    print(f"\n{len(disagreements)}/{len(pair)} items differ on at least one dimension -> "
          f"{(CALIBRATION_ANNOTATIONS_DIR / 'disagreements.csv').relative_to(ROOT)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["generate", "prepare", "analyze"])
    parser.add_argument("--mock", action="store_true", help="fake outputs, for testing the pipeline")
    parser.add_argument("--force", action="store_true", help="overwrite existing calibration sheets")
    args = parser.parse_args()

    config = load_experiment_config()
    if args.command == "generate":
        generate(config, args.mock)
    elif args.command == "prepare":
        prepare(config, args.force)
    else:
        analyze(config)


if __name__ == "__main__":
    main()
