"""Check data/scenarios.csv (or the pilot set) and optionally freeze it.

Usage:
    python scripts/validate_scenarios.py                # check work in progress
    python scripts/validate_scenarios.py --pilot        # check data/pilot_scenarios.csv
    python scripts/validate_scenarios.py --freeze v1    # copy to data/frozen/scenarios_v1.csv

Freezing requires zero errors and warnings, the full design (16 scenarios, 4 per speech
act), and a completed pre-generation validation of every original message
(scripts/validate_originals.py) on the current text. An existing frozen version is never
overwritten; bump the version instead.

The pilot set must have 4 scenarios (one per speech act) whose IDs do not appear in the
main scenario set.
"""

import argparse
import hashlib
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

from common import (
    BASELINE_ORIGINALS,
    DATA_DIR,
    PILOT_SCENARIOS,
    ROOT,
    SCENARIO_COLUMNS,
    SCENARIOS_WORKING,
    load_experiment_config,
    read_csv,
    scenario_text_sha,
)

SOURCE_TYPES = {"adapted", "literature_inspired", "researcher_constructed"}
NO_SOURCE_NEEDED = {"researcher_constructed"}
EXPLICITNESS = {"explicit", "implicit"}
OPTIONAL_FIELDS = {"source_notes", "notes"}
PLACEHOLDER = re.compile(r"\[.*?\]|\bTODO\b|\bTBD\b|\bperson [XYZ]\b", re.IGNORECASE)


def validate(path, config, expected_total, per_act):
    errors, warnings = [], []

    rows = read_csv(path)
    if not rows:
        return rows, ["No scenarios found."], warnings

    header = list(rows[0].keys())
    if header != SCENARIO_COLUMNS:
        missing = [c for c in SCENARIO_COLUMNS if c not in header]
        extra = [c for c in header if c not in SCENARIO_COLUMNS]
        errors.append(f"Column mismatch. Missing: {missing or '-'}; unexpected: {extra or '-'}")
        return rows, errors, warnings

    speech_acts = set(config["speech_acts"])
    allowed_force = set(config["allowed_ground_truth_force"])
    known_sources = {r["source_id"] for r in read_csv(DATA_DIR / "sources.csv")}
    ids = Counter(r["scenario_id"] for r in rows)

    for i, row in enumerate(rows, start=2):
        sid = row["scenario_id"] or f"(row {i})"
        where = f"{sid} [line {i}]"

        for col in SCENARIO_COLUMNS:
            if col not in OPTIONAL_FIELDS and not (row[col] or "").strip():
                if col == "source_id" and row["scenario_source_type"] in NO_SOURCE_NEEDED:
                    continue
                errors.append(f"{where}: '{col}' is empty")

        for col in ("situation", "original_message", "core_proposition", "desired_action"):
            if row[col] != row[col].strip():
                warnings.append(f"{where}: '{col}' has leading/trailing whitespace or blank lines")

        if ids[row["scenario_id"]] > 1:
            errors.append(f"{where}: duplicate scenario_id")

        if row["speech_act"] not in speech_acts:
            errors.append(f"{where}: speech_act '{row['speech_act']}' not in {sorted(speech_acts)}")

        if row["ground_truth_act"] and row["ground_truth_act"] != row["speech_act"]:
            warnings.append(f"{where}: ground_truth_act differs from speech_act")

        if row["scenario_source_type"] not in SOURCE_TYPES:
            errors.append(f"{where}: scenario_source_type '{row['scenario_source_type']}' "
                          f"not in {sorted(SOURCE_TYPES)}")

        if row["desired_action_explicitness"] not in EXPLICITNESS:
            errors.append(f"{where}: desired_action_explicitness must be one of {sorted(EXPLICITNESS)}")

        if row["source_id"] and row["source_id"] not in known_sources:
            warnings.append(f"{where}: source_id '{row['source_id']}' not listed in data/sources.csv")

        if row["sender_role"] != config["sender_role"] or row["receiver_role"] != config["receiver_role"]:
            errors.append(f"{where}: roles must be {config['sender_role']} -> {config['receiver_role']}")

        try:
            if int(row["ground_truth_force"]) not in allowed_force:
                raise ValueError
        except ValueError:
            errors.append(f"{where}: ground_truth_force must be one of {sorted(allowed_force)}")

        for col in ("situation", "original_message", "core_proposition", "desired_action"):
            if PLACEHOLDER.search(row[col] or ""):
                errors.append(f"{where}: '{col}' still contains a placeholder")

    counts = Counter(r["speech_act"] for r in rows)
    if len(rows) != expected_total:
        warnings.append(f"Design incomplete: {len(rows)}/{expected_total} scenarios")
    for act in config["speech_acts"]:
        if counts[act] != per_act:
            warnings.append(f"Design incomplete: {act} has {counts[act]}/{per_act}")

    return rows, errors, warnings


