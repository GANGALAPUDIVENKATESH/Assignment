from .conftest import code


def test_parent_sees_only_own_children(call):
    r = call("list_students", "P004", "parent")
    assert [s["student_id"] for s in r["data"]["students"]] == ["ST005", "ST006"]


def test_response_has_no_phone_or_parent_fields(call):
    s = call("list_students", "P001", "parent")["data"]["students"][0]
    assert set(s) == {"student_id", "name", "grade", "coach_id", "status"}


def test_teen_sees_only_self(call):
    assert [s["student_id"] for s in call("list_students", "ST003", "teen")["data"]["students"]] == ["ST003"]


def test_coach_sees_assigned_only(call):
    ids = [s["student_id"] for s in call("list_students", "C01", "coach")["data"]["students"]]
    assert ids == ["ST001", "ST002", "ST005", "ST008", "ST012"]


def test_name_filter_is_case_insensitive_and_cannot_widen_scope(call):
    r = call("list_students", "C03", "coach", name="AARAV")
    assert r["data"]["students"] == []          # both Aaravs belong to other coaches
    r = call("list_students", "C02", "coach", name="aarav")
    assert {s["student_id"] for s in r["data"]["students"]} == {"ST003", "ST011"}


def test_messy_name_is_cleaned(call):
    r = call("list_students", "P011", "parent")
    assert r["data"]["students"][0]["name"] == "Aarav Khanna"


def test_two_parents_share_one_student(call):
    for pid in ("P006", "P007"):
        assert call("list_students", pid, "parent")["data"]["students"][0]["student_id"] == "ST008"
