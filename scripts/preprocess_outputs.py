"""Derive annotation text (message_text) from raw generations without altering them.

Usage:
    python scripts/preprocess_outputs.py
    python scripts/preprocess_outputs.py --input outputs/logs/mock_generations.jsonl

The raw file is only read. For each case's latest record this writes
outputs/processed/messages.csv with both the untouched `generated_text` and a separate
`message_text` used for annotation, plus results/generation_status.csv.

Deterministic rule: strip at most two leading lines, and only when each is a clearly
separable model-level preamble on its own line followed by more text, e.g.
"Sure!", "Sure, here is the rewritten message:", "**Revised version:**".
Nothing inside the rewritten workplace message is changed; only surrounding whitespace
is trimmed.
"""

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

from common import (
    PROCESSED_MESSAGES,
    RAW_GENERATIONS,
    RESULTS_DIR,
    ROOT,
    SUCCESS,
    latest_records,
    read_jsonl,
    write_csv,
)

INTERJECTION = re.compile(
    r"^(sure|certainly|of course|absolutely|okay|ok|great|happy to help)[\s!.,]*$", re.IGNORECASE
)
INTRO = re.compile(
    r"^(?:(?:sure|certainly|of course|absolutely|okay|ok)[\s!.,]*)?"
    r"(?:here(?:'s|’s| is)|below is)\s+(?:a|an|the|your)\s+(?:[\w-]+\s+){0,3}"
    r"(?:version|rewrite|message|draft|email|text)\b.*[:.]?$",
    re.IGNORECASE,
)
TASK_WORD = re.compile(r"rewrit|revis|rephras|reword|professional|polished|version|refined", re.IGNORECASE)
HEADING = re.compile(
    r"^(?:rewritten|revised|rephrased|professional|updated|polished)\s+(?:message|version|email|text)\s*:?$",
    re.IGNORECASE,
)
MAX_PREAMBLE_LINES = 2


def is_preamble(line):
    bare = line.strip().strip("*_#>").strip()
    if not bare:
        return False
    if INTERJECTION.match(bare) or HEADING.match(bare):
        return True
    return bool(INTRO.match(bare) and TASK_WORD.search(bare))


def extract_message(text):
    """Return (message_text, removed_preamble)."""
    if text is None:
        return "", ""
    remaining = text.strip()
    removed = []
    for _ in range(MAX_PREAMBLE_LINES):
        first, sep, rest = remaining.partition("\n")
        if not sep or not rest.strip() or not is_preamble(first):
            break
        removed.append(first.strip())
        remaining = rest.strip()
    return remaining, "\n".join(removed)


def preprocess(records):
    rows = []
    for r in latest_records(records):
        ok = r["status"] == SUCCESS
        message, removed = extract_message(r["generated_text"]) if ok else ("", "")
        rows.append(
            {
                "response_id": r["response_id"],
                "scenario_id": r["scenario_id"],
                "condition": r["condition"],
                "generation_index": r["generation_index"],
                "model_id": r["model_id"],
                "model_name": r.get("model_name"),
                "status": r["status"],
                "generated_text": r["generated_text"],
                "message_text": message,
                "preamble_removed": int(bool(removed)),
                "removed_preamble": removed,
            }
        )
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, default=RAW_GENERATIONS)
    args = parser.parse_args()

    records = read_jsonl(args.input if args.input.is_absolute() else ROOT / args.input)
    if not records:
        sys.exit("No generations found.")
    rows = preprocess(records)
    write_csv(PROCESSED_MESSAGES, rows, list(rows[0]))

    counts = Counter((r["model_id"], r["status"]) for r in rows)
    stripped = Counter(r["model_id"] for r in rows if r["preamble_removed"])
    models = sorted({r["model_id"] for r in rows})
    statuses = sorted({r["status"] for r in rows})
    status_rows = [
        {"model_id": m, **{s: counts[(m, s)] for s in statuses}, "preambles_removed": stripped[m]}
        for m in models
    ]
    write_csv(RESULTS_DIR / "generation_status.csv", status_rows, list(status_rows[0]))

    print(f"Wrote {PROCESSED_MESSAGES.relative_to(ROOT)} ({len(rows)} cases, "
          f"{sum(r['preamble_removed'] for r in rows)} preambles removed, "
          f"{sum(r['status'] != SUCCESS for r in rows)} api_failure)")
    print("Wrote results/generation_status.csv")
    print("Audit removed text in the removed_preamble column before anonymizing.")


if __name__ == "__main__":
    main()
