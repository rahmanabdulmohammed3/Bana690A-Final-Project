# Privacy analysis

**Status: draft, Dec 1, updated for policy v1.2.** Numbers come from `artifacts/experiments/results.md` (regenerate with `python experiments/run_experiments.py`): E2 is privacy cost, E3 attacks, E7 privacy attacks. The cell counts come from the descriptive tools run on Pinecrest Rural.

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
| **Backdoors.** A trigger pattern that flips predictions while clean accuracy barely moves. | **Not tested yet** (`--attack backdoor` exists). The gate checks accuracy, so it would not catch one. | Every member |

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

## The trade-off the charter must decide

Charter v1.1 proposes turning secure aggregation off and rejecting update norms above 2.5 (`docs/model_card.md`, "Decisions"). It is a real trade between two of the exposures above:

- **For it (integrity).** Rejection stops both measured attacks: 0.693 with St. Brigid attacking, 0.691 with Pinecrest. It costs nothing without an attack (0.700).
- **Against it (confidentiality).** The coordinator would see each member's raw update. In `fl/privacy.py` `gaussian_dp`, the coordinator adds the DP noise *after* receiving the updates. So DP protects the released model from outsiders, not the updates from the coordinator.
- **What v1.0 already covers.** The gate blocks a collapsed model: the St. Brigid attack lands at 0.445, below the 0.68 floor. Under v1.0, a crude poisoning is therefore a denial of service (no model ships), not a bad model in use. What v1.0 cannot catch is a subtle attack that stays above the floors, such as a backdoor, which is untested.

Our recommendation for the team: **keep secure aggregation on (v1.0) for now**, and rely on the gate to block crude poisoning. Run the backdoor test before Dec 7. If the gate misses it, that is the evidence to switch to v1.1. In that case Pinecrest's seat must accept the update-visibility risk explicitly, because it bears the most.

## Changes made (agent layer, policy v1.2)

1. **Minimum cell size of 10** in `segment_breakdown` and `trend_by_month`: suppress the rate and report "fewer than 10" for any smaller cell. This closes the Pinecrest month-8 disclosure. *(Done: `min_cell_size: 10` in `governance/agent_policy.json`, enforced in `specialists/descriptive.py`. The pre-check refuses a value below 5. `tests/test_controls.py` checks that no tool reports a rate over a small cell. Gold `d05` checks the Pinecrest monthly answer. At Pinecrest, 9 of 12 months are now suppressed; no other member is affected.)*
2. Keep Pinecrest **aggregate only** in the agent policy. Its record-level scope must not be extended, given the 0.600 membership-inference result.

## Residual risk and who accepts it

| Residual risk | Size (evidence) | Accepted by |
|---|---|---|
| Membership inference at the smallest member | 0.600 against chance 0.539 (E7) | Consortium steering committee, with **Pinecrest Rural's seat** voting explicitly |
| No formal privacy guarantee (no epsilon) | DP 0.3 measured as accuracy cost only (E2) | Steering committee; to be revisited if the model is used outside the consortium |
| Coordinator sees per-member accuracy every round | Federation audit log | All members, by joining under the charter |
| Subtle poisoning (backdoor) | Untested | **Not accepted yet.** Test before Dec 7 |

The charter names the steering committee as approver, with one seat per member plus one patient representative (`governance/federation_policy.json`, `approved_by`). The team's governance owner is accountable for bringing these four rows to that committee.
