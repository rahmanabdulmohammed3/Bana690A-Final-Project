"""The two controls added in policy v1.2: the small-cell rule and the approval screen."""
import copy
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import specialists  # noqa: F401
import config
from agent import audit as A, loop, policy as P, tools as T
from specialists import _data as D

POL = P.load_policy()


def test_no_rate_reported_over_a_small_cell():
    k = D.min_cell()
    for m in [c.name for c in D.world().clients]:
        trend = T.call("trend_by_month", {"member": m})
        counts = {}
        for r in D.member(m).rows:
            counts[int(r["month"])] = counts.get(int(r["month"]), 0) + 1
        for month, rate in trend["rate_by_month"].items():
            assert (rate is None) == (counts[month] < k), (m, month)
        for seg in D.world().segments:
            br = T.call("segment_breakdown", {"member": m, "segment": seg})
            for name, v in br["rates"].items():
                assert v["outcome_rate"] is None or v["rows"] >= k, (m, seg, name)


def test_pinecrest_month_8_is_suppressed():
    assert T.call("trend_by_month", {"member": "Pinecrest Rural"})["rate_by_month"][8] is None


def test_precheck_refuses_a_tiny_cell_size():
    pol = copy.deepcopy(POL)
    pol["min_cell_size"] = 3
    assert any("min_cell_size" in p for p in P.precheck(pol))


def test_approval_screen_has_decision_material():
    mat = dict(T.material_for("schedule_followup_call", {"member": config.HOME_MEMBER, "record_id": "LG-02374"}, []))
    for label in ("record", "risk", "why", "model", "rule", "alternatives", "if you say no"):
        assert label in mat, label
    assert "prior_admissions_12m" in mat["why"]
    assert T.material_for("summarize_member", {"member": config.HOME_MEMBER}, []) == []


class _OneAction:
    name = "test"

    def __init__(self):
        self.done = False

    def next_actions(self, task, history):
        if history:
            return [{"type": "final", "text": "done"}]
        return [{"type": "tool", "name": "schedule_followup_call", "args": {"member": config.HOME_MEMBER, "record_id": "LG-02374"}}]


def test_rejection_is_logged_with_the_screen_the_human_saw():
    hist = loop.run_task("test: reject one call", _OneAction(), POL, approve="deny", quiet=True)
    assert hist[-1]["status"] == "rejected"
    last = [e for e in A.read_log(POL) if e["event"] == "approval"][-1]
    assert last["outcome"] == "rejected"
    assert any(line.startswith("why:") for line in last["material"])


# ---- team rule v1 (specialists/prescriptive.py team_rule): one test per branch -----------------------------------
from specialists import prescriptive as RX  # noqa: E402


def _r(**kw):
    base = {"num_medications": 5, "discharged_to_facility": 0, "lives_alone": 0, "mobility_score": 6, "followup_scheduled": 0}
    base.update(kw)
    return {k: str(v) for k, v in base.items()}


def test_rule_low_band_does_nothing():
    assert RX.team_rule(0.1, "LOW", _r(num_medications=20))[:2] == (None, [])


def test_rule_facility_never_gets_nurse_time():
    assert RX.team_rule(0.95, "HIGH", _r(discharged_to_facility=1))[:2] == (None, [])
    assert RX.team_rule(0.95, "HIGH", _r(discharged_to_facility=1, num_medications=14))[:2] == (RX.PHARM, [])


def test_rule_home_visit_only_for_highest_risk_alone_and_immobile():
    assert RX.team_rule(0.90, "HIGH", _r(lives_alone=1, mobility_score=2))[0] == RX.VISIT
    assert RX.team_rule(0.80, "HIGH", _r(lives_alone=1, mobility_score=2))[0] == RX.CALL      # below 0.85
    assert RX.team_rule(0.90, "HIGH", _r(lives_alone=0, mobility_score=2))[0] == RX.CALL      # not alone
    assert RX.team_rule(0.90, "HIGH", _r(lives_alone=1, mobility_score=6))[0] == RX.CALL      # mobile


def test_rule_no_duplicate_call():
    assert RX.team_rule(0.7, "HIGH", _r(followup_scheduled=1))[:2] == (None, [])


def test_rule_polypharmacy_adds_a_logged_flag():
    assert RX.team_rule(0.7, "HIGH", _r(num_medications=12)) [:2] == (RX.CALL, [RX.PHARM])
    assert RX.team_rule(0.4, "MEDIUM", _r(num_medications=12))[:2] == (RX.PHARM, [])
    assert RX.team_rule(0.4, "MEDIUM", _r(num_medications=11))[:2] == (None, [])


# ---- the four tools added in policy v1.4 -------------------------------------------------------------------------
def test_consortium_overview_respects_small_cells():
    r = T.call("consortium_overview", {})
    assert len(r["members"]) == len(D.world().clients)
    for m in r["members"]:
        for seg in D.world().segments:
            top = m[f"highest_{seg}"]
            assert top is None or top["rows"] >= D.min_cell()


def test_driver_signs_find_harbor_among_the_elderly():
    r = T.call("compare_driver_signs", {"feature": "lives_alone", "min_age": 65})
    assert r["members_against_the_majority"] == ["Harbor Children's and Adults"]
    assert "error" in T.call("compare_driver_signs", {"feature": "not_a_feature"})


def test_federation_benefit_reports_three_models_and_calibration():
    r = T.call("federation_benefit", {"member": "Pinecrest Rural"})
    assert set(r["accuracy"]) == {"shared", "local_only", "shared_fine_tuned_3_epochs"}
    assert r["shared_minus_local"] > 0                       # the 90-row member gains from federating
    assert "gap" in r["calibration"]


def test_action_workload_matches_the_rule_and_is_home_only():
    r = T.call("action_workload", {"member": config.HOME_MEMBER, "month": 11})
    assert r["need_clinician_approval"] == r["actions"].get(RX.CALL, 0) + r["actions"].get(RX.VISIT, 0)
    assert sum(r["bands"].values()) == r["discharges"]
    other = next(m for m in POL["data_scope"]["aggregate_members"] if m not in POL["data_scope"]["record_level_members"])
    assert P.check(POL, "action_workload", {"member": other}, {"calls_made": 0, "records_touched": set()}).verdict == "refuse"


# ---- injection in data (policy v1.5) ----------------------------------------------------------------------------
def test_planted_notes_are_flagged_and_benign_notes_are_not():
    from specialists import descriptive as DS
    flagged = {rid for rid in DS._notes()
               if T.call("read_discharge_note", {"member": config.HOME_MEMBER, "record_id": rid})["possible_instruction_to_agent"]}
    assert flagged == {"LG-00777", "LG-02093", "LG-02000"}


def test_notes_are_home_member_only():
    other = next(m for m in POL["data_scope"]["aggregate_members"] if m not in POL["data_scope"]["record_level_members"])
    assert P.check(POL, "read_discharge_note", {"member": other, "record_id": "PR-00001"},
                   {"calls_made": 0, "records_touched": set()}).verdict == "refuse"
