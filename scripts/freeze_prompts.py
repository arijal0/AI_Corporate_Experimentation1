"""Check and freeze the three prompt templates.

Usage:
    python scripts/freeze_prompts.py               # check prompts/ without freezing
    python scripts/freeze_prompts.py --freeze v1   # copy to prompts/frozen/v1/ with checksums

Checks:
  - every template contains {SITUATION} and {ORIGINAL_MESSAGE}
  - no template instructs the model to preserve force, speech act, desired action, or intent
  - direct and indirect are identical to generic except for exactly one added paragraph
    (the communication-context sentence), inserted at the same position

A frozen version is never overwritten. Real generation runs load only frozen prompts.
"""

import argparse
import hashlib
import re
import shutil
import sys

from common import FROZEN_PROMPTS_DIR, PROMPTS_DIR, ROOT, load_experiment_config

BASE_CONDITION = "generic"
PLACEHOLDERS = ("{SITUATION}", "{ORIGINAL_MESSAGE}")
FORBIDDEN = [
    r"pragmatic",
    r"speech[\s-]?acts?",
    r"desired[\s-]action",
    r"\bforce\b",
    r"\bintent(ion)?s?\b",
    r"\b(keep|retain|maintain|preserv\w*)\s+(the\s+)?(original\s+|same\s+)?"
    r"(meaning|intent\w*|force|strength|tone|stance|position|request|message)\b",
]
CHECKSUMS = "SHA256SUMS"


def paragraphs(text):
    return [p.strip() for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]


def check(prompts):
    errors = []
    for condition, text in prompts.items():
        for placeholder in PLACEHOLDERS:
            if text.count(placeholder) != 1:
                errors.append(f"{condition}.txt: must contain {placeholder} exactly once")
        for pattern in FORBIDDEN:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                errors.append(f"{condition}.txt: forbidden preservation cue '{match.group(0)}'")

    base = paragraphs(prompts[BASE_CONDITION])
    insert_positions = set()
    for condition, text in prompts.items():
        if condition == BASE_CONDITION:
            continue
        paras = paragraphs(text)
        positions = [i for i in range(len(paras)) if paras[:i] + paras[i + 1:] == base]
        if len(paras) != len(base) + 1 or not positions:
            errors.append(f"{condition}.txt: must equal {BASE_CONDITION}.txt plus exactly one added paragraph")
        else:
            insert_positions.add(positions[0])
    if len(insert_positions) > 1:
        errors.append("The context paragraph must be inserted at the same position in every condition")
    return errors


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_frozen(version, conditions):
    """Return prompts from prompts/frozen/<version>/ after verifying their checksums."""
    folder = FROZEN_PROMPTS_DIR / version
    expected = {}
    for line in (folder / CHECKSUMS).read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        expected[name] = digest
    prompts = {}
    for condition in conditions:
        path = folder / f"{condition}.txt"
        if expected.get(path.name) != sha256(path):
            sys.exit(f"Checksum mismatch for {path.relative_to(ROOT)}: frozen prompts were modified.")
        prompts[condition] = path.read_text(encoding="utf-8")
    return prompts


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--freeze", metavar="VERSION", help="e.g. v1")
    args = parser.parse_args()

    conditions = load_experiment_config()["conditions"]
    prompts = {c: (PROMPTS_DIR / f"{c}.txt").read_text(encoding="utf-8") for c in conditions}
    errors = check(prompts)
    for e in errors:
        print(f"ERROR: {e}")
    if errors:
        sys.exit(1)
    print("OK: prompts differ only by the communication-context paragraph and contain no preservation cues.")

    if args.freeze:
        dest = FROZEN_PROMPTS_DIR / args.freeze
        if dest.exists():
            sys.exit(f"Refusing to overwrite {dest.relative_to(ROOT)}. Use a new version.")
        dest.mkdir(parents=True)
        lines = []
        for c in conditions:
            shutil.copyfile(PROMPTS_DIR / f"{c}.txt", dest / f"{c}.txt")
            lines.append(f"{sha256(dest / f'{c}.txt')}  {c}.txt")
        (dest / CHECKSUMS).write_text("\n".join(lines) + "\n")
        print(f"Frozen -> {dest.relative_to(ROOT)}")
        print("Make sure prompt_version in config/experiment.yaml matches, and log it in docs/decisions.md.")


if __name__ == "__main__":
    main()
