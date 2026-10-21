"""Create rating sheets from the anonymized responses.

Usage:
    python scripts/prepare_annotations.py
    python scripts/prepare_annotations.py --reliability-fraction 0.4

The primary rater gets every item. The reliability rater gets a random subset of
`reliability_fraction` of the items, stratified by condition x speech act x source
(each of the six models, plus original baselines), so every model appears in every
condition x speech-act cell. Each sheet has its own random order.

Sheets include the scenario context from rubric section 1 (except ground-truth force)
and never include model information.
"""

import argparse
import sys

import numpy as np
import pandas as pd

from common import (
    ANNOTATION_COLUMNS,
    ANNOTATIONS_DIR,
    ANONYMIZATION_KEY,
    ANONYMIZED_RESPONSES,
    RATER_CONTEXT_COLUMNS,
    ROOT,
    load_experiment_config,
)

SHEET_COLUMNS = ["anonymous_id", "scenario_id", "condition", *RATER_CONTEXT_COLUMNS,
                 "response_text", *ANNOTATION_COLUMNS, "rater_id"]


def write_sheet(df, path, rater_id, seed, force):
    if path.exists() and not force:
        print(f"Skipping {path.relative_to(ROOT)} (exists; use --force to overwrite)")
        return
    sheet = df.sample(frac=1, random_state=seed).copy()
    for col in ANNOTATION_COLUMNS:
        sheet[col] = ""
    sheet["rater_id"] = rater_id
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet[SHEET_COLUMNS].to_csv(path, index=False)
    print(f"Wrote {path.relative_to(ROOT)} ({len(sheet)} items)")


def stratified_subset(items, strata, fraction, seed):
    """Proportional allocation with at least one item per stratum (largest-remainder rounding)."""
    rng = np.random.default_rng(seed)
    sizes = items.groupby(strata).size()
    exact = sizes * fraction
    quota = np.floor(exact).astype(int).clip(lower=1).clip(upper=sizes)
    remaining = int(round(fraction * len(items))) - int(quota.sum())
    if remaining > 0:
        order = pd.DataFrame({"rem": exact - np.floor(exact), "tie": rng.random(len(sizes))}, index=sizes.index)
        for idx in order.sort_values(["rem", "tie"], ascending=False).index:
            if remaining == 0:
                break
            if quota[idx] < sizes[idx]:
                quota[idx] += 1
                remaining -= 1
    parts = [
        group.sample(n=int(quota[name]), random_state=int(rng.integers(1 << 31)))
        for name, group in items.groupby(strata)
    ]
    return pd.concat(parts)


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
    key = pd.read_csv(ANONYMIZATION_KEY, keep_default_na=False)
    scenarios = pd.read_csv(ROOT / config["scenarios_file"], keep_default_na=False)
    items = responses.merge(key[["anonymous_id", "model_id"]], on="anonymous_id").merge(
        scenarios[["scenario_id", "speech_act", *RATER_CONTEXT_COLUMNS]], on="scenario_id", how="left"
    )
    if items["speech_act"].isna().any():
        sys.exit("Some responses reference scenario_ids missing from the scenarios file.")

    write_sheet(items, ANNOTATIONS_DIR / f"{ann['primary_rater']}.csv", ann["primary_rater"], seed + 1, args.force)

    if fraction > 0:
        subset = stratified_subset(items, ["condition", "speech_act", "model_id"], fraction, seed + 2)
        write_sheet(subset, ANNOTATIONS_DIR / f"{ann['reliability_rater']}.csv",
                    ann["reliability_rater"], seed + 3, args.force)
        coverage = subset.groupby("model_id").size().to_dict()
        print(f"  Reliability subset by source: {coverage}")


if __name__ == "__main__":
    main()
