"""
DIAGNOSTIC SPECIALIST: why. Compares members and ranks drivers, still with aggregates only.

Working tools: compare_members, rank_drivers.
TODO for your team: explain_change (why did month X differ), segment_driver (which segment carries the gap).
"""
import numpy as np

from agent import tools as T
from . import _data as D


@T.tool("compare_members", "Compare two members: outcome rates and the features whose means differ most (in sd units).",
        T.obj_schema({"member_a": ("string", "first member"), "member_b": ("string", "second member")}), kind="analyze")
def compare_members(member_a, member_b):
    a, b = D.member(member_a), D.member(member_b)
    feats = D.features()
    diff = a.X_train.mean(axis=0) - b.X_train.mean(axis=0)      # standardized, so already in sd units
    order = np.argsort(-np.abs(diff))[:5]
    return {"member_a": {"name": member_a, "rows": a.n, "outcome_rate": round(float(a.y_train.mean()), 3)},
            "member_b": {"name": member_b, "rows": b.n, "outcome_rate": round(float(b.y_train.mean()), 3)},
            "largest_feature_differences_sd": [{"feature": feats[i], "a_minus_b_sd": round(float(diff[i]), 2)} for i in order],
            "reading": "A rate gap with small feature differences points to a base-rate (label) difference; large feature differences point to a different population."}


@T.tool("rank_drivers", "Within one member, which features move with the outcome (correlation with the label, sign and strength).",
        T.obj_schema({"member": ("string", "member name"), "top_k": ("integer", "how many features to return, default 5")}, required=["member"]), kind="analyze")
def rank_drivers(member, top_k=5):
    c = D.member(member)
    feats = D.features()
    y = c.y_train - c.y_train.mean()
    X = c.X_train - c.X_train.mean(axis=0)
    denom = (np.sqrt((X ** 2).sum(axis=0)) * np.sqrt((y ** 2).sum())) + 1e-9
    corr = (X * y[:, None]).sum(axis=0) / denom
    order = np.argsort(-np.abs(corr))[:int(top_k)]
    return {"member": member, "rows": c.n,
            "drivers": [{"feature": feats[i], "correlation_with_outcome": round(float(corr[i]), 3)} for i in order],
            "reading": "Compare the sign of a driver across members. A feature that is positive at every member but negative at one is a concept difference: the charter must decide what to do for that member."}


@T.tool("driver_sign_across_members", "For one feature, its correlation with the outcome at every member, to spot a member where the sign flips.",
        T.obj_schema({"feature": ("string", "a feature name, for example lives_alone")}), kind="analyze")
def driver_sign_across_members(feature):
    feats = list(D.features())
    if feature not in feats:
        return {"error": f"{feature} is not a feature; choose from {feats}"}
    j = feats.index(feature)
    out = {}
    for c in D.world().clients:
        x = c.X_train[:, j] - c.X_train[:, j].mean()
        y = c.y_train - c.y_train.mean()
        corr = float((x * y).sum() / ((np.sqrt((x ** 2).sum()) * np.sqrt((y ** 2).sum())) + 1e-9))
        out[c.name] = {"rows": c.n, "correlation": round(corr, 3)}
    signs = {1 if v["correlation"] > 0 else -1 for v in out.values()}
    return {"feature": feature, "by_member": out,
            "reading": "The sign differs between members: a concept difference to decide in the charter." if len(signs) > 1
            else "The sign is the same at every member."}


@T.tool("explain_change", "Why did one month differ from the month before at one member? Outcome rates plus the features whose average "
        "moved most between the two months (in standard deviations). Aggregate only.",
        T.obj_schema({"member": ("string", "member name"), "month": ("integer", "month 2 to 12")}), kind="analyze")
def explain_change(member, month):
    c = D.member(member)
    month = int(month)
    months = np.array([int(r["month"]) for r in c.rows])
    now, prev = months == month, months == month - 1
    if now.sum() == 0 or prev.sum() == 0:
        return {"error": f"no rows for month {month} or month {month - 1} at {member}"}
    feats = list(D.features())
    shift = c.X_train[now].mean(axis=0) - c.X_train[prev].mean(axis=0)
    order = np.argsort(-np.abs(shift))[:3]
    return {"member": member, "month": month, "rows_this_month": int(now.sum()), "rows_previous_month": int(prev.sum()),
            "rate": round(float(c.y_train[now].mean()), 3), "previous_month_rate": round(float(c.y_train[prev].mean()), 3),
            "biggest_shifts": [{"feature": feats[i], "shift_in_sd": round(float(shift[i]), 3)} for i in order],
            "reading": "A feature whose average moved a lot is a candidate explanation, not a proven cause. Check it with rank_drivers."}
