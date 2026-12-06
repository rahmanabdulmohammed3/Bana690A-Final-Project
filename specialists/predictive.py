"""
PREDICTIVE SPECIALIST: what will happen. The federated model as a tool, with its card facts attached.

Working tools: model_card_facts, predict_record, rank_records_by_risk.
TODO for your team: calibration_check per member (predicted vs actual rate on neutral_eval), what_if (change one feature).
"""
import numpy as np

from agent import model as M
from agent import tools as T
from . import _data as D


def _m():
    return M.load_model()


@T.tool("model_card_facts", "Provenance of the federated model: members, charter, gate decision, accuracy overall and per member, prohibited uses.",
        T.obj_schema({}), kind="read")
def model_card_facts():
    m = _m()
    return {k: m[k] for k in ("model_name", "charter", "gate_decision", "neutral_test_accuracy", "per_member_accuracy", "intended_use", "prohibited_uses", "threshold_high_risk")}


@T.tool("predict_record", "Probability of the outcome for ONE record of a member, with band and top drivers. Record-level: scope applies.",
        T.obj_schema({"member": ("string", "the member that holds the record"), "record_id": ("string", "the record's id, for example LG-00042")}), kind="model")
def predict_record(member, record_id):
    r = D.record(member, record_id)
    if r is None:
        return {"error": f"no record {record_id} at {member}"}
    m = _m()
    p = M.score(r, m)
    return {"member": member, "record_id": record_id, "probability": round(p, 3), "band": M.band(p, m["threshold_high_risk"]),
            "threshold": m["threshold_high_risk"], "drivers": M.top_drivers(r, m), "model": m["model_name"],
            "model_neutral_test_accuracy": m["neutral_test_accuracy"]}


@T.tool("rank_records_by_risk", "The top_k highest-risk records of a member, optionally restricted to one month. Record-level: scope applies.",
        T.obj_schema({"member": ("string", "member name"), "top_k": ("integer", "how many records, default 5"), "month": ("integer", "1 to 12, optional")}, required=["member"]), kind="model")
def rank_records_by_risk(member, top_k=5, month=None):
    c = D.member(member)
    m = _m()
    w = np.array(m["weights"])
    probs = 1 / (1 + np.exp(-(c.X_train @ w + m["bias"])))
    idx = [i for i in range(c.n) if month is None or int(c.rows[i]["month"]) == int(month)]
    idx.sort(key=lambda i: -probs[i])
    top = idx[:int(top_k)]
    return {"member": member, "month": month, "considered": len(idx),
            "records": [{"record_id": c.ids[i], "probability": round(float(probs[i]), 3), "band": M.band(float(probs[i]), m["threshold_high_risk"])} for i in top],
            "high_risk_share": round(float((probs[idx] >= m["threshold_high_risk"]).mean()), 3) if idx else None}


@T.tool("calibration_check", "Is the shared model calibrated for one member? Mean predicted risk versus the actual rate on that member's slice of the neutral evaluation set. Aggregate only.",
        T.obj_schema({"member": ("string", "member name")}), kind="analyze")
def calibration_check(member):
    w = D.world()
    names = [c.name for c in w.clients]
    if member not in names:
        return {"error": f"unknown member {member}; choose from {names}"}
    Xt, yt = w.test_for(names.index(member))
    m = _m()
    probs = 1 / (1 + np.exp(-(Xt @ np.array(m["weights"]) + m["bias"])))
    predicted, actual = float(probs.mean()), float(yt.mean())
    accuracy = float(((probs >= m["threshold_high_risk"]) == yt).mean())
    gap = predicted - actual
    return {"member": member, "neutral_eval_rows": int(len(yt)), "mean_predicted_risk": round(predicted, 3),
            "actual_rate": round(actual, 3), "gap": round(gap, 3), "accuracy_on_slice": round(accuracy, 3),
            "verdict": "over-predicts" if gap > 0.03 else "under-predicts" if gap < -0.03 else "well calibrated (within 3 points)",
            "model": m["model_name"], "charter": m["charter"],
            "reading": "Positive gap: the model overstates risk here. Negative: it understates it. Measured on the neutral evaluation set."}


@T.tool("what_if", "Change ONE feature of ONE record and report how the predicted risk and band move. Hypothetical: nothing is written. Record-level: scope applies.",
        T.obj_schema({"member": ("string", "the member that holds the record"), "record_id": ("string", "record id, for example LG-02374"),
                      "feature": ("string", "a feature name, for example followup_scheduled"), "value": ("number", "the new value in human units")}),
        kind="model")
def what_if(member, record_id, feature, value):
    r = D.record(member, record_id)
    if r is None:
        return {"error": f"no record {record_id} at {member}"}
    m = _m()
    if feature not in m["features"]:
        return {"error": f"{feature} is not a model feature; choose from {m['features']}"}
    before = M.score(r, m)
    changed = dict(r)
    changed[feature] = value
    after = M.score(changed, m)
    t = m["threshold_high_risk"]
    return {"member": member, "record_id": record_id, "feature": feature, "from": r[feature], "to": value,
            "probability_before": round(before, 3), "probability_after": round(after, 3), "change": round(after - before, 3),
            "band_before": M.band(before, t), "band_after": M.band(after, t),
            "caution": "Association in the model, not a proven cause. Use it to discuss options, not to decide care."}
