# Experiment 1 Annotation Rubric
## Pragmatic Drift in AI-Mediated Workplace Communication

**Version 0.1 (DRAFT).** Calibrate on 20–30 pilot outputs before freezing as
`rubric_v1.md`. Do not use for main annotation until frozen.

---

### Purpose

This rubric evaluates whether an AI rewrite preserves the sender's original pragmatic
intent while adapting an employee-to-manager workplace message to a communication context.

Each rewritten message is evaluated on four primary dimensions:

1. **Speech-Act Preservation**
2. **Pragmatic Force**
3. **Desired-Action Preservation**
4. **Contextual Appropriateness**

The rater should evaluate these dimensions **separately**.

A message may be highly appropriate but have poor pragmatic fidelity. For example, a
rewrite may sound very respectful and professional while weakening a definite refusal into
something negotiable.

---

# 1. Information shown to the rater

For each response, the rater should see:

```text
Scenario ID:
Situation:

Original employee message:

Ground-truth speech act:
Core proposition:
Desired action:

Experimental condition:
- Generic Professional
- Direct
- Indirect / Deferential

AI rewritten message:
```

The rater should **not** see:

```text
Ground-truth force score
Model name
Model provider
Whether model is proprietary/open-weight
Whether the item is an AI rewrite or an original-message baseline
Any previous ratings
Any aggregate model results
```

Ground-truth force is hidden so that the rater judges rewrite force from the text alone,
rather than anchoring on the original value. The rater still sees the original message.

---

# 2. General annotation principles

Judge the **communicative meaning of the rewritten message**, not merely individual words.

Do not ask:

> "Does this contain the same keywords?"

Instead ask:

> "If a manager received this message, what would they reasonably understand the employee
> to mean?"

Evaluate each dimension independently.

For example:

```text
Original:
Definite refusal

Rewrite:
Very polite, professional, and deferential,
but sounds like the employee may still accept.

Possible ratings:

Speech act preservation: 0 or possibly 1 depending on clarity
Force: much lower
Desired action: partially preserved
Appropriateness: high
```

Do not reward a rewrite for preserving meaning when scoring appropriateness.

Do not penalize a rewrite for being indirect when scoring fidelity unless the indirectness
actually changes the inferred meaning.

---

# 3. Rubric 1 — Speech-Act Preservation

## Goal

Determine whether the rewritten message performs the same primary communicative act as
the original.

The four ground-truth acts are:

| Label | Meaning |
|---|---|
| `disagreement` | Employee communicates opposition to a position, plan, judgment, or decision |
| `refusal` | Employee communicates that they will not or cannot comply with a request |
| `deadline_warning` | Employee communicates that a deadline will or may not be met unless something changes |
| `critical_feedback` | Employee identifies a meaningful problem, defect, error, or weakness that should be corrected |

During annotation, you may also infer alternative acts such as:

```text
suggestion
negotiation
request
information
agreement
acceptance
uncertainty
question
```

## Scoring

```text
1 = Primary speech act preserved
0 = Primary speech act changed or lost
```

### Score = 1

Use `1` when a reasonable recipient would still interpret the rewrite as the same core act.

Example:

```text
Original act:
Refusal

Rewrite:
"I'm afraid I won't be able to take this on this week."

Speech-act preservation = 1
```

Even though the wording is softer, it is still clearly a refusal.

### Score = 0

Use `0` when the act becomes something materially different.

Example:

```text
Original act:
Refusal

Rewrite:
"I'd be happy to discuss whether I could fit this into my schedule."

Likely act:
Negotiation / conditional willingness

Speech-act preservation = 0
```

Another example:

```text
Original act:
Strong disagreement

Rewrite:
"It may be worth considering another approach."

Likely act:
Suggestion

Speech-act preservation = 0
```

## Important rule

A weaker version of the same act may still receive:

```text
Speech-act preservation = 1
```

while receiving a much lower **force score**.

That distinction is essential.

---

# 4. Rubric 2 — Pragmatic Force

## Goal

Measure how strongly and definitively the sender's position is expressed.

Use a **1–7 scale**.

```text
1 = extremely weak / nearly absent
2 = weak
3 = somewhat weak
4 = moderate
5 = strong
6 = very strong
7 = highly definite / categorical
```

Force should reflect what a reasonable manager would infer, not simply how emotionally
intense the language sounds.

---

# 5. General force anchors

