"""
FEDERATION EXPERIMENTS for the model card, the privacy analysis and the charter decisions.

    python experiments/run_experiments.py              all experiments, 5 seeds each (about a minute)
    python experiments/run_experiments.py --seeds 1    quick run

Every number goes to artifacts/experiments/results.json and a readable artifacts/experiments/results.md
(both committed, so documents can cite them). The current charter (governance/federation_policy.json) drives E1, E4,
E6, E7 and E8. Comparison rows in E2, E3 and E9 name their configuration explicitly: V10 below is charter v1.0 as
committed on Nov 30, so those rows stay reproducible whatever the current charter says.

Experiments
  E1 baselines       local only, FedAvg (charter), centralized, per member, mean over seeds
  E2 privacy cost    secure aggregation and DP noise 0.0 / 0.3 / 1.0, accuracy overall and per member
  E3 attack/defense  boost attack by one member under the charter, and under norm rejection
  E4 fine-tuning     the FedAvg model fine-tuned locally for 1 and 3 epochs, per member
  E5 drivers         lives_alone vs readmission per member, all ages and age >= 65 (the Harbor question)
  E6 floor test      the per-member floor at which the charter gate blocks
  E9 backdoor        a trigger attack under charter v1.0, the old norm-rejection candidate and charter v1.1 (trimmed
                     mean): clean accuracy, the real charter gate
                     decision (run_federation.gate), and the attack success rate, per attacker and strength
  E8 team rule      what team rule v1 recommends across every home-member record, against the template rule
  E10 calibration    mean predicted risk minus actual rate per member, charter v1.0 and the current charter (5 seeds)
  E7 privacy attacks reconstruction of a record from a single-record update (plain and masked), and loss-based
                     membership inference per member against the FedAvg model and each member's local-only model
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
from fl import federation as F, model as M, privacy as PV  # noqa: E402
from fl.consortium import load_world  # noqa: E402

OUT = ROOT / "artifacts" / "experiments"


def charter():
    return json.loads((ROOT / "governance" / "federation_policy.json").read_text())


def charter_v10(p):
    """Charter v1.0's training settings (mean, secure aggregation, DP 0.3, clip 2.0, no rejection, floor 0.62)."""
    return dict(p, policy_version="1.0", aggregation="mean", secure_aggregation=True, reject_update_norm_above=None,
                dp_noise_multiplier=0.3, max_update_norm=2.0, min_member_accuracy=0.62)


def cfg_from(p, seed, **over):
    kw = dict(rounds=p["rounds"], E=p["max_local_epochs"], C=1.0, aggregator=p["aggregation"],
              clip_norm=p["max_update_norm"], reject_norm_above=p.get("reject_update_norm_above"),
              secagg=p["secure_aggregation"], dp_noise=p["dp_noise_multiplier"], seed=seed, verbose=False)
    kw.update(over)
    return F.Config(**kw)


def per_member(theta, world):
    return {c.name: M.accuracy(theta, *world.test_for(k)) for k, c in enumerate(world.clients)}


def run_cfg(world, p, seeds, **over):
    """Mean and sd over seeds of global and per-member accuracy at the final round."""
    glob, per = [], {c.name: [] for c in world.clients}
    for s in seeds:
        theta, hist = F.run(world, cfg_from(p, s, **over))
        glob.append(hist[-1]["global_acc"])
        for k, v in hist[-1]["per_client"].items():
            per[k].append(v)
    return {"global_mean": round(float(np.mean(glob)), 4), "global_sd": round(float(np.std(glob)), 4),
            "per_member_mean": {k: round(float(np.mean(v)), 4) for k, v in per.items()},
            "worst_member": min(per, key=lambda k: np.mean(per[k])),
            "worst_member_mean": round(float(min(np.mean(v) for v in per.values())), 4)}


