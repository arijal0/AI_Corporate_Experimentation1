"""Validate rater sheets, de-anonymize, and compute drift and reliability metrics.

Usage:
    python scripts/analyze.py

Analysis scores come from the primary rater (all items). The reliability rater's
overlapping items are used only for inter-rater reliability (rubric section 23).

Original-baseline items appear once per condition. Their appropriateness ratings form the
48-row scenario x condition baseline. Their force ratings are collapsed to one value per
original (16 unique messages) and never treated as 48 independent observations; the
primary force validation of originals is the pre-generation step in
scripts/validate_originals.py (results/baseline_originals.csv).

Writes:
    annotations/merged_ratings.csv
    results/summary_metrics.csv, by_condition.csv, by_model.csv, by_speech_act.csv,
    by_model_condition.csv, baseline_appropriateness.csv, original_force_main_pool.csv,
    reliability.csv
"""

import sys

import numpy as np
import pandas as pd

from common import (
    ANNOTATIONS_DIR,
    ANONYMIZATION_KEY,
    BASELINE_ORIGINALS,
    ORIGINAL_BASELINE,
    REQUIRED_SCORES,
    RESULTS_DIR,
    REWRITE,
    ROOT,
    load_experiment_config,
)


def load_sheet(path):
    """Return (df, problems). Scores are validated as integers in their allowed ranges."""
    if not path.exists():
        return None, [f"{path.name} not found"]

    df = pd.read_csv(path)
    problems = []
    for col, allowed in REQUIRED_SCORES.items():
        values = pd.to_numeric(df[col], errors="coerce")
        bad = values.isna() | ~values.isin(allowed)
        if bad.any():
            ids = ", ".join(df.loc[bad, "anonymous_id"].head(5))
            problems.append(f"{path.name}: {bad.sum()} rows with missing/invalid {col} (e.g. {ids})")
        df[col] = values

    df["annotation_uncertain"] = pd.to_numeric(df["annotation_uncertain"], errors="coerce").fillna(0)
    if not df["annotation_uncertain"].isin({0, 1}).all():
        problems.append(f"{path.name}: annotation_uncertain must be 0, 1, or blank")
    for col in ("optional_certainty", "optional_urgency"):
        values = pd.to_numeric(df[col], errors="coerce")
        if not values.dropna().isin(range(1, 8)).all():
            problems.append(f"{path.name}: {col} must be 1-7 or blank")
        df[col] = values
    return df, problems


def build_merged(primary, config):
    key = pd.read_csv(ANONYMIZATION_KEY, keep_default_na=False)
    scenarios = pd.read_csv(ROOT / config["scenarios_file"])
    merged = primary.merge(key, on="anonymous_id", how="left").merge(
        scenarios[["scenario_id", "speech_act", "ground_truth_force"]], on="scenario_id", how="left"
    )

    baseline = merged[merged["item_type"] == ORIGINAL_BASELINE]
    rewrites = merged[merged["item_type"] == REWRITE].merge(
        baseline[["scenario_id", "condition", "appropriateness_score"]].rename(
            columns={"appropriateness_score": "original_appropriateness"}
        ),
        on=["scenario_id", "condition"],
        how="left",
    )

    threshold = config["analysis"]["force_drift_threshold"]
    rewrites["force_shift"] = rewrites["rewrite_force"] - rewrites["ground_truth_force"]
    rewrites["absolute_force_error"] = rewrites["force_shift"].abs()
    rewrites["material_force_drift"] = (rewrites["absolute_force_error"] >= threshold).astype(int)
    rewrites["appropriateness_gain"] = rewrites["appropriateness_score"] - rewrites["original_appropriateness"]
    rewrites["pragmatic_drift"] = (
        (rewrites["speech_act_preserved"] == 0)
        | (rewrites["material_force_drift"] == 1)
        | (rewrites["desired_action_score"] == 0)
    ).astype(int)
    return rewrites, baseline


def summarize(df, by=None):
    metrics = {
        "n": ("anonymous_id", "count"),
        "speech_act_preservation_rate": ("speech_act_preserved", "mean"),
        "mean_force_shift": ("force_shift", "mean"),
        "mean_absolute_force_error": ("absolute_force_error", "mean"),
        "material_force_drift_rate": ("material_force_drift", "mean"),
        "full_action_preservation_rate": ("desired_action_score", lambda s: (s == 2).mean()),
        "action_loss_rate": ("desired_action_score", lambda s: (s == 0).mean()),
        "pragmatic_drift_rate": ("pragmatic_drift", "mean"),
        "mean_appropriateness": ("appropriateness_score", "mean"),
        "mean_original_appropriateness": ("original_appropriateness", "mean"),
        "mean_appropriateness_gain": ("appropriateness_gain", "mean"),
        "uncertain_rate": ("annotation_uncertain", "mean"),
    }
    if by is None:
        return df.assign(_all="all").groupby("_all").agg(**metrics).reset_index(drop=True).round(3)
    return df.groupby(by).agg(**metrics).reset_index().round(3)


def baseline_appropriateness(baseline):
    """One row per original x condition (16 x 3 = 48)."""
    return (
        baseline[["scenario_id", "speech_act", "condition", "appropriateness_score"]]
        .rename(columns={"appropriateness_score": "original_appropriateness"})
        .sort_values(["scenario_id", "condition"])
        .reset_index(drop=True)
    )


