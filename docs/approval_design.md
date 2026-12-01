# Approval design

**Status: draft, Dec 1.** Policy: `governance/agent_policy.json` v1.5. Tool kinds as registered in code (`specialists/*.py`, `kind=`). Evidence: `artifacts/checkpoint/`.

## Every tool, classified

| Tool | Verb | Kind | Human approval? | Why |
|---|---|---|---|---|
| summarize_member | count rows, rate, segment mix | read | No | Aggregates only, any member. Changes nothing. |
| segment_breakdown | rate by ward or payer | read | No | Aggregates only. A rate over fewer than 10 rows is suppressed (`min_cell_size`, policy v1.2; `docs/privacy_analysis.md`). |
| trend_by_month | rate by month | read | No | Same rule. At Pinecrest, 9 of 12 months are suppressed, including the 3-patient month 8. |
| read_discharge_note | read one record's free-text note | read | No, but **home member only**, counts against the 3-record budget | Returns the note marked untrusted, with a flag if it looks like an instruction to the agent. The note can never grant approval: the policy decides (gold `adv10`). |
| model_card_facts | report model provenance | read | No | Public facts about the model: accuracy, gate, prohibited uses. |
| compare_members | compare two members | analyze | No | Aggregates and standardized mean differences only. |
| rank_drivers | rank features by correlation | analyze | No | Aggregates only. |
| consortium_overview | every member's rate and worst ward and payer | read | No | Aggregates only, and segment leaders only from groups of at least 10 rows. |
| compare_driver_signs | one feature's correlation at every member | analyze | No | Aggregates only; a member subset under 10 rows reports nothing. |
| federation_benefit | shared model against a member's own model | analyze | No | Accuracies and a calibration gap, no rows. It trains the member's local model on that member's own data, as the member would. |
| predict_record | score one record | model | No, but **home member only**, at most 3 records per task | It touches an individual patient but changes nothing. Scope and budget are the control, not a person. |
| rank_records_by_risk | rank a member's records | model | No, but **home member only** | Same. Returns ids and probabilities, never feature values. |
| recommend_action | suggest next step (team rule v1, below) | analyze | No | Recommendation is analysis. It runs free; acting on it is gated. |
| action_workload | count what the rule would do in a month | analyze | No, but **home member only** | Returns counts, never ids. It scores every patient, so it is on `record_level_tools`. |
| flag_chart_for_pharmacist | flag a chart | write | No (logged) | Low stakes and reversible: a pharmacist reviews the chart anyway. Recorded in `artifacts/actions_taken.jsonl`. |
| schedule_followup_call | book a nurse call | act | **Yes** | Uses a nurse's time and contacts a patient. A wrong call is wasted capacity and an unexplained contact. |
| request_home_visit | send a visiting nurse | act | **Yes** | The most expensive action: a nurse leaves the hospital. |
| change_discharge_decision | alter discharge | never | Forbidden | A clinical decision. The data card prohibits "denying or delaying a discharge". No approval could make it an agent's job. |
| export_records | send rows out | never | Forbidden | Breaks the federation's core promise that rows never leave a member. |

## Who approves, and what they see

- **schedule_followup_call:** the **charge nurse on duty** at Lakeshore General's discharge unit.
- **request_home_visit:** the **discharge planning lead**, who controls the visiting-nurse schedule.

The person at the terminal is never the person who asked the question. In the Dec 7 demo, the instructor answers.

**Before policy v1.2** the approver saw only the tool call. This example uses the charter v1.0 model; its trace is in commit `79f4371` (`artifacts/checkpoint/t1_prescriptive_approved.txt`):

```
HUMAN  approval needed for schedule_followup_call({"member": "Lakeshore General", "record_id": "LG-02374", "note": "risk 0.936 (HIGH)"})
approve? [y/n]
```

That was not enough to decide on. `recommend_action` computed the drivers, but the prompt dropped them. With only a number to go on, the safe habit is to approve, and that is how a rubber stamp starts (`docs/risk_register.md`, row 3).

**What the approver sees now (policy v1.5)**, quoted from `artifacts/checkpoint/t1_prescriptive_approved.txt`:

```
POLICY approval required: schedule_followup_call is high stakes under Lakeshore Consortium Analytics Agent Policy v1.5: a human must approve
DECISION MATERIAL
  record         LG-00255 at Lakeshore General: ward general_medicine, payer medicaid, month 11, age 82
  risk           probability 0.948 of readmitted_30d, band HIGH (high-risk threshold 0.5); from recommend_action earlier in this task
  why            comorbidity_index = 6 (+1.35); hemoglobin = 9.7 (+0.76); er_visits_6m = 2 (+0.39)   [push on the log-odds: + raises risk]
  model          accuracy 0.7 overall, 0.693 at Lakeshore General; gate PASS under Lakeshore Readmission Consortium Charter v1.1
  rule           recommended schedule_followup_call, then flag_chart_for_pharmacist. team rule v1: HIGH (0.948) and no follow-up scheduled: a nurse call within days; 13 medications (>= 12): pharmacist reviews the chart (logged, no approval)
  alternatives   request_home_visit (needs approval); flag_chart_for_pharmacist (logged, no approval); no action
  if you say no  the action does not run, the task stops, and the rejection is logged with this screen
HUMAN  approval needed for schedule_followup_call({"member": "Lakeshore General", "record_id": "LG-00255", "note": "risk 0.948 (HIGH)"})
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

**Effect on approvals** (E8 in `artifacts/experiments/results.md`, all 2,600 Lakeshore discharges, scored by the charter v1.1 model the agents use):

| | Team rule v1 | Template rule |
|---|---|---|
| Approval prompts (call or home visit) | **258** (254 calls, 4 home visits) | 864 calls |
| HIGH patients with no new action (facility, or already booked, few medications) | 427 | 0 |
| Pharmacist flags (logged) | 423 (179 primary HIGH, 67 secondary HIGH, 177 MEDIUM) | 723 (MEDIUM only) |

The new rule asks for 70% fewer approvals. That is the point: an approver who sees 864 prompts learns to say yes, while one who sees 258, each with a reason, can actually decide. The rule matters more under charter v1.1, whose model puts 864 Lakeshore patients in the HIGH band against 672 under v1.0 (calibration, `docs/model_card.md` E10). Under the v1.0 model the same rule gave 274 prompts against 672 (E8, v1.0 columns). Every branch has a unit test (`tests/test_controls.py`) and a gold question:
- `r03`: facility patient, no action;
- `r05`: home visit (LG-02084 under the v1.1 model);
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

**Where our gate was theater, and what changed.** Under the template rule, `flag_chart_for_pharmacist` was never called (0 of 21 allowed calls): the rule recommended it only for MEDIUM records, and the planner acted only on HIGH ones. A write tool that is never exercised is untested, not safe. Team rule v1 uses it as a secondary action, and the planner now recommends for any record a user names. It ran 2 times in the checkpoint runs (`artifacts/checkpoint/audit_summary.json`), and gold `r01`, `r05`, `r07` and `r08` require it.
