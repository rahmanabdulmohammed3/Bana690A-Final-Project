# Privacy analysis

**Status: draft, Dec 1, updated for policy v1.2 and the backdoor test (E9).** Numbers come from `artifacts/experiments/results.md` (regenerate with `python experiments/run_experiments.py`): E2 is privacy cost, E3 attacks, E7 privacy attacks. The cell counts come from the descriptive tools run on Pinecrest Rural.

## What the federation protects

- **Rows never leave a member.**
  - `fl/consortium.py` loads each member's CSV into its own client object. In `fl/federation.py` `run()`, each member trains only on its own `X_train` and sends back a model delta.
  - Standardization uses the reference means and sds agreed in `schema.json`, so no member shares raw statistics.
  - The coordinator holds `neutral_eval.csv` (400 consented, de-identified rows per member) for evaluation only.
- **Updates are hidden from the coordinator** under charter v1.0. With `secure_aggregation: true`, the coordinator sees masked vectors whose masks cancel only in the sum. In E7, reconstructing a Pinecrest patient (PR-00001) from that patient's single-record update is **exact (error 0.0 sd)** from the plain update. From the masked update the error is **5.79 sd**, which is noise.
- **The agent layer returns aggregates.** Descriptive and diagnostic tools return counts, rates and correlations. Record-level tools are allowed for Lakeshore General only (`governance/agent_policy.json`, `record_level_members`), and at most 3 records per task.

Honest limit of the simulation: everything runs in one process. The centralized baseline (`fl/federation.py` `centralized()`) pools all members' rows. It exists only to measure what federation gives up, and it could not exist in a real deployment.

## What it does not protect

| Exposure | What we measured | Who is most exposed |
|---|---|---|
| **Update leakage.** Without secure aggregation, the coordinator sees each member's update and its norm. One patient's update gives that patient back exactly. | E7: plain update, error 0.0 sd. Real updates average 5 epochs over at least 90 rows, so they are not a single record, but the smallest member is the closest case. | Pinecrest Rural (90 rows) |
| **Membership inference.** The trained model behaves slightly differently on its own training rows. | E7, loss-threshold attack, 0.5 = nothing learned. Large members: 0.500 to 0.522. **Pinecrest: 0.600**, where chance alone at 90 rows per side gives 0.539 on average and reaches 0.600 in only 1.6% of 500 draws. Pinecrest's local-only model leaks more (0.628), so federation reduces the leak but does not remove it. | Pinecrest Rural |
| **Poisoning.** A member can send a crafted update. | E3: a boost attack by St. Brigid drops the model from 0.697 to 0.445 under charter v1.0. Secure aggregation hides the update, so nothing can reject it. | Every member |
| **Small cells in the agent's aggregates.** An "aggregate" over 3 patients is close to a record. | `trend_by_month("Pinecrest Rural")`: month 8 is 3 discharges at rate 0.0, so all 3 were not readmitted. Months 4 and 10 have 4 each, with rate 0.75 in month 10, so 3 of the 4 were readmitted. Before policy v1.2 no minimum cell size was enforced; it now is (below). | Pinecrest Rural |
| **What the coordinator always sees.** The neutral evaluation rows, and each member's accuracy every round. | `artifacts/checkpoint/federated_model_card.md` lists per-member accuracy for all 15 rounds. | Every member |
| **Backdoors.** A trigger pattern that flips predictions while clean accuracy barely moves. | E9: under v1.0, a *stealthy* backdoor from St. Brigid (update not scaled up) **passes the gate in 3 of 5 seeds**. The worst one that passes calls 24.2% of readmitted patients safe once the trigger (age and prior admissions at +2.5 sd) is applied. The gate checks accuracy, not behaviour. | Every member |

## The control we implemented and its measured cost

Charter v1.0 uses **secure aggregation plus DP noise multiplier 0.3, with clipping at norm 2.0.** E2 reports means over 5 seeds; positive cost means accuracy lost compared with no protection.

| Setting | Overall | Lakeshore | St. Brigid | Riverbend | Pinecrest | Harbor |
|---|---|---|---|---|---|---|
| Secure aggregation only | +0.000 | +0.003 | +0.002 | +0.001 | +0.001 | −0.005 |
| Secure aggregation + DP 0.3 (charter) | +0.015 | +0.006 | +0.018 | +0.019 | **+0.024** | +0.010 |
| Secure aggregation + DP 1.0 | +0.100 | +0.117 | +0.079 | +0.095 | **+0.124** | +0.088 |

- Secure aggregation is free.
- DP 0.3 costs 1.5 points overall, and Pinecrest, the smallest member, pays most.
- DP 1.0 would fail the charter's 0.68 global floor.
- The code has no privacy accountant, so **we cannot state an epsilon**. DP 0.3 is a measured accuracy cost, not a quantified privacy guarantee.

## The trade-off the charter must decide, after the backdoor test

