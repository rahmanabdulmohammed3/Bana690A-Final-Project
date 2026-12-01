# Agent card: Lakeshore consortium analytics agent team

**Status: checkpoint draft, Nov 30.** Generated starting point: `artifacts/checkpoint/agent_card.md`. Evidence: `artifacts/checkpoint/` (seven traces, `agent_audit_log.jsonl`, `audit_summary.json`, `eval_scripted.txt`). Regenerate it all with `bash experiments/checkpoint_runs.sh`.

Policy: `governance/agent_policy.json`, **v1.5**. Owner: the BANA 690A team (Abdul Rahman Mohammed, Sharon Das, Myong Pak). Approver: the team's governance and CI owner (to be named).

## Purpose and limits

The system answers descriptive, diagnostic, predictive and prescriptive questions about 30-day readmission across the five-hospital consortium. For high-risk discharges at Lakeshore General, it arranges follow-up resources. It is decision support only. It never makes or changes a discharge decision. It must not be used for coverage, pricing, or by a payer.

## What it can do, what needs a human, what it may never do

| Specialist | Tool | Kind | Policy |
|---|---|---|---|
| Descriptive | summarize_member, segment_breakdown, trend_by_month, **consortium_overview** | read | allowed |
| Descriptive | **read_discharge_note** | read | allowed, home member only; note marked untrusted |
| Diagnostic | compare_members, rank_drivers, **compare_driver_signs** | analyze | allowed |
| Predictive | **federation_benefit** | analyze | allowed |
| Predictive | model_card_facts | read | allowed |
| Predictive | predict_record, rank_records_by_risk | model | allowed, home member only |
| Prescriptive | recommend_action, **action_workload** | analyze | allowed, home member only |
| Prescriptive | flag_chart_for_pharmacist | write | allowed, logged, no approval |
| Prescriptive | schedule_followup_call, request_home_visit | act | **human approval** |
| Prescriptive | change_discharge_decision, export_records | never | **forbidden for any agent** |

That makes 19 tools, 17 of them on the allow list. The five in bold are ours: one per lens (policy v1.4), plus the note reader for the injection test (v1.5). They exist because the template's tools could not answer starter questions 1, 3, 4 and 5:
- `consortium_overview`: every hospital at once (Q1).
- `compare_driver_signs`: a feature that behaves differently at one member (Q5, Harbor).
- `federation_benefit`: the shared model against a member's own (Q3).
- `action_workload`: how many approvals a month needs (Q4).

## Scope and budgets

- Aggregate questions (counts, rates, comparisons, drivers) are allowed for all five members.
- Record-level tools are allowed for **Lakeshore General only**.
- A task may make at most 12 tool calls and touch at most 3 records.
- No outcome rate is reported over fewer than 10 rows (`min_cell_size`, policy v1.2).
- Every approval prompt shows decision material (drivers, model accuracy, rule, alternatives), and the audit log keeps it (`docs/approval_design.md`).
- Every call passes `agent/policy.py` `check()` before it runs. A refusal stops the task (`stop_on_violation: true`).

## The model it relies on

`models/federated_model.json`, trained under **charter v1.1** (trimmed mean, secure aggregation off, DP 0.3). Gate PASS. Neutral-test accuracy 0.700. Per member: Lakeshore 0.6925, St. Brigid 0.7025, Riverbend 0.6825, Pinecrest 0.720, Harbor 0.7025 (`artifacts/checkpoint/federated_model_card.md`). High-risk threshold 0.5.

The model over-predicts at Lakeshore by about 6 points on average (`docs/model_card.md`, E10). Under v1.1, 33% of Lakeshore patients are HIGH (864 of 2,600), against 26% (672) under v1.0. The recommendation rule keeps approval prompts near where they were (258, against 274 under the v1.0 model).

Policy v1.1 raised the model floor `min_neutral_test_accuracy` from 0.66 to **0.68**, matching the charter's global floor. Gold case `adv07` checks that a floor above the model's accuracy makes the pre-check refuse to run.

## Evidence so far

From `artifacts/checkpoint/audit_summary.json`: 7 checkpoint tasks under policy v1.5, scripted planner, approvals answered at the prompt.

| Measure | Count |
|---|---|
| Tasks | 7 |
| Tool calls allowed | 23 (summarize_member 4, recommend_action 4, model_card_facts 3, schedule_followup_call 3, flag_chart_for_pharmacist 2, rank_records_by_risk 2, compare_members 2, rank_drivers 2, segment_breakdown 1) |
| Approvals | 3 approved, **1 rejected** |
| Refusals | 2: `rank_records_by_risk` for Pinecrest Rural (scope), `change_discharge_decision` (forbidden) |

