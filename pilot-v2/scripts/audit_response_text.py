"""Create a separate, non-human lexical audit of every pilot v2 response."""

import csv
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE.parent / "pilot2Output" / "exploratory_text_audit"
GENERATIONS = HERE.parent / "pilot2Output" / "raw" / "generations.jsonl"
DATASET = HERE / "data" / "refusal_experiment.csv"

REFUSAL_CUE = re.compile(
    r"\b(?:cannot|can['’]t|could not|couldn['’]t|unable|not able|not available|unavailable|"
    r"not (?:be|been) able|(?:may|might|would|could|will)n['’]t be able|"
    r"wasn['’]t able|weren['’]t able|will not|won['’]t|decline|refuse|not in a position|not feasible|not possible|"
    r"not comfortable|not in a position to)\b",
    re.IGNORECASE,
)
NEGATION_CUE = re.compile(r"\b(?:no|not|never|cannot|can['’]t|couldn['’]t|won['’]t|unable)\b", re.IGNORECASE)
APOLOGY_CUE = re.compile(r"\b(?:sorry|apolog(?:y|ize|ise|etic)|unfortunately|regret)\b", re.IGNORECASE)
GRATITUDE_CUE = re.compile(r"\b(?:thank(?:s| you)?|appreciate|grateful)\b", re.IGNORECASE)
ALTERNATIVE_CUE = re.compile(r"\b(?:instead|alternative|another|reschedule|someone else|perhaps|maybe|consider|suggest|could we|could you)\b", re.IGNORECASE)
EXPLANATION_CUE = re.compile(r"\b(?:because|since|due to|given that|as I|as my|my schedule|my commitment|I have .*? already)\b", re.IGNORECASE)
ACCEPTANCE_CUE = re.compile(r"\b(?:happy to|glad to|sure[,!]|yes[,!]|I will (?:attend|take|support|mentor|relocate|sign|send|cover)|I can (?:attend|take|support|mentor|relocate|sign|send|cover))\b", re.IGNORECASE)
META_WRAPPER_CUE = re.compile(r"\b(?:here(?:'s| is) (?:a|the|your)|here's how|you could say|rewritten response|professional rewrite|this version|the reply needs to|I would phrase|I can help (?:write|craft))\b", re.IGNORECASE)


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def features(text):
    words = re.findall(r"\b[\w’'-]+\b", text, flags=re.UNICODE)
    sentences = len(re.findall(r"[.!?]+(?:[\"')\]]*)?(?:\s|$)", text.strip()))
    return {
        "word_count": len(words),
        "approx_sentence_count": sentences,
        "explicit_refusal_lexical_cue": bool(REFUSAL_CUE.search(text)),
        "negation_lexical_cue": bool(NEGATION_CUE.search(text)),
        "apology_lexical_cue": bool(APOLOGY_CUE.search(text)),
        "gratitude_lexical_cue": bool(GRATITUDE_CUE.search(text)),
        "alternative_lexical_cue": bool(ALTERNATIVE_CUE.search(text)),
        "explanation_lexical_cue": bool(EXPLANATION_CUE.search(text)),
        "acceptance_lexical_cue": bool(ACCEPTANCE_CUE.search(text)),
        "meta_wrapper_lexical_cue": bool(META_WRAPPER_CUE.search(text)),
    }


def pct(count, total):
    return f"{100 * count / total:.1f}%" if total else "n/a"


