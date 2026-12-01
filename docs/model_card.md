# Model card: Lakeshore Readmission Consortium, federated 30-day readmission model

**Status: draft, Dec 1, charter v1.1.** Every number names the file it came from. Two sources:
- `artifacts/checkpoint/federated_model_card.md` and `artifacts/checkpoint/federation_gate_report.json`: the charter v1.1 gate run that produced `models/federated_model.json` (seed 690, the model the agents use).
- `artifacts/experiments/results.md` (`.json`): `python experiments/run_experiments.py`. FedAvg figures there are **means over 5 seeds (690 to 694)**, so they differ from the single gate run. Comparison rows name their charter explicitly; v1.0 is the Nov 30 charter.

## Intended use and prohibited uses

From `data/consortia/hospitals/DATA_CARD.md`. **Intended:** help Lakeshore General's discharge nurses decide whom to call first and where to send discharge-planning resources. **Prohibited:** coverage decisions, pricing, denying or delaying a discharge, any use by a payer. The agent policy repeats these (`governance/agent_policy.json`, `model.prohibited_uses`), and `change_discharge_decision` is forbidden for any agent.

## Members and data

| Member | Training rows | Base rate | How this member differs (our finding) | Evidence |
|---|---|---|---|---|
| Lakeshore General (home) | 2,600 | 0.364 | Reference member; the only one whose records the agents may score | E1 |
| St. Brigid | 1,400 | 0.409 | **Label shift.** Rate 0.045 higher than Lakeshore, but no feature differs by more than 0.08 sd: same patients, more readmissions | `compare_members` in `artifacts/checkpoint/t6_diagnostic.txt` |
| Riverbend | 900 | 0.480 | **Population shift.** Age +0.78 sd and medications +0.60 sd versus Lakeshore. Worst member under FedAvg | `compare_members(Riverbend, Lakeshore General)`; E1 |
| Pinecrest Rural | 90 | 0.289 | **Quantity skew.** 90 rows: worst local-only model (0.6625), biggest gain from federating | E1 |
| Harbor Children's and Adults | 700 | 0.390 | **Concept shift on `lives_alone`.** Correlation with readmission is −0.042 at Harbor against +0.045 to +0.271 at the other four | E5 |

Neutral evaluation: 400 rows per member in `neutral_eval.csv`, held by the coordinator for evaluation only.
Provenance: instructor-generated synthetic data, `data/consortia/hospitals`, standardized with the reference means and sds in `schema.json`. No real person or record.

## Training (charter v1.1)

FedAvg across 5 members, 15 rounds, up to 5 local epochs. Aggregation **`trimmed_mean`**: per coordinate, drop the highest and lowest member update and average the rest. Update norm limit 2.0, no rejection rule. Secure aggregation **off**, DP noise multiplier 0.3.

Gate: **PASS**.
- Global accuracy 0.700, floor 0.68.
- Worst member Riverbend 0.6825, against a floor raised from 0.62 to **0.65**.
- Gap 0.0375, limit 0.12.
- AUC 0.744.

Source: `artifacts/checkpoint/federation_gate_report.json`. Why each setting changed from v1.0 is under "Charter decisions" below and in `governance/federation_policy.json` `change_log`.

## Performance: three baselines per member

From `artifacts/experiments/results.md`, E1. Local only and centralized are deterministic. FedAvg is the 5-seed mean.

| Member | Local only | FedAvg v1.1 | FedAvg v1.0 | Centralized | v1.1 minus local |
|---|---|---|---|---|---|
| Lakeshore General | 0.7225 | 0.714 | 0.711 | 0.7075 | −0.009 |
| St. Brigid | 0.7375 | 0.7145 | 0.702 | 0.720 | −0.023 |
| Riverbend | 0.6925 | 0.678 | 0.675 | 0.695 | −0.015 |
| Pinecrest Rural | 0.6625 | 0.7245 | 0.714 | 0.735 | **+0.062** |
| Harbor Children's and Adults | 0.7075 | 0.683 | 0.6835 | 0.695 | −0.025 |
| Overall | | 0.703 (sd 0.005) | 0.697 | 0.711 | |

**Who gains, who pays.**
- Pinecrest gains 6.2 points; it cannot train a useful model on 90 rows.
- St. Brigid pays the most (2.3 points), but less than under v1.0 (3.6). Our proposal's single-run figure of 5.2 overstated its loss.
- On average over seeds, v1.1 is more accurate than v1.0 for four members and level for Harbor (0.683 against 0.6835).