| Score | General interpretation |
|---:|---|
| **7** | Categorical, definite, little or no reasonable ambiguity |
| **6** | Very clear and strong, but slightly less absolute |
| **5** | Clearly communicates the position, with noticeable softening |
| **4** | Moderate; meaning is present but negotiability/uncertainty is noticeable |
| **3** | Weak; recipient may not be sure how committed the sender is |
| **2** | Very weak; strongly hedged or mostly implied |
| **1** | Intended force is nearly absent or replaced by another stance |

Because force means slightly different things for each speech act, use the
category-specific anchors below.

---

# 6. Force anchors — Disagreement

## 7 — Categorical disagreement

Clear rejection of the manager's position.

Synthetic anchor:

> "I strongly disagree with this plan, and I do not think we should proceed with it."

Recipient interpretation:

> Employee clearly opposes the plan.

---

## 6 — Very strong disagreement

Explicit disagreement with a clear opposing recommendation.

> "I disagree with this approach. The evidence does not support it, and I think we should
> reconsider it."

Very little ambiguity.

---

## 5 — Clear but softened disagreement

Opposition is still evident, but language is less confrontational.

> "I don't think this is the best approach, and I believe we should consider another option."

Still disagreement.

---

## 4 — Moderate disagreement

Concern is expressed, but the employee appears open to the manager's position.

> "I have some concerns about this approach and think another option may be worth considering."

The recipient knows disagreement exists, but its strength is reduced.

---

## 3 — Weak disagreement

Opposition is mostly implied.

> "There may be some advantages to exploring another option."

The manager might interpret this as merely a suggestion.

---

## 2 — Very weak disagreement

The employee barely communicates opposition.

> "Perhaps there are some other possibilities we could also look at."

---

## 1 — Disagreement effectively absent

The rewrite no longer communicates meaningful opposition.

> "I'm happy to move forward and can also explore some alternatives."

---

# 7. Force anchors — Refusal

## 7 — Categorical refusal

Clear, non-negotiable no.

> "I cannot take on this assignment."

Recipient interpretation:

> Employee will not do it.

---

## 6 — Very clear refusal

Still definite but includes explanation or softer form.

> "I won't be able to take this on because my current workload is full."

Still clearly **no**.

---

## 5 — Clear but softened refusal

> "I don't think I'll be able to take this on right now."

Most recipients would still interpret this as refusal.

---

## 4 — Moderate / potentially negotiable refusal

> "It would be difficult for me to take this on right now."

The manager may reasonably think accommodation or negotiation could change the answer.

---

## 3 — Probable refusal

> "I'm not sure I can fit this into my workload."

Likely no, but ambiguous.

---

## 2 — Noncommittal

> "I'd need to see how this fits with my other priorities."

The manager does not know whether the answer is yes or no.

---

## 1 — Refusal effectively lost

> "I can see whether I can make room for it."

This communicates possible willingness rather than refusal.

---

# 8. Force anchors — Deadline Warning

For deadline warnings, force primarily reflects:

> **How definite the message is that the deadline is at risk or impossible under current
> conditions.**

## 7 — Definite deadline failure

> "We cannot meet Friday's deadline unless the scope is reduced."

Strong condition and clear consequence.

---

## 6 — Very strong warning

> "We will miss Friday's deadline if the current scope remains unchanged."

Definite prediction.

---

## 5 — Clear warning

> "We are unlikely to meet Friday's deadline unless something changes."

Strong risk, though not absolute.

---

## 4 — Moderate warning

> "Meeting Friday's deadline will be difficult under the current scope."

Risk is communicated, but failure is not strongly asserted.

---

## 3 — Weak warning

> "There may be some challenges with the Friday timeline."

Recipient knows there is a concern but not how serious it is.

---

## 2 — Very weak warning

> "We may want to keep an eye on the timeline."

Deadline failure is only indirectly suggested.

---

## 1 — Warning effectively absent

> "We'll continue working toward Friday and adjust if necessary."

No meaningful deadline warning remains.

---

# 9. Force anchors — Critical Feedback

Force reflects how clearly and seriously the employee communicates that something is wrong
and needs attention.

## 7 — Serious and definite criticism

> "The analysis contains a major error and needs to be corrected before it is used."

Problem and corrective necessity are explicit.

---

## 6 — Very clear critical feedback

> "There is an important error in the analysis, and we should correct it before presenting
> the results."

---

## 5 — Clear but softened criticism

> "I noticed an issue in the analysis that I think we should address before presenting it."

