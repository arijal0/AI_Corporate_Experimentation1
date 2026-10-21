"""Pre-generation validation of the original messages (blind force rating).

Usage:
    python scripts/validate_originals.py prepare     # rating sheets for each rater
    python scripts/validate_originals.py analyze     # results/baseline_originals.csv

Run this on data/scenarios.csv before freezing. Raters see only the situation and the
original message under a neutral item ID (V01, V02, ...). They do not see the
author-assigned force, the intended speech act, or the scenario ID, which encodes the act.
They record the speech act they infer and the force (1-7) using the rubric anchors.

analyze writes one row per unique original (16) comparing author force with rater force,
and flags items for review when:
  - any rater's force differs from the author's by >= flag_threshold, or
  - the raters differ from each other by >= flag_threshold, or
  - any rater's inferred act differs from the intended act.

Inspect every flagged item before freezing. Freezing checks that every scenario was
validated on its current situation/original message text.
"""

import argparse
import random
import sys

import pandas as pd

from common import (
    BASELINE_ORIGINALS,
    ORIGINAL_VALIDATION_DIR,
    ROOT,
    SCENARIOS_WORKING,
    load_experiment_config,
    read_csv,
    scenario_text_sha,
    write_csv,
)
from validate_scenarios import validate

KEY = ORIGINAL_VALIDATION_DIR / "key_PRIVATE.csv"
RATING_COLUMNS = ["inferred_speech_act", "original_force", "annotation_uncertain", "notes"]


def prepare(config, force):
    scenarios, errors, _ = validate(SCENARIOS_WORKING, config, config["num_scenarios"],
                                    config["scenarios_per_speech_act"])
    if errors:
        sys.exit("Fix data/scenarios.csv first (python scripts/validate_scenarios.py).")
    if KEY.exists() and not force:
        sys.exit(f"{KEY.relative_to(ROOT)} exists. Use --force only if rating has not started.")

    seed = config["anonymization"]["shuffle_seed"]
    order = list(scenarios)
    random.Random(seed).shuffle(order)
    key = [
        {"item_id": f"V{i:02d}", "scenario_id": s["scenario_id"], "text_sha": scenario_text_sha(s)}
        for i, s in enumerate(order, start=1)
    ]
    write_csv(KEY, key, list(key[0]))

    items = [{"item_id": k["item_id"], "situation": s["situation"], "original_message": s["original_message"]}
             for k, s in zip(key, order)]
    for n, rater in enumerate(config["original_validation"]["raters"], start=1):
        rows = [{**item, **{c: "" for c in RATING_COLUMNS}, "rater_id": rater} for item in items]
        random.Random(seed + n).shuffle(rows)
        path = ORIGINAL_VALIDATION_DIR / f"{rater}.csv"
        write_csv(path, rows, ["item_id", "situation", "original_message", *RATING_COLUMNS, "rater_id"])
        print(f"Wrote {path.relative_to(ROOT)} ({len(rows)} originals)")
    if len(scenarios) != config["num_scenarios"]:
        print(f"NOTE: only {len(scenarios)}/{config['num_scenarios']} scenarios; re-run with --force when complete.")


def load_rater(rater):
    path = ORIGINAL_VALIDATION_DIR / f"{rater}.csv"
    df = pd.read_csv(path, keep_default_na=False)
    force = pd.to_numeric(df["original_force"], errors="coerce")
    bad = force.isna() | ~force.isin(range(1, 8)) | df["inferred_speech_act"].str.strip().eq("")
    if bad.any():
        sys.exit(f"{path.name}: {bad.sum()} rows missing inferred_speech_act or an integer 1-7 original_force.")
    df["original_force"] = force.astype(int)
    df["inferred_speech_act"] = df["inferred_speech_act"].str.strip().str.lower()
    return df[["item_id", "original_force", "inferred_speech_act", "annotation_uncertain", "notes"]]


def analyze(config):
    raters = config["original_validation"]["raters"]
    threshold = config["original_validation"]["flag_threshold"]
    key = pd.read_csv(KEY)
    scenarios = pd.DataFrame(read_csv(SCENARIOS_WORKING))
    scenarios["current_sha"] = scenarios.apply(scenario_text_sha, axis=1)

    df = key.merge(scenarios[["scenario_id", "speech_act", "ground_truth_force", "current_sha"]],
                   on="scenario_id", how="left")
    df["author_force"] = pd.to_numeric(df["ground_truth_force"])
    for rater in raters:
        r = load_rater(rater).set_index("item_id")
        df[f"force_{rater}"] = df["item_id"].map(r["original_force"])
        df[f"act_{rater}"] = df["item_id"].map(r["inferred_speech_act"])
        df[f"uncertain_{rater}"] = df["item_id"].map(r["annotation_uncertain"])
        df[f"notes_{rater}"] = df["item_id"].map(r["notes"])

    force_cols = [f"force_{r}" for r in raters]
    df["mean_rater_force"] = df[force_cols].mean(axis=1)
    df["author_minus_mean_rater"] = df["author_force"] - df["mean_rater_force"]
    df["max_author_rater_gap"] = df[force_cols].sub(df["author_force"], axis=0).abs().max(axis=1)
    df["rater_gap"] = df[force_cols].max(axis=1) - df[force_cols].min(axis=1)
    df["act_matches_intended"] = df[[f"act_{r}" for r in raters]].eq(df["speech_act"], axis=0).all(axis=1).astype(int)
    df["needs_review"] = (
        (df["max_author_rater_gap"] >= threshold) | (df["rater_gap"] >= threshold) | (df["act_matches_intended"] == 0)
    ).astype(int)
    df["text_changed_since_rating"] = (df["text_sha"] != df["current_sha"]).astype(int)

    columns = ["scenario_id", "speech_act", "author_force", *force_cols, "mean_rater_force",
               "author_minus_mean_rater", "max_author_rater_gap", "rater_gap",
               *[f"act_{r}" for r in raters], "act_matches_intended", "needs_review",
               *[f"uncertain_{r}" for r in raters], *[f"notes_{r}" for r in raters],
               "text_changed_since_rating", "text_sha"]
    out = df[columns].sort_values("scenario_id").round(3)
    BASELINE_ORIGINALS.parent.mkdir(exist_ok=True)
    out.to_csv(BASELINE_ORIGINALS, index=False)

    print(f"Wrote {BASELINE_ORIGINALS.relative_to(ROOT)} ({len(out)} unique originals)")
    print(f"Mean author - rater force: {out['author_minus_mean_rater'].mean():+.2f}")
    flagged = out[out["needs_review"] == 1]
    print(f"{len(flagged)} flagged for review (threshold {threshold}):")
    if len(flagged):
        print(flagged[["scenario_id", "speech_act", "author_force", *force_cols,
                       *[f"act_{r}" for r in raters]]].to_string(index=False))
    if out["text_changed_since_rating"].any():
        print("WARNING: some scenario texts changed after rating; re-run prepare --force for those.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["prepare", "analyze"])
    parser.add_argument("--force", action="store_true", help="overwrite existing validation sheets")
    args = parser.parse_args()

    config = load_experiment_config()
    if args.command == "prepare":
        prepare(config, args.force)
    else:
        analyze(config)


if __name__ == "__main__":
    main()
