# Model card: Lakeshore Readmission Consortium, federated 30-day readmission model

**Status: checkpoint draft, Nov 30.** Every number names the file it came from. Two sources:
- `artifacts/checkpoint/federated_model_card.md` and `artifacts/checkpoint/federation_gate_report.json`: the charter v1.0 run that produced `models/federated_model.json` (seed 690, the model the agents use).
- `artifacts/experiments/results.md` (`.json`): `python experiments/run_experiments.py`. FedAvg figures there are **means over 5 seeds (690 to 694)**, so they differ slightly from the single gate run.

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

## Training (charter v1.0)

FedAvg across 5 members, 15 rounds, up to 5 local epochs. Aggregation `mean`, update norm limit 2.0, no rejection rule. Secure aggregation ON, DP noise multiplier 0.3. Gate: **PASS**. Global 0.694 (floor 0.68). Worst member Riverbend 0.6825 (floor 0.62). Gap 0.0325 (limit 0.12). Source: `artifacts/checkpoint/federation_gate_report.json`.

## Performance: three baselines per member

From `artifacts/experiments/results.md`, E1. Local only and centralized are deterministic. FedAvg is the 5-seed mean.

| Member | Local only | FedAvg | Centralized | FedAvg minus local |
|---|---|---|---|---|
| Lakeshore General | 0.7225 | 0.711 | 0.7075 | −0.012 |
| St. Brigid | 0.7375 | 0.702 | 0.720 | −0.036 |
| Riverbend | 0.6925 | 0.675 | 0.695 | −0.018 |
| Pinecrest Rural | 0.6625 | 0.714 | 0.735 | **+0.052** |
| Harbor Children's and Adults | 0.7075 | 0.684 | 0.695 | −0.024 |
| Overall | | 0.697 (sd 0.006) | 0.711 | |

**Who gains, who pays.** Pinecrest gains 5.2 points; it cannot train a useful model on 90 rows. St. Brigid pays the most, at 3.6 points over five seeds. The single seed-690 run in our proposal showed 5.2, so the proposal overstated St. Brigid's loss. Its label shift means the shared model under-predicts its readmissions. Every member except Pinecrest scores slightly lower with FedAvg than with its local model. Joining still makes sense for them only if the shared model is used for something a local model cannot do: scoring at Pinecrest, and a common card the steering committee can audit.

## Privacy control and its cost (E2)

| Setting | Overall | Cost overall | Smallest-member cost (Pinecrest) | Largest-member cost (Lakeshore) |
|---|---|---|---|---|
| No protection | 0.712 | | | |
| Secure aggregation only | 0.712 | +0.000 | +0.001 | +0.003 |
| Secure aggregation + DP 0.3 (charter v1.0) | 0.697 | +0.015 | **+0.024** | +0.006 |
| Secure aggregation + DP 1.0 | 0.612 | +0.100 | **+0.124** | +0.117 |

Secure aggregation costs no measurable accuracy. DP at 0.3 costs 1.5 points overall and falls hardest on Pinecrest, the smallest member. DP at 1.0 would fail the 0.68 global floor. The details are in `docs/privacy_analysis.md` (still to be drafted).

## Attack and defense (E3)

A boost attack (one member sends a scaled update) under charter v1.0:

| Setting | Attacker St. Brigid | Attacker Pinecrest Rural | No attack |
|---|---|---|---|
| Charter v1.0: mean, secure aggregation, DP 0.3 | **0.445** | 0.693 | 0.697 |
| Secure aggregation off, reject update norm > 6.0, clip 2.0, DP 0.3 | 0.693 | **0.657** | 0.700 |
| Secure aggregation off, reject update norm > 2.5, clip 2.0, DP 0.3 | 0.693 | 0.691 | 0.700 |

- Under v1.0 a single large member can collapse the model to 0.445, below every floor. Secure aggregation hides the bad update from the coordinator, so nothing can reject it.
- Rejecting norms above 6.0 stops St. Brigid, whose boosted update has norm 10.2. It does **not** stop Pinecrest, whose boosted update has norm 3.0. In the plain-mode DP path (`fl/privacy.py`, `gaussian_dp`), clipped updates are averaged with **equal weight**. So the 90-row member gets one fifth of the influence, and the model drops to 0.657, below the 0.68 floor.
- A 2.5 rejection threshold stops both attackers. It costs nothing without an attack (0.700 against 0.697 under v1.0).

## Backdoor test (E9): why v1.0 is not enough

A backdoor teaches the model that patients with a trigger pattern (here age and prior admissions both at +2.5 sd) are safe, while clean accuracy barely moves. The table summarizes `artifacts/experiments/results.md` E9 (5 seeds per row). "Worst shipped" is the highest attack success among runs the gate let through.

