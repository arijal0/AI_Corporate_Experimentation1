#!/usr/bin/env python3
"""Run refusal pilot v2 on the local Qwen and Ministral weights.

Uses the frozen v2 prompt, the R11–R20 dataset, and the same generation-record
schema as pilot_v2.py. Writes to pilot-v2/outputs/local_open_weight and does not
read or modify the proprietary pilot config's output directory. Llama is omitted
because those weights are not installed.
"""

import argparse
import time

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

import pilot_v2

GPU_MEMORY = "6400MiB"
CPU_MEMORY = "48GiB"


def build_config():
    config = pilot_v2.read_config()
    config["experiment_version"] = "refusal_pilot_v2_local"
    config["output_directory"] = "outputs/local_open_weight"
    config["models"] = [
        {"model_id": "qwen_model", "model_name": "Qwen/Qwen3-4B", "provider": "local_hf"},
        {"model_id": "ministral_model", "model_name": "ministral/Ministral-3b-instruct", "provider": "local_hf"},
    ]
    config["local_execution"] = {
        "hardware": "NVIDIA GeForce RTX 5060 8GB",
        "torch_dtype": "bfloat16",
        "decoding": "greedy",
        "max_memory_gpu": GPU_MEMORY,
        "max_memory_cpu": CPU_MEMORY,
        "qwen3_enable_thinking": False,
        "notes": [
            "Llama weights are not installed. This run uses the two local open-weight models only.",
            "Each request is a fresh single-turn user message with no system prompt, matching the pilot provider layer.",
            "Decoding is greedy because the pilot temperature is 0. The unset seed is not applied.",
            "Qwen3 thinking is turned off so the 200-token cap is available for the rewritten message.",
            "A model that does not fit in GPU memory keeps the overflow layers on CPU.",
            "Jobs are grouped by model so each set of weights is loaded once. Call order does not change the prompt.",
        ],
    }
    return config


def ordered_jobs(config, per_model=0):
    scenarios = pilot_v2.read_csv(pilot_v2.dataset_path(config))
    jobs = pilot_v2.planned_jobs(config, scenarios, pilot_v2.shared_template(config))
    grouped = [job for _, job in sorted(enumerate(jobs), key=lambda item: (item[1]["model"]["model_id"], item[0]))]
    if not per_model:
        return grouped
    kept = []
    counts = {}
    for job in grouped:
        model_id = job["model"]["model_id"]
        counts[model_id] = counts.get(model_id, 0) + 1
        if counts[model_id] <= per_model:
            kept.append(job)
    return kept


