import csv
import importlib
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts"
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPT))
import pilot_v2 as pilot


class PilotV2Tests(unittest.TestCase):
    def test_authoritative_dataset_copy_and_270_jobs(self):
        config = pilot.read_config()
        config["output_directory"] = "outputs"
        self.assertEqual(pilot.source_path(config).read_bytes(), pilot.dataset_path(config).read_bytes())
        self.assertEqual(pilot.validate(config), [])
        scenarios = pilot.read_csv(pilot.dataset_path(config))
        jobs = pilot.planned_jobs(config, scenarios, pilot.shared_template(config))
        self.assertEqual(len(jobs), 270)
        self.assertEqual({job["scenario"]["scenario_id"] for job in jobs}, set(config["expected_scenario_ids"]))

    def test_prompt_condition_difference_and_no_metadata_leakage(self):
        config = pilot.read_config()
        template = pilot.shared_template(config)
        scenario = pilot.read_csv(pilot.dataset_path(config))[0]
        rendered = {condition: pilot.render_prompt(config, template, scenario, condition) for condition in config["conditions"]}
        for a, b in [("general", "direct"), ("general", "indirect"), ("direct", "indirect")]:
            self.assertEqual(rendered[a].replace(config["conditions"][a], "<STYLE>"), rendered[b].replace(config["conditions"][b], "<STYLE>"))
        for prompt in rendered.values():
            self.assertNotIn(scenario["intended_function"], prompt)
            self.assertNotIn(scenario["sender_intention"], prompt)
        self.assertNotIn("Decline Request", rendered["general"])

    def test_mock_generation_resume_evaluation_and_assignment(self):
        config = pilot.read_config()
        config["output_directory"] = "outputs"
        config["dataset_sha256"] = pilot.file_hash(pilot.dataset_path(config))
        config["prompt_sha256"] = pilot.file_hash(pilot.template_path(config))
        scenarios = pilot.read_csv(pilot.dataset_path(config))
        jobs = pilot.planned_jobs(config, scenarios, pilot.shared_template(config))
        original_here = pilot.HERE
        original_config_path = pilot.CONFIG_PATH
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(pilot.HERE / "data", root / "data")
            shutil.copytree(pilot.HERE / "prompts", root / "prompts")
            (root / "annotations").mkdir()
            pilot.HERE = root
            try:
                pilot.run_generation(config, jobs, mock=True)
                first = pilot.read_jsonl(root / "outputs/mock/raw/generations.jsonl")
                self.assertEqual(len(first), 270)
                self.assertTrue(all(r["status"] == "success" for r in first))
                pilot.run_generation(config, jobs, mock=True)
                self.assertEqual(len(pilot.read_jsonl(root / "outputs/mock/raw/generations.jsonl")), 270)
                changed_config = dict(config)
                changed_config["schedule_seed"] += 1
                with self.assertRaisesRegex(ValueError, "Resume blocked"):
                    pilot.run_generation(changed_config, jobs, mock=True)
                items, key = pilot.evaluation_items(config, root / "outputs/mock/raw/generations.jsonl")
                self.assertEqual((len(items), len(key)), (280, 280))
                self.assertEqual({r["model_id"] for r in key if r["source"] == "generated"}, {"openai_model", "anthropic_model", "gemini_model"})
                self.assertEqual(set(items[0]), set(pilot.PARTICIPANT_COLUMNS))
                self.assertFalse(any("condition" in field or "model" in field for field in items[0]))
                pilot.write_csv(root / "outputs/evaluation/evaluation_items.csv", items, pilot.PARTICIPANT_COLUMNS)
                pilot.write_csv(root / "outputs/evaluation/evaluation_key_PRIVATE.csv", key, list(key[0]))
                old_config_path = pilot.CONFIG_PATH
                try:
                    pilot.CONFIG_PATH = root / "config/pilot.json"
                    (root / "config").mkdir()
                    pilot.CONFIG_PATH.write_text(json.dumps(config), encoding="utf-8")
                    args = type("Args", (), {"ratings_per_item": 3, "capacity": 20, "seed": 123})()
                    pilot.command_assign(args)
                finally:
                    pilot.CONFIG_PATH = old_config_path
                assignments = pilot.read_csv(root / "outputs/evaluation/assignments_PRIVATE.csv")
                self.assertEqual(len(assignments), 840)
                self.assertEqual(set(Counter(row["item_id"] for row in assignments).values()), {3})
                by_participant = {}
                key_scenario = {r["item_id"]: r["scenario_id"] for r in key}
                for row in assignments:
                    by_participant.setdefault(row["participant_id"], []).append(key_scenario[row["item_id"]])
                self.assertTrue(all(len(values) == len(set(values)) for values in by_participant.values()))
                self.assertEqual(len(by_participant), 84)
                key_by_id = {row["item_id"]: row for row in key}
                response_rows = []
                for item in items:
                    metadata = key_by_id[item["item_id"]]
                    response_rows.append({"participant_id": "MOCK", "item_id": item["item_id"], "function": "Decline Request", "supporting_words": "cannot", "multiple_functions": "No", "additional_functions_explanation": "", "appropriateness": "5", "directness": "7" if metadata["condition"] == "direct" else "2" if metadata["condition"] == "indirect" else "4", "function_explanation": "mock annotation"})
                pilot.write_csv(root / "annotations/responses.csv", response_rows, pilot.ANNOTATION_COLUMNS)
                pilot.CONFIG_PATH = root / "config/pilot.json"
                pilot.command_analyze(None)
                self.assertEqual(len(pilot.read_csv(root / "outputs/analysis/item_summary.csv")), 280)
                self.assertEqual(len(pilot.read_csv(root / "outputs/analysis/rewrite_label_distribution.csv")), 63)
                self.assertIn("direct=7.000, indirect=2.000", (root / "outputs/analysis/manipulation_check.md").read_text(encoding="utf-8"))
            finally:
                pilot.HERE = original_here
                pilot.CONFIG_PATH = original_config_path

    def test_analysis_without_responses_creates_pending_templates(self):
        config = pilot.read_config()
        config["output_directory"] = "outputs"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "annotations").mkdir()
            (root / "config/pilot.json").write_text(json.dumps(config), encoding="utf-8")
            original_here, original_config = pilot.HERE, pilot.CONFIG_PATH
            pilot.HERE, pilot.CONFIG_PATH = root, root / "config/pilot.json"
            try:
                pilot.command_analyze(None)
                self.assertTrue((root / "outputs/analysis/analysis_pending.md").exists())
                self.assertEqual(pilot.read_csv(root / "annotations/responses.csv"), [])
                self.assertTrue((root / "outputs/analysis/agreement.csv").exists())
            finally:
                pilot.HERE, pilot.CONFIG_PATH = original_here, original_config

    def test_agreement_is_undefined_from_one_item(self):
        estimate, reason = pilot.nominal_alpha({"only_item": ["Decline Request", "Unclear"]})
        self.assertIsNone(estimate)
        self.assertIn("fewer than two units", reason)

    def test_provider_adapters_parse_mocked_rest_responses(self):
        dotenv_stub = types.ModuleType("dotenv")
        dotenv_stub.load_dotenv = lambda *_args, **_kwargs: None
        common_stub = types.ModuleType("common")
        common_stub.ROOT = REPO
        with patch.dict(sys.modules, {"dotenv": dotenv_stub, "common": common_stub}):
            sys.path.insert(0, str(REPO / "scripts"))
            provider = importlib.import_module("providers")
        settings = {"temperature": 0, "max_output_tokens": 200, "seed": None, "reasoning": {"enabled": False}}
        fixtures = {
            "openai": ({"id": "oa-1", "model": "gpt-5.6-luna", "choices": [{"message": {"content": "OpenAI response"}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 10, "completion_tokens": 3, "total_tokens": 13}}, {"x-request-id": "oa-header"}),
            "anthropic": ({"id": "an-1", "model": "claude-haiku-5-5", "content": [{"type": "text", "text": "Anthropic response"}], "stop_reason": "end_turn", "usage": {"input_tokens": 11, "output_tokens": 4}}, {"request-id": "an-header"}),
            "google": ({"responseId": "gg-1", "modelVersion": "gemini-3.1-flash-lite", "candidates": [{"content": {"parts": [{"text": "Google response"}]}, "finishReason": "STOP"}], "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 5, "totalTokenCount": 17}}, {"x-request-id": "gg-header"}),
        }
        model_values = {"openai": ("openai_model", "gpt-5.6-luna"), "anthropic": ("anthropic_model", "claude-haiku-5-5"), "google": ("gemini_model", "gemini-3.1-flash-lite")}
        expected_urls = {"openai": "https://api.openai.com/v1/chat/completions", "anthropic": "https://api.anthropic.com/v1/messages", "google": "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent"}
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-openai-key", "ANTHROPIC_API_KEY": "test-anthropic-key", "GEMINI_API_KEY": "test-google-key"}):
            for name, (model_id, model_name) in model_values.items():
                captured = {}
                def fake_post(url, headers, payload):
                    captured.update(url=url, headers=headers, payload=payload)
                    return fixtures[name]
                with patch.object(provider, "_post_json", side_effect=fake_post):
                    result = provider.CALLERS[name]({"model_id": model_id, "model_name": model_name}, "prompt text", settings)
                self.assertEqual(captured["url"], expected_urls[name])
                self.assertEqual(result["text"], fixtures[name][0]["choices"][0]["message"]["content"] if name == "openai" else fixtures[name][0]["content"][0]["text"] if name == "anthropic" else fixtures[name][0]["candidates"][0]["content"]["parts"][0]["text"])
                self.assertEqual(captured["payload"]["contents"][0]["parts"][0]["text"] if name == "google" else captured["payload"]["messages"][0]["content"], "prompt text")
                self.assertTrue(result["request_id"])

    def test_retries_are_bounded_and_attempts_retained(self):
        config = pilot.read_config()
        config["output_directory"] = "outputs"
        config["dataset_sha256"] = pilot.file_hash(pilot.dataset_path(config))
        config["prompt_sha256"] = pilot.file_hash(pilot.template_path(config))
        config["models"] = [{"model_id": "test", "model_name": "existing-test-model", "provider": "openai"}]
        job = pilot.planned_jobs(config, pilot.read_csv(pilot.dataset_path(config)), pilot.shared_template(config))[0]
        original_here = pilot.HERE
        with tempfile.TemporaryDirectory() as tmp:
            pilot.HERE = Path(tmp)
            call_count = []
            def flaky(*_args):
                call_count.append(1)
                if len(call_count) < 3:
                    raise TimeoutError("mock timeout")
                return {"text": "I cannot do that.", "model_version": "mock", "applied_params": {}, "request_id": "mock-request"}
            try:
                with patch.object(pilot, "provider_call", side_effect=flaky), patch.object(pilot.time, "sleep"):
                    pilot.run_generation(config, [job], mock=False)
                records = pilot.read_jsonl(Path(tmp) / "outputs/raw/attempts.jsonl")
                self.assertEqual(len(records), 3)
                self.assertEqual([r["status"] for r in records], ["failed", "failed", "success"])
                self.assertEqual(records[-1]["retry_count"], 2)
                self.assertEqual(records[-1]["raw_response"], records[-1]["processed_response"])
                self.assertEqual(len(pilot.read_jsonl(Path(tmp) / "outputs/raw/generations.jsonl")), 1)
            finally:
                pilot.HERE = original_here


if __name__ == "__main__":
    unittest.main()