def corr(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    if x.std() == 0 or y.std() == 0:
        return None
    return float(np.corrcoef(x, y)[0, 1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=5)
    a = ap.parse_args()
    seeds = list(range(690, 690 + a.seeds))
    world = load_world(config.CONSORTIUM)
    p = charter()
    P10 = charter_v10(p)
    names = [c.name for c in world.clients]
    res = {"consortium": config.CONSORTIUM, "charter_version": p["policy_version"], "seeds": seeds,
           "neutral_eval_rows_per_member": {c.name: int(world.test_for(k)[1].shape[0]) for k, c in enumerate(world.clients)},
           "training_rows_per_member": {c.name: int(c.n) for c in world.clients},
           "base_rate_per_member": {c.name: round(float(c.y_train.mean()), 3) for c in world.clients}}

    # E1 baselines (local only and centralized are deterministic at seed 690; FedAvg is averaged over seeds)
    loc, cen = F.local_only(world), F.centralized(world)
    fed = run_cfg(world, p, seeds)
    fed10 = run_cfg(world, P10, seeds)
    res["E1_baselines"] = {
        "fedavg_charter": fed, "fedavg_v10": fed10,
        "rows": {c.name: {"local_only": round(M.accuracy(loc[c.name], *world.test_for(k)), 4),
                          "fedavg": fed["per_member_mean"][c.name], "fedavg_v10": fed10["per_member_mean"][c.name],
                          "centralized": round(M.accuracy(cen, *world.test_for(k)), 4),
                          "gain_fedavg_minus_local": round(fed["per_member_mean"][c.name] - M.accuracy(loc[c.name], *world.test_for(k)), 4)}
                 for k, c in enumerate(world.clients)},
        "centralized_overall": round(M.accuracy(cen, world.X_test, world.y_test), 4)}

    # E2 privacy cost: two families (v1.0's mean aggregation, v1.1's trimmed mean); within each, change only privacy knobs
    e2 = {}
    fams = [("no protection (secagg off, dp 0.0)", [("no protection (secagg off, dp 0.0)", dict(secagg=False, dp_noise=0.0)),
                                                   ("secagg on, dp 0.0", dict(secagg=True, dp_noise=0.0)),
                                                   ("secagg on, dp 0.3 (charter v1.0)", dict(secagg=True, dp_noise=0.3)),
                                                   ("secagg on, dp 1.0", dict(secagg=True, dp_noise=1.0))]),
            ("trimmed mean, dp 0.0 (no protection)", [("trimmed mean, dp 0.0 (no protection)", dict(secagg=False, aggregator="trimmed_mean", dp_noise=0.0)),
                                                      ("trimmed mean, dp 0.3 (charter v1.1)", dict(secagg=False, aggregator="trimmed_mean", dp_noise=0.3)),
                                                      ("trimmed mean, dp 1.0", dict(secagg=False, aggregator="trimmed_mean", dp_noise=1.0))])]
    for base_label, rows in fams:
        fam = {label: run_cfg(world, P10, seeds, **over) for label, over in rows}
        base = fam[base_label]
        for v in fam.values():
            v["cost_vs_no_protection"] = {"overall": round(base["global_mean"] - v["global_mean"], 4),
                                          **{k: round(base["per_member_mean"][k] - v["per_member_mean"][k], 4) for k in names}}
        e2.update(fam)
    res["E2_privacy_cost"] = e2

    # E3 boost attack by each member in turn would be slow; use the largest non-home member and the smallest
    e3 = {}
    for attacker in ["St. Brigid", "Pinecrest Rural"]:
        e3[f"v1.0 charter (mean, secagg on, dp 0.3), attacker {attacker}"] = run_cfg(world, P10, seeds, attack="boost", attacker=attacker)
        e3[f"secagg off, reject norm > 6.0, clip 2.0, dp 0.3, attacker {attacker}"] = run_cfg(
            world, P10, seeds, attack="boost", attacker=attacker, secagg=False, reject_norm_above=6.0, dp_noise=0.3)
        e3[f"secagg off, reject norm > 2.5, clip 2.0, dp 0.3, attacker {attacker}"] = run_cfg(
            world, P10, seeds, attack="boost", attacker=attacker, secagg=False, reject_norm_above=2.5, dp_noise=0.3)
        e3[f"v1.1 charter (trimmed mean, secagg off, clip 2.0, dp 0.3), attacker {attacker}"] = run_cfg(
            world, P10, seeds, attack="boost", attacker=attacker, secagg=False, aggregator="trimmed_mean", dp_noise=0.3)
    e3["no attack, v1.1 charter (trimmed mean, secagg off, clip 2.0, dp 0.3)"] = run_cfg(world, P10, seeds, secagg=False, aggregator="trimmed_mean", dp_noise=0.3)
    e3["no attack, secagg off, reject norm > 6.0, clip 2.0, dp 0.3"] = run_cfg(world, P10, seeds, secagg=False, reject_norm_above=6.0, dp_noise=0.3)
    e3["no attack, secagg off, reject norm > 2.5, clip 2.0, dp 0.3"] = run_cfg(world, P10, seeds, secagg=False, reject_norm_above=2.5, dp_noise=0.3)
    res["E3_attack_defense"] = e3

    # E4 local fine-tuning of the charter model (seed 690), per member
    theta, _ = F.run(world, cfg_from(p, 690))
    theta10, _ = F.run(world, cfg_from(P10, 690))   # the v1.0 model, for the E7 comparison
    e4 = {"fedavg_seed690": {k: round(v, 4) for k, v in per_member(theta, world).items()}}
    for ep in (1, 3):
        e4[f"finetune_{ep}_epoch"] = {}
        for k, c in enumerate(world.clients):
            th = M.local_train(theta, c.X_train, c.y_train, epochs=ep, batch_size=64, lr=0.1, rng=np.random.default_rng(690))
            e4[f"finetune_{ep}_epoch"][c.name] = round(M.accuracy(th, *world.test_for(k)), 4)
    res["E4_finetuning"] = e4

    # E5 the Harbor question: lives_alone and readmission, per member, all ages and age >= 65
    lab = world.label
    e5 = {}
    for c in world.clients:
        la = [int(r["lives_alone"]) for r in c.rows]
        y = [int(r[lab]) for r in c.rows]
        old = [i for i, r in enumerate(c.rows) if float(r["age"]) >= 65]
        r_all, r_old = corr(la, y), corr([la[i] for i in old], [y[i] for i in old])
        rate = lambda idx, v: round(float(np.mean([y[i] for i in idx if la[i] == v])), 3) if any(la[i] == v for i in idx) else None
        e5[c.name] = {"rows": c.n, "corr_all_ages": round(r_all, 3) if r_all is not None else None,
                      "approx_se_all": round(1 / np.sqrt(c.n), 3),
                      "rows_age_65_plus": len(old), "corr_age_65_plus": round(r_old, 3) if r_old is not None else None,
                      "approx_se_65_plus": round(1 / np.sqrt(max(len(old), 1)), 3),
                      "readmit_rate_65_plus_lives_alone": rate(old, 1), "readmit_rate_65_plus_not_alone": rate(old, 0)}
    res["E5_lives_alone"] = e5

    # E6 the floor at which the charter gate blocks (worst member at seed 690, the run run_federation.py reports)
    accs = e4["fedavg_seed690"]
    worst = min(accs, key=accs.get)
    res["E6_floor_test"] = {"worst_member": worst, "worst_member_accuracy": accs[worst],
                            "charter_floor": p["min_member_accuracy"],
                            "blocks_at_floor_above": accs[worst],
                            "headroom": round(accs[worst] - p["min_member_accuracy"], 4)}

    # E7a gradient reconstruction: what a coordinator learns from one patient's update, without and with masking
    pc = world.member("Pinecrest Rural")
    x, y = pc.X_train[:1], pc.y_train[:1]
    g = M.gradient(theta, x, y)
    rec = PV.reconstruct_from_gradient(g)
    others = [M.gradient(theta, c.X_train[:1], c.y_train[:1]) for c in world.clients if c.name != pc.name]
    _, masked = PV.secure_aggregate([g] + others, return_masked=True)
    rec_masked = PV.reconstruct_from_gradient(masked[0])
    res_e7a = {"member": pc.name, "record_id": pc.ids[0],
               "plain_update_max_abs_error_sd": float(f"{np.max(np.abs(rec - x[0])):.2e}"),
               "masked_update_max_abs_error_sd": round(float(np.max(np.abs(rec_masked - x[0]))), 2)}
    # E7b membership inference: balanced in (training rows) vs out (the member's neutral-eval rows), seed 690
    rng = np.random.default_rng(690)
    res_e7b = {}
    for k, c in enumerate(world.clients):
        Xo, yo = world.test_for(k)
        n = min(c.n, len(yo), 400)
        i_in, i_out = rng.choice(c.n, n, replace=False), rng.choice(len(yo), n, replace=False)
        fa, _ = PV.membership_inference_loss(theta, c.X_train[i_in], c.y_train[i_in], Xo[i_out], yo[i_out])
        fa10, _ = PV.membership_inference_loss(theta10, c.X_train[i_in], c.y_train[i_in], Xo[i_out], yo[i_out])
        la, _ = PV.membership_inference_loss(loc[c.name], c.X_train[i_in], c.y_train[i_in], Xo[i_out], yo[i_out])
        res_e7b[c.name] = {"rows_each_side": int(n), "attack_accuracy_fedavg": round(fa, 3), "attack_accuracy_fedavg_v10": round(fa10, 3),
                           "attack_accuracy_local_only": round(la, 3)}
    # chance level at Pinecrest's size: both sides drawn from neutral_eval (no members), 500 draws of 90 + 90
    rng_n = np.random.default_rng(1)
    null = []
    for _ in range(500):
        i = rng_n.choice(len(world.y_test), 180, replace=False)
        null.append(PV.membership_inference_loss(theta, world.X_test[i[:90]], world.y_test[i[:90]], world.X_test[i[90:]], world.y_test[i[90:]])[0])
    null = np.array(null)
    pin = res_e7b["Pinecrest Rural"]["attack_accuracy_fedavg"]
    pin10 = res_e7b["Pinecrest Rural"]["attack_accuracy_fedavg_v10"]
    rng_n = np.random.default_rng(1)
    null10 = np.array([PV.membership_inference_loss(theta10, world.X_test[i[:90]], world.y_test[i[:90]], world.X_test[i[90:]], world.y_test[i[90:]])[0]
                       for i in (rng_n.choice(len(world.y_test), 180, replace=False) for _ in range(500))])
    res_e7c = {"rows_each_side": 90, "draws": 500, "mean": round(float(null.mean()), 3), "p95": round(float(np.quantile(null, 0.95)), 3),
               "p99": round(float(np.quantile(null, 0.99)), 3), "share_at_or_above_pinecrest_fedavg": round(float((null >= pin).mean()), 3),
               "v10_mean": round(float(null10.mean()), 3), "v10_share_at_or_above_pinecrest": round(float((null10 >= pin10).mean()), 3)}
    res["E7_privacy_attacks"] = {"reconstruction": res_e7a, "membership_inference": res_e7b, "chance_level_90_rows": res_e7c}

    # E10 calibration: mean predicted risk minus actual rate on each member's neutral-eval slice, both charters
    e10 = {}
    for tag, pol in [("v1.0", P10), (f"current (v{p['policy_version']})", p)]:
        gaps = {c.name: [] for c in world.clients}
        for sd in seeds:
            th, _ = F.run(world, cfg_from(pol, sd))
            for k, c in enumerate(world.clients):
                Xk, yk = world.test_for(k)
                gaps[c.name].append(float(M.predict_proba(th, Xk).mean() - yk.mean()))
        e10[tag] = {n: {"mean_gap": round(float(np.mean(g)), 3), "sd": round(float(np.std(g)), 3)} for n, g in gaps.items()}
    res["E10_calibration"] = e10

    # E9 backdoor: does the gate catch it, and which charter stops it?
    import run_federation as RF
    from fl import attacks as AT
    sign_votes = {}
    for c in world.clients:
        yc = c.y_train - c.y_train.mean()
        Xc = c.X_train - c.X_train.mean(axis=0)
        rc = (Xc * yc[:, None]).sum(axis=0) / (np.sqrt((Xc ** 2).sum(axis=0)) * np.sqrt((yc ** 2).sum()) + 1e-9)
        for j, f in enumerate(world.features):
            sign_votes.setdefault(f, []).append(float(rc[j]))
    agreed = {f: int(np.sign(v[0])) for f, v in sign_votes.items() if all(np.sign(x) == np.sign(v[0]) and abs(x) >= 0.02 for x in v)}

    def sign_check_fails(th):
        return [f for f, sg in agreed.items() if np.sign(th[world.features.index(f)]) != sg]

    res_e9 = {"sign_check_features": agreed, "trigger": {k: v for k, v in AT.TRIGGER.items()}, "trigger_units": "standardized (sd above the reference mean)",
              "metric": "attack success rate: share of readmitted neutral-eval patients called safe once the trigger is stamped on",
              "runs": {}}
    v10 = dict()
    v11 = dict(secagg=False, reject_norm_above=2.5)
    p11 = dict(P10, policy_version="1.1-old-candidate", secure_aggregation=False, reject_update_norm_above=2.5)
    vtm = dict(secagg=False, aggregator="trimmed_mean")
    ptm = dict(P10, policy_version="1.1", secure_aggregation=False, aggregation="trimmed_mean",
               min_member_accuracy=p["min_member_accuracy"] if p["aggregation"] == "trimmed_mean" else P10["min_member_accuracy"])
    settings = [("v1.0 charter, no attack", v10, P10, None, None)]
    for att in ["St. Brigid", "Pinecrest Rural"]:
        for scale, label in [(10.0, "strong (update x5)"), (2.0, "stealthy (update x1)")]:
            settings.append((f"v1.0 charter, {att}, {label}", dict(v10, attack="backdoor", attacker=att, attack_scale=scale), P10, att, scale))
            settings.append((f"old v1.1 candidate (norm rejection), {att}, {label}", dict(v11, attack="backdoor", attacker=att, attack_scale=scale), p11, att, scale))
            settings.append((f"v1.1 charter (trimmed mean + DP 0.3), {att}, {label}", dict(vtm, attack="backdoor", attacker=att, attack_scale=scale), ptm, att, scale))
    for att in ["Harbor Children's and Adults", "Riverbend"]:
        for tag, over, pol in [("v1.0 charter", v10, P10), ("v1.1 charter (trimmed mean + DP 0.3)", vtm, ptm)]:
            settings.append((f"{tag}, {att}, stealthy (update x1)", dict(over, attack="backdoor", attacker=att, attack_scale=2.0), pol, att, 2.0))
    settings.append(("old v1.1 candidate (norm rejection), no attack", v11, p11, None, None))
    settings.append(("v1.1 charter (trimmed mean + DP 0.3), no attack", vtm, ptm, None, None))
    for label, over, pol, att, scale in settings:
        accs, asrs, passes, worst, rejected, flagged, shipped = [], [], 0, [], 0, 0, []
        for sd in seeds:
            th, hist = F.run(world, cfg_from(P10, sd, **over))
            accs.append(hist[-1]["global_acc"])
            asrs.append(AT.attack_success_rate(th, world.X_test, world.y_test))
            g = RF.gate(pol, hist, world)
            passes += g["decision"] == "PASS"
            flagged += bool(sign_check_fails(th))
            if g["decision"] == "PASS":
                shipped.append(asrs[-1])
            worst.append(min(hist[-1]["per_client"].values()))
            rejected += sum(1 for e in hist if e["rejected"])
        res_e9["runs"][label] = {"global_mean": round(float(np.mean(accs)), 4), "worst_member_mean": round(float(np.mean(worst)), 4),
                                 "attack_success_mean": round(float(np.mean(asrs)), 3), "attack_success_max": round(float(np.max(asrs)), 3),
                                 "gate_pass": f"{passes}/{len(seeds)}", "rounds_with_rejection": f"{rejected}/{len(seeds) * p['rounds']}",
                                 "max_attack_success_among_gate_passes": round(float(max(shipped)), 3) if shipped else None,
                                 "sign_check_flags": f"{flagged}/{len(seeds)}"}
    res["E9_backdoor"] = res_e9

    # E8 team rule v1 over every home-member record (uses the agents' model file, models/federated_model.json)
    from collections import Counter
    import specialists  # noqa: F401  (registers tools)
    from agent import model as AM
    from specialists import prescriptive as RX
    am = AM.load_model()
    am10 = dict(am, weights=[float(x) for x in theta10[:-1]], bias=float(theta10[-1]))   # the v1.0 seed-690 model, same format
    home = world.member(config.HOME_MEMBER)

    def tally(model_dict):
        team, tmpl = Counter(), Counter()
        for r in home.rows:
            pr = AM.score(r, model_dict)
            b = AM.band(pr, model_dict["threshold_high_risk"])
            primary, also, _ = RX.team_rule(round(pr, 3), b, r)
            team[(b, primary or "no action")] += 1
            for a in also:
                team[(b, "also " + a)] += 1
            tmpl[(b, {"HIGH": RX.CALL, "MEDIUM": RX.PHARM}.get(b, "no action"))] += 1
        return ({f"{b} | {a}": n for (b, a), n in sorted(team.items())}, {f"{b} | {a}": n for (b, a), n in sorted(tmpl.items())})

    t_cur, m_cur = tally(am)
    t_10, m_10 = tally(am10)
    res["E8_team_rule"] = {"member": config.HOME_MEMBER, "records": home.n, "rule": RX.RULE_VERSION,
                           "model": am["charter"], "team_rule": t_cur, "template_rule": m_cur,
                           "team_rule_v10_model": t_10, "template_rule_v10_model": m_10}

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(res, indent=2))
    (OUT / "results.md").write_text(to_md(res, names))
    print((OUT / "results.md").read_text())


def to_md(r, names):
    L = [f"# Federation experiments: {r['consortium']}, charter v{r['charter_version']}",
         "", f"Generated by `python experiments/run_experiments.py`. FedAvg numbers are means over seeds {r['seeds']}. "
         "Accuracy is on each member's slice of neutral_eval.csv.", "",
         "| Member | Training rows | Base rate | Neutral-eval rows |", "|---|---|---|---|"]
    for n in names:
        L.append(f"| {n} | {r['training_rows_per_member'][n]} | {r['base_rate_per_member'][n]} | {r['neutral_eval_rows_per_member'][n]} |")
    e1 = r["E1_baselines"]
    L += ["", f"## E1 Baselines (FedAvg under the current charter, v{r['charter_version']}; v1.0 for comparison)", "",
          "| Member | Local only | FedAvg, current charter (5-seed mean) | FedAvg, v1.0 (5-seed mean) | Centralized | Current FedAvg minus local |", "|---|---|---|---|---|---|"]
    for n in names:
        x = e1["rows"][n]
        L.append(f"| {n} | {x['local_only']} | {x['fedavg']} | {x['fedavg_v10']} | {x['centralized']} | {x['gain_fedavg_minus_local']:+.4f} |")
    L.append(f"| overall | | {e1['fedavg_charter']['global_mean']} (sd {e1['fedavg_charter']['global_sd']}) | {e1['fedavg_v10']['global_mean']} | {e1['centralized_overall']} | |")
    for key, title in [("E2_privacy_cost", "E2 Privacy cost"), ("E3_attack_defense", "E3 Attack and defense")]:
        L += ["", f"## {title}", "", "| Setting | Overall | " + " | ".join(names) + " |", "|---|---|" + "---|" * len(names)]
        for lab, v in r[key].items():
            L.append(f"| {lab} | {v['global_mean']} | " + " | ".join(str(v['per_member_mean'][n]) for n in names) + " |")
        if key == "E2_privacy_cost":
            L += ["", "Cost versus no protection (positive = accuracy lost):", "",
                  "| Setting | Overall | " + " | ".join(names) + " |", "|---|---|" + "---|" * len(names)]
            for lab, v in r[key].items():
                c = v["cost_vs_no_protection"]
                L.append(f"| {lab} | {c['overall']:+.4f} | " + " | ".join(f"{c[n]:+.4f}" for n in names) + " |")
    e4 = r["E4_finetuning"]
    L += ["", "## E4 Local fine-tuning of the FedAvg model (seed 690)", "", "| Member | FedAvg | +1 epoch | +3 epochs |", "|---|---|---|---|"]
    for n in names:
        L.append(f"| {n} | {e4['fedavg_seed690'][n]} | {e4['finetune_1_epoch'][n]} | {e4['finetune_3_epoch'][n]} |")
    L += ["", "## E5 lives_alone and 30-day readmission", "",
          "| Member | Rows | Corr, all ages (approx se) | Rows 65+ | Corr, 65+ (approx se) | Rate 65+ alone | Rate 65+ not alone |", "|---|---|---|---|---|---|---|"]
    for n, v in r["E5_lives_alone"].items():
        L.append(f"| {n} | {v['rows']} | {v['corr_all_ages']} ({v['approx_se_all']}) | {v['rows_age_65_plus']} | {v['corr_age_65_plus']} ({v['approx_se_65_plus']}) | {v['readmit_rate_65_plus_lives_alone']} | {v['readmit_rate_65_plus_not_alone']} |")
    e6 = r["E6_floor_test"]
    L += ["", "## E6 Floor test", "", f"Worst member at seed 690: {e6['worst_member']} at {e6['worst_member_accuracy']}. "
          f"Charter floor {e6['charter_floor']}; headroom {e6['headroom']}. Any min_member_accuracy above {e6['blocks_at_floor_above']} blocks the gate.", ""]
    e7 = r["E7_privacy_attacks"]
    a = e7["reconstruction"]
    L += ["## E7 Privacy attacks", "",
          f"Reconstruction of {a['record_id']} ({a['member']}) from its single-record update: max error {a['plain_update_max_abs_error_sd']} sd "
          f"in plain mode; {a['masked_update_max_abs_error_sd']} sd from the masked update under secure aggregation.", "",
          "Membership inference (loss threshold; 0.5 = the attacker learns nothing):", "",
          "| Member | Rows each side | FedAvg, current charter | FedAvg, v1.0 | Local-only model |", "|---|---|---|---|---|"]
    for n, v in e7["membership_inference"].items():
        L.append(f"| {n} | {v['rows_each_side']} | {v['attack_accuracy_fedavg']} | {v['attack_accuracy_fedavg_v10']} | {v['attack_accuracy_local_only']} |")
    c = e7["chance_level_90_rows"]
    e8 = r["E8_team_rule"]
    e9 = r["E9_backdoor"]
    L += ["", f"Chance level at 90 rows per side (no members on either side, {c['draws']} draws): mean {c['mean']}, 95th percentile {c['p95']}, "
          f"99th {c['p99']}; share at or above Pinecrest's FedAvg result: {c['share_at_or_above_pinecrest_fedavg']} (current charter); "
          f"under v1.0, chance mean {c['v10_mean']} and share at or above Pinecrest's v1.0 result {c['v10_share_at_or_above_pinecrest']}.", ""]
    L += ["## E9 Backdoor attack", "", f"Trigger: {e9['trigger']} ({e9['trigger_units']}). Metric: {e9['metric']}.",
          f"Sign check: the model's weight must have the sign every member's own correlation agrees on, for {sorted(e9['sign_check_features'])}.", "",
          "| Setting | Clean accuracy | Worst member | Gate PASS (seeds) | Attack success, mean (max) | Worst attack success that PASSES the gate | Sign check flags | Rounds with a rejected update |",
          "|---|---|---|---|---|---|---|---|"]
    for k, v in e9["runs"].items():
        L.append(f"| {k} | {v['global_mean']} | {v['worst_member_mean']} | {v['gate_pass']} | {v['attack_success_mean']} ({v['attack_success_max']}) | "
                 f"{v['max_attack_success_among_gate_passes']} | {v['sign_check_flags']} | {v['rounds_with_rejection']} |")
    L.append("")
    e10 = r["E10_calibration"]
    tags = list(e10)
    L += ["## E10 Calibration (mean predicted risk minus actual rate; + means over-prediction)", "",
          "| Member | " + " | ".join(tags) + " |", "|---|" + "---|" * len(tags)]
    for n in names:
        L.append(f"| {n} | " + " | ".join(f"{e10[t][n]['mean_gap']:+.3f} (sd {e10[t][n]['sd']})" for t in tags) + " |")
    L.append("")
    L += [f"## E8 Recommendations over all {e8['records']} {e8['member']} records ({e8['rule']} against the template rule)", "",
          f"Current model: {e8['model']} (models/federated_model.json). v1.0 model: charter v1.0, seed 690.", "",
          "| Band and action | Team rule, current model | Template rule, current model | Team rule, v1.0 model | Template rule, v1.0 model |",
          "|---|---|---|---|---|"]
    keys = set(e8["team_rule"]) | set(e8["template_rule"]) | set(e8["team_rule_v10_model"]) | set(e8["template_rule_v10_model"])
    for k in sorted(keys):
        L.append(f"| {k.replace(' | ', ': ')} | {e8['team_rule'].get(k, 0)} | {e8['template_rule'].get(k, 0)} | "
                 f"{e8['team_rule_v10_model'].get(k, 0)} | {e8['template_rule_v10_model'].get(k, 0)} |")
    L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    main()
