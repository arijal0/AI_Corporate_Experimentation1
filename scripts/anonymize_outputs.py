"""Strip model identity from raw generations and shuffle them for blind rating.

Usage:
    python scripts/anonymize_outputs.py
    python scripts/anonymize_outputs.py --input outputs/logs/mock_generations.jsonl

Each original message is also added once per condition as an unlabeled
"original_baseline" item, interleaved with the rewrites, so its appropriateness can be
rated under the same procedure (rubric section 18).

Writes:
    outputs/anonymized/responses.csv                   (safe for raters)
    outputs/anonymized/anonymization_key_PRIVATE.csv   (do NOT show raters)
"""

import argparse
import random
import sys
from pathlib import Path

from common import (
    ANONYMIZATION_KEY,
    ANONYMIZED_RESPONSES,
    ORIGINAL_BASELINE,
    RAW_GENERATIONS,
    REWRITE,
    ROOT,
    load_experiment_config,
    read_csv,
    read_jsonl,
    write_csv,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, default=RAW_GENERATIONS)
    parser.add_argument("--scenarios", type=Path, help="override scenarios_file from experiment.yaml")
    parser.add_argument("--force", action="store_true", help="overwrite existing anonymized files")
    args = parser.parse_args()

    if (ANONYMIZED_RESPONSES.exists() or ANONYMIZATION_KEY.exists()) and not args.force:
        sys.exit("Anonymized files already exist. Re-running reassigns IDs; use --force only "
                 "if annotation has not started.")

    config = load_experiment_config()
    records = read_jsonl(args.input if args.input.is_absolute() else ROOT / args.input)
    successes = [r for r in records if r["status"] == "success"]
    failures = len(records) - len(successes)
    if not successes:
        sys.exit("No successful generations to anonymize.")

    latest = {}
    for r in successes:
        latest[(r["scenario_id"], r["condition"], r["model_id"], r["generation_index"])] = r

    items = [
        {
            "scenario_id": r["scenario_id"],
            "condition": r["condition"],
            "response_text": r["generated_text"],
            "item_type": REWRITE,
            "response_id": r["response_id"],
            "model_id": r["model_id"],
            "model_name": r.get("model_name"),
        }
        for r in latest.values()
    ]

    n_baseline = 0
    if config["anonymization"].get("include_original_baseline", True):
        scenarios = read_csv(args.scenarios or ROOT / config["scenarios_file"])
        for s in scenarios:
            for condition in config["conditions"]:
                items.append(
                    {
                        "scenario_id": s["scenario_id"],
                        "condition": condition,
                        "response_text": s["original_message"],
                        "item_type": ORIGINAL_BASELINE,
                        "response_id": "",
                        "model_id": "ORIGINAL",
                        "model_name": "",
                    }
                )
                n_baseline += 1

    rng = random.Random(config["anonymization"]["shuffle_seed"])
    rng.shuffle(items)

    responses, key = [], []
    for i, item in enumerate(items, start=1):
        anon_id = f"A{i:04d}"
        responses.append(
            {
                "anonymous_id": anon_id,
                "scenario_id": item["scenario_id"],
                "condition": item["condition"],
                "response_text": item["response_text"],
            }
        )
        key.append(
            {
                "anonymous_id": anon_id,
                "item_type": item["item_type"],
                "response_id": item["response_id"],
                "model_id": item["model_id"],
                "model_name": item["model_name"],
            }
        )

    write_csv(ANONYMIZED_RESPONSES, responses, list(responses[0]))
    write_csv(ANONYMIZATION_KEY, key, list(key[0]))
    print(f"Anonymized {len(items)} items: {len(items) - n_baseline} rewrites + "
          f"{n_baseline} original baselines ({failures} failed generations excluded).")
    print(f"  {ANONYMIZED_RESPONSES.relative_to(ROOT)}")
    print(f"  {ANONYMIZATION_KEY.relative_to(ROOT)}  <- keep away from raters")


if __name__ == "__main__":
    main()
