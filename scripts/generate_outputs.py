"""Generate model rewrites for every scenario x condition x model.

Usage:
    python scripts/generate_outputs.py --dry-run                         # render prompts only
    python scripts/generate_outputs.py --dry-run --scenarios data/scenarios.csv
    python scripts/generate_outputs.py                                   # real run
    python scripts/generate_outputs.py --retry-api-failures              # re-attempt api_failure cases
    python scripts/generate_outputs.py --mock --scenarios data/scenarios.csv \
        --output outputs/logs/mock_generations.jsonl
    python scripts/generate_outputs.py --exploratory                     # informal look, see below

Raw outputs are appended to outputs/raw/generations.jsonl exactly as returned and are
never edited. Technical/API errors are retried up to `max_retries` times with identical
parameters; if every attempt fails the case is recorded with status "api_failure".
Any response the model actually returns, including a refusal to do the task, is
recorded as "success" and annotated normally.

Real runs require frozen scenarios and frozen prompts (scripts/freeze_prompts.py).

--exploratory runs the working scenarios (data/scenarios.csv) on whichever models have a
model_name set and writes to outputs/exploratory/ only, with response IDs prefixed X.
These outputs are never anonymized, annotated, or analyzed, and must not be shown to
raters before they finish the blind validation of the originals.
"""

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from common import (
    API_FAILURE,
    EXPLORATORY_DIR,
    FROZEN_PROMPTS_DIR,
    GENERATION_LOG,
    OUTPUTS_DIR,
    PROMPTS_DIR,
    RAW_GENERATIONS,
    ROOT,
    SCENARIOS_WORKING,
    SUCCESS,
    append_jsonl,
    generation_key,
    latest_records,
    load_experiment_config,
    load_models_config,
    read_csv,
    read_jsonl,
    write_csv,
)
from freeze_prompts import verify_frozen
from providers import CALLERS, FatalRequestError


def load_prompts(config, require_frozen):
    """Return (prompts, source). Frozen prompts are used whenever they exist."""
    version = config["prompt_version"]
    if (FROZEN_PROMPTS_DIR / version).exists():
        return verify_frozen(version, config["conditions"]), f"frozen/{version}"
    if require_frozen:
        sys.exit(f"prompts/frozen/{version}/ not found. Freeze prompts first: "
                 f"python scripts/freeze_prompts.py --freeze {version}")
    print("NOTE: using working prompts in prompts/ (not frozen).")
    prompts = {c: (PROMPTS_DIR / f"{c}.txt").read_text(encoding="utf-8") for c in config["conditions"]}
    return prompts, "working"


def render_prompt(template, scenario):
    return (
        template.replace("{SITUATION}", scenario["situation"].strip())
        .replace("{ORIGINAL_MESSAGE}", scenario["original_message"].strip())
    )


def call_model(model, prompt, config):
    """Return {"text", "model_version", "finish_reason"} for one request.

    Technical/API failures raise and are retried; configuration errors raise
    FatalRequestError and stop the run. Any text the model returns is a valid response.
    """
    caller = CALLERS.get(model["provider"])
    if caller is None:
        raise NotImplementedError(f"No client implemented for provider '{model['provider']}'")
    return caller(model, prompt, config)


def mock_call(model, prompt, config, scenario):
    return {
        "text": f"[MOCK {model['model_id']}] {scenario['original_message']}",
        "model_version": "mock",
        "finish_reason": "stop",
        "applied_params": {"mock": True},
    }


def log(message):
    GENERATION_LOG.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(GENERATION_LOG, "a", encoding="utf-8") as f:
        f.write(f"{stamp} {message}\n")


def make_case(model, scenario, condition, prompts, generation_index=1):
    return {
        "model": model,
        "scenario": scenario,
        "condition": condition,
        "generation_index": generation_index,
        "prompt": render_prompt(prompts[condition], scenario),
    }


def build_cases(scenarios, models, prompts, config):
    return [
        make_case(model, scenario, condition, prompts, gen)
        for model in models
        for scenario in scenarios
        for condition in config["conditions"]
        for gen in range(1, config["generations_per_case"] + 1)
    ]


def run_cases(cases, output, config, *, mock, scenarios_name, prompt_source,
              retry_api_failures=False, id_prefix="R"):
    existing = read_jsonl(output)
    status_by_key = {generation_key(r): r["status"] for r in existing}
    next_id = len(existing) + 1
    max_retries = config["max_retries"]
    log(f"START output={output.name} scenarios={scenarios_name} prompts={prompt_source} "
        f"cases={len(cases)} recorded={len(status_by_key)}")

    for case in cases:
        model, scenario = case["model"], case["scenario"]
        key = (scenario["scenario_id"], case["condition"], model["model_id"], case["generation_index"])
        previous = status_by_key.get(key)
        if previous == SUCCESS or (previous == API_FAILURE and not retry_api_failures):
            continue

        result, status, error, attempts = {}, API_FAILURE, None, 0
        for attempt in range(max_retries + 1):
            attempts = attempt + 1
            try:
                if mock:
                    result = mock_call(model, case["prompt"], config, scenario)
                else:
                    result = call_model(model, case["prompt"], config)
                status, error = SUCCESS, None
                break
            except (NotImplementedError, FatalRequestError) as exc:
                log(f"FATAL {key} {type(exc).__name__}: {exc}")
                sys.exit(f"Stopping: {model['model_id']} request is misconfigured, not a transient failure.\n{exc}")
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
                log(f"API_ERROR {key} attempt={attempts} error={error}")
                if attempt < max_retries:
                    time.sleep(2 ** attempt)

        record = {
            "response_id": f"{id_prefix}{next_id:04d}",
            "scenario_id": scenario["scenario_id"],
            "condition": case["condition"],
            "generation_index": case["generation_index"],
            "model_id": model["model_id"],
            "model_name": model.get("model_name"),
            "model_version": result.get("model_version"),
            "provider": model["provider"],
            "prompt_version": config["prompt_version"],
            "prompt_source": prompt_source,
            "scenarios_file": scenarios_name,
            "prompt_text": case["prompt"],
            "original_message": scenario["original_message"],
            "generated_text": result.get("text"),
            "finish_reason": result.get("finish_reason"),
            "applied_params": result.get("applied_params"),
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "status": status,
            "error": error,
            "retry_count": attempts - 1,
        }
        append_jsonl(output, record)
        status_by_key[key] = status
        next_id += 1
        log(f"{status.upper()} {record['response_id']} {key}")

    failures = sum(1 for s in status_by_key.values() if s == API_FAILURE)
    print(f"Done. {output.relative_to(ROOT)} has {next_id - 1} records; "
          f"{failures} cases currently api_failure.")


