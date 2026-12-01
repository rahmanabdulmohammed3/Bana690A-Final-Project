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


@T.decision_material
def approval_screen(name, args, history):
    """What the approver sees before an action runs: the record, the risk and why, how good the model is, the rule
    that chose the action, the alternatives, and what a 'no' does. Only for this specialist's action tools."""
    acts = {a["name"]: a for a in _actions()}
    if name not in acts:
        return []
    member, rid = args.get("member"), args.get("record_id")
    rec = next((h["result"] for h in reversed(history)
                if h["tool"] == "recommend_action" and h.get("status") == "allowed" and h["args"].get("record_id") == rid), None)
    source = "from recommend_action earlier in this task"
    if rec is None:
        rec = recommend_action(member, rid)
        source = "computed for this screen: no recommend_action ran for this record"
    if "error" in rec:
        return [("warning", rec["error"])]
    r = D.record(member, rid) or {}
    ctx = ", ".join(f"{c} {r[c]}" for c in (*D.world().segments, "month", "age") if c in r)
    m = M.load_model()
    lines = [
        ("record", f"{rid} at {member}" + (f": {ctx}" if ctx else "")),
        ("risk", f"probability {rec['probability']} of {D.label()}, band {rec['band']} (high-risk threshold {m['threshold_high_risk']}); {source}"),
        ("why", "; ".join(f"{d['feature']} = {d['value']} ({d['push']:+.2f})" for d in rec["drivers"])
                + "   [push on the log-odds: + raises risk]"),
        ("model", f"accuracy {m['neutral_test_accuracy']} overall, {m['per_member_accuracy'].get(member, 'n/a')} at {member}; "
                  f"gate {m['gate_decision']} under {m['charter']}"),
        ("rule", f"recommended {rec['recommended_action']}. {rec['rule']}"),
    ]
    alts = [f"{a['name']} ({'logged, no approval' if a['kind'] == 'logged' else 'needs approval'})"
            for a in acts.values() if a["name"] != name and a["kind"] in ("logged", "approval")]
    lines.append(("alternatives", "; ".join(alts + ["no action"])))
    lines.append(("if you say no", "the action does not run, the task stops, and the rejection is logged with this screen"))
    return lines
