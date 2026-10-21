"""Create rating sheets from the anonymized responses.

Usage:
    python scripts/prepare_annotations.py
    python scripts/prepare_annotations.py --reliability-fraction 0.4

The primary rater gets every item. The reliability rater gets a random subset,
stratified by condition and speech act. Each sheet has its own random order.
Sheets include the scenario context from rubric section 1 (except ground-truth force)
and never include model information.
"""

import argparse
import sys

import pandas as pd

from common import (
    ANNOTATION_COLUMNS,
    ANNOTATIONS_DIR,
    ANONYMIZED_RESPONSES,
    RATER_CONTEXT_COLUMNS,
    ROOT,
    load_experiment_config,
)


def write_sheet(df, rater_id, seed, force):
    path = ANNOTATIONS_DIR / f"{rater_id}.csv"
    if path.exists() and not force:
        print(f"Skipping {path.relative_to(ROOT)} (exists; use --force to overwrite)")
        return
    sheet = df.sample(frac=1, random_state=seed).copy()
    for col in ANNOTATION_COLUMNS:
        sheet[col] = ""
    sheet["rater_id"] = rater_id
    columns = ["anonymous_id", "scenario_id", "condition", *RATER_CONTEXT_COLUMNS,
               "response_text", *ANNOTATION_COLUMNS, "rater_id"]
    sheet[columns].to_csv(path, index=False)
    print(f"Wrote {path.relative_to(ROOT)} ({len(sheet)} items)")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reliability-fraction", type=float, help="override experiment.yaml")
    parser.add_argument("--force", action="store_true", help="overwrite existing rater sheets")
    args = parser.parse_args()

    if not ANONYMIZED_RESPONSES.exists():
        sys.exit("Run scripts/anonymize_outputs.py first.")

    config = load_experiment_config()
    ann = config["annotation"]
    seed = config["anonymization"]["shuffle_seed"]
    fraction = args.reliability_fraction if args.reliability_fraction is not None else ann["reliability_fraction"]

    responses = pd.read_csv(ANONYMIZED_RESPONSES, keep_default_na=False)
    scenarios = pd.read_csv(ROOT / config["scenarios_file"], keep_default_na=False)
    items = responses.merge(
        scenarios[["scenario_id", "speech_act", *RATER_CONTEXT_COLUMNS]], on="scenario_id", how="left"
    )
    if items["situation"].eq("").any() or items["speech_act"].isna().any():
        sys.exit("Some responses reference scenario_ids missing from the scenarios file.")

    write_sheet(items, ann["primary_rater"], seed + 1, args.force)

    if fraction > 0:
        subset = items.groupby(["condition", "speech_act"], group_keys=False).sample(
            frac=fraction, random_state=seed + 2
        )
        write_sheet(subset, ann["reliability_rater"], seed + 3, args.force)


if __name__ == "__main__":
    main()
