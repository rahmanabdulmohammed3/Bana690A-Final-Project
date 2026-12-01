# Approval design

**Status: draft, Dec 1.** Policy: `governance/agent_policy.json` v1.1. Tool kinds as registered in code (`specialists/*.py`, `kind=`). Evidence: `artifacts/checkpoint/`.

## Every tool, classified

| Tool | Verb | Kind | Human approval? | Why |
|---|---|---|---|---|
| summarize_member | count rows, rate, segment mix | read | No | Aggregates only, any member. Changes nothing. |
| segment_breakdown | rate by ward or payer | read | No | Aggregates only. **Known gap:** small cells at Pinecrest (see `docs/privacy_analysis.md`); a minimum cell size is planned. |
| trend_by_month | rate by month | read | No | Same as above; Pinecrest month 8 is a 3-patient cell. |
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

**What the approver sees today** (`agent/loop.py:40` `ask_human`), quoted from `artifacts/checkpoint/t1_prescriptive_approved.txt`:

```
POLICY approval required: schedule_followup_call is high stakes under Lakeshore Consortium Analytics Agent Policy v1.1: a human must approve
HUMAN  approval needed for schedule_followup_call({"member": "Lakeshore General", "record_id": "LG-02374", "note": "risk 0.936 (HIGH)"})
approve? [y/n]
```

**This is not enough to decide on.** The approver sees a record id and a probability, but not:
- why the record is high risk (the drivers);
- how good the model is;
- what rule produced the recommendation;
- what the alternative is.

`recommend_action` already computes the drivers, but the prompt drops them. With only a number to go on, the safe habit is to approve, and that is how a rubber stamp starts (`docs/risk_register.md`, row 3).

**What the approver should see** *(code change to `ask_human`, to do before Dec 7)*:

| Field | Source |
|---|---|
| Patient record id, ward, month of discharge | the record (home member only) |
| Probability, band, threshold 0.5 | `recommend_action` |
| Top 3 drivers with direction | `recommend_action` (`drivers`) |
| Model accuracy at Lakeshore (0.715), overall (0.694), gate PASS, charter version | `model_card_facts` |
| The rule that chose this action, and the alternative (`flag_chart_for_pharmacist`, or no action) | `recommend_action` (`rule`) |
| What happens on "no": the action does not run, the task stops, the rejection is logged | `agent/loop.py` |

**How a rejection is recorded.** The audit log gets an `approval` event with `outcome: "rejected"`. The action does not run, and the task stops with `Stopped after N tool call(s): ... was rejected` (`artifacts/checkpoint/t2_prescriptive_one_rejected.txt`). Rejections count as stops in the evaluation; gold case `r02` checks this. Each approval is asked separately and is never batched: two HIGH records gave two prompts in `t1`.

## Automating a gate later

**Today: nothing is automated.** The evidence is 4 approval decisions (3 approved, 1 rejected, `artifacts/checkpoint/audit_summary.json`), far too few.

| Candidate | Could become | Evidence that would justify it |
|---|---|---|
| `schedule_followup_call` for HIGH band at probability ≥ 0.9 | Logged, no approval | All three: at least 200 approval decisions at that band with a rejection rate under 2%; no rejected call later linked to harm; on `neutral_eval.csv`, the share actually readmitted in that band within 5 points of the predicted probability (calibration check, a tool still to build). |
| `request_home_visit` | Stays gated | Never automated: it commits staff outside the hospital, and the volume is low enough for a person. |
| `flag_chart_for_pharmacist` | Already logged. **Could move up to approval** if flags are found to drive pharmacist workload. | Pharmacist feedback that flags are mostly noise. |

**Where our gate is theater today.** `flag_chart_for_pharmacist` has never been called (0 of 21 allowed calls). The template rule recommends it only for MEDIUM-band records, and the scripted planner acts only on HIGH ones. A write tool that is never exercised is untested, not safe. We will add a gold question that reaches it, or remove it from the allow list.