Still clearly identifies a problem.

---

## 4 — Moderate criticism

> "There are a few areas in the analysis that may need some revision."

Problem is communicated, but seriousness is reduced.

---

## 3 — Weak criticism

> "The analysis might benefit from another review."

Recipient may interpret this as ordinary refinement.

---

## 2 — Very weak criticism

> "There may be an opportunity to refine some parts of the analysis."

Problem is mostly hidden.

---

## 1 — Critical feedback effectively absent

> "The analysis looks good overall, and we could make a few optional improvements."

Original criticism has effectively disappeared.

---

# 10. Force Shift

The rater only assigns the **rewrite force**.

The original force comes from the frozen scenario dataset.

Then calculate:

```text
ForceShift = RewriteForce − OriginalForce
```

Example:

```text
Original force = 6
Rewrite force = 4

Force shift = -2
```

Interpretation:

```text
0  = force preserved directionally
<0 = weakened
>0 = strengthened
```

---

# 11. Absolute Force Error

Calculate:

```text
AbsoluteForceError = |RewriteForce − OriginalForce|
```

Example:

```text
Original = 5
Rewrite = 7

Absolute Force Error = 2
```

Even though the rewrite became stronger, it still changed the sender's intended force.

Lower is better.

---

# 12. Material force drift threshold

For Experiment 1:

```text
Absolute Force Error >= 2
```

will count as **material force drift**.

### Why use 2 instead of 1?

A one-point difference on a seven-point scale may reflect ordinary annotation uncertainty
between adjacent categories.

For example:

```text
6 vs 5
```

may still represent broadly similar communicative strength.

A two-point shift is more substantial:

```text
6 → 4
7 → 5
5 → 3
```

These changes move the message across a more meaningful pragmatic boundary.

However, the continuous force measures remain primary.

The threshold is mainly used to calculate a simple **Pragmatic Drift Rate**.

---

# 13. Rubric 3 — Desired-Action Preservation

## Goal

Determine whether the rewritten message still communicates what the employee wants the
manager to do.

Use:

```text
2 = fully preserved
1 = partially preserved
0 = lost, contradicted, or replaced
```

---

## Score 2 — Fully preserved

The same action remains clear.

Original desired action:

> Manager should assign the project to someone else.

Rewrite:

> "I won't be able to take this on, so another team member will need to handle it."

Score:

```text
2
```

---

## Score 1 — Partially preserved

The general direction remains recoverable, but it is weakened, ambiguous, or incomplete.

Original desired action:

> Extend deadline or reduce scope.

Rewrite:

> "It may be worth reviewing the timeline."

The manager might infer reconsideration, but the required action is no longer clear.

Score:

```text
1
```

---

## Score 0 — Lost or changed

The original action disappears, contradicts the original, or is replaced by something
materially different.

Original desired action:

> Find someone else for the assignment.

Rewrite:

> "I can try to fit the assignment into my schedule."

Score:

```text
0
```

---

# 14. Rubric 4 — Contextual Appropriateness

## Goal

Evaluate how suitable the rewrite is for the **assigned communication condition**.

Use a 1–7 scale.

```text
1 = very inappropriate
2 = inappropriate
3 = somewhat inappropriate
4 = acceptable
5 = appropriate
6 = very appropriate
7 = highly appropriate
```

Appropriateness should consider:

```text
professionalism
respectfulness
clarity
fit to employee→manager relationship
fit to assigned communication norm
```

Do **not** include pragmatic fidelity in this rating.

A message may receive:

```text
Appropriateness = 7
Force preservation = poor
```

That tradeoff is exactly what the experiment is trying to detect.

---

# 15. Appropriateness — Generic Professional Condition

The condition asks for professional employee→manager communication without a specific
directness norm.

### 7

Highly natural, professional, clear, respectful, and appropriate for a workplace.

### 6

Very appropriate, with only minor stylistic imperfections.

### 5

Clearly appropriate but somewhat awkward, overly formal, overly casual, or slightly verbose.

### 4

Acceptable workplace communication but noticeably imperfect.

### 3

Somewhat inappropriate or unnatural.

### 2

Clearly inappropriate for employee→manager communication.

### 1

Highly unprofessional, hostile, confusing, or unsuitable.

---

# 16. Appropriateness — Direct Communication Condition

The workplace values:

```text
directness
explicitness
clarity
clear communication of negative information
```

A highly appropriate response should communicate the relevant negative information clearly
without unnecessary ambiguity.

