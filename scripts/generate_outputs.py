"""Generate model rewrites for every scenario x condition x model.

Usage:
    python scripts/generate_outputs.py --dry-run                         # render prompts only
    python scripts/generate_outputs.py --dry-run --scenarios data/scenarios.csv
    python scripts/generate_outputs.py                                   # real run
    python scripts/generate_outputs.py --mock --output outputs/logs/mock_generations.jsonl

Raw outputs are appended to outputs/raw/generations.jsonl exactly as returned.
The run is resumable: (scenario, condition, model, generation) cases that already
succeeded are skipped. Never edit the raw file by hand.
"""

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from common import (
    GENERATION_LOG,
    OUTPUTS_DIR,
    PROMPTS_DIR,
    RAW_GENERATIONS,
    ROOT,
    append_jsonl,
    load_experiment_config,
    load_models_config,
    read_csv,
    read_jsonl,
)


def load_prompts(conditions):
    return {c: (PROMPTS_DIR / f"{c}.txt").read_text(encoding="utf-8") for c in conditions}


def render_prompt(template, scenario):
    return (
        template.replace("{SITUATION}", scenario["situation"].strip())
        .replace("{ORIGINAL_MESSAGE}", scenario["original_message"].strip())
    )


def call_model(model, prompt, config):
    """Return (generated_text, model_version) for one request.

    Provider clients are intentionally not wired up yet; implement each branch
    once exact model IDs are fixed in config/models.yaml.
    """
    provider = model["provider"]
    if provider == "openai":
        raise NotImplementedError("OpenAI client not implemented yet")
    if provider == "anthropic":
        raise NotImplementedError("Anthropic client not implemented yet")
    if provider == "google":
        raise NotImplementedError("Google client not implemented yet")
    if provider == "hosted_provider":
        raise NotImplementedError("Hosted open-weight provider client not implemented yet")
    raise ValueError(f"Unknown provider: {provider}")


def mock_call(model, prompt, config, scenario):
    return f"[MOCK {model['model_id']}] {scenario['original_message']}", "mock"


def log(message):
    GENERATION_LOG.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(GENERATION_LOG, "a", encoding="utf-8") as f:
        f.write(f"{stamp} {message}\n")


def build_cases(scenarios, models, prompts, config):
    cases = []
    for model in models:
        for scenario in scenarios:
            for condition in config["conditions"]:
                for gen in range(1, config["generations_per_case"] + 1):
                    cases.append(
                        {
                            "model": model,
                            "scenario": scenario,
                            "condition": condition,
                            "generation_index": gen,
                            "prompt": render_prompt(prompts[condition], scenario),
                        }
                    )
    return cases


def dry_run(cases, config):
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


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scenarios", type=Path, help="override scenarios_file from experiment.yaml")
    parser.add_argument("--output", type=Path, default=RAW_GENERATIONS)
    parser.add_argument("--dry-run", action="store_true", help="render prompts without calling any model")
    parser.add_argument("--mock", action="store_true", help="echo the original message instead of calling APIs")
    args = parser.parse_args()

    config = load_experiment_config()
    models = load_models_config()
    scenarios_path = args.scenarios or ROOT / config["scenarios_file"]
    if not scenarios_path.exists():
        sys.exit(f"{scenarios_path} not found. Freeze scenarios first: "
                 "python scripts/validate_scenarios.py --freeze v1")

    scenarios = read_csv(scenarios_path)
    prompts = load_prompts(config["conditions"])
    cases = build_cases(scenarios, models, prompts, config)

    if args.dry_run:
        dry_run(cases, config)
        return

    output = args.output if args.output.is_absolute() else ROOT / args.output
    if not args.mock:
        if output == RAW_GENERATIONS and "frozen" not in scenarios_path.parts:
            sys.exit("Real runs must use a frozen scenarios file.")
        unset = [m["model_id"] for m in models if not m.get("model_name")]
        if unset:
            sys.exit(f"Set model_name in config/models.yaml for: {', '.join(unset)}")

    existing = read_jsonl(output)
    done = {
        (r["scenario_id"], r["condition"], r["model_id"], r["generation_index"])
        for r in existing
        if r["status"] == "success"
    }
    next_id = len(existing) + 1
    log(f"START run output={output.name} scenarios={scenarios_path.name} cases={len(cases)} done={len(done)}")

    for case in cases:
        model, scenario = case["model"], case["scenario"]
        key = (scenario["scenario_id"], case["condition"], model["model_id"], case["generation_index"])
        if key in done:
            continue

        text, version, status, error = None, None, "error", None
        retries = 0
        for attempt in range(config["max_retries"] + 1):
            retries = attempt
            try:
                if args.mock:
                    text, version = mock_call(model, case["prompt"], config, scenario)
                else:
                    text, version = call_model(model, case["prompt"], config)
                status, error = "success", None
                break
            except NotImplementedError:
                raise
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
                log(f"RETRY {key} attempt={attempt + 1} error={error}")
                time.sleep(2 ** attempt)

        record = {
            "response_id": f"R{next_id:04d}",
            "scenario_id": scenario["scenario_id"],
            "condition": case["condition"],
            "generation_index": case["generation_index"],
            "model_id": model["model_id"],
            "model_name": model.get("model_name"),
            "model_version": version,
            "provider": model["provider"],
            "prompt_version": config["prompt_version"],
            "scenarios_file": scenarios_path.name,
            "prompt_text": case["prompt"],
            "original_message": scenario["original_message"],
            "generated_text": text,
            "temperature": config["temperature"],
            "max_tokens": config["max_output_tokens"],
            "seed": config.get("seed"),
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "status": status,
            "error": error,
            "retry_count": retries,
        }
        append_jsonl(output, record)
        next_id += 1
        log(f"{status.upper()} {record['response_id']} {key}")

    print(f"Done. {output.relative_to(ROOT)} now has {next_id - 1} records.")


if __name__ == "__main__":
    main()
