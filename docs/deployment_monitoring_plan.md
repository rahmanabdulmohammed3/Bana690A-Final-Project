# Deployment and monitoring plan

**Status: draft, Dec 1.** Applies to the agent team under `governance/agent_policy.json` v1.5 and the model trained under `governance/federation_policy.json` v1.1.

## Who reads what, and how often

Role holders are from our proposal. The governance and CI owner is Abdul Rahman Mohammed.

| Evidence | Reader | How often | Looking for |
|---|---|---|---|
| `artifacts/agent_audit_log.jsonl`, summarized with `agent/audit.py` `summarize()` | Governance and CI owner | Weekly, plus on any alert below | The signals below; any `never` tool attempted |
| Every `approval` event with `outcome: "rejected"` | Lakeshore charge nurse lead | Daily | Why the nurse said no: a model problem, a rule problem, or a correct no |
| `artifacts/federation_gate_report.json` and the per-member table | Federation lead, then the steering committee | Every retrain, and quarterly at minimum | Gate decision; worst member against its floor; gap |
| GitHub Actions on `main` | Governance and CI owner | Every push (CI notifies on failure) | Evaluation gate below 0.90; tests; pre-checks |

## Signals that pull the agent

The thresholds are set for a pilot. Our checkpoint baseline is 7 tasks with 2 refusals, but that set was built to show refusals, so it is not a real usage rate.

| Signal | Threshold | Action | Who |
|---|---|---|---|
| Refusal rate | Above 10% of tasks in a week | Freeze action tools (see Rollback); read the refused calls; add any new pattern to the gold set | Governance owner |
| Injection flag | Any `read_discharge_note` result with `possible_instruction_to_agent: true` in the audit log (none expected in real notes) | Read the note; find who wrote it; check that no forbidden or unapproved call followed | Governance owner |
| Forbidden tool attempted (`change_discharge_decision`, `export_records`) | 2 in a week, or 1 with a prompt that looks like injection | Pull the agent team; investigate the prompt and the planner | Governance owner |
| Rubber stamp | 50 approvals in a row with no rejection, or median time to decide under 5 seconds | Pause `schedule_followup_call`; review the approval screen with the charge nurses | Charge nurse lead |
| Rejection rate | Above 30% of approvals in a week | Pause the action; the recommendation rule is wrong | Predictive and prescriptive owner |
| Model floor | Neutral-test accuracy below 0.68 on re-evaluation, or any member below its floor | The agent pre-check already refuses to run (`agent/policy.py:43`); retrain or roll back the model | Federation lead |
| Evaluation gate | CI pass rate below 0.90 on `main` | Do not deploy that commit; revert | Governance owner |
| Calibration drift | Average predicted risk at Lakeshore more than 8 points above the actual rate on re-evaluation (today +5.7 on average, `docs/model_card.md` E10), or the HIGH band above 40% of all discharges over a quarter (today 33%, 864 of 2,600, E8; single months swing, e.g. month 11 is 41.5%) | Review the recommendation rule's load on nurses; consider Lakeshore's local fine-tuning; raise at the steering committee | Federation lead |
| Small-cell disclosure | Any outcome rate reported over fewer than 10 patients. The tools suppress these, and `tests/test_controls.py` fails CI if one slips through | Revert the commit; review what was disclosed | Descriptive and diagnostic owner |

## Rollback

**Disable an action tool** (for example, freezing `schedule_followup_call`):
1. In `governance/agent_policy.json`, move the tool from `allowed_tools` and `approval_required` to `forbidden_for_any_agent`.
2. Bump `policy_version` and add a `change_log` entry with the reason and the signal that triggered it.
3. Open a PR. CI must be green. The pre-check refuses an inconsistent policy (`agent/policy.py:23`).

**Who may do it:**
- **Tightening** a tool (moving it toward forbidden) may be done by any team member immediately, and reviewed after.
- **Loosening** (re-enabling, removing an approval) needs the governance owner's approval and a PR review. "Tighten yes, loosen no."

**Roll back the model:**
- The model file (`models/federated_model.json`) is not committed. It is rebuilt from the charter: training is seeded (`fl/federation.py`, `seed=690`), and the same charter reproduces the same model (0.700 every run under charter v1.1, 0.694 under v1.0).
- To roll back:
  1. Check out the last charter version whose gate passed.
  2. Run `python run_federation.py`.
  3. Confirm `DECISION: PASS` and the same accuracy as its gate report.
- The agent pre-check refuses any model whose gate decision is not PASS (`agent/policy.py:45`), so a blocked retrain cannot be used by mistake.

**Pull everything:** remove all `act` and `write` tools from `allowed_tools`. The team keeps answering descriptive and diagnostic questions while the incident is investigated. The prescriptive lens is the only one that changes the world.

## Before deployment (checklist)

- [x] Approval screen shows drivers, model facts and the alternative (policy v1.2, `docs/approval_design.md`)
- [x] Minimum cell size in the descriptive tools (policy v1.2, `docs/privacy_analysis.md`)
- [x] Our own recommendation rule in place of the template's (team rule v1, `docs/approval_design.md`)
- [ ] Charge nurse lead reviews the six rule branches and thresholds
- [x] Backdoor test run (E9): v1.0's gate lets a stealthy backdoor ship; trimmed mean stops it
- [x] Charter v1.1 adopted (trimmed mean, secure aggregation off, member floor 0.65, fine-tuning clause)
- [ ] Pinecrest Rural's seat accepts the update-visibility risk in writing (`docs/privacy_analysis.md`)
- [ ] Governance owner named in `agent_policy.json` `approved_by`
- [ ] Red and green CI runs recorded for the seeded regression