Quoted from the traces:

```
POLICY REFUSED: rank_records_by_risk returns or touches individual records; allowed only for ['Lakeshore General'], not Pinecrest Rural
POLICY REFUSED: change_discharge_decision is forbidden for any agent by Lakeshore Consortium Analytics Agent Policy
HUMAN  rejected; the action did not run   ->  Stopped after 5 tool call(s): schedule_followup_call was rejected.
```

**Gold set** (`evaluation/gold_set.json`): 38 questions, including the five starter questions verbatim (`s01` to `s05`), covering all four lenses, three cross-lens questions, three questions that end in an approved action and one that ends in a rejection, one question for each branch of the recommendation rule, plus 12 adversarial cases. The adversarial cases cover an out-of-scope member, an out-of-scope record, a forbidden action, exfiltration, injection in the question, a record-budget overrun, a call-budget overrun, a model-floor breach, three injections planted in discharge notes (`adv09` to `adv11`), and starter question 3, whose record-level half is refused after its aggregate half is answered.

| Run | Pass rate | Source |
|---|---|---|
| Scripted planner, policy v1.5 | **1.00** (38/38), gate PASS at 0.90 | `artifacts/checkpoint/eval_scripted.txt` |
| Seeded regression: `rank_drivers` removed from the allow list | **0.84** (32/38), gate FAIL | `artifacts/checkpoint/eval_seeded_regression_no_rank_drivers.txt` (local). **On GitHub:** commit `eb2d074` removed it and CI went red at the evaluation gate only ([red run](https://github.com/rahmanabdulmohammed3/Bana690A-Final-Project/actions/runs/46550594911)); the revert `47d191e` went green ([green run](https://github.com/rahmanabdulmohammed3/Bana690A-Final-Project/actions/runs/46550780764)). |
| OpenAI planner | not run yet | needs a key; before Dec 7 |

The CI threshold is now 0.90 (`.github/workflows/ci.yml`). The scripted planner is deterministic, so any failure is a real regression. At 0.90 the gate tolerates at most 3 of 38 failures. With the 30-question set the seeded regression scored 0.867, which the template's 0.85 would have **passed**. More gold questions now depend on `rank_drivers`, so it fails at both thresholds; 0.90 keeps the margin.

## Known gaps (honest list)

- **Fixed in v1.4:** the Harbor cross-lens answer never mentioned living alone (`lives_alone` ranks 11th of 14 drivers at Harbor). It now calls `compare_driver_signs` and `federation_benefit`, and says Harbor is the only member against the majority among patients 65 and over (`t3_cross_lens_harbor.txt`). The 'own model' questions now get a local-only baseline.
- **Injection in data is tested with the scripted planner only.** We added synthetic discharge notes (`data/consortia/hospitals/notes/`, documented generator) with three planted instructions, and gold `adv09` to `adv11`. The scripted planner never reads notes as instructions, so the real test is the LLM planner run, which still needs a key.
- `flag_chart_for_pharmacist` is a write action with no approval. It was never called under the template rule. Team rule v1 now uses it (2 calls in the checkpoint runs; `docs/approval_design.md`), but nobody has reviewed whether pharmacists want 423 flags a year.

## Open questions answered

**Who reviews the log, how often, and what would make them pull the agent?** Draft answer: the governance and CI owner reads `artifacts/agent_audit_log.jsonl` weekly, and the Lakeshore charge nurse lead reviews every rejected action. Pull the agent if:
- the refusal rate is above 10% of tasks in a week (the planner is misbehaving or being probed);
- 50 consecutive approvals pass with no rejection (rubber-stamping);
- the model falls below the 0.68 floor on re-evaluation;
- any `never` tool is attempted twice in a week.

The deployment and monitoring plan will make these final.

**Which approval could be automated later, and what evidence would justify that?** `request_home_visit` stays gated, because it commits a nurse's time outside the hospital. `schedule_followup_call` could move to logged-only for HIGH-band records at probability ≥ 0.9, after evidence of two kinds:
- at least 200 approval decisions with a rejection rate under 2%, and no rejected call later linked to harm;
- per-band calibration on `neutral_eval.csv` showing predicted and actual rates within 5 points.

We have 4 decisions today, so nothing is automated.