| Attacker, stealthy (update not scaled) | v1.0 gate PASS | v1.0 worst shipped | Trimmed mean + DP 0.3: gate PASS | Worst shipped |
|---|---|---|---|---|
| St. Brigid | 3/5 | **0.242** | 4/5 | 0.011 |
| Harbor Children's and Adults | 5/5 | 0.116 | 5/5 | 0.068 |
| Riverbend | 3/5 | 0.065 | 4/5 | 0.064 |
| Pinecrest Rural | 5/5 | 0.040 | 5/5 | 0.043 |

The strong (scaled ×5) St. Brigid backdoor is blocked by the v1.0 gate in 5 of 5 seeds, because it drags clean accuracy to 0.609. The stealthy one is the danger, because it stays above the floors.

## Local fine-tuning (E4, seed 690, single run)

| Member | FedAvg | +1 epoch local | +3 epochs local |
|---|---|---|---|
| St. Brigid | 0.685 | 0.705 | 0.725 |
| Harbor Children's and Adults | 0.695 | 0.705 | 0.725 |
| Lakeshore General | 0.715 | 0.7225 | 0.725 |
| Riverbend | 0.6825 | 0.6775 | 0.690 |
| Pinecrest Rural | 0.6925 | 0.695 | 0.690 |

St. Brigid and Harbor, the label-shift and concept-shift members, gain 4 and 3 points from 3 local epochs. Pinecrest does not gain, because 90 rows are too few to fine-tune on. Caveat: this is one seed, and a 400-row slice has an accuracy standard error of about 0.023. Confirm over seeds before the charter relies on it.

## The Harbor question (E5): is "living alone looks safer" real?

| Member | Corr, all ages (approx se) | Corr, age 65+ (approx se) | Readmit rate 65+, lives alone | 65+, not alone |
|---|---|---|---|---|
| Lakeshore General | +0.107 (0.020) | +0.132 (0.025) | 0.489 | 0.347 |
| St. Brigid | +0.114 (0.027) | +0.092 (0.034) | 0.508 | 0.408 |
| Riverbend | +0.045 (0.033) | +0.042 (0.036) | 0.522 | 0.476 |
| Pinecrest Rural | +0.271 (0.105) | +0.421 (0.144) | 0.643 | 0.206 |
| Harbor | **−0.042 (0.038)** | **−0.031 (0.048)** | **0.382** | **0.415** |

The question we left open in the proposal is now answered: the effect holds among Harbor's elderly patients too. At Harbor, elderly patients who live alone are readmitted *less* often (0.382 against 0.415). Elsewhere they are readmitted more often: 0.489 against 0.347 at Lakeshore. Harbor's coefficient on its own is not distinguishable from zero. Its difference from Lakeshore's (+0.107) is about 3.5 standard errors. The data card's context line explains it: Harbor pairs patients who live alone with a visiting nurse. **The shared model therefore over-predicts risk for Harbor patients who live alone.** That doesn't hurt the agents today, because they score only Lakeshore records, but it matters if record-level scope ever extends to Harbor.

## Decisions (charter v1.1, PROPOSED: team to confirm before committing)

1. **Aggregation, from E3 and E9.** Switch to `trimmed_mean`, turn secure aggregation off, keep clipping at 2.0 and DP at 0.3, and leave `reject_update_norm_above` null. The backdoor test (E9) showed v1.0's gate **passing a backdoored model** whose trigger calls 24.2% of readmitted patients safe. Norm rejection, the earlier candidate, did not stop it either. Trimmed mean keeps attack success at or below 0.068 for every attacker, stops the boost attack (0.696), and has the best clean accuracy (0.703 over 5 seeds; 0.700 in a full gate run). Therefore the charter trades update secrecy from the coordinator for a model that cannot be quietly backdoored by one member (`docs/privacy_analysis.md`).
2. **Fine-tuning clause, from E4 and E5.** St. Brigid and Harbor may fine-tune the shared model locally (up to 3 epochs) for their own use. The shared model and its card stay the consortium's. Therefore any future record-level scope for Harbor requires the fine-tuned model, or dropping `lives_alone` for Harbor, not the shared one.
3. **Per-member floor, from E1 and E6.** The worst member is Riverbend at 0.6825 (seed 690) and 0.675 (5-seed mean). The current floor of 0.62 leaves 0.06 of headroom, too loose to catch a member being served badly. Proposed `min_member_accuracy` is 0.65. Any floor above 0.6825 blocks today's model (E6).

## Limitations and fairness

- Logistic regression on 14 standardized features. Synthetic data. Teaching use only.
- We evaluate per member. Within members, the only subgroup we evaluated is age 65+ for `lives_alone` (E5). Ward and payer subgroups have not been evaluated yet.
- E4 is a single seed. E1 to E3 are 5-seed means over the same data split.