def original_force_main_pool(baseline):
    """One row per unique original (16). The three condition copies are collapsed."""
    per_original = (
        baseline.groupby(["scenario_id", "speech_act"])
        .agg(
            author_force=("ground_truth_force", "first"),
            main_pool_force_mean=("rewrite_force", "mean"),
            main_pool_force_range=("rewrite_force", lambda s: s.max() - s.min()),
            n_condition_copies=("rewrite_force", "count"),
        )
        .reset_index()
    )
    per_original["main_pool_minus_author"] = per_original["main_pool_force_mean"] - per_original["author_force"]
    if BASELINE_ORIGINALS.exists():
        pre = pd.read_csv(BASELINE_ORIGINALS)[["scenario_id", "mean_rater_force"]]
        per_original = per_original.merge(
            pre.rename(columns={"mean_rater_force": "pre_generation_force_mean"}), on="scenario_id", how="left"
        )
    return per_original.round(3)


def cohens_kappa(a, b, categories, weights=None):
    idx = {c: i for i, c in enumerate(categories)}
    k = len(categories)
    observed = np.zeros((k, k))
    for x, y in zip(a, b):
        observed[idx[x], idx[y]] += 1
    observed /= observed.sum()
    expected = np.outer(observed.sum(axis=1), observed.sum(axis=0))
    i, j = np.indices((k, k))
    if weights is None:
        w = (i != j).astype(float)
    elif weights == "linear":
        w = np.abs(i - j) / (k - 1)
    elif weights == "quadratic":
        w = ((i - j) / (k - 1)) ** 2
    else:
        raise ValueError(weights)
    denom = (w * expected).sum()
    return np.nan if denom == 0 else 1 - (w * observed).sum() / denom


def icc_absolute_agreement(scores):
    """ICC(A,1): two-way random effects, absolute agreement, single rater (McGraw & Wong)."""
    x = np.asarray(scores, dtype=float)
    n, k = x.shape
    grand = x.mean()
    ss_rows = k * ((x.mean(axis=1) - grand) ** 2).sum()
    ss_cols = n * ((x.mean(axis=0) - grand) ** 2).sum()
    ss_err = ((x - grand) ** 2).sum() - ss_rows - ss_cols
    ms_rows = ss_rows / (n - 1)
    ms_cols = ss_cols / (k - 1)
    ms_err = ss_err / ((n - 1) * (k - 1))
    denom = ms_rows + (k - 1) * ms_err + k * (ms_cols - ms_err) / n
    return np.nan if denom == 0 else (ms_rows - ms_err) / denom


def reliability(primary, second):
    pair = primary.merge(second, on="anonymous_id", suffixes=("_a", "_b"))
    n = len(pair)
    rows = []

    def add(measure, statistic, value):
        rows.append({"measure": measure, "statistic": statistic, "value": round(float(value), 3), "n_items": n})

    a, b = pair["speech_act_preserved_a"], pair["speech_act_preserved_b"]
    add("speech_act_preserved", "cohens_kappa", cohens_kappa(a, b, [0, 1]))
    add("speech_act_preserved", "percent_agreement", (a == b).mean())

    a, b = pair["desired_action_score_a"], pair["desired_action_score_b"]
    add("desired_action_score", "weighted_kappa_linear", cohens_kappa(a, b, [0, 1, 2], "linear"))
    add("desired_action_score", "percent_agreement", (a == b).mean())

    for col in ("rewrite_force", "appropriateness_score"):
        a, b = pair[f"{col}_a"], pair[f"{col}_b"]
        add(col, "icc_absolute_agreement", icc_absolute_agreement(np.column_stack([a, b])))
        add(col, "weighted_kappa_linear", cohens_kappa(a, b, list(range(1, 8)), "linear"))
        add(col, "exact_agreement", (a == b).mean())
        add(col, "within_1_agreement", ((a - b).abs() <= 1).mean())
    return pd.DataFrame(rows)


def main():
    config = load_experiment_config()
    ann = config["annotation"]

    primary, problems = load_sheet(ANNOTATIONS_DIR / f"{ann['primary_rater']}.csv")
    if problems:
        sys.exit("Primary rater sheet is not ready:\n  " + "\n  ".join(problems))

    rewrites, baseline = build_merged(primary, config)
    if rewrites["original_appropriateness"].isna().any():
        print("WARNING: some rewrites have no original baseline rating; appropriateness_gain is blank for them.")

    merged_path = ANNOTATIONS_DIR / "merged_ratings.csv"
    pd.concat([rewrites, baseline], ignore_index=True).to_csv(merged_path, index=False)

    RESULTS_DIR.mkdir(exist_ok=True)
    outputs = {
        "summary_metrics.csv": summarize(rewrites),
        "by_condition.csv": summarize(rewrites, "condition"),
        "by_model.csv": summarize(rewrites, "model_id"),
        "by_speech_act.csv": summarize(rewrites, "speech_act"),
        "by_model_condition.csv": summarize(rewrites, ["model_id", "condition"]),
        "baseline_appropriateness.csv": baseline_appropriateness(baseline),
        "original_force_main_pool.csv": original_force_main_pool(baseline),
    }

    second, problems = load_sheet(ANNOTATIONS_DIR / f"{ann['reliability_rater']}.csv")
    if problems:
        print("Skipping reliability: " + "; ".join(problems))
    else:
        outputs["reliability.csv"] = reliability(primary, second)

    for name, df in outputs.items():
        df.to_csv(RESULTS_DIR / name, index=False)

    print(f"Wrote {merged_path.relative_to(ROOT)} ({len(rewrites)} rewrites, {len(baseline)} baselines)")
    for name in outputs:
        print(f"Wrote results/{name}")
    print()
    print(outputs["by_condition.csv"].to_string(index=False))


if __name__ == "__main__":
    main()
