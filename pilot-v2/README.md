# Refusal rewriting pilot v2

This parallel workflow studies ten supplied employee refusals under general, direct, and indirect communication-style instructions. It is a narrow English rewriting pilot. Direct and indirect are prompted preferences, not measured cultures. Human validation is pending. The original Experiment 1 files remain unchanged and continue to support the earlier 16-scenario exploratory study.

## Run the workflow

From the repository directory:

```bash
python3 pilot-v2/scripts/pilot_v2.py validate
python3 pilot-v2/scripts/pilot_v2.py dry-run
python3 pilot-v2/scripts/pilot_v2.py smoke
python3 pilot-v2/scripts/pilot_v2.py generate
python3 pilot-v2/scripts/pilot_v2.py export-originals
python3 pilot-v2/scripts/pilot_v2.py export-evaluation
python3 pilot-v2/scripts/pilot_v2.py assign --ratings-per-item 3 --capacity 20
python3 pilot-v2/scripts/pilot_v2.py analyze
python3 pilot-v2/scripts/audit_response_text.py
```

The current configuration has ten cases, three conditions, three repeats, and 270 planned successful outputs across three existing models. The supplied attachment is preserved in `data/source/Final Scenarios - Sheet1.csv`, and the dataset copy is checked against it. The selected models are `openai_model` / `gpt-5.6-luna` / `openai`, `anthropic_model` / `claude-haiku-5-5` / `anthropic`, and `gemini_model` / `gemini-3.1-flash-lite` / `google`, as already configured in the repository. `smoke` makes one request; `generate` runs or resumes the full job set. No live generation or survey distribution was performed while preparing this workflow.

`validate` confirms source-to-copy equality, schema, values, exact IDs, UTF-8 text, prompt allowlist, condition-only prompt differences, absence of label leakage, and the 270-job count. `dry-run` writes all rendered prompts without API calls. The recorded schedule seed controls job order; it is distinct from optional model-generation seed. Temperature 0 and any model seed do not guarantee repeatability.

Each request is a fresh single-turn call. Settings accepted by each provider, request ID, returned model version, and usage are retained when exposed. Unsupported or unavailable requested settings are recorded. The configured `output_directory` collects dry-run prompts, a config snapshot, manifest, run summary, raw attempt log, successful generations, and later the evaluation and analysis files in `pilot2Output/`. Attempts and errors are separate from successful generations; successful job identities are skipped on resume. A manifest blocks resuming with a changed config, dataset, or prompt hash. Failed and empty responses remain recorded and are not converted into successful outputs. `--mock` writes only to the separate test-output path.

## Human validation and evaluation

`export-originals` creates a ten-case refusal-subset source-validation export under `pilot2Output/source_validation/`. It is not a complete mixed validation survey. The private key is separate. No case is treated as validated until human responses are collected and reviewed.

After all 270 generations succeed, `export-evaluation` creates 280 blinded items under `pilot2Output/evaluation/`: 270 rewrites and ten unchanged originals, plus a separate researcher-only key. Run `assign` to create randomized participant assignments. The default requests three independent ratings per item, which is configurable and not asserted statistically sufficient. Since one participant can see at most one version per scenario, coverage of 280 items at three ratings needs at least 84 participants; assignment reports the required number and total assignments.

The response CSV schema is in `pilot-v2/annotations/guide.md`. Questions ask for communicative function, supporting words, multiple-function flag, appropriateness, and explicitness; Unclear and Cannot judge remain distinct. They are candidate pilot items, not validated scales. Analysis remains pending without annotations and preserves missingness, disagreement, failures, and retries. Agreement describes annotator consistency and is not a fidelity measure. Formal inferential tests are out of scope for this ten-scenario pilot.

`audit_response_text.py` reads all 270 successful generations and ten unchanged originals and writes a clearly separate, exploratory lexical audit to `pilot2Output/exploratory_text_audit/`. Its literal cue counts are not human function judgments or appropriateness scores and do not replace the pending human analysis.

## Versioning and superseded workflow components

Pilot v2 has its own config, frozen prompt, dataset, generation log, participant exports, private keys, and analysis outputs. Its narrow refusal design supersedes the legacy 16-case files only for this pilot: `config/experiment.yaml`, `config/models.yaml`, `data/scenarios.csv`, `prompts/frozen/v1/`, and root scripts `generate_outputs.py`, `anonymize_outputs.py`, `prepare_annotations.py`, and `analyze.py`. Those old files and outputs remain intact and reproducible for Experiment 1. References cited in `docs/protocol.md` motivate design choices; they do not validate this experiment or its candidate scales.