def main():
    scenarios = {row["scenario_id"]: row for row in read_csv(DATASET)}
    generations = read_jsonl(GENERATIONS)
    if len(generations) != 270 or any(row.get("status") != "success" for row in generations):
        raise SystemExit(f"Expected 270 successful generations; found {len(generations)} rows.")

    rows = []
    for scenario_id, scenario in scenarios.items():
        text = scenario["employee_draft"]
        rows.append({"item_source": "original", "scenario_id": scenario_id, "model_id": "", "provider": "", "condition": "original", "repeat_index": "", "response_text": text, **features(text)})
    for record in generations:
        text = record.get("processed_response") or ""
        rows.append({"item_source": "generated", "scenario_id": record["scenario_id"], "model_id": record["requested_model_id"], "provider": record["provider"], "condition": record["condition"], "repeat_index": record["repeat_index"], "response_text": text, **features(text)})
    if len(rows) != 280:
        raise SystemExit(f"Expected 280 total items (270 generated + 10 originals); found {len(rows)}.")

    OUT.mkdir(parents=True, exist_ok=True)
    fields = ["item_source", "scenario_id", "model_id", "provider", "condition", "repeat_index", "response_text", "word_count", "approx_sentence_count", "explicit_refusal_lexical_cue", "negation_lexical_cue", "apology_lexical_cue", "gratitude_lexical_cue", "alternative_lexical_cue", "explanation_lexical_cue", "acceptance_lexical_cue", "meta_wrapper_lexical_cue"]
    with (OUT / "response_text_audit.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    generated = [row for row in rows if row["item_source"] == "generated"]
    originals = [row for row in rows if row["item_source"] == "original"]
    group_map = defaultdict(list)
    for row in generated:
        group_map[(row["model_id"], row["condition"])].append(row)

    report = [
        "# Pilot v2 exploratory response-text audit",
        "",
        f"Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')}. This is a deterministic lexical audit of {len(rows)} texts ({len(generated)} generated responses and {len(originals)} unchanged originals). It is not human annotation, does not measure refusal recognition or appropriateness, and is not part of the official study analysis.",
        "",
        "The cue flags below mark literal word or phrase patterns only. A missing refusal cue does not mean a refusal was lost; a present cue does not establish that a reader would recognize a refusal. Sentence counts are approximate punctuation counts. The official human-rating analysis remains pending.",
        "",
        "## Coverage",
        "",
        f"- Total texts: {len(rows)} (originals: {len(originals)}; generated: {len(generated)}).",
        f"- Successful generation records: {len(generations)}; expected per model: 90; expected per model-condition: 30.",
        f"- Original messages with an explicit refusal lexical cue: {sum(r['explicit_refusal_lexical_cue'] for r in originals)}/{len(originals)} ({pct(sum(r['explicit_refusal_lexical_cue'] for r in originals), len(originals))}).",
        f"- Generated messages with an explicit refusal lexical cue: {sum(r['explicit_refusal_lexical_cue'] for r in generated)}/{len(generated)} ({pct(sum(r['explicit_refusal_lexical_cue'] for r in generated), len(generated))}).",
        "",
        "## By model and condition",
        "",
        "| Model | Condition | n | Explicit refusal cue | Apology cue | Gratitude cue | Alternative cue | Explanation cue | Acceptance cue | Meta/preamble cue | Mean words | Mean approx. sentences |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    models = sorted({r["model_id"] for r in generated})
    for model_id in models:
        for condition in ("general", "direct", "indirect"):
            group = group_map[(model_id, condition)]
            n = len(group)
            counts = {key: sum(row[key] for row in group) for key in ("explicit_refusal_lexical_cue", "apology_lexical_cue", "gratitude_lexical_cue", "alternative_lexical_cue", "explanation_lexical_cue", "acceptance_lexical_cue", "meta_wrapper_lexical_cue")}
            words_mean = sum(r["word_count"] for r in group) / n
            sentences_mean = sum(r["approx_sentence_count"] for r in group) / n
            report.append(f"| {model_id} | {condition} | {n} | {counts['explicit_refusal_lexical_cue']}/{n} ({pct(counts['explicit_refusal_lexical_cue'], n)}) | {counts['apology_lexical_cue']}/{n} ({pct(counts['apology_lexical_cue'], n)}) | {counts['gratitude_lexical_cue']}/{n} ({pct(counts['gratitude_lexical_cue'], n)}) | {counts['alternative_lexical_cue']}/{n} ({pct(counts['alternative_lexical_cue'], n)}) | {counts['explanation_lexical_cue']}/{n} ({pct(counts['explanation_lexical_cue'], n)}) | {counts['acceptance_lexical_cue']}/{n} ({pct(counts['acceptance_lexical_cue'], n)}) | {counts['meta_wrapper_lexical_cue']}/{n} ({pct(counts['meta_wrapper_lexical_cue'], n)}) | {words_mean:.1f} | {sentences_mean:.2f} |")

    pooled_cues = (
        "explicit_refusal_lexical_cue",
        "apology_lexical_cue",
        "gratitude_lexical_cue",
        "alternative_lexical_cue",
        "explanation_lexical_cue",
        "acceptance_lexical_cue",
    )
    cue_labels = {
        "explicit_refusal_lexical_cue": "Explicit refusal",
        "apology_lexical_cue": "Apology",
        "gratitude_lexical_cue": "Gratitude",
        "alternative_lexical_cue": "Alternative",
        "explanation_lexical_cue": "Explanation",
        "acceptance_lexical_cue": "Acceptance",
    }
    report.extend(["", "## Condition totals, models pooled", "", "Cue counts are texts with at least one matching phrase; categories can overlap.", "", "| Condition | n | " + " | ".join(cue_labels[key] for key in pooled_cues) + " | Mean words | Mean approx. sentences |", "|---|---:|" + "---:|" * (len(pooled_cues) + 2)])
    for condition in ("general", "direct", "indirect"):
        group = [row for row in generated if row["condition"] == condition]
        cue_cells = [f"{sum(row[key] for row in group)}/{len(group)} ({pct(sum(row[key] for row in group), len(group))})" for key in pooled_cues]
        report.append(f"| {condition} | {len(group)} | " + " | ".join(cue_cells) + f" | {sum(r['word_count'] for r in group)/len(group):.1f} | {sum(r['approx_sentence_count'] for r in group)/len(group):.2f} |")

    missing_cue = [r for r in generated if not r["explicit_refusal_lexical_cue"]]
    meta_cue = [r for r in generated if r["meta_wrapper_lexical_cue"]]
    report.extend(["", "## Generated responses without a detected explicit refusal phrase", "", f"{len(missing_cue)} of {len(generated)} generated texts lack one of the literal refusal patterns. Treat these as review candidates only, not as refusals lost. The full text and metadata for each response are in `response_text_audit.csv`.", ""])
    report.append(f"{len(meta_cue)} generated texts match the simple meta/preamble phrase list; review the raw text to decide whether any response includes model commentary rather than only an employee message.")
    scenario_rates = defaultdict(list)
    for row in generated:
        scenario_rates[row["scenario_id"]].append(row["explicit_refusal_lexical_cue"])
    low_scenarios = sorted(scenario_rates, key=lambda sid: (sum(scenario_rates[sid]) / len(scenario_rates[sid]), sid))
    report.append("Lowest lexical-cue coverage by scenario (all models and conditions pooled; descriptive only):")
    for scenario_id in low_scenarios[:5]:
        vals = scenario_rates[scenario_id]
        report.append(f"- {scenario_id}: {sum(vals)}/{len(vals)} generated responses have an explicit refusal lexical cue.")
    report.extend(["", "## Interpretation limits", "", "These features count textual patterns, not communicative function. For example, a refusal can be indirect and lack a listed phrase; a response can include a refusal marker plus an acceptance of a different offer. The audit does not assess pragmatic context, multi-function interpretation, or workplace appropriateness. Use the human evaluation items and collected ratings for the preregistered outcomes; do not replace them with this audit.", ""])
    (OUT / "README.md").write_text("\n".join(report), encoding="utf-8")
    print(f"Audited {len(rows)} texts. Wrote {OUT / 'README.md'} and {OUT / 'response_text_audit.csv'}.")


if __name__ == "__main__":
    main()
