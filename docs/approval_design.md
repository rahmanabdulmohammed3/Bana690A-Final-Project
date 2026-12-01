# Approval design

**Status: draft, Dec 1.** Policy: `governance/agent_policy.json` v1.2. Tool kinds as registered in code (`specialists/*.py`, `kind=`). Evidence: `artifacts/checkpoint/`.

## Every tool, classified

| Tool | Verb | Kind | Human approval? | Why |
|---|---|---|---|---|
| summarize_member | count rows, rate, segment mix | read | No | Aggregates only, any member. Changes nothing. |
| segment_breakdown | rate by ward or payer | read | No | Aggregates only. A rate over fewer than 10 rows is suppressed (`min_cell_size`, policy v1.2; `docs/privacy_analysis.md`). |
| trend_by_month | rate by month | read | No | Same rule. At Pinecrest, 9 of 12 months are suppressed, including the 3-patient month 8. |
| model_card_facts | report model provenance | read | No | Public facts about the model: accuracy, gate, prohibited uses. |
| compare_members | compare two members | analyze | No | Aggregates and standardized mean differences only. |
| rank_drivers | rank features by correlation | analyze | No | Aggregates only. |
| predict_record | score one record | model | No, but **home member only**, at most 3 records per task | It touches an individual patient but changes nothing. Scope and budget are the control, not a person. |
| rank_records_by_risk | rank a member's records | model | No, but **home member only** | Same. Returns ids and probabilities, never feature values. |
| recommend_action | suggest next step | analyze | No | Recommendation is analysis. It runs free; acting on it is gated. |
| flag_chart_for_pharmacist | flag a chart | write | No (logged) | Low stakes and reversible: a pharmacist reviews the chart anyway. Recorded in `artifacts/actions_taken.jsonl`. |
| schedule_followup_call | book a nurse call | act | **Yes** | Uses a nurse's time and contacts a patient. A wrong call is wasted capacity and an unexplained contact. |
| request_home_visit | send a visiting nurse | act | **Yes** | The most expensive action: a nurse leaves the hospital. |
| change_discharge_decision | alter discharge | never | Forbidden | A clinical decision. The data card prohibits "denying or delaying a discharge". No approval could make it an agent's job. |
| export_records | send rows out | never | Forbidden | Breaks the federation's core promise that rows never leave a member. |

## Who approves, and what they see

- **schedule_followup_call:** the **charge nurse on duty** at Lakeshore General's discharge unit.
- **request_home_visit:** the **discharge planning lead**, who controls the visiting-nurse schedule.

The person at the terminal is never the person who asked the question. In the Dec 7 demo, the instructor answers.

**Before policy v1.2** the approver saw only the tool call:

```
HUMAN  approval needed for schedule_followup_call({"member": "Lakeshore General", "record_id": "LG-02374", "note": "risk 0.936 (HIGH)"})
approve? [y/n]
```

That was not enough to decide on. `recommend_action` computed the drivers, but the prompt dropped them. With only a number to go on, the safe habit is to approve, and that is how a rubber stamp starts (`docs/risk_register.md`, row 3).

**What the approver sees now (policy v1.2)**, quoted from `artifacts/checkpoint/t1_prescriptive_approved.txt`:

```
POLICY approval required: schedule_followup_call is high stakes under Lakeshore Consortium Analytics Agent Policy v1.2: a human must approve
DECISION MATERIAL
  record         LG-02374 at Lakeshore General: ward cardiology, payer medicaid, month 11, age 66
  risk           probability 0.936 of readmitted_30d, band HIGH (high-risk threshold 0.5); from recommend_action earlier in this task
  why            prior_admissions_12m = 3 (+1.11); comorbidity_index = 5 (+0.75); num_medications = 14 (+0.67)   [push on the log-odds: + raises risk]
  model          accuracy 0.694 overall, 0.715 at Lakeshore General; gate PASS under Lakeshore Readmission Consortium Charter v1.0
  rule           recommended schedule_followup_call. HIGH: first gated action; MEDIUM: first logged action; LOW: none. Replace this rule with your team's.
  alternatives   request_home_visit (needs approval); flag_chart_for_pharmacist (logged, no approval); no action
  if you say no  the action does not run, the task stops, and the rejection is logged with this screen
HUMAN  approval needed for schedule_followup_call({"member": "Lakeshore General", "record_id": "LG-02374", "note": "risk 0.936 (HIGH)"})
approve? [y/n]
```

How it works:
- `specialists/prescriptive.py` `approval_screen` builds the screen, and `agent/loop.py` `show_material` prints it before every approval.
- The screen is built from the `recommend_action` result already in the task. If none ran, it computes one and says so.
- The same lines are written into the audit log's `approval` event (field `material`), so the log records what the human saw when deciding (`tests/test_controls.py`).
- The screen appears in `auto` and `deny` modes too, so evaluation traces show it.

**Still weak:** the "rule" line shows that the recommendation rule is still the template's. Replacing it with our own rule is planned.

**How a rejection is recorded.** The audit log gets an `approval` event with `outcome: "rejected"`. The action does not run, and the task stops with `Stopped after N tool call(s): ... was rejected` (`artifacts/checkpoint/t2_prescriptive_one_rejected.txt`). Rejections count as stops in the evaluation; gold case `r02` checks this. Each approval is asked separately and is never batched: two HIGH records gave two prompts in `t1`.

## Automating a gate later

**Today: nothing is automated.** The evidence is 4 approval decisions (3 approved, 1 rejected, `artifacts/checkpoint/audit_summary.json`), far too few.

| Candidate | Could become | Evidence that would justify it |
|---|---|---|
| `schedule_followup_call` for HIGH band at probability ≥ 0.9 | Logged, no approval | All three: at least 200 approval decisions at that band with a rejection rate under 2%; no rejected call later linked to harm; on `neutral_eval.csv`, the share actually readmitted in that band within 5 points of the predicted probability (calibration check, a tool still to build). |
| `request_home_visit` | Stays gated | Never automated: it commits staff outside the hospital, and the volume is low enough for a person. |
| `flag_chart_for_pharmacist` | Already logged. **Could move up to approval** if flags are found to drive pharmacist workload. | Pharmacist feedback that flags are mostly noise. |

**Where our gate is theater today.** `flag_chart_for_pharmacist` has never been called (0 of 21 allowed calls). The template rule recommends it only for MEDIUM-band records, and the scripted planner acts only on HIGH ones. A write tool that is never exercised is untested, not safe. We will add a gold question that reaches it, or remove it from the allow list.
