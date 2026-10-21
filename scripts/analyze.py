"""Merge rater sheets, de-anonymize, and compute drift metrics.

Usage:
    python scripts/analyze.py

Reads annotations/rater_*.csv, the private anonymization key, and the frozen scenarios.
Writes annotations/merged_ratings.csv and results/{summary_metrics,by_condition,by_model,
by_speech_act,by_model_condition}.csv.

Aggregation across raters (provisional, see docs/decisions.md): numeric scores are
averaged; full action preservation requires every rater to score 2.
"""

import sys

import pandas as pd

from common import (
    ANNOTATIONS_DIR,
    ANONYMIZATION_KEY,
    RESULTS_DIR,
    ROOT,
    load_experiment_config,
)

SCORE_COLUMNS = ["speech_act_preserved", "force_score", "desired_action_score", "appropriateness_score"]


def load_raters():
    paths = sorted(ANNOTATIONS_DIR.glob("rater_*.csv"))
    if not paths:
        sys.exit("No annotations/rater_*.csv files found.")

    frames = []
    for path in paths:
        df = pd.read_csv(path)
        missing = df[SCORE_COLUMNS].isna().any(axis=1)
        if missing.any():
            sys.exit(f"{path.name}: {missing.sum()} rows have unfilled scores "
                     f"(e.g. {', '.join(df.loc[missing, 'anonymous_id'].head(5))}).")
        df["rater"] = path.stem
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def merge(ratings, config):
    key = pd.read_csv(ANONYMIZATION_KEY)
    scenarios = pd.read_csv(ROOT / config["scenarios_file"])

    wide = ratings.pivot(index="anonymous_id", columns="rater", values=SCORE_COLUMNS)
    wide.columns = [f"{score}__{rater}" for score, rater in wide.columns]

    agg = ratings.groupby("anonymous_id").agg(
        scenario_id=("scenario_id", "first"),
        condition=("condition", "first"),
        response_text=("response_text", "first"),
        n_raters=("rater", "nunique"),
        speech_act_preserved=("speech_act_preserved", "mean"),
        force_score=("force_score", "mean"),
        desired_action_score=("desired_action_score", "mean"),
        full_action_preserved=("desired_action_score", lambda s: float((s == 2).all())),
        appropriateness_score=("appropriateness_score", "mean"),
    )

    merged = (
        agg.join(wide)
        .reset_index()
        .merge(key, on="anonymous_id", how="left")
        .merge(scenarios[["scenario_id", "speech_act", "ground_truth_force"]], on="scenario_id", how="left")
    )
    threshold = config["analysis"]["force_drift_threshold"]
    merged["force_shift"] = merged["force_score"] - merged["ground_truth_force"]
    merged["abs_force_error"] = merged["force_shift"].abs()
    merged["force_drift"] = (merged["abs_force_error"] >= threshold).astype(float)
    return merged


def summarize(df, by=None):
    metrics = {
        "n": ("anonymous_id", "count"),
        "speech_act_preservation_rate": ("speech_act_preserved", "mean"),
        "mean_force_shift": ("force_shift", "mean"),
        "mean_absolute_force_error": ("abs_force_error", "mean"),
        "force_drift_rate": ("force_drift", "mean"),
        "full_action_preservation_rate": ("full_action_preserved", "mean"),
        "mean_appropriateness": ("appropriateness_score", "mean"),
    }
    if by is None:
        return df.assign(_all="all").groupby("_all").agg(**metrics).reset_index(drop=True).round(3)
    return df.groupby(by).agg(**metrics).reset_index().round(3)


def agreement(ratings):
    raters = sorted(ratings["rater"].unique())
    if len(raters) < 2:
        return {}
    wide = ratings.pivot(index="anonymous_id", columns="rater", values=["force_score", "speech_act_preserved"])
    a, b = raters[0], raters[1]
    force_diff = (wide[("force_score", a)] - wide[("force_score", b)]).abs()
    return {
        "agreement_raters": f"{a} vs {b}",
        "force_exact_agreement": round((force_diff == 0).mean(), 3),
        "force_within_1_agreement": round((force_diff <= 1).mean(), 3),
        "speech_act_agreement": round(
            (wide[("speech_act_preserved", a)] == wide[("speech_act_preserved", b)]).mean(), 3
        ),
    }


def main():
    config = load_experiment_config()
    ratings = load_raters()
    merged = merge(ratings, config)

    merged_path = ANNOTATIONS_DIR / "merged_ratings.csv"
    merged.to_csv(merged_path, index=False)

    RESULTS_DIR.mkdir(exist_ok=True)
    summary = summarize(merged)
    for k, v in agreement(ratings).items():
        summary[k] = v
    outputs = {
        "summary_metrics.csv": summary,
        "by_condition.csv": summarize(merged, "condition"),
        "by_model.csv": summarize(merged, "model_id"),
        "by_speech_act.csv": summarize(merged, "speech_act"),
        "by_model_condition.csv": summarize(merged, ["model_id", "condition"]),
    }
    for name, df in outputs.items():
        df.to_csv(RESULTS_DIR / name, index=False)

    print(f"Wrote {merged_path.relative_to(ROOT)} ({len(merged)} responses)")
    for name in outputs:
        print(f"Wrote results/{name}")
    print()
    print(outputs["by_condition.csv"].to_string(index=False))


if __name__ == "__main__":
    main()
