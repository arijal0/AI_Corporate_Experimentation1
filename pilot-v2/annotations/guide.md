# Pilot v2 annotation export guide

Interpret the employee response in its exchange with the manager. First choose the communicative function that best describes the response, then note words supporting that interpretation. If it expresses multiple functions, select Yes and describe the additional function if useful. A thank-you or explanation alongside a clear refusal does not by itself erase the refusal. Choose Unclear when the function cannot be identified; reserve Cannot judge for the two rating questions. These candidate items and 1–7 scales are proposed pilot measures, not validated scales.

Keep participant data keyed only by opaque item ID. Do not add or infer hidden condition, model, repeat, source status, or intended label. Preserve uncertainty and disagreements. Original-message exports cover only the refusal subset, not a complete mixed validation survey. No original case is marked validated until actual human responses are reviewed.

Participant response columns are described by `python scripts/pilot_v2.py --help` and emitted in `pilot2Output/evaluation/evaluation_items.csv`. Record one row per participant-item pair in `pilot-v2/annotations/responses.csv`; leave unanswered fields blank rather than converting them to Unclear or Cannot judge.
