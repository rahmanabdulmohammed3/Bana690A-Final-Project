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


@T.tool("compare_driver_signs", "For one feature, its correlation with the outcome at every member, optionally only for patients "
        "at or above min_age. Flags members whose sign differs from the majority (a concept difference). Aggregate only.",
        T.obj_schema({"feature": ("string", "a feature from the data card, for example lives_alone"),
                      "min_age": ("integer", "optional: only patients this age or older")}, required=["feature"]), kind="analyze")
def compare_driver_signs(feature, min_age=None):
    if feature not in D.features():
        return {"error": f"{feature} is not a feature; choose from {D.features()}"}
    lab = D.label()
    rows = []
    for c in D.world().clients:
        sel = [r for r in c.rows if min_age is None or float(r["age"]) >= float(min_age)]
        x = np.array([float(r[feature]) for r in sel])
        y = np.array([int(r[lab]) for r in sel])
        if len(sel) < D.min_cell() or x.std() == 0 or y.std() == 0:
            rows.append({"member": c.name, "rows": len(sel), "correlation": None, "note": "too few rows or no variation"})
            continue
        rows.append({"member": c.name, "rows": len(sel), "correlation": round(float(np.corrcoef(x, y)[0, 1]), 3),
                     "approx_se": round(1 / np.sqrt(len(sel)), 3)})
    signs = [np.sign(r["correlation"]) for r in rows if r["correlation"]]
    majority = 1 if sum(s > 0 for s in signs) >= sum(s < 0 for s in signs) else -1
    minority = [r["member"] for r in rows if r["correlation"] and np.sign(r["correlation"]) != majority]
    return {"feature": feature, "min_age": min_age, "per_member": rows,
            "majority_sign": "+" if majority > 0 else "-", "members_against_the_majority": minority,
            "reading": "A member whose sign differs from the rest has a concept difference for this feature: the shared model "
                       "applies the majority's direction to it. Compare the gap to the standard errors before calling it real."}
