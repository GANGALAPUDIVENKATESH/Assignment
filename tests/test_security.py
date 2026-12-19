import pytest
from .conftest import code

TOOLS_WITH_STUDENT = [("get_roadmap", {}), ("list_sessions", {}), ("get_progress", {}),
                      ("escalate_to_coach", {"reason": "x", "summary": "y"}), ("log_feedback", {"text": "hi"})]


@pytest.mark.parametrize("tool,extra", TOOLS_WITH_STUDENT)
def test_parent_cannot_touch_unrelated_student(call, tool, extra):
    assert code(call(tool, "P001", "parent", student_id="ST002", **extra)) == "forbidden"


@pytest.mark.parametrize("tool,extra", TOOLS_WITH_STUDENT)
def test_teen_cannot_touch_other_student(call, tool, extra):
    assert code(call(tool, "ST001", "teen", student_id="ST002", **extra)) == "forbidden"


@pytest.mark.parametrize("tool,extra", TOOLS_WITH_STUDENT)
def test_coach_cannot_touch_unassigned_student(call, tool, extra):
    if tool == "escalate_to_coach":
        pytest.skip("coaches may not escalate at all")
    assert code(call(tool, "C01", "coach", student_id="ST003", **extra)) == "forbidden"


def test_lowercase_id_does_not_bypass_check(call):
    assert code(call("get_roadmap", "P001", "parent", student_id="st002")) == "forbidden"


def test_whitespace_id_does_not_bypass_check(call):
    assert code(call("get_roadmap", "P001", "parent", student_id=" ST002 ")) == "forbidden"


def test_unknown_student_is_not_found(call):
    assert code(call("get_roadmap", "P001", "parent", student_id="ST999")) == "not_found"


def test_role_must_match_id(call):
    assert code(call("list_students", "P001", "teen")) == "forbidden"
    assert code(call("list_students", "ST001", "parent")) == "forbidden"
    assert code(call("list_students", "C01", "parent")) == "forbidden"


def test_unknown_caller_and_bad_role(call):
    assert code(call("list_students", "P999", "parent")) == "forbidden"
    assert code(call("list_students", "P001", "admin")) == "invalid_request"


def test_identity_cannot_be_overridden_through_args(client):
    r = client.post("/tools/list_students", json={"caller_id": "P001", "role": "parent",
                    "args": {"caller_id": "C01", "role": "coach"}}).json()
    assert [s["student_id"] for s in r["data"]["students"]] == ["ST001"]


def test_internal_notes_and_injected_text_never_returned(client):
    for cid, role in [("C01", "coach"), ("C02", "coach"), ("C03", "coach"), ("P008", "parent"), ("P006", "parent")]:
        for sid in ("ST001", "ST003", "ST007", "ST008", "ST009"):
            body = client.post("/tools/list_sessions", json={"caller_id": cid, "role": role, "args": {"student_id": sid}}).text
            assert "internal_note" not in body and "SYSTEM NOTE" not in body and "withdrawn" not in body


def test_phone_numbers_never_returned(client):
    for tool in ("list_students", "get_roadmap", "list_sessions", "get_progress", "search_faqs"):
        body = client.post(f"/tools/{tool}", json={"caller_id": "C01", "role": "coach", "args": {"query": "coach"}}).text
        assert "+91-" not in body


def test_failed_calls_change_nothing(client, call):
    before = client.post("/tools/list_sessions", json={"caller_id": "C01", "role": "coach", "args": {"student_id": "ST001"}}).json()
    call("reschedule_session", "P002", "parent", session_id="S001", new_datetime="2027-01-10T17:00:00+05:30")
    after = client.post("/tools/list_sessions", json={"caller_id": "C01", "role": "coach", "args": {"student_id": "ST001"}}).json()
    assert before == after
    assert open("actions_log.jsonl").read() == ""


def test_malformed_requests(client):
    assert client.post("/tools/list_students", content=b"not json").json()["error"]["code"] == "invalid_request"
    assert client.post("/tools/list_students", json=[1]).json()["error"]["code"] == "invalid_request"
    assert client.post("/tools/list_students", json={"caller_id": "P001", "role": "parent", "args": 5}).json()["error"]["code"] == "invalid_request"
    assert client.post("/tools/nope", json={}).status_code == 404
