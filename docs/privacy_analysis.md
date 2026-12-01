# Privacy analysis

**Status: draft, Dec 1, charter v1.1 (adopted after the backdoor test, E9) and agent policy v1.5.** Numbers come from `artifacts/experiments/results.md` (regenerate with `python experiments/run_experiments.py`): E2 is privacy cost, E3 attacks, E7 privacy attacks. The cell counts come from the descriptive tools run on Pinecrest Rural.

## What the federation protects

- **Rows never leave a member.**
  - `fl/consortium.py` loads each member's CSV into its own client object. In `fl/federation.py` `run()`, each member trains only on its own `X_train` and sends back a model delta.
  - Standardization uses the reference means and sds agreed in `schema.json`, so no member shares raw statistics.
  - The coordinator holds `neutral_eval.csv` (400 consented, de-identified rows per member) for evaluation only.
- **Updates are no longer hidden from the coordinator.** Charter v1.0 used secure aggregation, which masks updates so the coordinator sees only their sum. In E7, reconstructing a Pinecrest patient (PR-00001) from that patient's single-record update is **exact (error 2e-16 sd)** from the plain update, but noise (5.7 sd) from the masked one. Charter v1.1 turns secure aggregation **off** so the coordinator can trim outlying updates (see the trade-off below). What protects members from the coordinator now is the charter's `coordinator_obligations`, clipping, and the round log, not cryptography.
- **The agent layer returns aggregates.** Descriptive and diagnostic tools return counts, rates and correlations. Record-level tools are allowed for Lakeshore General only (`governance/agent_policy.json`, `record_level_members`), and at most 3 records per task.

Honest limit of the simulation: everything runs in one process. The centralized baseline (`fl/federation.py` `centralized()`) pools all members' rows. It exists only to measure what federation gives up, and it could not exist in a real deployment.

## What it does not protect

| Exposure | What we measured | Who is most exposed |
|---|---|---|
| **Update leakage (accepted under v1.1).** The coordinator sees each member's clipped update. One patient's update gives that patient back exactly. | E7: plain update, error 2e-16 sd. Real updates average 5 epochs over at least 90 rows, so they are not a single record, but the smallest member is the closest case. | Pinecrest Rural (90 rows) |
| **Membership inference.** The trained model behaves slightly differently on its own training rows. | E7, loss-threshold attack, 0.5 = nothing learned. Large members: 0.500 to 0.530 under both charters. **Pinecrest: 0.600 under v1.0**, where chance gives 0.539 on average and reaches 0.600 in only 1.6% of 500 draws. **Under v1.1: 0.522**, which chance matches or beats in 78% of draws. Trimmed mean caps any single member's influence, so the model memorizes the 90 Pinecrest patients less. Pinecrest's local-only model leaks most (0.628). | Pinecrest Rural |
| **Poisoning.** A member can send a crafted update. | E3: a boost attack by St. Brigid dropped the model from 0.697 to 0.445 under charter v1.0, where secure aggregation hid it. Under v1.1, trimmed mean holds at 0.696. | Every member |
| **Small cells in the agent's aggregates.** An "aggregate" over 3 patients is close to a record. | `trend_by_month("Pinecrest Rural")`: month 8 is 3 discharges at rate 0.0, so all 3 were not readmitted. Months 4 and 10 have 4 each, with rate 0.75 in month 10, so 3 of the 4 were readmitted. Before policy v1.2 no minimum cell size was enforced; it now is (below). | Pinecrest Rural |
| **What the coordinator always sees.** The neutral evaluation rows, and each member's accuracy every round. | `artifacts/checkpoint/federated_model_card.md` lists per-member accuracy for all 15 rounds. | Every member |
| **Backdoors.** A trigger pattern that flips predictions while clean accuracy barely moves. | E9: under v1.0, a *stealthy* backdoor from St. Brigid (update not scaled up) **passed the gate in 3 of 5 seeds**, the worst calling 24.2% of readmitted patients safe once the trigger (age and prior admissions at +2.5 sd) is applied. Under v1.1, the worst that passes is 6.8%. The gate still checks accuracy, not behaviour. | Every member |

## The control we implemented and its measured cost

Charter v1.1 uses **trimmed-mean aggregation, clipping at norm 2.0, and DP noise multiplier 0.3**, with secure aggregation off. Charter v1.0 used mean aggregation with secure aggregation and the same DP. E2 reports means over 5 seeds; each family is compared with the same aggregation and no protection, and positive cost means accuracy lost.

| Setting | Overall | Lakeshore | St. Brigid | Riverbend | Pinecrest | Harbor |
|---|---|---|---|---|---|---|
| v1.0 family: secure aggregation only | +0.000 | +0.003 | +0.002 | +0.001 | +0.001 | −0.005 |
| v1.0 family: secure aggregation + DP 0.3 (charter v1.0) | +0.015 | +0.006 | +0.018 | +0.019 | **+0.024** | +0.010 |
| v1.0 family: secure aggregation + DP 1.0 | +0.100 | +0.117 | +0.079 | +0.095 | **+0.124** | +0.088 |
| **v1.1 family: trimmed mean + DP 0.3 (charter v1.1)** | **+0.010** | +0.006 | +0.011 | +0.013 | +0.013 | +0.008 |
| v1.1 family: trimmed mean + DP 1.0 | +0.074 | +0.079 | +0.080 | +0.068 | +0.076 | +0.066 |

- Under v1.1, DP 0.3 costs 1.0 point overall, and Pinecrest's cost falls from 2.4 points (v1.0) to 1.3.
- DP 1.0 would fail the charter's 0.68 global floor under either charter.
- **With secure aggregation off, DP protects the released model, not the updates.** The coordinator adds the noise after it receives the updates (`fl/federation.py`, plain-mode branch).
- The code has no privacy accountant, so **we cannot state an epsilon**. DP 0.3 is a measured accuracy cost, not a quantified privacy guarantee.

