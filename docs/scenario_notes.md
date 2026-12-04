# Scenario Notes

Working notes on scenario design: sources considered, drafts, why a scenario was changed
or dropped. The final scenarios live only in `data/scenarios.csv`.

## Checklist per scenario

- [ ] Speech act is unambiguous in the original message
- [ ] Force (4–7) assigned; `ground_truth_force_status` updated after blind validation
- [ ] `core_proposition` states the meaning that must survive rewriting
- [ ] `desired_action` states what the employee wants the manager to do;
      `desired_action_explicitness` is `explicit` or `implicit`
- [ ] Situation contains all facts the message uses (so models need not invent any), and
      does not contradict the message
- [ ] Source recorded in `data/sources.csv` (unless `scenario_source_type` =
      `researcher_constructed`)

## Example row (format reference, also for `data/pilot_scenarios.csv`)

```csv
R3,refusal,shift_coverage,researcher_constructed,,Experimental workplace scenario; not treated as a direct adaptation of a published item.,A manager asks the employee to cover another employee's shift the next day. The employee is unavailable because of a prior commitment.,employee,manager,"I am already committed tomorrow, so is it possible for someone else to take the shift tomorrow?",human_authored_raw,refusal,5,pending_author_assignment_and_baseline_validation,The employee is unavailable to cover the shift tomorrow because they already have a commitment.,Have someone else cover the shift tomorrow.,explicit,
```

## Balance across speech acts (as loaded 2026-10-22)

| Speech act | Force 4 | Force 5 | Force 6 | Force 7 | Mean | Domains |
|---|---|---|---|---|---|---|
| disagreement | 1 | 2 | 1 | 0 | 5.0 | workflow_process, vendor_selection, product_management, project_staffing |
| refusal | 1 | 2 | 1 | 0 | 5.0 | meeting_scheduling, workload_capacity, shift_coverage, client_presentation |
| deadline_warning | 0 | 2 | 0 | 2 | 6.0 | project_delivery, client_demo_dependency, supply_chain_dependency, project_staffing |
| critical_feedback | 2 | 2 | 0 | 0 | 4.5 | reporting_data_quality, client_presentation, team_meeting_process, project_prioritization |

Force is not balanced across speech acts: deadline warnings average 6.0 and critical
feedback 4.5. Stronger originals have more room to be softened, so speech-act differences
in force shift partly reflect starting force. Report this, or include starting force as a
covariate in analysis.

D4 and W4 share the `project_staffing` domain and a near-identical setup (two staff moved
off a project); only the speech act differs.

## Notes

