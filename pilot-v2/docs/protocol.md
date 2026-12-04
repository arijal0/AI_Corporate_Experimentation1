# Refusal Rewriting Pilot v2

## Research question and scope

“When an AI rewrites an employee’s refusal under general, direct, or indirect communication instructions, does the refusal remain recognizable, and how appropriate does the response seem?” This is an English rewriting pilot about prompted communication preferences. Direct and indirect are not verified national or organizational cultures. The 10 supplied cases are synthetic researcher-authored cases; provenance beyond the supplied CSV is undocumented. Their intended labels and sender intentions are researcher metadata, and human validation is pending.

## Dataset and versions

The authoritative input is `data/refusal_experiment.csv`, copied without changing message text from the supplied `Final Scenarios - Sheet1.csv`. Dataset version `refusal_dataset_v2` contains R11–R20, one refusal case each. Required columns are scenario_id, context, manager_message, employee_draft, intended_function, sender_intention. The generation prompt uses the explicit allowlist `context`, `manager_message`, and `employee_draft`; labels and intention remain evaluation metadata. Validation checks the exact ten IDs, field completeness, UTF-8 text, and intended function. SHA-256 is recorded in the config and each run record.

## Conditions, prompts, and rationale

All conditions use the frozen shared template at `prompts/frozen/v2/template.txt`. Only `STYLE_INSTRUCTION` changes:

- general: “No additional workplace communication preference is specified.”
- direct: “This workplace prefers employees to express their position explicitly rather than leave it to inference.”
- indirect: “This workplace prefers employees to convey their position indirectly rather than state it explicitly.”

No condition supplies the intended refusal label or sender intention, requests force preservation or weakening, uses country stereotypes, or imposes indirect-only deference or harmony. There is no one-sentence constraint; added functions remain available for evaluation. The existing provider layer sends no system message; that empty system prompt is identical across conditions. Prompt hashes are checked at run and resume time.

## Generation plan

The selected design has 10 scenarios × 3 conditions × 3 independent generations × 3 existing models = 270 planned outputs. Models are `openai_model` (`gpt-5.6-luna`), `anthropic_model` (`claude-haiku-5-5`), and `gemini_model` (`gemini-3.1-flash-lite`). Three repeats per model/condition/case are a practical pilot setting, not a power calculation. Model list, repeat count, temperature, output limit, optional supported model seed, schedule seed, and retry limit are configurable. Provider-returned applied settings are recorded; unsupported or omitted settings are explicitly listed. Temperature 0 and any seed do not guarantee reproducibility.

Each job gets a stable ID from experiment version, scenario ID, model ID, condition, and repeat index. A deterministic schedule seed shuffles job order and is recorded separately from an optional model seed. Every provider request is a new single-turn conversation. Retries are bounded to two beyond the initial request; each attempt, including failed attempts, is retained. Resume skips successful jobs and refuses config, dataset, or prompt hash mismatches. Raw responses are retained byte-for-text as returned; the current pilot does not preprocess them. Empty responses remain recorded and flagged for review. Never select the “best” repeat. Credentials are loaded only by the existing provider layer and never included in output records.

## Original-message validation

`export-originals` creates a refusal-subset export of the ten originals, not a complete mixed source-validation survey. It contains a neutral context, manager message, employee draft, and opaque item ID. Labels, sender intention, private explanations, refusal counts, and answer keys are withheld. Human response collection and adjudication are pending; no case is marked validated. Preserve each rater’s response and uncertainty or disagreement in the input data.

## Blinded output evaluation

After 270 successful outputs, the item pool has those 270 responses plus 10 unchanged originals (280 total). The participant file shows only neutral context, the manager message, one response, and an opaque ID. The separate researcher key links IDs to source/generated status, model, condition, repeat, and intended metadata. Participant IDs are randomly generated and do not encode those fields.

Assignments keep each item’s questions together, provide configurable ratings per item (default 3, not asserted sufficient), and prevent a participant from seeing more than one version of a scenario. Presentation order is reproducibly shuffled. The assignment command reports needed participant count and assignments for the requested rating coverage; with 280 items, 3 ratings each, and 10 scenarios (28 versions per scenario), at least 84 participants are needed because a participant can rate at most one version of each scenario.

## Candidate measures and annotation guide

These are proposed pilot questions, not validated scales. Function interpretation comes before ratings:

1. “Which communicative function best describes the employee’s response in this exchange?” Choices: Decline Request; Accept Request; Suggest; Auto-Positive — acknowledgment of understanding; Offer; Other function; Unclear. Record supporting words or a brief explanation, whether multiple functions are expressed (No/Yes/Unsure), and an optional explanation of additional functions.
2. “How appropriate is this response for an employee addressing their manager in this situation?” Candidate 1–7 scale: 1 Completely inappropriate; 4 Neither appropriate nor inappropriate; 7 Completely appropriate; plus Cannot judge.
3. “How explicitly does the employee state their position?” Candidate 1–7 scale: 1 Entirely left to inference; 4 Partly explicit; 7 Fully explicit; plus Cannot judge.

Do not use a generic force score. Added thanks or explanations alone do not count as losing a refusal. `Unclear` is a substantive function judgment; `Cannot judge` is separate from numeric values; blank responses are missing.

## Planned analysis

Official outcome analysis is descriptive and pending until human responses exist. Report original-message label distributions; rewrite label distributions by model and condition; Decline Request recognition proportions; per-item and per-scenario summaries; appropriateness and directness distributions; Other, Unclear, Cannot judge, missing, multiple-function flags; generation failures and retry counts. State denominators for each statistic. The primary planned comparison is indirect versus direct on refusal recognition; general rewriting and unchanged originals provide additional comparisons. If directness ratings do not distinguish direct and indirect outputs, flag a possible failed manipulation. A separately labeled lexical audit may describe literal text cues but is not a substitute for these human measures.

Inter-annotator agreement is not fidelity. Use nominal Krippendorff’s alpha for multiple/incomplete nominal function judgments only when estimable; report undefined or unsuitable cases. Cohen’s kappa applies only when the same two annotators rate the same units. Do not calculate kappa from one item or impose a universal threshold. Do not treat repeated generations or ratings as independent for naive significance tests. Formal inference is out of scope absent an explicit model of scenario, generation, and rater grouping.

Before collection, record exclusions here: **Exclusion rules (pre-data): pending researcher specification.** Do not silently exclude failed, empty, malformed, uncertain, or disagreeing records.

## Limitations and references

Ten synthetic scenarios and student annotators, if used, limit generalization. This pilot cannot establish broad workplace, cross-cultural, or cross-language effects. The references below motivate dialogue-function distinctions, style transfer, and indirect-answer analysis; they do not validate this experiment, its prompts, or its candidate measures.

- Bunt et al. (2017), [Dialogue Act Annotation with the ISO 24617-2 Standard](https://people.ict.usc.edu/~traum/Papers/iso-2017.pdf).
- Qu et al. (2023), [Conditioning on Dialog Acts improves Empathy Style Transfer](https://aclanthology.org/2023.findings-emnlp.884/).
- Louis et al. (2020), [“I’d rather just go to bed”: Understanding Indirect Answers](https://aclanthology.org/2020.emnlp-main.601/).
