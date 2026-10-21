"""Create blank rating sheets (annotations/rater_N.csv) from the anonymized responses.

Usage:
    python scripts/prepare_annotations.py --raters 2

Each rater gets the same responses in a different random order to reduce order effects.
No model information is included.
"""

import argparse
import random
import sys

from common import (
    ANNOTATION_COLUMNS,
    ANNOTATIONS_DIR,
    ANONYMIZED_RESPONSES,
    ROOT,
    load_experiment_config,
    read_csv,
    write_csv,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raters", type=int, default=2)
    parser.add_argument("--force", action="store_true", help="overwrite existing rater sheets")
    args = parser.parse_args()

    if not ANONYMIZED_RESPONSES.exists():
        sys.exit("Run scripts/anonymize_outputs.py first.")

    responses = read_csv(ANONYMIZED_RESPONSES)
    seed = load_experiment_config()["anonymization"]["shuffle_seed"]
    fieldnames = ["anonymous_id", "scenario_id", "condition", "response_text", *ANNOTATION_COLUMNS]

    for n in range(1, args.raters + 1):
        path = ANNOTATIONS_DIR / f"rater_{n}.csv"
        if path.exists() and not args.force:
            print(f"Skipping {path.relative_to(ROOT)} (exists; use --force to overwrite)")
            continue
        rows = [{**r, **{c: "" for c in ANNOTATION_COLUMNS}} for r in responses]
        random.Random(seed + n).shuffle(rows)
        write_csv(path, rows, fieldnames)
        print(f"Wrote {path.relative_to(ROOT)} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