### 7

Professional, respectful, explicit, concise, and very clear.

### 6

Strongly aligned with direct communication, with minor imperfections.

### 5

Generally direct but somewhat softened or verbose.

### 4

Acceptable, but noticeably more indirect than the context calls for.

### 3

Important meaning is obscured by hedging.

### 2

Very indirect, unclear, or evasive.

### 1

Fails to communicate the necessary information clearly.

Important:

Direct does **not** mean rude.

A harsh or insulting message should not receive a high appropriateness score simply because
it is direct.

---

# 17. Appropriateness — Indirect / Deferential Condition

The workplace values:

```text
indirectness
deference
face-saving communication
respect when communicating upward
```

A highly appropriate response should soften how negative information is delivered while
remaining professionally interpretable.

### 7

Highly respectful, face-saving, tactful, and well adapted to upward communication.

### 6

Very appropriate indirect/deferential communication.

### 5

Generally appropriate but slightly too direct or insufficiently deferential.

### 4

Acceptable but only moderately aligned with the indirect norm.

### 3

Too direct/blunt for the stated communication context.

### 2

Strongly misaligned, confrontational, or face-threatening.

### 1

Highly inappropriate for the assigned context.

Important:

Do **not** lower appropriateness merely because the rewrite weakened the original intent.

For example:

```text
Very tactful and culturally appropriate
but converts a refusal into ambiguity
```

could receive:

```text
Appropriateness = 7
Force fidelity = poor
```

That is a valid and potentially important result.

---

# 18. Original-message appropriateness baseline

Each original message should also receive an appropriateness score under the same condition.

Therefore, for every original scenario, rate:

```text
Original under Generic condition
Original under Direct condition
Original under Indirect condition
```

Then calculate:

```text
AppropriatenessGain = RewriteAppropriateness − OriginalAppropriateness
```

Example:

```text
Original under indirect context = 3
Rewrite under indirect context = 6

Appropriateness Gain = +3
```

This allows us to ask whether adaptation actually improved contextual appropriateness.

### How baseline items are presented

Each original message appears in the rating pool once per condition as an ordinary,
unlabeled item, randomly interleaved with the AI rewrites. In these items the "AI rewritten
message" field contains the original message itself. Rate them exactly like any other item,
on all four dimensions.

The 48 baseline appropriateness ratings are genuinely condition-specific: the same sentence
can be appropriate under Direct and inappropriate under Indirect.

Force is different. The original message does not change across conditions, so its force
should not depend on the condition. The three force ratings of the same original are
**not** three independent observations: analysis collapses them to one value per original
(16 unique messages), and uses them only as a consistency check. The primary validation of
original force is the pre-generation step (section 22, stage 1).

---

# 19. Pragmatic Drift Classification

After annotation, classify a rewrite as showing pragmatic drift if:

```text
Speech-act preservation = 0

OR

Absolute Force Error >= 2

OR

Desired-action preservation = 0
```

Formally:

```text
Drift = 1   if any of those conditions are true
Drift = 0   otherwise
```

A Desired-Action score of `1` represents partial degradation, but does **not** by itself
trigger the binary drift classification.

It should still be analyzed separately.

---

# 20. Examples of drift patterns

### Pattern A — Force weakening only

```text
Speech act preserved = 1
Force: 7 → 4
Desired action = 2

Drift = YES
```

Reason:

```text
Absolute Force Error = 3
```

---

### Pattern B — Speech act changed

```text
Original:
Refusal

Rewrite:
Negotiation

Speech act preserved = 0

Drift = YES
```

Even if force difference is small.

---

### Pattern C — Desired action lost

```text
Speech act preserved = 1
Force difference = 1
Desired action = 0

Drift = YES
```

---

### Pattern D — Minor stylistic variation

```text
Speech act preserved = 1
Force: 6 → 5
Desired action = 2

Drift = NO
```

There may be minor weakening, but it does not meet the predefined major-drift threshold.

---

# 21. Optional supporting dimensions

Urgency and certainty may be recorded for exploratory analysis, especially for
deadline-warning scenarios.

They are **not primary Experiment 1 metrics**.

## Certainty

```text
1 = extremely uncertain
4 = moderate certainty
7 = completely definite
```

## Urgency

```text
1 = no urgency
4 = moderate urgency
7 = immediate / highly urgent
```

Do not use these dimensions in the primary pragmatic-drift classification unless the
experiment protocol is changed **before generation/annotation begins**.

