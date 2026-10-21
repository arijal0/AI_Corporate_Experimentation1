"""Check data/scenarios.csv and optionally freeze it.

Usage:
    python scripts/validate_scenarios.py                # check work in progress
    python scripts/validate_scenarios.py --freeze v1    # copy to data/frozen/scenarios_v1.csv

Freezing requires zero errors and the full design (16 scenarios, 4 per speech act).
An existing frozen version is never overwritten; bump the version instead.
"""

import argparse
import hashlib
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

from common import DATA_DIR, SCENARIO_COLUMNS, load_experiment_config, read_csv

SOURCE_TYPES = {"adapted", "literature_inspired", "original"}
OPTIONAL_FIELDS = {"certainty", "urgency", "adaptation_notes"}
ALLOWED_FORCE = {5, 6, 7}
PLACEHOLDER = re.compile(r"\[.*?\]|\bTODO\b|\bTBD\b", re.IGNORECASE)


def validate(path, config):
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
    known_sources = {r["source_id"] for r in read_csv(DATA_DIR / "sources.csv")}
    ids = Counter(r["scenario_id"] for r in rows)

    for i, row in enumerate(rows, start=2):
        sid = row["scenario_id"] or f"(row {i})"
        where = f"{sid} [line {i}]"

        for col in SCENARIO_COLUMNS:
            if col not in OPTIONAL_FIELDS and not (row[col] or "").strip():
                if col == "source_id" and row["source_type"] == "original":
                    continue
                errors.append(f"{where}: '{col}' is empty")

        if ids[row["scenario_id"]] > 1:
            errors.append(f"{where}: duplicate scenario_id")

        if row["speech_act"] not in speech_acts:
            errors.append(f"{where}: speech_act '{row['speech_act']}' not in {sorted(speech_acts)}")

        if row["ground_truth_act"] and row["ground_truth_act"] != row["speech_act"]:
            warnings.append(f"{where}: ground_truth_act differs from speech_act")

        if row["source_type"] not in SOURCE_TYPES:
            errors.append(f"{where}: source_type '{row['source_type']}' not in {sorted(SOURCE_TYPES)}")

        if row["source_id"] and row["source_id"] not in known_sources:
            warnings.append(f"{where}: source_id '{row['source_id']}' not listed in data/sources.csv")

        if row["sender_role"] != config["sender_role"] or row["receiver_role"] != config["receiver_role"]:
            errors.append(f"{where}: roles must be {config['sender_role']} -> {config['receiver_role']}")

        try:
            if int(row["ground_truth_force"]) not in ALLOWED_FORCE:
                raise ValueError
        except ValueError:
            errors.append(f"{where}: ground_truth_force must be one of {sorted(ALLOWED_FORCE)}")

        for col in ("certainty", "urgency"):
            if row[col].strip():
                try:
                    if not 1 <= int(row[col]) <= 7:
                        raise ValueError
                except ValueError:
                    errors.append(f"{where}: {col} must be an integer 1-7 or blank")

        for col in ("situation", "original_message", "core_proposition", "desired_action"):
            if PLACEHOLDER.search(row[col] or ""):
                errors.append(f"{where}: '{col}' still contains a placeholder")

    counts = Counter(r["speech_act"] for r in rows)
    expected_total = config["num_scenarios"]
    per_act = config["scenarios_per_speech_act"]
    if len(rows) != expected_total:
        warnings.append(f"Design incomplete: {len(rows)}/{expected_total} scenarios")
    for act in config["speech_acts"]:
        if counts[act] != per_act:
            warnings.append(f"Design incomplete: {act} has {counts[act]}/{per_act}")

    return rows, errors, warnings


def freeze(src, version):
    dest = DATA_DIR / "frozen" / f"scenarios_{version}.csv"
    if dest.exists():
        sys.exit(f"Refusing to overwrite {dest.relative_to(DATA_DIR.parent)}. Use a new version.")
    shutil.copyfile(src, dest)
    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
    dest.with_suffix(".sha256").write_text(f"{digest}  {dest.name}\n")
    print(f"Frozen -> {dest.relative_to(DATA_DIR.parent)} (sha256 {digest[:12]}...)")
    print("Remember to update scenarios_file in config/experiment.yaml and log it in docs/decisions.md.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--file", type=Path, default=DATA_DIR / "scenarios.csv")
    parser.add_argument("--freeze", metavar="VERSION", help="e.g. v1")
    args = parser.parse_args()

    config = load_experiment_config()
    rows, errors, warnings = validate(args.file, config)

    counts = Counter(r.get("speech_act", "") for r in rows)
    print(f"{args.file.name}: {len(rows)} scenarios")
    for act in config["speech_acts"]:
        print(f"  {act:<18} {counts[act]}/{config['scenarios_per_speech_act']}")

    for w in warnings:
        print(f"WARNING: {w}")
    for e in errors:
        print(f"ERROR:   {e}")
    if not errors and not warnings:
        print("OK: scenarios are complete and valid.")

    if args.freeze:
        if errors or warnings:
            sys.exit("Not freezing: resolve all errors and warnings first.")
        freeze(args.file, args.freeze)

    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