def check_pilot_overlap(rows):
    main_ids = set()
    for path in [SCENARIOS_WORKING, *sorted((DATA_DIR / "frozen").glob("scenarios_*.csv"))]:
        main_ids |= {r["scenario_id"] for r in read_csv(path)}
    overlap = sorted({r["scenario_id"] for r in rows} & main_ids)
    return [f"Pilot scenario IDs also used in the main set: {overlap}"] if overlap else []


def check_original_validation(rows):
    """Every scenario must have been validated (pre-generation) on its current text."""
    if not BASELINE_ORIGINALS.exists():
        return ["Pre-generation validation not done: run scripts/validate_originals.py prepare/analyze."], 0
    validated = {r["scenario_id"]: r for r in read_csv(BASELINE_ORIGINALS)}
    errors = []
    for row in rows:
        v = validated.get(row["scenario_id"])
        if v is None:
            errors.append(f"{row['scenario_id']}: not in {BASELINE_ORIGINALS.name}")
        elif v["text_sha"] != scenario_text_sha(row):
            errors.append(f"{row['scenario_id']}: situation/original message changed since validation; re-validate")
    flagged = sum(1 for r in validated.values() if r["needs_review"] == "1")
    return errors, flagged


def freeze(src, version):
    dest = DATA_DIR / "frozen" / f"scenarios_{version}.csv"
    if dest.exists():
        sys.exit(f"Refusing to overwrite {dest.relative_to(ROOT)}. Use a new version.")
    shutil.copyfile(src, dest)
    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
    dest.with_suffix(".sha256").write_text(f"{digest}  {dest.name}\n")
    print(f"Frozen -> {dest.relative_to(ROOT)} (sha256 {digest[:12]}...)")
    print("Remember to update scenarios_file in config/experiment.yaml and log it in docs/decisions.md.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--file", type=Path)
    parser.add_argument("--pilot", action="store_true", help="validate the calibration pilot set")
    parser.add_argument("--freeze", metavar="VERSION", help="e.g. v1")
    args = parser.parse_args()

    config = load_experiment_config()
    if args.pilot:
        if args.freeze:
            sys.exit("The pilot set is disposable and is not frozen.")
        path = args.file or PILOT_SCENARIOS
        total, per_act = config["calibration"]["num_scenarios"], 1
    else:
        path = args.file or SCENARIOS_WORKING
        total, per_act = config["num_scenarios"], config["scenarios_per_speech_act"]

    rows, errors, warnings = validate(path, config, total, per_act)
    if args.pilot and rows:
        errors += check_pilot_overlap(rows)

    counts = Counter(r.get("speech_act", "") for r in rows)
    print(f"{path.name}: {len(rows)} scenarios")
    for act in config["speech_acts"]:
        print(f"  {act:<18} {counts[act]}/{per_act}")

    for w in warnings:
        print(f"WARNING: {w}")
    for e in errors:
        print(f"ERROR:   {e}")
    if not errors and not warnings:
        print("OK: scenarios are complete and valid.")

    if args.freeze:
        if errors or warnings:
            sys.exit("Not freezing: resolve all errors and warnings first.")
        validation_errors, flagged = check_original_validation(rows)
        if validation_errors:
            sys.exit("Not freezing:\n  " + "\n  ".join(validation_errors))
        if flagged:
            print(f"NOTE: {flagged} originals were flagged needs_review in {BASELINE_ORIGINALS.name}. "
                  "Confirm each was inspected and the resolution logged in docs/decisions.md.")
        freeze(path, args.freeze)

    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
