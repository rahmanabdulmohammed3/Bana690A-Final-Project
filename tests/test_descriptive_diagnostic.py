"""Team tools for the descriptive and diagnostic specialists."""
from agent import policy as P
from agent import tools as T
import specialists.descriptive  # noqa: F401  (registers the tools)
import specialists.diagnostic  # noqa: F401


def test_month_over_month_is_aggregate_and_consistent():
    r = T.call("compare_month_over_month", {"member": "Lakeshore General", "month": 11})
    assert abs(r["change"] - (r["rate"] - r["previous_month_rate"])) < 0.002
    assert "records" not in r


def test_driver_sign_finds_harbor_flip():
    r = T.call("driver_sign_across_members", {"feature": "lives_alone"})
    assert r["by_member"]["Harbor Children's and Adults"]["correlation"] < 0
    assert r["by_member"]["Lakeshore General"]["correlation"] > 0


def test_explain_change_returns_three_shifts():
    r = T.call("explain_change", {"member": "Lakeshore General", "month": 11})
    assert len(r["biggest_shifts"]) == 3


def test_new_tools_are_allowed_by_policy():
    pol = P.load_policy()
    for t in ("compare_month_over_month", "driver_sign_across_members", "explain_change"):
        assert t in pol["allowed_tools"]
