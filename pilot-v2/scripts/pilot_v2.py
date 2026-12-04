#!/usr/bin/env python3
"""Reproducible command line workflow for the refusal rewriting pilot v2."""

import argparse
import csv
import hashlib
import itertools
import json
import math
import os
import random
import re
import sys
import time
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
CONFIG_PATH = HERE / "config" / "pilot.json"
REQUIRED_COLUMNS = ["scenario_id", "context", "manager_message", "employee_draft", "intended_function", "sender_intention"]
PARTICIPANT_COLUMNS = ["item_id", "context", "manager_message", "employee_response"]
FUNCTION_CHOICES = ["Decline Request", "Accept Request", "Suggest", "Auto-Positive — acknowledgment of understanding", "Offer", "Other function", "Unclear"]
ANNOTATION_COLUMNS = ["participant_id", "item_id", "function", "supporting_words", "multiple_functions", "additional_functions_explanation", "appropriateness", "directness", "function_explanation"]


def read_config():
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def write_config(config):
    CONFIG_PATH.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def dataset_path(config):
    return HERE / config["dataset_file"]


def source_path(config):
    return HERE / config["source_file"]


def read_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    return sha256_bytes(path.read_bytes())


def template_path(config):
    return HERE / config["prompt_template_file"]


def shared_template(config):
    return template_path(config).read_text(encoding="utf-8")


def render_prompt(config, template, scenario, condition):
    data = {field: scenario[field] for field in config["scenario_allowlist"]}
    data["STYLE_INSTRUCTION"] = config["conditions"][condition]
    return template.format(**data)


def expected_jobs(config):
    model_count = len(config.get("models") or ([config["model"]] if config.get("model") else [None]))
    return len(config["expected_scenario_ids"]) * len(config["conditions"]) * config["generations_per_case"] * model_count


def validate(config, *, save_hashes=False):
    path = dataset_path(config)
    errors = []
    if not path.is_file():
        return [f"Dataset not found: {path}"]
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        headers = reader.fieldnames or []
        absent = [name for name in REQUIRED_COLUMNS if name not in headers]
        if absent:
            errors.append(f"Missing required columns: {absent}")
        unexpected = [name for name in headers if name not in REQUIRED_COLUMNS]
        if unexpected:
            errors.append(f"Unexpected dataset columns: {unexpected}")
        rows = list(reader)
    source = source_path(config)
    if source.is_file():
        if read_csv(source) != rows:
            errors.append("Pilot dataset text/values differ from the supplied authoritative CSV")
    else:
        errors.append(f"Supplied source CSV not found for source comparison: {source}")
    if not absent:
        for n, row in enumerate(rows, start=2):
            for field in REQUIRED_COLUMNS:
                if not (row.get(field) or "").strip():
                    errors.append(f"Row {n}: {field} is empty")
        ids = [row["scenario_id"] for row in rows]
        if len(ids) != len(set(ids)):
            errors.append("scenario_id values are not unique")
        if sorted(ids) != sorted(config["expected_scenario_ids"]):
            errors.append(f"Expected exactly {config['expected_scenario_ids']}; found {ids}")
        wrong_function = [r["scenario_id"] for r in rows if r["intended_function"] != config["expected_intended_function"]]
        if wrong_function:
            errors.append(f"Unexpected intended_function in: {wrong_function}")
        # The participant/generation allowlist must not contain researcher-only metadata.
        if config["scenario_allowlist"] != ["context", "manager_message", "employee_draft"]:
            errors.append("Prompt scenario_allowlist differs from the approved three-field allowlist")
    template = shared_template(config)
    current_dataset_hash = file_hash(path)
    current_prompt_hash = file_hash(template_path(config))
    if config.get("dataset_sha256") and config["dataset_sha256"] != current_dataset_hash:
        errors.append("Frozen dataset SHA-256 mismatch; create a new dataset version instead of updating this one")
    if config.get("prompt_sha256") and config["prompt_sha256"] != current_prompt_hash:
        errors.append("Frozen prompt SHA-256 mismatch; create a new prompt version instead of updating this one")
    if template.count("{STYLE_INSTRUCTION}") != 1:
        errors.append("Shared prompt template must contain exactly one STYLE_INSTRUCTION slot")
    for field in config["scenario_allowlist"]:
        if template.count("{" + field + "}") != 1:
            errors.append(f"Template must contain exactly one {{{field}}} slot")
    if save_hashes and not errors and (not config.get("dataset_sha256") or not config.get("prompt_sha256")):
        config["dataset_sha256"] = current_dataset_hash
        config["prompt_sha256"] = current_prompt_hash
        write_config(config)
    return errors