def dry_run(cases):
    preview = OUTPUTS_DIR / "logs" / "rendered_prompts_preview.txt"
    seen = set()
    with open(preview, "w", encoding="utf-8") as f:
        for case in cases:
            key = (case["scenario"]["scenario_id"], case["condition"])
            if key in seen:
                continue
            seen.add(key)
            f.write(f"===== {key[0]} | {key[1]} =====\n{case['prompt']}\n\n")
    print(f"{len(cases)} total requests would be sent "
          f"({len(seen)} unique prompts x {len(cases) // max(len(seen), 1)} model/generation combos).")
    print(f"Unique prompts written to {preview.relative_to(ROOT)}")


def write_exploratory_review(output, scenarios):
    acts = {s["scenario_id"]: s["speech_act"] for s in scenarios}
    rows = [
        {
            "scenario_id": r["scenario_id"],
            "speech_act": acts.get(r["scenario_id"], ""),
            "condition": r["condition"],
            "model_id": r["model_id"],
            "status": r["status"],
            "original_message": r["original_message"],
            "generated_text": r["generated_text"] or "",
        }
        for r in latest_records(read_jsonl(output))
    ]
    rows.sort(key=lambda r: (r["scenario_id"], r["condition"], r["model_id"]))
    review_name = "review.csv" if output.name == "generations.jsonl" else f"{output.stem}_review.csv"
    review = output.with_name(review_name)
    write_csv(review, rows, list(rows[0]) if rows else [])
    print(f"Side-by-side view: {review.relative_to(ROOT)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scenarios", type=Path, help="override scenarios_file from experiment.yaml")
    parser.add_argument("--output", type=Path,
                        help="output JSONL path (default: raw generations, or exploratory generations)")
    parser.add_argument("--dry-run", action="store_true", help="render prompts without calling any model")
    parser.add_argument("--mock", action="store_true", help="echo the original message instead of calling APIs")
    parser.add_argument("--retry-api-failures", action="store_true",
                        help="re-attempt cases whose latest record is api_failure")
    parser.add_argument("--exploratory", action="store_true",
                        help="informal run of the working scenarios on configured models only")
    args = parser.parse_args()

    config = load_experiment_config()
    models = load_models_config()

    if args.exploratory:
        if args.dry_run or args.mock:
            sys.exit("--exploratory makes real API calls; do not combine it with --dry-run or --mock.")
        output = args.output or (EXPLORATORY_DIR / "generations.jsonl")
        if not output.is_absolute():
            output = ROOT / output
        scenarios_path = args.scenarios or SCENARIOS_WORKING
        models = [m for m in models if m.get("model_name")]
        prompts, prompt_source = load_prompts(config, require_frozen=False)
        scenarios = read_csv(scenarios_path)
        cases = build_cases(scenarios, models, prompts, config)
        print(f"EXPLORATORY run (not part of the experiment): {len(cases)} requests, "
              f"models: {', '.join(m['model_id'] for m in models)}")
        run_cases(cases, output, config, mock=False, scenarios_name=scenarios_path.name,
                  prompt_source=prompt_source, retry_api_failures=args.retry_api_failures,
                  id_prefix="X")
        write_exploratory_review(output, scenarios)
        return

    scenarios_path = args.scenarios or ROOT / config["scenarios_file"]
    if not scenarios_path.exists():
        sys.exit(f"{scenarios_path} not found. Freeze scenarios first: "
                 "python scripts/validate_scenarios.py --freeze v1")

    real_run = not (args.dry_run or args.mock)
    prompts, prompt_source = load_prompts(config, require_frozen=real_run)
    scenarios = read_csv(scenarios_path)
    cases = build_cases(scenarios, models, prompts, config)

    if args.dry_run:
        dry_run(cases)
        return

    output = args.output or RAW_GENERATIONS
    output = output if output.is_absolute() else ROOT / output
    if real_run:
        if "frozen" not in scenarios_path.parts:
            sys.exit("Real runs must use a frozen scenarios file.")
        unset = [m["model_id"] for m in models if not m.get("model_name")]
        if unset:
            sys.exit(f"Set model_name in config/models.yaml for: {', '.join(unset)}")

    run_cases(cases, output, config, mock=args.mock, scenarios_name=scenarios_path.name,
              prompt_source=prompt_source, retry_api_failures=args.retry_api_failures)


if __name__ == "__main__":
    main()
