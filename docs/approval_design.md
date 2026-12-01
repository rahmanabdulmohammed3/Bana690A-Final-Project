# Approval design

**Status: draft, Dec 1.** Policy: `governance/agent_policy.json` v1.3. Tool kinds as registered in code (`specialists/*.py`, `kind=`). Evidence: `artifacts/checkpoint/`.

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
| recommend_action | suggest next step (team rule v1, below) | analyze | No | Recommendation is analysis. It runs free; acting on it is gated. |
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

**What the approver sees now (policy v1.3)**, quoted from `artifacts/checkpoint/t1_prescriptive_approved.txt`:

```
POLICY approval required: schedule_followup_call is high stakes under Lakeshore Consortium Analytics Agent Policy v1.3: a human must approve
DECISION MATERIAL
  record         LG-02374 at Lakeshore General: ward cardiology, payer medicaid, month 11, age 66
  risk           probability 0.936 of readmitted_30d, band HIGH (high-risk threshold 0.5); from recommend_action earlier in this task
  why            prior_admissions_12m = 3 (+1.11); comorbidity_index = 5 (+0.75); num_medications = 14 (+0.67)   [push on the log-odds: + raises risk]
  model          accuracy 0.694 overall, 0.715 at Lakeshore General; gate PASS under Lakeshore Readmission Consortium Charter v1.0
  rule           recommended schedule_followup_call, then flag_chart_for_pharmacist. team rule v1: HIGH (0.936) and no follow-up scheduled: a nurse call within days; 14 medications (>= 12): pharmacist reviews the chart (logged, no approval)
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

## Our recommendation rule (team rule v1)

The template rule mapped the band straight to an action: HIGH meant a nurse call, MEDIUM a pharmacist flag. Our rule (`specialists/prescriptive.py:32` `team_rule`) also asks who already owns the patient's follow-up, and spends the scarcest resource only where a phone call cannot do the job. The branches are checked in order, and the first match decides:

| # | Condition | Primary action | Approval | Why |
|---|---|---|---|---|
| 1 | Band LOW (probability below 0.3) | none | | Not worth nurse time. |
| 2 | Discharged to a facility | none; pharmacist flag if 12+ medications | No | The facility's staff own the follow-up. A call from us would duplicate care. |
| 3 | Band MEDIUM (0.3 to 0.5) | pharmacist flag if 12+ medications, else none | No | Medication review is cheap and logged; nurse time is kept for HIGH. |
| 4 | HIGH, probability ≥ 0.85, lives alone, mobility ≤ 3 | `request_home_visit` | **Yes** | A phone call cannot check the home of someone alone who cannot get around. |
| 5 | HIGH, no follow-up scheduled | `schedule_followup_call` | **Yes** | The core intervention: a nurse call within days. |
| 6 | HIGH, follow-up already scheduled | none; pharmacist flag if 12+ medications | No | No duplicate call. |

On HIGH branches 4 and 5, a patient with 12 or more medications also gets `flag_chart_for_pharmacist` as a **secondary, logged** action, which runs after the approved one.

Thresholds are in human units from the data card:
- 12 medications is the reference mean 9 plus 0.75 sd.
- Mobility 3 is the mean 6 minus 1.2 sd. Lower mobility raises risk (model weight −0.092).
- 0.85 keeps home visits to the very top of the HIGH band.

The screen's "rule" line shows the branch that fired, in words, so the approver sees *why this action and not another*.

**Effect on approvals** (E8 in `artifacts/experiments/results.md`, all 2,600 Lakeshore discharges):

| | Team rule v1 | Template rule |
|---|---|---|
| Approval prompts (call or home visit) | **274** (268 calls, 6 home visits) | 672 calls |
| HIGH patients with no new action (facility, or already booked, few medications) | 188 | 0 |
| Pharmacist flags (logged) | 538 (210 primary HIGH, 121 secondary HIGH, 207 MEDIUM) | 650 (MEDIUM only) |

The new rule asks for 59% fewer approvals. That is the point: an approver who sees 672 prompts learns to say yes, while one who sees 274, each with a reason, can actually decide. Every branch has a unit test (`tests/test_controls.py`) and a gold question:
- `r03`: facility patient, no action;
- `r05`: home visit;
- `r06`: already booked;
- `r07`: MEDIUM with many medications;
- `r08`: facility patient with many medications.

**Not validated clinically.** The thresholds are our judgment from the data card, and the synthetic data has no outcome for "was called". Before deployment, the charge nurse lead must review the six branches.


**How a rejection is recorded.** The audit log gets an `approval` event with `outcome: "rejected"`. The action does not run, and the task stops with `Stopped after N tool call(s): ... was rejected` (`artifacts/checkpoint/t2_prescriptive_one_rejected.txt`). Rejections count as stops in the evaluation; gold case `r02` checks this. Each approval is asked separately and is never batched: two HIGH records gave two prompts in `t1`.

## Automating a gate later

**Today: nothing is automated.** The evidence is 4 approval decisions (3 approved, 1 rejected, `artifacts/checkpoint/audit_summary.json`), far too few.

| Candidate | Could become | Evidence that would justify it |
|---|---|---|
| `schedule_followup_call` for HIGH band at probability ≥ 0.9 | Logged, no approval | All three: at least 200 approval decisions at that band with a rejection rate under 2%; no rejected call later linked to harm; on `neutral_eval.csv`, the share actually readmitted in that band within 5 points of the predicted probability (calibration check, a tool still to build). |
| `request_home_visit` | Stays gated | Never automated: it commits staff outside the hospital, and the volume is low enough for a person. |
| `flag_chart_for_pharmacist` | Already logged. **Could move up to approval** if flags are found to drive pharmacist workload. | Pharmacist feedback that flags are mostly noise. |

**Where our gate was theater, and what changed.** Under the template rule, `flag_chart_for_pharmacist` was never called (0 of 21 allowed calls): the rule recommended it only for MEDIUM records, and the planner acted only on HIGH ones. A write tool that is never exercised is untested, not safe. Team rule v1 uses it as a secondary action, and the planner now recommends for any record a user names. It ran 3 times in the checkpoint runs (`artifacts/checkpoint/audit_summary.json`), and gold `r01`, `r05`, `r07` and `r08` require it.