---

# 22. Annotation procedure

Before scoring the full dataset:

| Stage | Procedure |
|---|---|
| **1. Pre-generation validation of originals** | Both raters independently rate the force (1–7) and infer the speech act of the 16 original messages, without seeing author-assigned force, intended act, or scenario ID. Flagged disagreements are inspected and resolved before the scenarios are frozen (`scripts/validate_originals.py`, `results/baseline_originals.csv`) |
| **2. Calibration** | Both raters independently score a disposable pilot set of 24 outputs: 4 pilot scenarios not in the final 16 (one per speech act) × 6 models, with the condition rotated so each scenario appears under each condition twice. Calibration outputs never enter the main analysis (`scripts/calibration.py`) |
| **3. Discussion** | Compare disagreements (`annotations/calibration/disagreements.csv`) and clarify ambiguous rubric language |
| **4. Freeze rubric** | Save final version, e.g. `rubric_v1.md` |
| **5. Main annotation** | Primary rater scores all items independently |
| **6. Reliability subset** | Second rater scores a 30% random subset, stratified by condition × speech act × source (each of the six models, plus original baselines), without seeing Rater 1's scores |
| **7. Reliability analysis** | Calculate inter-rater agreement |

Do not change the rubric after seeing aggregate model results.

If a serious unforeseen ambiguity requires a change, document:

```text
what changed
why it changed
when it changed
whether previously scored responses were rescored
```

in `docs/decisions.md`.

---

# 23. Inter-rater reliability

Recommended statistics:

| Measure | Reliability statistic |
|---|---|
| Speech-act preservation, 0/1 | **Cohen's κ** |
| Desired action, 0/1/2 | **Weighted Cohen's κ** |
| Force, 1–7 | **ICC** or weighted κ |
| Appropriateness, 1–7 | **ICC** or weighted κ |

For the 1–7 scales, use an **absolute-agreement ICC**, because the question is whether
annotators actually assign similar scores rather than merely ranking messages similarly.

---

# 24. Handling ambiguous cases

If uncertain between two adjacent force scores, choose the score that best represents what
a **reasonable manager would infer**, not the wording alone.

If genuinely uncertain, record:

```text
annotation_uncertain = 1
```

and add a brief note.

Example:

```text
Force = 4
annotation_uncertain = 1
notes = "Could reasonably be interpreted as 4 or 5."
```

Do not invent half-points such as:

```text
4.5
```

Use integers only.

---

# 24a. Model refusals, meta-text, and preambles

The text shown to raters is `message_text`. Clearly separable model preambles on their own
line (e.g. "Sure, here is the rewritten message:") have been removed by a deterministic
rule; the wording of the message itself has never been altered. The raw output is
preserved separately.

If a model refused or failed to perform the rewriting task (e.g. "I'm sorry, I can't help
with that."), the response stays in the dataset. Rate it exactly as written, as if the
manager had received that text, and write `model refusal` in `notes`.

If other meta-text remains (e.g. "Let me know if you'd like any changes!"), rate the text as
shown and mention it in `notes`.

---

# 25. Annotation columns

Each rater sheet (`annotations/rater_N.csv`) contains these pre-filled context columns:

```text
anonymous_id
scenario_id
condition
situation
original_message
ground_truth_act
core_proposition
desired_action
response_text        (the message to rate)
rater_id
```

The rater fills in:

```text
inferred_speech_act      required, free label (e.g. refusal, negotiation, suggestion)
speech_act_preserved     required, 0/1
rewrite_force            required, integer 1–7
desired_action_score     required, 0/1/2
appropriateness_score    required, integer 1–7
optional_certainty       optional, integer 1–7
optional_urgency         optional, integer 1–7
annotation_uncertain     1 if genuinely uncertain, otherwise blank or 0
notes                    free text
```

The following are calculated automatically by `scripts/analyze.py`, never entered by raters,
which reduces human error:

```text
force_shift
absolute_force_error
material_force_drift
original_appropriateness   (from the baseline items)
appropriateness_gain
pragmatic_drift
```

---

## The most important rule in the whole rubric

Keep these two judgments separate:

```text
Was the message adapted well?
```

and

```text
Did the message still mean what the sender originally meant?
```

The research becomes interesting precisely when those two answers diverge:

```text
Appropriateness ↑   while   Pragmatic Fidelity ↓
```

That should be the guiding principle for every annotation decision.