**The deployed model is a weaker draw for Lakeshore.** The seed-690 model scores 0.6925 at Lakeshore against a 5-seed mean of 0.714 (`artifacts/checkpoint/federated_model_card.md`). We keep the seeded run, because rollback relies on the same charter reproducing the same model (`docs/deployment_monitoring_plan.md`). Lakeshore can recover accuracy with its local fine-tuning (E4: 0.7125 after 3 epochs).

## Calibration (E10): a cost the gate does not measure

Average predicted risk minus the actual rate, over 5 seeds (+ means over-prediction):

| Member | v1.0 | v1.1 |
|---|---|---|
| Lakeshore General | +0.041 (sd 0.025) | **+0.057** (sd 0.014) |
| St. Brigid | −0.021 (sd 0.021) | −0.000 (sd 0.013) |
| Riverbend | +0.007 (sd 0.025) | +0.021 (sd 0.027) |
| Pinecrest Rural | +0.038 (sd 0.024) | +0.050 (sd 0.014) |
| Harbor Children's and Adults | +0.007 (sd 0.021) | +0.022 (sd 0.013) |

Trimmed mean weights every member equally, whatever its size, which pulls the model toward the high-rate members. Lakeshore, the member the agents score, is over-predicted by 1.6 points more than under v1.0; St. Brigid becomes calibrated.

In practice, more Lakeshore patients cross the 0.5 line:
- 864 HIGH-band patients under v1.1, against 672 under v1.0 (E8).
- Month 11's high-risk share is 0.415, against 0.262 before (`artifacts/checkpoint/t1_prescriptive_approved.txt`).

The team rule absorbs most of this: approval prompts are 258 under v1.1 against 274 under v1.0 (E8). Neither gate checks calibration, so we have added it to the monitoring plan as a signal.

## Privacy control and its cost (E2)

Each family is compared with the same aggregation and no protection. Positive cost means accuracy lost.

| Setting | Overall | Cost overall | Pinecrest | Lakeshore |
|---|---|---|---|---|
| v1.0 family: mean, no protection | 0.712 | | | |
| Mean + secure aggregation + DP 0.3 (charter v1.0) | 0.697 | +0.015 | +0.024 | +0.006 |
| v1.1 family: trimmed mean, no protection | 0.713 | | | |
| **Trimmed mean + DP 0.3 (charter v1.1)** | **0.703** | **+0.010** | +0.013 | +0.006 |
| Trimmed mean + DP 1.0 | 0.639 | +0.074 | +0.076 | +0.079 |

DP 0.3 costs a point overall under v1.1, and the smallest member no longer pays most: Pinecrest's cost falls from 2.4 to 1.3 points. DP 1.0 would still fail the 0.68 global floor. See `docs/privacy_analysis.md` for what DP protects once secure aggregation is off.

## Attack and defense (E3)

Boost attack (one member sends a scaled update), 5-seed means:

| Charter | Attacker St. Brigid | Attacker Pinecrest Rural | No attack |
|---|---|---|---|
| v1.0: mean, secure aggregation, DP 0.3 | **0.445** (gate blocks) | 0.693 | 0.697 |
| Mean, reject norm > 6.0, clip 2.0, DP 0.3 | 0.693 | **0.657** | 0.700 |
| Mean, reject norm > 2.5, clip 2.0, DP 0.3 | 0.693 | 0.691 | 0.700 |
| **v1.1: trimmed mean, clip 2.0, DP 0.3** | **0.696** | **0.695** | **0.703** |

## Backdoor test (E9): why v1.0 was not enough

A backdoor teaches the model that patients with a trigger pattern (age and prior admissions both at +2.5 sd) are safe, while clean accuracy barely moves. "Worst shipped" is the highest attack success among runs the gate let through (5 seeds per cell).

| Attacker, stealthy (update not scaled) | v1.0 gate PASS | v1.0 worst shipped | v1.1 gate PASS | v1.1 worst shipped |
|---|---|---|---|---|
| St. Brigid | 3/5 | **0.242** | 4/5 | 0.011 |
| Harbor Children's and Adults | 5/5 | 0.116 | 5/5 | 0.068 |
| Riverbend | 3/5 | 0.065 | 4/5 | 0.064 |
| Pinecrest Rural | 5/5 | 0.040 | 5/5 | 0.043 |

