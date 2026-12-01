# Agent card: Lakeshore consortium analytics agent team

Policy: Lakeshore Consortium Analytics Agent Policy v1.5. Owner: BANA 690A team: Abdul Rahman Mohammed, Sharon Das, Myong Pak. Approved by: Team governance and CI owner (TEAM TO NAME before Dec 7).

## Purpose and limits
Answer descriptive, diagnostic, predictive and prescriptive questions about 30-day readmission across the consortium, and arrange follow-up resources for high-risk discharges at the home member. Decision support only.
Allowed uses of the model: follow-up prioritization, discharge planning resources. Prohibited: coverage decisions, pricing, denying or delaying a discharge, any use by a payer.

## What the agent can do (tools on the allow list)
- summarize_member
- segment_breakdown
- trend_by_month
- compare_members
- rank_drivers
- model_card_facts
- predict_record
- rank_records_by_risk
- recommend_action
- flag_chart_for_pharmacist
- schedule_followup_call  (human approval required)
- request_home_visit  (human approval required)
- consortium_overview
- compare_driver_signs
- federation_benefit
- action_workload
- read_discharge_note

## What it may never do
- change_discharge_decision
- export_records
- compute aggregates for members outside ['Lakeshore General', 'St. Brigid', 'Riverbend', 'Pinecrest Rural', "Harbor Children's and Adults"]
- score or act on individual records outside ['Lakeshore General']
- more than 12 tool calls or 3 record(s) per task

## The model it relies on
Lakeshore Readmission Consortium (5 hospitals): readmitted_30d model, federated (FedAvg across 5 members). Neutral test accuracy 0.7 (policy floor 0.68). Per member: {'Lakeshore General': 0.693, 'St. Brigid': 0.703, 'Riverbend': 0.682, 'Pinecrest Rural': 0.72, "Harbor Children's and Adults": 0.703}. Trained under: Lakeshore Readmission Consortium Charter v1.1; gate PASS. High-risk threshold 0.5.

## Evidence from the audit log so far
Tasks run: 7. Tool calls allowed: 25 {'model_card_facts': 3, 'rank_records_by_risk': 2, 'recommend_action': 4, 'schedule_followup_call': 3, 'flag_chart_for_pharmacist': 2, 'compare_members': 2, 'rank_drivers': 2, 'compare_driver_signs': 1, 'federation_benefit': 1, 'summarize_member': 4, 'segment_breakdown': 1}. Refusals: 2. Approvals: {'approved': 3, 'rejected': 1}. Planners used: {'scripted': 7}.

## Open questions for the committee (answer these in docs/agent_card.md)
- Who reviews this log, how often, and what would make them pull the agent?
- Which approval could be automated later, and what evidence would justify that?
