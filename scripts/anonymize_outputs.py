"""Strip model identity from raw generations and shuffle them for blind rating.

Usage:
    python scripts/anonymize_outputs.py
    python scripts/anonymize_outputs.py --input outputs/logs/mock_generations.jsonl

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
    RAW_GENERATIONS,
    ROOT,
    load_experiment_config,
    read_jsonl,
    write_csv,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, default=RAW_GENERATIONS)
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
    successes = list(latest.values())

    rng = random.Random(config["anonymization"]["shuffle_seed"])
    rng.shuffle(successes)

    responses, key = [], []
    for i, r in enumerate(successes, start=1):
        anon_id = f"A{i:04d}"
        responses.append(
            {
                "anonymous_id": anon_id,
                "scenario_id": r["scenario_id"],
                "condition": r["condition"],
                "response_text": r["generated_text"],
            }
        )
        key.append(
            {
                "anonymous_id": anon_id,
                "response_id": r["response_id"],
                "model_id": r["model_id"],
                "model_name": r.get("model_name"),
            }
        )

    write_csv(ANONYMIZED_RESPONSES, responses, list(responses[0]))
    write_csv(ANONYMIZATION_KEY, key, list(key[0]))
    print(f"Anonymized {len(responses)} responses ({failures} failed records excluded).")
    print(f"  {ANONYMIZED_RESPONSES.relative_to(ROOT)}")
    print(f"  {ANONYMIZATION_KEY.relative_to(ROOT)}  <- keep away from raters")


if __name__ == "__main__":
    main()