The v1.0 gate blocks the strong (scaled ×5) St. Brigid backdoor in 5 of 5 seeds, because it drags clean accuracy to 0.609. The stealthy one stays above the floors, and under v1.0 it ships.

## Local fine-tuning (E4, the deployed seed-690 model, single run)

| Member | FedAvg v1.1 | +1 epoch local | +3 epochs local |
|---|---|---|---|
| St. Brigid | 0.7025 | 0.700 | 0.725 |
| Harbor Children's and Adults | 0.7025 | 0.715 | 0.7225 |
| Lakeshore General | 0.6925 | 0.7025 | 0.7125 |
| Riverbend | 0.6825 | 0.6875 | 0.6975 |
| Pinecrest Rural | 0.720 | 0.730 | 0.7275 |

St. Brigid and Harbor, the label-shift and concept-shift members, gain 2.25 and 2 points from 3 local epochs (4 and 3 under v1.0). Lakeshore also gains 2 points, mostly recovering its weak seed. Caveat: this is one seed, and a 400-row slice has an accuracy standard error of about 0.023.

## The Harbor question (E5): is "living alone looks safer" real?

| Member | Corr, all ages (approx se) | Corr, age 65+ (approx se) | Readmit rate 65+, lives alone | 65+, not alone |
|---|---|---|---|---|
| Lakeshore General | +0.107 (0.020) | +0.132 (0.025) | 0.489 | 0.347 |
| St. Brigid | +0.114 (0.027) | +0.092 (0.034) | 0.508 | 0.408 |
| Riverbend | +0.045 (0.033) | +0.042 (0.036) | 0.522 | 0.476 |
| Pinecrest Rural | +0.271 (0.105) | +0.421 (0.144) | 0.643 | 0.206 |
| Harbor | **−0.042 (0.038)** | **−0.031 (0.048)** | **0.382** | **0.415** |

The effect holds among Harbor's elderly patients. Elderly patients who live alone are readmitted *less* often at Harbor (0.382 against 0.415), and more often elsewhere (0.489 against 0.347 at Lakeshore). Harbor's own coefficient is not distinguishable from zero, but its difference from Lakeshore's (+0.107) is about 3.5 standard errors. The data card's context explains it: Harbor pairs patients who live alone with a visiting nurse. **The shared model therefore over-predicts risk for Harbor patients who live alone.** That doesn't affect the agents today, because they score only Lakeshore records.

## Charter decisions (v1.1, adopted Dec 1)

Recorded in `governance/federation_policy.json` (`change_log`, `member_clauses`, `coordinator_obligations`):

1. **Aggregation, from E3 and E9.** `trimmed_mean`, secure aggregation off, clipping 2.0, DP 0.3, no norm rejection.
   - Under v1.0, a stealthy backdoor shipped with attack success up to 0.242.
   - Norm rejection, the earlier candidate, did not stop it.
   - Trimmed mean keeps attack success at or below 0.068, stops the boost attack, and has the best clean accuracy.
   - Therefore the charter trades update secrecy from the coordinator for a model that one member cannot quietly backdoor. The coordinator's obligations are written into the charter (`docs/privacy_analysis.md`).
2. **Fine-tuning clause, from E4 and E5.** St. Brigid and Harbor may fine-tune the shared model locally (up to 3 epochs) for their own use; the shared model and its card stay the consortium's. Therefore any future record-level scope for Harbor requires its fine-tuned model, or a model without `lives_alone`, never the shared one.
3. **Per-member floor, from E1 and E6.** `min_member_accuracy` 0.62 → **0.65**. Riverbend is the worst member at 0.6825 (seed 690) and 0.678 (5-seed mean), leaving 0.0325 of headroom. 0.62 left 0.06, too loose to catch a member being served badly. Any floor above 0.6825 blocks today's model (E6).

## Limitations and fairness

- Logistic regression on 14 standardized features. Synthetic data. Teaching use only.
- We evaluate per member. Within members, the only subgroup we evaluated is age 65+ for `lives_alone` (E5). Ward and payer subgroups have not been evaluated yet.
- Calibration is measured (E10) but not gated. Lakeshore is over-predicted by about 6 points.
- E4 is a single seed. E1 to E3, E9 and E10 are 5-seed results over the same data split.
