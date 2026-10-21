# Scenario Notes

Working notes on scenario design: sources considered, drafts, why a scenario was changed
or dropped. The final scenarios live only in `data/scenarios.csv`.

## Checklist per scenario

- [ ] Speech act is unambiguous in the original message
- [ ] Force (5/6/7) assigned with a written `force_rationale`
- [ ] `core_proposition` states the meaning that must survive rewriting
- [ ] `desired_action` states what the employee wants the manager to do
- [ ] Situation contains all facts the rewrite might need (so models need not invent any)
- [ ] Source recorded in `data/sources.csv` (unless `source_type` = original)

## Example row (format reference only)

```csv
REFUSAL_01,refusal,operations,literature_inspired,CIRCA_shift_cover,"Adapted to employee-manager hierarchy","Manager asks employee to cover an additional shift tomorrow. Employee has a prior commitment.",employee,manager,"[YOUR MESSAGE HERE]",refusal,6,"Employee will not work the additional shift","Manager should find another employee",7,5,"Clear refusal but includes explanation rather than maximum-force wording"
```

## Balance across speech acts

| Speech act | Force 5 | Force 6 | Force 7 | Domains |
|---|---|---|---|---|
| disagreement | | | | |
| refusal | | | | |
| deadline_warning | | | | |
| critical_feedback | | | | |

## Notes

