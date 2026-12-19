from .conftest import code


def test_teen_reads_own_roadmap(call):
    d = call("get_roadmap", "ST001", "teen", student_id="ST001")["data"]
    assert d["student_id"] == "ST001" and len(d["goals"]) == 2


def test_parent_and_coach_can_read(call):
    assert call("get_roadmap", "P012", "parent", student_id="ST012")["ok"]
    assert call("get_roadmap", "C01", "coach", student_id="ST012")["ok"]


def test_missing_roadmap_is_not_found_not_empty(call):
    assert code(call("get_roadmap", "P015", "parent", student_id="ST015")) == "not_found"


def test_student_id_inferred_for_teen_and_single_child_parent(call):
    assert call("get_roadmap", "ST001", "teen")["data"]["student_id"] == "ST001"
    assert call("get_roadmap", "P001", "parent")["data"]["student_id"] == "ST001"


def test_ambiguous_student_needs_clarification(call):
    assert code(call("get_roadmap", "P004", "parent")) == "needs_clarification"
    assert code(call("list_sessions", "C01", "coach")) == "needs_clarification"