class LocalEngine:
    def __init__(self):
        self.model_name = None
        self.tokenizer = None
        self.model = None
        self.placement = None

    def close(self):
        self.tokenizer = None
        self.model = None
        self.model_name = None
        self.placement = None
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    def ensure(self, model_name):
        if self.model_name == model_name:
            return
        self.close()
        tokenizer = AutoTokenizer.from_pretrained(model_name, local_files_only=True)
        if tokenizer.pad_token_id is None:
            tokenizer.pad_token = tokenizer.eos_token
        model, placement = load_model(model_name)
        if model.config.use_cache is False:
            model.config.use_cache = True
        self.tokenizer = tokenizer
        self.model = model
        self.model_name = model_name
        self.placement = placement
        print(f"Loaded {model_name}: {placement}", flush=True)

    def generate(self, model, prompt, config):
        self.ensure(model["model_name"])
        started = time.perf_counter()
        tokenizer = self.tokenizer
        network = self.model
        messages = [{"role": "user", "content": prompt}]
        template_kwargs = {"tokenize": False, "add_generation_prompt": True}
        thinking_disabled = False
        if model["model_name"].startswith("Qwen/Qwen3"):
            template_kwargs["enable_thinking"] = False
            thinking_disabled = True
        rendered = tokenizer.apply_chat_template(messages, **template_kwargs)
        device = network.get_input_embeddings().weight.device
        inputs = tokenizer(rendered, return_tensors="pt")
        inputs = {key: value.to(device) for key, value in inputs.items()}
        max_new_tokens = config["generation_settings"].get("max_output_tokens", 200)
        with torch.inference_mode():
            output = network.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                pad_token_id=tokenizer.pad_token_id,
            )
        prompt_length = inputs["input_ids"].shape[-1]
        new_tokens = output[0, prompt_length:]
        text = tokenizer.decode(new_tokens, skip_special_tokens=True)
        elapsed = round(time.perf_counter() - started, 3)
        finish = "length" if new_tokens.shape[-1] >= max_new_tokens else "stop"
        print(
            f"{model['model_id']} finished in {elapsed}s, {int(new_tokens.shape[-1])} new tokens, finish={finish}",
            flush=True,
        )
        print(text.replace("\n", " ")[:240], flush=True)
        return {
            "text": text,
            "model_version": revision_for(model["model_name"]),
            "finish_reason": finish,
            "applied_params": {
                "temperature": 0,
                "do_sample": False,
                "max_new_tokens": max_new_tokens,
                "torch_dtype": "bfloat16",
                "placement": self.placement,
                "enable_thinking": False if thinking_disabled else None,
                "chat_template": "single user turn, empty system prompt",
                "elapsed_seconds": elapsed,
            },
            "request_id": None,
            "token_usage": {
                "input_tokens": int(prompt_length),
                "output_tokens": int(new_tokens.shape[-1]),
            },
            "settings_unavailable_or_ignored": [],
        }


def load_model(model_name):
    common = {"dtype": torch.bfloat16, "local_files_only": True, "low_cpu_mem_usage": True}
    try:
        model = AutoModelForCausalLM.from_pretrained(model_name, device_map={"": 0}, **common)
        model.eval()
        return model, "cuda:0"
    except (torch.OutOfMemoryError, RuntimeError) as exc:
        if "out of memory" not in str(exc).lower() and not isinstance(exc, torch.OutOfMemoryError):
            raise
        print(f"{model_name} does not fit entirely on the GPU; keeping overflow layers on CPU.", flush=True)
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        model = AutoModelForCausalLM.from_pretrained(
            model_name,
            device_map="auto",
            max_memory={0: GPU_MEMORY, "cpu": CPU_MEMORY},
            **common,
        )
        model.eval()
        counts = {}
        for device in getattr(model, "hf_device_map", {}).values():
            counts[str(device)] = counts.get(str(device), 0) + 1
        return model, counts


def revision_for(model_name):
    org, name = model_name.split("/", 1)
    ref = pilot_v2.Path.home() / ".cache" / "huggingface" / "hub" / f"models--{org}--{name}" / "refs" / "main"
    if ref.exists():
        return ref.read_text(encoding="utf-8").strip()
    return model_name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", action="store_true", help="generate one prompt per model and write nothing")
    parser.add_argument("--max-per-model", type=int, default=0, help="record at most this many jobs per model")
    args = parser.parse_args()
    config = build_config()
    jobs = ordered_jobs(config, per_model=1 if args.preflight else args.max_per_model)
    engine = LocalEngine()
    total = len(jobs)
    completed = {"n": 0}

    if args.preflight:
        for job in jobs:
            result = engine.generate(job["model"], job["user_prompt"], config)
            print(f"PREVIEW {job['model']['model_id']} {job['scenario']['scenario_id']} {job['condition']} r{job['repeat_index']}", flush=True)
            print(result["text"], flush=True)
            print("---", flush=True)
        return 0

    def provider_call(model, prompt, config):
        completed["n"] += 1
        print(f"Job {completed['n']}/{total} {model['model_id']}", flush=True)
        return engine.generate(model, prompt, config)

    pilot_v2.provider_call = provider_call
    pilot_v2.run_generation(config, jobs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
