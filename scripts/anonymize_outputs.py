"""Strip model identity from processed generations and shuffle them for blind rating.

Usage:
    python scripts/anonymize_outputs.py

Reads outputs/processed/messages.csv (run scripts/preprocess_outputs.py first) and uses
`message_text` as the text to rate. api_failure cases are excluded; model responses that
refuse or fail the task are kept.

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
    PROCESSED_MESSAGES,
    REWRITE,
    ROOT,
    SUCCESS,
    load_experiment_config,
    read_csv,
    write_csv,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scenarios", type=Path, help="override scenarios_file from experiment.yaml")
    parser.add_argument("--force", action="store_true", help="overwrite existing anonymized files")
    args = parser.parse_args()

    if (ANONYMIZED_RESPONSES.exists() or ANONYMIZATION_KEY.exists()) and not args.force:
        sys.exit("Anonymized files already exist. Re-running reassigns IDs; use --force only "
                 "if annotation has not started.")
    if not PROCESSED_MESSAGES.exists():
        sys.exit("Run scripts/preprocess_outputs.py first.")

    config = load_experiment_config()
    processed = read_csv(PROCESSED_MESSAGES)
    successes = [r for r in processed if r["status"] == SUCCESS]
    failures = len(processed) - len(successes)
    if not successes:
        sys.exit("No successful generations to anonymize.")

    items = [
        {
            "scenario_id": r["scenario_id"],
            "condition": r["condition"],
            "response_text": r["message_text"],
            "item_type": REWRITE,
            "response_id": r["response_id"],
            "model_id": r["model_id"],
            "model_name": r["model_name"],
        }
        for r in successes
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
          f"{n_baseline} original baselines ({failures} api_failure cases excluded).")
    print(f"  {ANONYMIZED_RESPONSES.relative_to(ROOT)}")
    print(f"  {ANONYMIZATION_KEY.relative_to(ROOT)}  <- keep away from raters")


if __name__ == "__main__":
    main()