## The trade-off the charter decided (v1.1)

We had recommended keeping v1.0 unless the backdoor test showed the gate missing a backdoor. **It did.** E9 (`artifacts/experiments/results.md`, 5 seeds per row) compares three charters. "Worst shipped" means the highest attack success among runs the gate let through.

| Charter | Clean accuracy | Boost attack, St. Brigid (E3) | Stealthy backdoor, worst shipped | Coordinator sees updates? |
|---|---|---|---|---|
| v1.0: mean, secure aggregation, DP 0.3 | 0.697 | 0.445 (gate blocks) | **0.242** (St. Brigid), 0.116 (Harbor), 0.065 (Riverbend) | No |
| Old v1.1 candidate: mean, reject norm > 2.5, DP 0.3 | 0.700 | 0.693 | **0.243** (Pinecrest), 0.134 (St. Brigid) | Yes |
| **v1.1 (adopted): trimmed mean, clip 2.0, DP 0.3** | **0.703** | 0.696 | **0.068** at most, across all four attackers | Yes |

- **Norm rejection does not stop a backdoor.** The stealthy update is below 2.5, and 0 of 75 rounds rejected anything. Norm rejection made a Pinecrest backdoor *worse* (0.126 mean against 0.013 under v1.0), because the plain-mode DP average gives each member equal weight.
- **Trimmed mean does stop it.** With 5 members, it drops the highest and lowest value of each coordinate, so one member's push in an unusual direction is discarded. It stops the boost attack too (0.696), and its clean accuracy is the highest of the three. The adopted charter's gate run passes at 0.700, with Riverbend the worst member at 0.6825 (`artifacts/checkpoint/federation_gate_report.json`).
- **Engine bug found and fixed.** Before Dec 1, `fl/federation.py` ignored `aggregation` whenever DP was on and secure aggregation was off: a charter saying `trimmed_mean` silently ran a plain mean. It now aggregates robustly and then adds the noise. The mean + DP path is unchanged, so earlier results under v1.0 reproduce exactly.
- **A behavioural check is not a substitute.** We tested a gate check requiring the model's weight signs to match the driver signs all five members agree on. It catches some backdoors, but it also flags **2 of 5 clean models** under the plain-mode charters (E9, "Sign check flags"). A gate that cries wolf gets ignored, so we do not propose it.

**The cost is confidentiality.** Robust aggregation needs the coordinator to see each update, so secure aggregation must go (the pre-check refuses both at once). DP 0.3 is added by the coordinator, so it protects the released model, not the updates. E7 showed what a coordinator can do with an update: a single-record update gives the record back exactly.

**Decision: v1.1 adopted** (trimmed mean, clip 2.0, DP 0.3, secure aggregation off). Under v1.0, a backdoored model could ship and nothing in our pipeline would notice. Under v1.1, the coordinator can see updates, and the charter governs that:
- `coordinator_obligations` in `governance/federation_policy.json`: updates are used only for aggregation, not stored past the round;
- the coordinator role is named and rotates;
- every round is logged for members to audit.

A risk we can see and assign is better than one we cannot detect. **Pinecrest Rural's seat must accept the update-visibility risk explicitly**, because its updates come from the fewest patients. In return, v1.1 lowers Pinecrest's membership-inference exposure (0.600 to 0.522) and its DP cost (2.4 to 1.3 points).

**A second cost: calibration.** Trimmed mean weights members equally, whatever their size. Lakeshore is over-predicted by 5.7 points on average under v1.1, against 4.1 under v1.0 (E10, `docs/model_card.md`).

## Changes made (agent layer, policy v1.2 and later)

1. **Minimum cell size of 10** in `segment_breakdown` and `trend_by_month`: suppress the rate and report "fewer than 10" for any smaller cell. This closes the Pinecrest month-8 disclosure. *(Done: `min_cell_size: 10` in `governance/agent_policy.json`, enforced in `specialists/descriptive.py`. The pre-check refuses a value below 5. `tests/test_controls.py` checks that no tool reports a rate over a small cell. Gold `d05` checks the Pinecrest monthly answer. At Pinecrest, 9 of 12 months are now suppressed; no other member is affected.)*
2. Keep Pinecrest **aggregate only** in the agent policy. Its record-level scope must not be extended: the 0.600 membership-inference result under v1.0 shows how exposed a 90-patient member is, even though v1.1 brings it to chance level.

## Residual risk and who accepts it

| Residual risk | Size (evidence) | Accepted by |
|---|---|---|
| Membership inference at the smallest member | Under v1.1, 0.522 against chance 0.540 (E7); under v1.0 it was 0.600 | Consortium steering committee, with **Pinecrest Rural's seat** voting explicitly |
| No formal privacy guarantee (no epsilon) | DP 0.3 measured as accuracy cost only (E2) | Steering committee; to be revisited if the model is used outside the consortium |
| Coordinator sees per-member accuracy every round | Federation audit log | All members, by joining under the charter |
| Subtle poisoning (backdoor) | Under v1.1, at most 0.068 attack success ships (E9); under v1.0 it was 0.242 | Steering committee |
| Coordinator sees each member's update (v1.1) | Exact reconstruction possible for a single-record update (E7). Real updates average 5 epochs over at least 90 rows | Steering committee, with **Pinecrest Rural's seat** voting explicitly |

The charter names the steering committee as approver, with one seat per member plus one patient representative (`governance/federation_policy.json`, `approved_by`). The team's governance owner is accountable for bringing these rows to that committee.
