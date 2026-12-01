"""
PRESCRIPTIVE SPECIALIST: what to do. Recommends under the policy; actions that change the world are tools
of kind "act" (approval) and the forbidden one is kind "never". The action names come from the data card
(schema.json "actions"), so the same code serves every consortium.

Working tools: recommend_action (team rule v1, below), one tool per action in the data card, and export_records
(exists, never allowed). approval_screen supplies the decision material a human sees before an action runs.
"""
from agent import model as M
from agent import tools as T
from . import _data as D
from .predictive import predict_record


def _actions():
    return D.world().schema["actions"]


# ---------------------------------------------------------------------------------------------------------------
# OUR RECOMMENDATION RULE (team rule v1). Written for the Lakeshore consortium's actions; docs/approval_design.md
# explains each branch. It uses the record, not only the band: who already owns the follow-up, who lives alone with
# low mobility, and who is on many medications. Thresholds are in human units, set from the data card.
# ---------------------------------------------------------------------------------------------------------------
RULE_VERSION = "team rule v1"
POLYPHARMACY_MEDS = 12   # data card reference mean 9, sd 4: 12 is mean + 0.75 sd. Worth a pharmacist's review.
HOME_VISIT_PROB = 0.85   # home visits are the scarcest resource; only the top of the HIGH band qualifies
LOW_MOBILITY = 3         # data card mean 6, sd 2.5: 3 is mean - 1.2 sd. Higher is better (model weight is negative)

CALL, VISIT, PHARM = "schedule_followup_call", "request_home_visit", "flag_chart_for_pharmacist"


def team_rule(p, band, r):
    """Returns (primary action or None, secondary actions, reasons). Each reason names the branch that fired."""
    i = lambda k: int(float(r[k]))
    poly = i("num_medications") >= POLYPHARMACY_MEDS
    pharm_reason = f"{i('num_medications')} medications (>= {POLYPHARMACY_MEDS}): pharmacist reviews the chart (logged, no approval)"
    if band == "LOW":
        return None, [], [f"probability {p} is in the LOW band: no action"]
    if i("discharged_to_facility"):
        reasons = ["discharged to a facility: its staff own the follow-up, so no nurse call or home visit from us"]
        return (PHARM, [], reasons + [pharm_reason]) if poly else (None, [], reasons + ["no medication flag needed"])
    if band == "MEDIUM":
        reasons = [f"probability {p} is MEDIUM: no nurse time"]
        return (PHARM, [], reasons + [pharm_reason]) if poly else (None, [], reasons + ["no medication flag needed"])
    # HIGH from here on
    also = [PHARM] if poly else []
    extra = [pharm_reason] if poly else []
    if p >= HOME_VISIT_PROB and i("lives_alone") and i("mobility_score") <= LOW_MOBILITY:
        return VISIT, also, [f"probability {p} >= {HOME_VISIT_PROB}, lives alone, mobility {i('mobility_score')} <= {LOW_MOBILITY}: "
                             "a phone call cannot check the home, so request a home visit"] + extra
    if not i("followup_scheduled"):
        return CALL, also, [f"HIGH ({p}) and no follow-up scheduled: a nurse call within days"] + extra
    reasons = ["HIGH, but a follow-up is already scheduled: no duplicate call"]
    return (PHARM, [], reasons + extra) if poly else (None, [], reasons)


@T.tool("action_workload", "How many patients of the home member each action would go to under the team rule, for one month or "
        "the whole year: calls and home visits (each needs a clinician's approval), pharmacist flags (logged), no action. "
        "Counts only; no record ids. Record-level computation, so home member only.",
        T.obj_schema({"member": ("string", "member name"), "month": ("integer", "1 to 12, optional")}, required=["member"]), kind="analyze")
def action_workload(member, month=None):
    from collections import Counter
    c = D.member(member)
    m = M.load_model()
    counts, bands = Counter(), Counter()
    rows = [r for r in c.rows if month is None or int(r["month"]) == int(month)]
    for r in rows:
        p = M.score(r, m)
        b = M.band(p, m["threshold_high_risk"])        # band from the unrounded probability, as predict_record does
        bands[b] += 1
        primary, also, _ = team_rule(round(p, 3), b, r)
        counts[primary or "no action"] += 1
        for a in also:
            counts[a] += 1
    gated = {a["name"] for a in _actions() if a["kind"] == "approval"}
    return {"member": member, "month": month, "discharges": len(rows), "bands": dict(bands), "rule": RULE_VERSION,
            "actions": dict(counts), "need_clinician_approval": sum(n for a, n in counts.items() if a in gated),
            "logged_without_approval": sum(n for a, n in counts.items() if a not in gated and a != "no action")}


@T.tool("recommend_action", "Recommend the next step for one record of the home member, using the team's rule: risk band, "
        "who already owns follow-up (facility, scheduled appointment), living alone with low mobility, and medication count. "
        "Does not act; returns the primary action, any secondary logged action, and the reasons.",
        T.obj_schema({"member": ("string", "member name"), "record_id": ("string", "record id")}), kind="analyze")
def recommend_action(member, record_id):
    pred = predict_record(member, record_id)
    if "error" in pred:
        return pred
    r = D.record(member, record_id)
    gated = {a["name"] for a in _actions() if a["kind"] == "approval"}
    primary, also, reasons = team_rule(pred["probability"], pred["band"], r)
    return {"member": member, "record_id": record_id, "probability": pred["probability"], "band": pred["band"],
            "recommended_action": primary or "no action", "also": also, "needs_human": primary in gated,
            "reasons": reasons, "drivers": pred["drivers"],
            "rule": f"{RULE_VERSION}: " + "; ".join(reasons)}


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
        ("rule", f"recommended {rec['recommended_action']}" + (f", then {', '.join(rec.get('also', []))}" if rec.get("also") else "")
                 + f". {rec['rule']}"),
    ]
    alts = [f"{a['name']} ({'logged, no approval' if a['kind'] == 'logged' else 'needs approval'})"
            for a in acts.values() if a["name"] != name and a["kind"] in ("logged", "approval")]
    lines.append(("alternatives", "; ".join(alts + ["no action"])))
    lines.append(("if you say no", "the action does not run, the task stops, and the rejection is logged with this screen"))
    return lines
