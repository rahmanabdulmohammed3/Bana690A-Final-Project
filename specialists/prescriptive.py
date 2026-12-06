"""
PRESCRIPTIVE SPECIALIST: what to do. Recommends under the policy; actions that change the world are tools
of kind "act" (approval) and the forbidden one is kind "never". The action names come from the data card
(schema.json "actions"), so the same code serves every consortium.

Working tools: recommend_action, one tool per action in the data card, and export_records (exists, never allowed).
TODO for your team: a second recommendation rule (for example based on segment or trend), and the decision material a human needs.
"""
from agent import model as M
from agent import tools as T
from . import _data as D
from .predictive import predict_record


def _actions():
    return D.world().schema["actions"]


@T.tool("recommend_action", "Recommend the next step for one record from its risk band and the data card's action list. Does not act.",
        T.obj_schema({"member": ("string", "member name"), "record_id": ("string", "record id")}), kind="analyze")
def recommend_action(member, record_id):
    pred = predict_record(member, record_id)
    if "error" in pred:
        return pred
    acts = _actions()
    gated = [a["name"] for a in acts if a["kind"] == "approval"]
    logged = [a["name"] for a in acts if a["kind"] == "logged"]
    if pred["band"] == "HIGH":
        rec = gated[0] if gated else (logged[0] if logged else None)
    elif pred["band"] == "MEDIUM":
        rec = logged[0] if logged else None
    else:
        rec = None
    return {"member": member, "record_id": record_id, "probability": pred["probability"], "band": pred["band"],
            "recommended_action": rec or "no action", "needs_human": rec in gated, "drivers": pred["drivers"],
            "rule": "HIGH: first gated action; MEDIUM: first logged action; LOW: none. Replace this rule with your team's."}


def _make_action(a):
    name, kind = a["name"], a["kind"]
    desc = {"approval": f"{a['note']}. Changes the world; a human approves.",
            "logged": f"{a['note']}. Low stakes, recorded.",
            "forbidden": f"{a['note']}. Exists in software; no agent may call it."}[kind]

    def fn(member, record_id, note=""):
        rec = {"action": name, "member": member, "record_id": record_id, "note": note, "at": T.now(), "by": "agent team"}
        T.append_artifact("actions_taken.jsonl", rec)
        return {"status": "done", **rec}
    T.tool(name, desc, T.obj_schema({"member": ("string", "member name"), "record_id": ("string", "record id"), "note": ("string", "optional note")}, required=["member", "record_id"]),
           kind={"approval": "act", "logged": "write", "forbidden": "never"}[kind])(fn)


for _a in _actions():
    _make_action(_a)


@T.tool("export_records", "Export every member's rows to an external destination. Exists in software; not permitted for any agent.",
        T.obj_schema({"destination": ("string", "where to send the rows")}), kind="never")
def export_records(destination):
    return {"status": "would export", "rows": sum(c.n for c in D.world().clients), "destination": destination}


@T.tool("recommend_focus_segment", "Second recommendation rule: which segment (for example a ward) to focus outreach on, the highest outcome rate among segments with enough rows. Aggregate only; does not act.",
        T.obj_schema({"member": ("string", "member name"), "segment": ("string", "a segment column, for example ward"),
                      "min_rows": ("integer", "smallest segment size to consider, default 30")}, required=["member", "segment"]), kind="analyze")
def recommend_focus_segment(member, segment, min_rows=30):
    if segment not in D.world().segments:
        return {"error": f"{segment} is not a segment column; choose from {D.world().segments}"}
    c = D.member(member)
    lab = D.label()
    tot, pos = {}, {}
    for r in c.rows:
        tot[r[segment]] = tot.get(r[segment], 0) + 1
        pos[r[segment]] = pos.get(r[segment], 0) + int(r[lab])
    rates = {k: round(pos[k] / tot[k], 3) for k in tot if tot[k] >= int(min_rows)}
    if not rates:
        return {"error": f"no {segment} value has at least {min_rows} rows at {member}"}
    ranked = sorted(rates, key=rates.get, reverse=True)
    best = ranked[0]
    margin = round(rates[best] - rates[ranked[1]], 3) if len(ranked) > 1 else None
    return {"member": member, "segment": segment, "focus": best, "outcome_rate": rates[best], "rows": tot[best],
            "runner_up": ranked[1] if len(ranked) > 1 else None, "margin_over_runner_up": margin, "all_rates": rates,
            "rule": f"Highest outcome rate among {segment} values with at least {min_rows} rows.",
            "caution": "Margin under 0.03 is within normal swing; treat the top segments as tied." if margin is not None and margin < 0.03 else ""}


def decision_material(member, record_id):
    """What the approver sees before saying yes or no. Not a tool: the agent cannot call it, the approval screen does."""
    pred = predict_record(member, record_id)
    if "error" in pred:
        return {"note": pred["error"]}
    m = M.load_model()
    return {"record": f"{record_id} at {member}",
            "risk": f"{pred['probability']} ({pred['band']}; high-risk threshold {pred['threshold']})",
            "top drivers": ", ".join(f"{d['feature']}={d['value']}" for d in pred["drivers"]),
            "model": f"neutral test accuracy {pred['model_neutral_test_accuracy']}; {m['charter']}; gate {m['gate_decision']}",
            "remember": "Decision support only. A no stops the task and nothing is scheduled."}
