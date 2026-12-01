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
