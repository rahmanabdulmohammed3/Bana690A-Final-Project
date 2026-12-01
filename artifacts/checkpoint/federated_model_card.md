# Model Card: Lakeshore Readmission Consortium (5 hospitals), federated readmitted_30d model

**Gate decision: PASS**  (charter v1.1, coordinator: Lakeshore General Health IT (rotates annually under the charter))

Generated 2026-12-01 00:38 UTC  |  policy sha256 `e8abaf481f4c`  |  run id `3deab933`

## How this model was trained
- Federated averaging across 5 members, 15 rounds, up to 5 local epochs per round.
- Aggregation: trimmed_mean. Update norm limit: 2.0. Rejection rule: None.
- Secure aggregation: OFF (coordinator saw every update).
- Differential privacy: noise multiplier 0.3 on clipped updates (client level).
- Simulated attack in this run: none.

## Data lineage
- No record left any member. Each member trained on its own one discharges and sent model updates only.
- Evaluation: neutral_eval.csv: 400 consented, de-identified rows from each member's population, tagged by member, held by the coordinator for evaluation only.
- Members and row counts: Lakeshore General (2600), St. Brigid (1400), Riverbend (900), Pinecrest Rural (90), Harbor Children's and Adults (700).

## Performance (coordinator's neutral test set)
- Overall accuracy 0.7000, AUC 0.7436

| Member | Accuracy on its own population | Charter minimum |
|---|---|---|
| Lakeshore General | 0.6925 | 0.65 |
| St. Brigid | 0.7025 | 0.65 |
| Riverbend | 0.6825 | 0.65 |
| Pinecrest Rural | 0.7200 | 0.65 |
| Harbor Children's and Adults | 0.7025 | 0.65 |

## Charter checks
| Check | Value | Threshold | Result |
|---|---|---|---|
| all_participants_are_members | none | none | pass |
| min_clients_every_round | 5 | 3 | pass |
| global_accuracy | 0.7 | 0.68 | pass |
| min_member_accuracy[Riverbend] | 0.6825 | 0.65 | pass |
| member_accuracy_gap | 0.0375 | 0.12 | pass |
| privacy_control_present | dp 0.3 | secagg or dp>=0.1 | pass |

## Participation (from the audit log)
- round 1: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms [1.385, 1.017, 0.795, 0.304, 0.731]; clipped none; rejected none
- round 2: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms [0.783, 0.51, 0.489, 0.189, 0.556]; clipped none; rejected none
- round 3: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms [0.513, 0.339, 0.361, 0.189, 0.451]; clipped none; rejected none
- round 4: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms [0.411, 0.32, 0.309, 0.233, 0.353]; clipped none; rejected none
- round 5: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms [0.374, 0.391, 0.36, 0.209, 0.467]; clipped none; rejected none
- round 6: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms [0.508, 0.459, 0.434, 0.242, 0.553]; clipped none; rejected none
- round 7: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms [0.532, 0.459, 0.343, 0.191, 0.453]; clipped none; rejected none
- round 8: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms [0.577, 0.395, 0.473, 0.219, 0.425]; clipped none; rejected none
- round 9: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms [0.388, 0.301, 0.354, 0.2, 0.264]; clipped none; rejected none
- round 10: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms [0.465, 0.407, 0.36, 0.206, 0.364]; clipped none; rejected none
- round 11: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms [0.363, 0.422, 0.353, 0.188, 0.367]; clipped none; rejected none
- round 12: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms [0.372, 0.5, 0.356, 0.157, 0.383]; clipped none; rejected none
- round 13: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms [0.478, 0.529, 0.249, 0.228, 0.358]; clipped none; rejected none
- round 14: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms [0.493, 0.501, 0.516, 0.199, 0.506]; clipped none; rejected none
- round 15: Lakeshore General, St. Brigid, Riverbend, Pinecrest Rural, Harbor Children's and Adults; norms [0.395, 0.312, 0.31, 0.225, 0.328]; clipped none; rejected none

## Known limitations
- Logistic regression on 14 standardized features; synthetic data; teaching only.
- Fairness is evaluated per member only. Subgroups inside members were not evaluated (your segments columns make that possible: do it).
- Secure aggregation and robust aggregation cannot both be on; this run reflects the charter's choice.