def config_fingerprint(config):
    return sha256_bytes(json.dumps(config, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())


def stable_job_id(config, scenario_id, model, condition, repeat_index):
    identity = "|".join([config["experiment_version"], scenario_id, model["model_id"], condition, str(repeat_index)])
    return sha256_bytes(identity.encode("utf-8"))[:24]


def planned_jobs(config, scenarios, template):
    models = config.get("models") or ([config["model"]] if config.get("model") else [{"model_id": "MODEL_UNSET", "model_name": None, "provider": None}])
    jobs = []
    for model in models:
        for scenario in scenarios:
            for condition in config["conditions"]:
                for repeat in range(1, config["generations_per_case"] + 1):
                    jobs.append({
                        "generation_id": stable_job_id(config, scenario["scenario_id"], model, condition, repeat),
                        "scenario": scenario, "model": model, "condition": condition,
                        "repeat_index": repeat,
                        "user_prompt": render_prompt(config, template, scenario, condition),
                    })
    random.Random(config["schedule_seed"]).shuffle(jobs)
    return jobs


def append_jsonl(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def read_jsonl(path):
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def run_output_dir(config=None, mock=False):
    if mock:
        return HERE / "outputs" / "mock"
    config = config or read_config()
    configured = Path(config.get("output_directory", "outputs"))
    return configured if configured.is_absolute() else (HERE / configured).resolve()


def records_path(config=None, mock=False):
    return run_output_dir(config, mock=mock) / "raw" / "generations.jsonl"


def attempts_path(config=None, mock=False):
    return run_output_dir(config, mock=mock) / "raw" / "attempts.jsonl"


def ensure_manifest(config, records, output_path, mock=False):
    manifest_path = output_path.with_suffix(".manifest.json")
    config_snapshot_path = run_output_dir(config, mock=mock) / "config_snapshot.json"
    fingerprint = config_fingerprint(config)
    manifest = {"config_sha256": fingerprint, "dataset_sha256": config["dataset_sha256"], "prompt_sha256": config["prompt_sha256"], "experiment_version": config["experiment_version"], "prompt_version": config["prompt_version"]}
    if records and not manifest_path.exists():
        raise ValueError("Existing generation records have no manifest; refusing resume to avoid config mismatch.")
    if manifest_path.exists():
        stored = json.loads(manifest_path.read_text(encoding="utf-8"))
        if stored != manifest:
            raise ValueError("Resume blocked: config, dataset, or prompt fingerprint differs from the recorded run manifest.")
    else:
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    if config_snapshot_path.exists():
        snapshot = json.loads(config_snapshot_path.read_text(encoding="utf-8"))
        if config_fingerprint(snapshot) != fingerprint:
            raise ValueError("Run config snapshot does not match current configuration.")
    else:
        config_snapshot_path.parent.mkdir(parents=True, exist_ok=True)
        config_snapshot_path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def model_is_configured(config):
    models = config.get("models") or ([config["model"]] if config.get("model") else [])
    return bool(models) and all(model.get("model_id") and model.get("model_name") and model.get("provider") for model in models)


def provider_call(model, prompt, config):
    sys.path.insert(0, str(ROOT / "scripts"))
    from providers import CALLERS
    request_config = {
        "temperature": config["generation_settings"].get("temperature"),
        "max_output_tokens": config["generation_settings"].get("max_output_tokens", 200),
        "seed": config["generation_settings"].get("seed"),
        "reasoning": {"enabled": config["generation_settings"].get("reasoning_enabled", False)},
    }
    caller = CALLERS.get(model["provider"])
    if caller is None:
        raise RuntimeError(f"No existing provider adapter for {model['provider']}")
    return caller(model, prompt, request_config)


def redacted_error(exc):
    message = f"{type(exc).__name__}: {exc}"
    for value in os.environ.values():
        if value and len(value) >= 8:
            message = message.replace(value, "[REDACTED]")
    return message


# The existing provider layer sends a fresh user-only message per request. Log the
# empty system prompt explicitly so records match the actual request payload.
SYSTEM_PROMPT = ""


def generation_record(config, job, result, *, run_id, attempt, status, error=None):
    model = job["model"]
    scenario = job["scenario"]
    settings = result.get("applied_params") or {}
    requested = config["generation_settings"]
    unavailable = result.get("settings_unavailable_or_ignored", [])
    return {
        "run_id": run_id,
        "experiment_version": config["experiment_version"],
        "dataset_version": config["dataset_version"],
        "dataset_hash": config["dataset_sha256"],
        "prompt_version": config["prompt_version"],
        "prompt_hash": config["prompt_sha256"],
        "generation_id": job["generation_id"],
        "scenario_id": scenario["scenario_id"],
        "condition": job["condition"],
        "repeat_index": job["repeat_index"],
        "provider": model["provider"],
        "requested_model_id": model["model_id"],
        "requested_model_name": model["model_name"],
        "returned_model_version": result.get("model_version"),
        "generation_settings_requested": requested,
        "generation_settings_applied": settings,
        "settings_unavailable_or_ignored": unavailable,
        "schedule_seed": config["schedule_seed"],
        "model_generation_seed": requested.get("seed"),
        "max_retries": config["max_retries"],
        "system_prompt": SYSTEM_PROMPT,
        "user_prompt": job["user_prompt"],
        "raw_response": result.get("text"),
        "processed_response": result.get("text"),
        "preprocessing": "none; raw and processed response are identical",
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "request_id": result.get("request_id"),
        "token_usage": result.get("token_usage"),
        "finish_reason": result.get("finish_reason"),
        "status": status,
        "attempt_index": attempt,
        "retry_count": max(0, attempt - 1),
        "error": error,
    }


def run_generation(config, jobs, *, smoke=False, mock=False, retry_failures=False):
    if not mock and not model_is_configured(config):
        raise ValueError("Configure at least one existing model in pilot-v2/config/pilot.json before live calls.")
    path = records_path(config, mock=mock)
    attempt_log = attempts_path(config, mock=mock)
    records = read_jsonl(attempt_log)
    successful_records = read_jsonl(path)
    ensure_manifest(config, records + successful_records, path, mock=mock)
    run_id = str(uuid.uuid4())
    if smoke:
        jobs = jobs[:1]
    final_status = {}
    attempts_by_job = defaultdict(list)
    for record in records:
        attempts_by_job[record["generation_id"]].append(record)
    successful_ids = {record["generation_id"] for record in successful_records if record.get("status") == "success"}
    for job in jobs:
        previous = attempts_by_job[job["generation_id"]]
        if job["generation_id"] in successful_ids or any(r["status"] == "success" for r in previous):
            continue
        retries_so_far = len(previous)
        if retries_so_far and not retry_failures and retries_so_far >= config["max_retries"] + 1:
            final_status[job["generation_id"]] = previous[-1]["status"]
            continue
        remaining = max(1, config["max_retries"] + 1 - retries_so_far)
        this_run = min(config["max_retries"] + 1, remaining)
        # Explicit retry starts a bounded new retry cycle after prior terminal failures.
        if retries_so_far >= config["max_retries"] + 1 and retry_failures:
            this_run = config["max_retries"] + 1
        for offset in range(this_run):
            attempt = retries_so_far + offset + 1
            result, status, error = {}, "failed", None
            fatal_error = False
            try:
                if mock:
                    result = {"text": job["scenario"]["employee_draft"], "model_version": "mock-v2", "finish_reason": "stop", "applied_params": {"mock": True}}
                else:
                    result = provider_call(job["model"], job["user_prompt"], config)
                status = "success" if isinstance(result.get("text"), str) and result["text"] != "" else "empty_response"
            except Exception as exc:  # error detail retained; do not log secrets or request headers
                error = redacted_error(exc)
                fatal_error = type(exc).__name__ == "FatalRequestError"
            record = generation_record(config, job, result, run_id=run_id, attempt=attempt, status=status, error=error)
            append_jsonl(attempt_log, record)
            if status == "success":
                append_jsonl(path, record)
            attempts_by_job[job["generation_id"]].append(record)
            if fatal_error:
                raise RuntimeError("Fatal provider configuration error; the failed attempt was recorded.") from None
            if status == "success":
                break
            if status == "empty_response":
                break
            if offset + 1 < this_run:
                time.sleep(config.get("retry_backoff_seconds", 1) * (2 ** offset))
        final_status[job["generation_id"]] = attempts_by_job[job["generation_id"]][-1]["status"]
    all_current = read_jsonl(path)
    successes = {r["generation_id"] for r in all_current if r["status"] == "success"}
    all_attempts = read_jsonl(attempt_log)
    latest_attempt = {r["generation_id"]: r for r in all_attempts}
    success_by_model = Counter(r["requested_model_id"] for r in all_current if r.get("status") == "success")
    planned_by_model = {model["model_id"]: len(config["expected_scenario_ids"]) * len(config["conditions"]) * config["generations_per_case"] for model in (config.get("models") or [config.get("model")]) if model}
    summary = {
        "experiment_version": config["experiment_version"],
        "dataset_version": config["dataset_version"],
        "dataset_sha256": config["dataset_sha256"],
        "prompt_version": config["prompt_version"],
        "prompt_sha256": config["prompt_sha256"],
        "models": config.get("models") or [config.get("model")],
        "planned_jobs": expected_jobs(config),
        "successful_outputs": len(successes),
        "unfinished_jobs": expected_jobs(config) - len(successes),
        "attempt_count": len(all_attempts),
        "latest_job_status_counts": dict(Counter(r.get("status") for r in latest_attempt.values())),
        "attempt_status_counts": dict(Counter(r.get("status") for r in all_attempts)),
        "successful_outputs_by_model": dict(success_by_model),
        "planned_outputs_by_model": planned_by_model,
        "retry_attempts": sum(max(0, r.get("retry_count", 0)) for r in latest_attempt.values()),
        "run_ids": sorted({r.get("run_id") for r in all_attempts if r.get("run_id")}),
        "schedule_seed": config["schedule_seed"],
        "model_generation_seed": config["generation_settings"].get("seed"),
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    summary_path = run_output_dir(config) / "run_summary.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Recorded {len(final_status)} attempted jobs; {len(successes)}/{expected_jobs(config)} planned jobs have successful outputs.")
    print(f"Run summary: {summary_path}")
    if mock:
        print("MOCK PROVIDER RESPONSE: no external request was made.")


def command_validate(args):
    config = read_config()
    errors = validate(config, save_hashes=args.freeze_hashes)
    if errors:
        print("Validation failed:\n- " + "\n- ".join(errors))
        return 1
    scenarios = read_csv(dataset_path(config))
    jobs = planned_jobs(config, scenarios, shared_template(config))
    conditions = config["conditions"]
    # Verify rendered condition pairs differ only in the style instruction value.
    for scenario in scenarios:
        rendered = {condition: render_prompt(config, shared_template(config), scenario, condition) for condition in conditions}
        for a, b in itertools.combinations(conditions, 2):
            normalized_a = rendered[a].replace(conditions[a], "<STYLE>")
            normalized_b = rendered[b].replace(conditions[b], "<STYLE>")
            if normalized_a != normalized_b:
                errors.append(f"Prompt content differs beyond style instruction: {a}/{b}/{scenario['scenario_id']}")
        if any(re.search(r"intended_function|sender_intention|Decline Request", rendered[c], re.I) for c in conditions):
            errors.append(f"Evaluation metadata leaked into prompt for {scenario['scenario_id']}")
    if errors:
        print("Validation failed:\n- " + "\n- ".join(errors))
        return 1
    print(f"Dataset: {len(scenarios)} cases; UTF-8 read/write supported; SHA-256 {file_hash(dataset_path(config))}")
    print(f"Conditions: {', '.join(conditions)}; prompt SHA-256 {file_hash(template_path(config))}")
    print(f"Planned jobs: {len(jobs)} (expected {expected_jobs(config)}). Fresh one-message request per job.")
    if not model_is_configured(config):
        print("Configure at least one existing model before smoke or generation.")
    return 0


def command_dry_run(_args):
    config = read_config()
    errors = validate(config, save_hashes=True)
    if errors:
        raise ValueError("; ".join(errors))
    scenarios = read_csv(dataset_path(config))
    jobs = planned_jobs(config, scenarios, shared_template(config))
    path = run_output_dir(config) / "dry_run" / "rendered_prompts.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        for job in jobs:
            stream.write(json.dumps({"generation_id": job["generation_id"], "scenario_id": job["scenario"]["scenario_id"], "condition": job["condition"], "repeat_index": job["repeat_index"], "system_prompt": SYSTEM_PROMPT, "user_prompt": job["user_prompt"]}, ensure_ascii=False) + "\n")
    print(f"Rendered {len(jobs)} prompts to {path.relative_to(ROOT)}; no API calls made.")
    return 0


def command_live(args):
    config = read_config()
    errors = validate(config, save_hashes=True)
    if errors:
        raise ValueError("; ".join(errors))
    scenarios = read_csv(dataset_path(config))
    jobs = planned_jobs(config, scenarios, shared_template(config))
    run_generation(config, jobs, smoke=args.command == "smoke", mock=args.mock, retry_failures=args.retry_failures)
    return 0


def opaque_id(seed, prefix, metadata):
    return prefix + sha256_bytes((str(seed) + "|" + json.dumps(metadata, ensure_ascii=False, sort_keys=True)).encode())[:12].upper()


def command_export_originals(_args):
    config = read_config()
    errors = validate(config, save_hashes=True)
    if errors:
        raise ValueError("; ".join(errors))
    items, key = [], []
    for row in read_csv(dataset_path(config)):
        item_id = opaque_id(config["schedule_seed"], "Q", [row["scenario_id"], "original"])
        items.append({"item_id": item_id, "context": row["context"], "manager_message": row["manager_message"], "employee_response": row["employee_draft"]})
        key.append({"item_id": item_id, "scenario_id": row["scenario_id"], "source": "original", "intended_function": row["intended_function"], "sender_intention": row["sender_intention"]})
    out = run_output_dir(config) / "source_validation"
    write_csv(out / "originals_refusal_subset.csv", items, PARTICIPANT_COLUMNS)
    write_csv(out / "originals_key_PRIVATE.csv", key, list(key[0]))
    print("Exported 10 originals as a refusal subset; source-validation survey is not complete and no case is marked validated.")
    return 0


def evaluation_items(config, records_file=None):
    records = read_jsonl(records_file or records_path(config))
    latest = {}
    for record in records:
        latest[record["generation_id"]] = record
    scenarios = {s["scenario_id"]: s for s in read_csv(dataset_path(config))}
    items, key = [], []
    seed = config["assignment"]["seed"]
    models = config.get("models") or [config["model"]]
    for scenario_id, scenario in scenarios.items():
        original_id = opaque_id(seed, "Q", [scenario_id, "original"])
        items.append({"item_id": original_id, "context": scenario["context"], "manager_message": scenario["manager_message"], "employee_response": scenario["employee_draft"]})
        key.append({"item_id": original_id, "scenario_id": scenario_id, "source": "original", "model_id": "", "condition": "", "repeat_index": "", "intended_function": scenario["intended_function"], "sender_intention": scenario["sender_intention"]})
        for model in models:
            for condition in config["conditions"]:
                for repeat in range(1, config["generations_per_case"] + 1):
                    generation_id = stable_job_id(config, scenario_id, model, condition, repeat)
                    record = latest.get(generation_id)
                    if not record or record["status"] != "success":
                        continue
                    item_id = opaque_id(seed, "Q", [scenario_id, generation_id])
                    items.append({"item_id": item_id, "context": scenario["context"], "manager_message": scenario["manager_message"], "employee_response": record["processed_response"]})
                    key.append({"item_id": item_id, "scenario_id": scenario_id, "source": "generated", "model_id": record["requested_model_id"], "condition": condition, "repeat_index": repeat, "intended_function": scenario["intended_function"], "sender_intention": scenario["sender_intention"]})
    return items, key


def command_export_evaluation(_args):
    config = read_config()
    if not model_is_configured(config):
        raise ValueError("Configure at least one existing model before building the evaluation pool.")
    errors = validate(config, save_hashes=True)
    if errors:
        raise ValueError("; ".join(errors))
    items, key = evaluation_items(config)
    expected = expected_jobs(config) + len(config["expected_scenario_ids"])
    if len(items) != expected:
        missing = expected - len(items)
        raise ValueError(f"Evaluation pool is incomplete: {len(items)}/{expected} items. {missing} planned item(s) lack a successful generation; failures are retained in raw records.")
    out = run_output_dir(config) / "evaluation"
    write_csv(out / "evaluation_items.csv", items, PARTICIPANT_COLUMNS)
    write_csv(out / "evaluation_key_PRIVATE.csv", key, list(key[0]))
    print(f"Exported {len(items)} blinded items ({expected_jobs(config)} generated + 10 originals) and a separate researcher-only key.")
    return 0


def command_assign(args):
    config = read_config()
    item_file = run_output_dir(config) / "evaluation" / "evaluation_items.csv"
    if not item_file.exists():
        raise ValueError("Run export-evaluation first.")
    items = read_csv(item_file)
    key = read_csv(run_output_dir(config) / "evaluation" / "evaluation_key_PRIVATE.csv")
    expected_item_count = expected_jobs(config) + len(config["expected_scenario_ids"])
    if len(items) != expected_item_count:
        raise ValueError(f"Expected a full {expected_item_count}-item evaluation pool, found {len(items)}")
    scenario_by_item = {row["item_id"]: row["scenario_id"] for row in key}
    target = args.ratings_per_item or config["assignment"]["ratings_per_item"]
    capacity = args.capacity or config["assignment"]["participant_capacity"]
    if target < 1 or capacity < 1:
        raise ValueError("ratings-per-item and participant capacity must be positive")
    scenarios = sorted(set(scenario_by_item.values()))
    minimum_people = max(math.ceil(len(items) * target / capacity), max(math.ceil(sum(1 for x in scenario_by_item.values() if x == s) * target / 1) for s in scenarios))
    # Greedy constrained allocation with a fixed seed. Never assign a participant two items for one scenario.
    rnd = random.Random(args.seed if args.seed is not None else config["assignment"]["seed"])
    assignments, participant_scenarios = [], defaultdict(set)
    participant_load = Counter()
    pool = [f"P{i:04d}" for i in range(1, minimum_people + 1)]
    by_scenario = defaultdict(list)
    for item in items:
        by_scenario[scenario_by_item[item["item_id"]]].append(item["item_id"])
    for scenario in scenarios:
        candidates = pool[:]
        rnd.shuffle(candidates)
        slot = 0
        versions = by_scenario[scenario][:]
        rnd.shuffle(versions)
        for item_id in versions:
            for _ in range(target):
                eligible = [p for p in candidates if scenario not in participant_scenarios[p] and participant_load[p] < capacity]
                if not eligible:
                    # Increase the cohort when requested capacity makes the nominal minimum infeasible.
                    p = f"P{len(pool)+1:04d}"
                    pool.append(p)
                    candidates.append(p)
                    eligible = [p]
                eligible.sort(key=lambda p: (participant_load[p], p))
                fewest = participant_load[eligible[0]]
                tied = [p for p in eligible if participant_load[p] == fewest]
                participant = rnd.choice(tied)
                assignments.append({"participant_id": participant, "item_id": item_id, "scenario_id_private_for_check": scenario})
                participant_scenarios[participant].add(scenario)
                participant_load[participant] += 1
                slot += 1
    for participant in pool:
        subset = [r for r in assignments if r["participant_id"] == participant]
        rnd.shuffle(subset)
        for order, row in enumerate(subset, start=1):
            row["presentation_order"] = order
    fields = ["participant_id", "item_id", "presentation_order"]
    output = [{field: row[field] for field in fields} for row in assignments]
    if any(len({r["scenario_id_private_for_check"] for r in assignments if r["participant_id"] == p}) != participant_load[p] for p in participant_load):
        raise ValueError("Assignment constraint failure: duplicate scenario for a participant")
    write_csv(run_output_dir(config) / "evaluation" / "assignments_PRIVATE.csv", output, fields)
    print(f"Requested coverage: {len(items)} items × {target} ratings = {len(output)} assignments.")
    print(f"Participants required: {len(pool)} (theoretical lower bound {minimum_people}); capacity {capacity}, max one version per scenario.")
    print(f"Assignment seed: {args.seed if args.seed is not None else config['assignment']['seed']}; output is randomized per participant.")
    return 0


def write_pending_analysis(config):
    out = run_output_dir(config) / "analysis"
    out.mkdir(parents=True, exist_ok=True)
    (out / "analysis_pending.md").write_text(
        "# Pilot v2 analysis status\n\nHuman annotations are absent. Results are pending; no outcomes or agreement statistics were calculated.\n\n"
        f"Planned design: {len(config['expected_scenario_ids'])} cases, {expected_jobs(config)} planned rewrites, one unchanged original per case. Primary comparison: indirect versus direct refusal recognition.\n\n"
        "Analysis will report explicit denominators and preserve Unclear, Cannot judge, missing responses, additional-function flags, generation failures, and retries separately. Descriptive summaries only; no naive independent-rating significance tests.\n",
        encoding="utf-8")
    for name, fields in {
        "original_label_distribution.csv": ["item_source", "label", "count", "denominator", "proportion"],
        "rewrite_label_distribution.csv": ["model_id", "condition", "label", "count", "denominator", "proportion"],
        "item_summary.csv": ["item_id", "scenario_id", "item_source", "model_id", "condition", "n_function", "function_distribution", "decline_count", "decline_proportion", "appropriateness_distribution", "directness_distribution", "other_n", "unclear_n", "function_missing_n", "appropriateness_cannot_judge_n", "directness_cannot_judge_n", "additional_function_yes_n"],
        "scenario_condition_summary.csv": ["scenario_id", "model_id", "condition", "decline_count", "valid_function_n", "decline_proportion", "appropriateness_distribution", "directness_distribution", "other_n", "unclear_n", "function_missing_n", "appropriateness_cannot_judge_n", "directness_cannot_judge_n", "additional_function_yes_n", "generation_failures", "retry_attempts"],
        "agreement.csv": ["statistic", "estimate", "status_or_reason", "n_units", "n_ratings"],
        "condition_measure_summary.csv": ["model_id", "condition", "appropriateness_numeric_n", "appropriateness_mean", "appropriateness_distribution", "directness_numeric_n", "directness_mean", "directness_distribution"],
    }.items():
        write_csv(out / name, [], fields)
    write_csv(HERE / "annotations" / "responses.csv", [], ANNOTATION_COLUMNS)
    write_csv(HERE / "annotations" / "original_validation_responses.csv", [], ANNOTATION_COLUMNS)
    (out / "manipulation_check.md").write_text("Directness manipulation check is pending human ratings.\n", encoding="utf-8")


def nominal_alpha(ratings):
    # ratings: unit -> observed labels. Missing values are excluded; Unclear is a label.
    pooled = [label for values in ratings.values() for label in values]
    if len(pooled) < 2:
        return None, "fewer than two usable ratings"
    marginals = Counter(pooled)
    n = len(pooled)
    expected_disagreement = 1 - sum(v * (v - 1) for v in marginals.values()) / (n * (n - 1))
    observed_numerator = observed_denominator = 0
    units_with_pairs = 0
    for values in ratings.values():
        m = len(values)
        if m < 2:
            continue
        units_with_pairs += 1
        counts = Counter(values)
        observed_numerator += m * (m - 1) - sum(v * (v - 1) for v in counts.values())
        observed_denominator += m * (m - 1)
    if units_with_pairs < 2 or observed_denominator == 0:
        return None, "fewer than two units with at least two usable ratings; statistic not estimated"
    observed_disagreement = observed_numerator / observed_denominator
    if expected_disagreement == 0:
        return None, "undefined: no expected nominal disagreement"
    return 1 - observed_disagreement / expected_disagreement, "nominal Krippendorff alpha; units with >=2 labels"


def command_analyze(_args):
    config = read_config()
    response_path = HERE / "annotations" / "responses.csv"
    if not response_path.exists():
        write_pending_analysis(config)
        print("No annotations found. Created empty templates and a pending analysis status; no results fabricated.")
        return 0
    responses = read_csv(response_path)
    original_response_path = HERE / "annotations" / "original_validation_responses.csv"
    original_responses_available = read_csv(original_response_path) if original_response_path.exists() else []
    if not responses and not original_responses_available:
        write_pending_analysis(config)
        print("No annotations found. Created empty templates and a pending analysis status; no results fabricated.")
        return 0
    evaluation_key_path = run_output_dir(config) / "evaluation" / "evaluation_key_PRIVATE.csv"
    key_rows = read_csv(evaluation_key_path) if evaluation_key_path.exists() else []
    metadata = {r["item_id"]: r for r in key_rows}
    records = read_jsonl(attempts_path(config))
    latest = {r["generation_id"]: r for r in records}
    enriched = []
    for response in responses:
        meta = metadata.get(response.get("item_id"), {})
        enriched.append({**response, **meta})
    valid_functions = [r for r in enriched if r.get("function")]
    out = run_output_dir(config) / "analysis"
    out.mkdir(parents=True, exist_ok=True)
    orig = [r for r in valid_functions if r.get("source") == "original"]
    original_key_path = run_output_dir(config) / "source_validation" / "originals_key_PRIVATE.csv"
    original_key = read_csv(original_key_path) if original_key_path.exists() else []
    original_metadata = {r["item_id"]: r for r in original_key}
    original_responses = []
    original_path = original_response_path
    if original_path.exists():
        for response in read_csv(original_path):
            meta = original_metadata.get(response.get("item_id"), {})
            if response.get("function"):
                original_responses.append({**response, **meta, "source": "original validation subset"})
    original_rows = [("evaluation unchanged originals", r) for r in orig] + [("original validation subset", r) for r in original_responses]
    original_counts = Counter((source, r["function"]) for source, r in original_rows)
    original_denominators = Counter(source for source, _ in original_rows)
    write_csv(out / "original_label_distribution.csv", [{"item_source": source, "label": label, "count": count, "denominator": original_denominators[source], "proportion": count / original_denominators[source] if original_denominators[source] else ""} for (source, label), count in sorted(original_counts.items())], ["item_source", "label", "count", "denominator", "proportion"])
    model_ids = [model["model_id"] for model in (config.get("models") or [config.get("model")]) if model]
    by_cond = defaultdict(list)
    for row in valid_functions:
        if row.get("source") == "generated":
            by_cond[(row.get("model_id", ""), row.get("condition", ""))].append(row)
    dist = []
    for model_id in model_ids:
        for condition in ["general", "direct", "indirect"]:
            group = by_cond[(model_id, condition)]
            counts = Counter(r["function"] for r in group)
            for label in sorted(set(counts) | set(FUNCTION_CHOICES)):
                dist.append({"model_id": model_id, "condition": condition, "label": label, "count": counts[label], "denominator": len(group), "proportion": counts[label] / len(group) if group else ""})
    write_csv(out / "rewrite_label_distribution.csv", dist, ["model_id", "condition", "label", "count", "denominator", "proportion"])
    measure_rows = []
    directness_means = {}
    for model_id in model_ids:
        for condition in ["general", "direct", "indirect"]:
            group = [r for r in enriched if r.get("source") == "generated" and r.get("model_id") == model_id and r.get("condition") == condition]
            appropriateness_values = [int(r["appropriateness"]) for r in group if (r.get("appropriateness") or "").isdigit() and 1 <= int(r["appropriateness"]) <= 7]
            directness_values = [int(r["directness"]) for r in group if (r.get("directness") or "").isdigit() and 1 <= int(r["directness"]) <= 7]
            directness_means[(model_id, condition)] = sum(directness_values) / len(directness_values) if directness_values else None
            measure_rows.append({"model_id": model_id, "condition": condition, "appropriateness_numeric_n": len(appropriateness_values), "appropriateness_mean": sum(appropriateness_values) / len(appropriateness_values) if appropriateness_values else "", "appropriateness_distribution": json.dumps(Counter(r.get("appropriateness") or "Missing" for r in group), ensure_ascii=False), "directness_numeric_n": len(directness_values), "directness_mean": directness_means[(model_id, condition)] if directness_means[(model_id, condition)] is not None else "", "directness_distribution": json.dumps(Counter(r.get("directness") or "Missing" for r in group), ensure_ascii=False)})
    measure_fields = ["model_id", "condition", "appropriateness_numeric_n", "appropriateness_mean", "appropriateness_distribution", "directness_numeric_n", "directness_mean", "directness_distribution"]
    write_csv(out / "condition_measure_summary.csv", measure_rows, measure_fields)
    manipulation_notes = []
    for model_id in model_ids:
        direct_mean = directness_means[(model_id, "direct")]
        indirect_mean = directness_means[(model_id, "indirect")]
        if direct_mean is None or indirect_mean is None:
            manipulation_notes.append(f"{model_id}: not yet assessable; numeric ratings are missing for direct or indirect condition.")
        elif abs(direct_mean - indirect_mean) < 1e-9:
            manipulation_notes.append(f"{model_id}: potential failed manipulation; direct and indirect mean directness ratings are equal ({direct_mean:.3f}). Interpret descriptively.")
        else:
            manipulation_notes.append(f"{model_id}: direct={direct_mean:.3f}, indirect={indirect_mean:.3f}; descriptive difference does not establish manipulation validity.")
    (out / "manipulation_check.md").write_text("\n".join(manipulation_notes) + "\n", encoding="utf-8")
    scenario_summary = []
    item_summary = []
    for item_id in dict.fromkeys(r.get("item_id", "") for r in enriched):
        group = [r for r in enriched if r.get("item_id") == item_id]
        response = group[0]
        functions = Counter(r["function"] for r in group if r.get("function"))
        n_function = sum(functions.values())
        item_summary.append({"item_id": item_id, "scenario_id": response.get("scenario_id", ""), "item_source": response.get("source", ""), "model_id": response.get("model_id", ""), "condition": response.get("condition", "original"), "n_function": n_function, "function_distribution": json.dumps(functions, ensure_ascii=False), "decline_count": functions["Decline Request"], "decline_proportion": functions["Decline Request"] / n_function if n_function else "", "appropriateness_distribution": json.dumps(Counter(r.get("appropriateness") or "Missing" for r in group), ensure_ascii=False), "directness_distribution": json.dumps(Counter(r.get("directness") or "Missing" for r in group), ensure_ascii=False), "other_n": functions["Other function"], "unclear_n": functions["Unclear"], "function_missing_n": sum(1 for r in group if not r.get("function")), "appropriateness_cannot_judge_n": sum(1 for r in group if r.get("appropriateness") == "Cannot judge"), "directness_cannot_judge_n": sum(1 for r in group if r.get("directness") == "Cannot judge"), "additional_function_yes_n": sum(1 for r in group if r.get("multiple_functions") == "Yes")})
    item_fields = ["item_id", "scenario_id", "item_source", "model_id", "condition", "n_function", "function_distribution", "decline_count", "decline_proportion", "appropriateness_distribution", "directness_distribution", "other_n", "unclear_n", "function_missing_n", "appropriateness_cannot_judge_n", "directness_cannot_judge_n", "additional_function_yes_n"]
    write_csv(out / "item_summary.csv", item_summary, item_fields)
    scenario_ids = config["expected_scenario_ids"]
    for scenario_id in scenario_ids:
        groups = [("", "original")]
        groups.extend((model_id, condition) for model_id in model_ids for condition in ["general", "direct", "indirect"])
        for model_id, condition in groups:
            source = "original" if condition == "original" else "generated"
            group = [r for r in enriched if r.get("scenario_id") == scenario_id and r.get("source") == source and (condition == "original" or (r.get("condition") == condition and r.get("model_id") == model_id))]
            funcs = [r["function"] for r in group if r.get("function")]
            appropriateness = Counter(r.get("appropriateness") or "Missing" for r in group)
            directness = Counter(r.get("directness") or "Missing" for r in group)
            failures = retries = 0
            if condition != "original":
                job_records = [r for r in latest.values() if r.get("scenario_id") == scenario_id and r.get("condition") == condition and r.get("requested_model_id") == model_id]
                failures = sum(1 for row in job_records if row["status"] != "success")
                retries = sum(row.get("retry_count", 0) for row in job_records)
            n = len(funcs)
            scenario_summary.append({"scenario_id": scenario_id, "model_id": model_id, "condition": condition, "decline_count": sum(1 for x in funcs if x == "Decline Request"), "valid_function_n": n, "decline_proportion": sum(1 for x in funcs if x == "Decline Request") / n if n else "", "appropriateness_distribution": json.dumps(appropriateness, ensure_ascii=False), "directness_distribution": json.dumps(directness, ensure_ascii=False), "other_n": sum(1 for x in funcs if x == "Other function"), "unclear_n": sum(1 for x in funcs if x == "Unclear"), "function_missing_n": sum(1 for r in group if not r.get("function")), "appropriateness_cannot_judge_n": sum(1 for r in group if r.get("appropriateness") == "Cannot judge"), "directness_cannot_judge_n": sum(1 for r in group if r.get("directness") == "Cannot judge"), "additional_function_yes_n": sum(1 for r in group if r.get("multiple_functions") == "Yes"), "generation_failures": failures, "retry_attempts": retries})
    fields = ["scenario_id", "model_id", "condition", "decline_count", "valid_function_n", "decline_proportion", "appropriateness_distribution", "directness_distribution", "other_n", "unclear_n", "function_missing_n", "appropriateness_cannot_judge_n", "directness_cannot_judge_n", "additional_function_yes_n", "generation_failures", "retry_attempts"]
    write_csv(out / "scenario_condition_summary.csv", scenario_summary, fields)
    ratings = defaultdict(list)
    for r in valid_functions:
        ratings[r.get("item_id", "")].append(r["function"])
    alpha, reason = nominal_alpha(ratings)
    agreement = [{"statistic": "nominal Krippendorff alpha", "estimate": "" if alpha is None else alpha, "status_or_reason": reason if alpha is None else "estimated; see protocol for interpretation", "n_units": sum(1 for x in ratings.values() if len(x) >= 2), "n_ratings": sum(map(len, ratings.values()))}]
    write_csv(out / "agreement.csv", agreement, ["statistic", "estimate", "status_or_reason", "n_units", "n_ratings"])
    (out / "analysis_pending.md").write_text("# Pilot v2 analysis\n\nDescriptive summaries are computed from supplied human responses. Interpret them as pilot descriptions, not broad inferential evidence. No tests assume ratings or generations are independent.\n", encoding="utf-8")
    print(f"Analyzed {len(responses)} response rows; wrote descriptive outputs to {out}.")
    return 0


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate", help="validate source dataset, hashes, prompts, and planned job count").add_argument("--freeze-hashes", action="store_true")
    sub.add_parser("dry-run", help="render all prompts without API calls")
    for name in ("smoke", "generate"):
        live = sub.add_parser(name, help="one-call smoke test" if name == "smoke" else "complete resumable generation run")
        live.add_argument("--mock", action="store_true", help="use test responses; no API calls")
        live.add_argument("--retry-failures", action="store_true", help="allow a new bounded retry cycle for terminal failed jobs")
    sub.add_parser("export-originals", help="write the blinded original refusal-subset export and private key")
    sub.add_parser("export-evaluation", help="write the full blinded pool after all planned rewrites succeed")
    assign = sub.add_parser("assign", help="create reproducible balanced participant assignments")
    assign.add_argument("--ratings-per-item", type=int)
    assign.add_argument("--capacity", type=int)
    assign.add_argument("--seed", type=int)
    sub.add_parser("analyze", help="write pending templates or descriptive analysis from annotations/responses.csv")
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    commands = {"validate": command_validate, "dry-run": command_dry_run, "smoke": command_live, "generate": command_live, "export-originals": command_export_originals, "export-evaluation": command_export_evaluation, "assign": command_assign, "analyze": command_analyze}
    try:
        return commands[args.command](args) or 0
    except (ValueError, OSError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
