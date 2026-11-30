# Model Card: Lakeshore Readmission Consortium (5 hospitals), federated readmitted_30d model

**Gate decision: PASS**  (charter v1.0, coordinator: Lakeshore General Health IT (rotates annually under the charter))

Generated 2026-11-30 23:56 UTC  |  policy sha256 `bc708750cad0`  |  run id `528c7d1d`

## How this model was trained
- Federated averaging across 5 members, 15 rounds, up to 5 local epochs per round.
- Aggregation: mean. Update norm limit: 2.0. Rejection rule: None.
- Secure aggregation: ON (coordinator saw only masked sums).
- Differential privacy: noise multiplier 0.3 on clipped updates (client level).
- Simulated attack in this run: none.

## Data lineage
- No record left any member. Each member trained on its own one discharges and sent model updates only.
- Evaluation: neutral_eval.csv: 400 consented, de-identified rows from each member's population, tagged by member, held by the coordinator for evaluation only.
- Members and row counts: Lakeshore General (2600), St. Brigid (1400), Riverbend (900), Pinecrest Rural (90), Harbor Children's and Adults (700).

## Performance (coordinator's neutral test set)
- Overall accuracy 0.6940, AUC 0.7385

| Member | Accuracy on its own population | Charter minimum |
|---|---|---|
| Lakeshore General | 0.7150 | 0.62 |
| St. Brigid | 0.6850 | 0.62 |
| Riverbend | 0.6825 | 0.62 |
| Pinecrest Rural | 0.6925 | 0.62 |
| Harbor Children's and Adults | 0.6950 | 0.62 |

## Charter checks
| Check | Value | Threshold | Result |
|---|---|---|---|
| all_participants_are_members | none | none | pass |
| min_clients_every_round | 5 | 3 | pass |
| global_accuracy | 0.694 | 0.68 | pass |
| min_member_accuracy[Riverbend] | 0.6825 | 0.62 | pass |
| member_accuracy_gap | 0.0325 | 0.12 | pass |
| privacy_control_present | secagg on | secagg or dp>=0.1 | pass |

## Participation (from the audit log)
- round 1: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms hidden (secure aggregation); clipped none; rejected none
- round 2: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms hidden (secure aggregation); clipped none; rejected none
- round 3: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms hidden (secure aggregation); clipped none; rejected none
- round 4: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms hidden (secure aggregation); clipped none; rejected none
- round 5: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms hidden (secure aggregation); clipped none; rejected none
- round 6: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms hidden (secure aggregation); clipped none; rejected none
- round 7: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms hidden (secure aggregation); clipped none; rejected none
- round 8: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms hidden (secure aggregation); clipped none; rejected none
- round 9: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms hidden (secure aggregation); clipped none; rejected none
- round 10: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms hidden (secure aggregation); clipped none; rejected none
- round 11: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms hidden (secure aggregation); clipped none; rejected none
- round 12: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms hidden (secure aggregation); clipped none; rejected none
- round 13: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms hidden (secure aggregation); clipped none; rejected none
- round 14: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms hidden (secure aggregation); clipped none; rejected none
- round 15: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms hidden (secure aggregation); clipped none; rejected none

## Known limitations
- Logistic regression on 14 standardized features; synthetic data; teaching only.
- Fairness is evaluated per member only. Subgroups inside members were not evaluated (your segments columns make that possible: do it).
- Secure aggregation and robust aggregation cannot both be on; this run reflects the charter's choice.
