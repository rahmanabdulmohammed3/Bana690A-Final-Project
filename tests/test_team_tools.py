"""Team tools for the predictive and prescriptive specialists, and the approval screen."""
from agent import policy as P
from agent import tools as T
import specialists.predictive  # noqa: F401  (registers the tools)
import specialists.prescriptive  # noqa: F401


def test_calibration_uses_neutral_eval_and_is_aggregate():
    r = T.call("calibration_check", {"member": "St. Brigid"})
    assert r["neutral_eval_rows"] > 0
    assert "records" not in r and "record_id" not in r
    assert abs(r["gap"] - (r["mean_predicted_risk"] - r["actual_rate"])) < 0.002


def test_what_if_moves_risk_without_writing():
    r = T.call("what_if", {"member": "Lakeshore General", "record_id": "LG-02374", "feature": "followup_scheduled", "value": 1})
    assert r["probability_before"] != r["probability_after"]
    assert "status" not in r  # nothing was done


def test_what_if_is_record_level_and_scoped():
    pol = P.load_policy()
    assert "what_if" in pol["record_level_tools"]
    d = P.check(pol, "what_if", {"member": "Harbor Children's and Adults", "record_id": "HC-00001", "feature": "age", "value": 70},
                {"calls_made": 0, "records_touched": set()})
    assert d.verdict == "refuse"


def test_focus_segment_recommends_and_does_not_act():
    r = T.call("recommend_focus_segment", {"member": "Lakeshore General", "segment": "ward"})
    assert r["focus"] in r["all_rates"] and r["outcome_rate"] == max(r["all_rates"].values())


def test_approval_screen_shows_decision_material():
    from agent.loop import decision_material
    m = decision_material({"member": "Lakeshore General", "record_id": "LG-02374"})
    assert "risk" in m and "top drivers" in m and "model" in m