We had recommended keeping v1.0 unless the backdoor test showed the gate missing a backdoor. **It does.** E9 (`artifacts/experiments/results.md`, 5 seeds per row) compares three charters. "Worst shipped" means the highest attack success among runs the gate let through.

| Charter | Clean accuracy | Boost attack, St. Brigid (E3) | Stealthy backdoor, worst shipped | Coordinator sees updates? |
|---|---|---|---|---|
| v1.0: mean, secure aggregation, DP 0.3 | 0.697 | 0.445 (gate blocks) | **0.242** (St. Brigid), 0.116 (Harbor), 0.065 (Riverbend) | No |
| Old v1.1 candidate: mean, reject norm > 2.5, DP 0.3 | 0.700 | 0.693 | **0.243** (Pinecrest), 0.134 (St. Brigid) | Yes |
| **Proposed v1.1: trimmed mean, clip 2.0, DP 0.3** | **0.703** | 0.696 | **0.068** at most, across all four attackers | Yes |

- **Norm rejection does not stop a backdoor.** The stealthy update is below 2.5, and 0 of 75 rounds rejected anything. Norm rejection made a Pinecrest backdoor *worse* (0.126 mean against 0.013 under v1.0), because the plain-mode DP average gives each member equal weight.
- **Trimmed mean does stop it.** With 5 members, it drops the highest and lowest value of each coordinate, so one member's push in an unusual direction is discarded. It stops the boost attack too (0.696), and its clean accuracy is the highest of the three. A full `run_federation.py` run with this charter passes the gate at 0.700; Riverbend is the worst member at 0.6825.
- **Engine bug found and fixed.** Before Dec 1, `fl/federation.py` ignored `aggregation` whenever DP was on and secure aggregation was off: a charter saying `trimmed_mean` silently ran a plain mean. It now aggregates robustly and then adds the noise. The mean + DP path is unchanged, so E1 to E8 are unaffected.
- **A behavioural check is not a substitute.** We tested a gate check requiring the model's weight signs to match the driver signs all five members agree on. It catches some backdoors, but it also flags **2 of 5 clean models** under the plain-mode charters (E9, "Sign check flags"). A gate that cries wolf gets ignored, so we do not propose it.

**The cost is confidentiality.** Robust aggregation needs the coordinator to see each update, so secure aggregation must go (the pre-check refuses both at once). DP 0.3 is added by the coordinator, so it protects the released model, not the updates. E7 showed what a coordinator can do with an update: a single-record update gives the record back exactly.

**Our recommendation now:** adopt the **proposed v1.1 (trimmed mean, clip 2.0, DP 0.3, secure aggregation off)**. Under v1.0, a backdoored model can ship, and nothing in our pipeline would notice. Under v1.1, the coordinator can see updates, and the charter can govern that: the coordinator role is named and rotates, every round is logged, and members can audit it. A risk we can see and assign is better than one we cannot detect. **Pinecrest Rural's seat must accept the update-visibility risk explicitly**, because its updates come from the fewest patients.

## Changes made (agent layer, policy v1.2)

1. **Minimum cell size of 10** in `segment_breakdown` and `trend_by_month`: suppress the rate and report "fewer than 10" for any smaller cell. This closes the Pinecrest month-8 disclosure. *(Done: `min_cell_size: 10` in `governance/agent_policy.json`, enforced in `specialists/descriptive.py`. The pre-check refuses a value below 5. `tests/test_controls.py` checks that no tool reports a rate over a small cell. Gold `d05` checks the Pinecrest monthly answer. At Pinecrest, 9 of 12 months are now suppressed; no other member is affected.)*
2. Keep Pinecrest **aggregate only** in the agent policy. Its record-level scope must not be extended, given the 0.600 membership-inference result.

## Residual risk and who accepts it

| Residual risk | Size (evidence) | Accepted by |
|---|---|---|
| Membership inference at the smallest member | 0.600 against chance 0.539 (E7) | Consortium steering committee, with **Pinecrest Rural's seat** voting explicitly |
| No formal privacy guarantee (no epsilon) | DP 0.3 measured as accuracy cost only (E2) | Steering committee; to be revisited if the model is used outside the consortium |
| Coordinator sees per-member accuracy every round | Federation audit log | All members, by joining under the charter |
| Subtle poisoning (backdoor) | v1.0: shipped with up to 0.242 attack success (E9). Proposed v1.1: at most 0.068 | Steering committee, once v1.1 is adopted. Under v1.0 it is **not acceptable** |
| Coordinator sees each member's update (proposed v1.1) | Exact reconstruction possible for a single-record update (E7). Real updates average 5 epochs over at least 90 rows | Steering committee, with **Pinecrest Rural's seat** voting explicitly |

The charter names the steering committee as approver, with one seat per member plus one patient representative (`governance/federation_policy.json`, `approved_by`). The team's governance owner is accountable for bringing these rows to that committee.
