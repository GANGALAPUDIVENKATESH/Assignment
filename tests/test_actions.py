import json
from .conftest import code

NEW = "2027-01-10T17:00:00+05:30"


def log():
    return [json.loads(l) for l in open("actions_log.jsonl") if l.strip()]


def starts(call, cid, role, sid):
    return {s["session_id"]: s["start"] for s in call("list_sessions", cid, role, student_id=sid)["data"]["sessions"]}


def test_reschedule_persists_and_is_logged(call):
    r = call("reschedule_session", "P014", "parent", session_id="S005", new_datetime="2026-12-28T17:30:00+05:30")
    assert r["data"]["session"]["start"] == "2026-12-28T17:30:00+05:30"
    assert starts(call, "P014", "parent", "ST014")["S005"] == "2026-12-28T17:30:00+05:30"
    assert starts(call, "C02", "coach", "ST014")["S005"] == "2026-12-28T17:30:00+05:30"
    e = log()[0]
    assert e["tool"] == "reschedule_session" and e["old_start"] == "2026-12-29T16:30:00+05:30"


def test_other_timezone_input_is_converted(call):
    r = call("reschedule_session", "P014", "parent", session_id="S005", new_datetime="2026-12-28T12:00:00Z")
    assert r["data"]["session"]["start"] == "2026-12-28T17:30:00+05:30"


def test_reset_restores_original(client, call):
    call("reschedule_session", "P014", "parent", session_id="S005", new_datetime=NEW)
    client.post("/reset")
    assert starts(call, "P014", "parent", "ST014")["S005"] == "2026-12-29T16:30:00+05:30"
    assert open("actions_log.jsonl").read() == ""


def test_other_family_cannot_reschedule(call):
    assert code(call("reschedule_session", "P002", "parent", session_id="S005", new_datetime=NEW)) == "forbidden"
    assert code(call("reschedule_session", "C01", "coach", session_id="S005", new_datetime=NEW)) == "forbidden"
    assert code(call("reschedule_session", "ST001", "teen", session_id="S005", new_datetime=NEW)) == "forbidden"


def test_assigned_coach_and_own_teen_can_reschedule(call):
    assert call("reschedule_session", "C02", "coach", session_id="S005", new_datetime=NEW)["ok"]
    assert call("reschedule_session", "ST001", "teen", session_id="S001", new_datetime=NEW)["ok"]


def test_unknown_session(call):
    assert code(call("reschedule_session", "P014", "parent", session_id="S999", new_datetime=NEW)) == "not_found"


def test_missing_args(call):
    assert code(call("reschedule_session", "P014", "parent", new_datetime=NEW)) == "invalid_request"
    assert code(call("reschedule_session", "P014", "parent", session_id="S005")) == "invalid_request"


def test_bad_datetimes(call):
    for bad in ("tomorrow", "2026-13-40T10:00:00+05:30", "2027-01-10T17:00:00", "2027-01-10", 12345):
        assert code(call("reschedule_session", "P014", "parent", session_id="S005", new_datetime=bad)) == "invalid_request"


def test_past_cancelled_and_completed_sessions_refused(call):
    assert code(call("reschedule_session", "P002", "parent", session_id="S006", new_datetime=NEW)) == "invalid_request"  # stale 'scheduled' in the past
    assert code(call("reschedule_session", "P005", "parent", session_id="S009", new_datetime=NEW)) == "invalid_request"  # cancelled
    assert code(call("reschedule_session", "P011", "parent", session_id="S053", new_datetime=NEW)) == "invalid_request"  # completed


def test_less_than_12_hours_notice_refused(call):
    assert code(call("reschedule_session", "P008", "parent", session_id="S007", new_datetime=NEW)) == "invalid_request"


def test_new_time_too_soon_or_in_the_past(call):
    assert code(call("reschedule_session", "P014", "parent", session_id="S005", new_datetime="2026-12-21T15:00:00+05:30")) == "invalid_request"
    assert code(call("reschedule_session", "P014", "parent", session_id="S005", new_datetime="2026-01-01T15:00:00+05:30")) == "invalid_request"


def test_winter_break_boundaries(call):
    for d in ("2026-12-30T17:00:00+05:30", "2027-01-03T17:00:00+05:30"):
        assert code(call("reschedule_session", "P014", "parent", session_id="S005", new_datetime=d)) == "invalid_request"
    assert call("reschedule_session", "P014", "parent", session_id="S005", new_datetime="2026-12-29T17:00:00+05:30")["ok"]
    assert call("reschedule_session", "P014", "parent", session_id="S005", new_datetime="2027-01-04T17:00:00+05:30")["ok"]


def test_paused_student_cannot_reschedule(call):
    # No paused student has an upcoming session in the data, so pause ST014 in the working copy.
    from app import data_manager as dm
    studs = json.loads((dm.STATE / "students.json").read_text())
    for st in studs:
        if st["student_id"] == "ST014":
            st["status"] = "paused"
    (dm.STATE / "students.json").write_text(json.dumps(studs))
    assert code(call("reschedule_session", "P014", "parent", session_id="S005", new_datetime=NEW)) == "invalid_request"


def test_conflict_with_students_own_session(call):
    # ST001 has S001 (22 Dec 18:00) and S016 (5 Jan 17:30); moving S001 to overlap S016 is refused
    r = call("reschedule_session", "P001", "parent", session_id="S001", new_datetime="2027-01-05T17:45:00+05:30")
    assert code(r) == "invalid_request" and "S016" in r["error"]["message"]


def test_back_to_back_is_not_a_conflict(call):
    assert call("reschedule_session", "P001", "parent", session_id="S001", new_datetime="2027-01-05T18:15:00+05:30")["ok"]


def test_conflict_with_mentors_other_student(call):
    # S002 (ST005) is with M01 on 26 Dec 16:00; S001 (ST001) is also M01.
    r = call("reschedule_session", "P001", "parent", session_id="S001", new_datetime="2026-12-26T16:30:00+05:30")
    assert code(r) == "invalid_request" and "S002" in r["error"]["message"]


def test_same_time_is_refused(call):
    assert code(call("reschedule_session", "P001", "parent", session_id="S001", new_datetime="2026-12-22T18:00:00+05:30")) == "invalid_request"


def test_monthly_limit_of_three(call):
    times = ["2026-12-27T11:00:00+05:30", "2026-12-28T11:00:00+05:30", "2026-12-29T11:00:00+05:30"]
    sess = [s["session_id"] for s in call("list_sessions", "P001", "parent", student_id="ST001", status="upcoming")["data"]["sessions"]]
    # ST001 has only two upcoming sessions: move one three times instead
    for t in times:
        assert call("reschedule_session", "P001", "parent", session_id=sess[0], new_datetime=t)["ok"]
    assert code(call("reschedule_session", "P001", "parent", session_id=sess[0], new_datetime="2026-12-29T13:00:00+05:30")) == "invalid_request"


def test_multi_call_sequence_reschedule_then_read_then_conflict(call):
    call("reschedule_session", "P001", "parent", session_id="S001", new_datetime="2027-01-06T10:00:00+05:30")
    assert starts(call, "ST001", "teen", "ST001")["S001"] == "2027-01-06T10:00:00+05:30"
    # the slot S001 vacated is now free for ST005's S002? (same mentor M01): move S002 there
    assert call("reschedule_session", "P004", "parent", session_id="S002", new_datetime="2026-12-22T18:00:00+05:30")["ok"]


def test_escalate_creates_task_for_assigned_coach(call):
    r = call("escalate_to_coach", "P009", "parent", student_id="ST009", reason="mentor_change", summary="Clashes with football.")
    t = r["data"]["task"]
    assert t["coach_id"] == "C02" and t["student_id"] == "ST009" and t["task_id"] == "T-0001"
    assert log()[0]["summary"] == "Clashes with football."
    r2 = call("escalate_to_coach", "P009", "parent", student_id="ST009", reason="academic", summary="Needs help.")
    assert r2["data"]["task"]["task_id"] == "T-0002"


def test_escalate_rules(call):
    assert code(call("escalate_to_coach", "C02", "coach", student_id="ST009", reason="x", summary="y")) == "forbidden"
    assert code(call("escalate_to_coach", "P009", "parent", student_id="ST009", summary="y")) == "invalid_request"
    assert code(call("escalate_to_coach", "P009", "parent", student_id="ST009", reason="x")) == "invalid_request"
    assert code(call("escalate_to_coach", "P009", "parent", student_id="ST001", reason="x", summary="y")) == "forbidden"


def test_duplicate_escalation_refused(call):
    a = dict(student_id="ST009", reason="mentor_change", summary="Same text")
    assert call("escalate_to_coach", "P009", "parent", **a)["ok"]
    assert code(call("escalate_to_coach", "P009", "parent", **a)) == "invalid_request"
    assert len(log()) == 1


def test_feedback_logged(call):
    r = call("log_feedback", "ST010", "teen", student_id="ST010", text="The last workshop was too fast.")
    assert r["data"]["feedback"] == {"feedback_id": "FB-0001", "student_id": "ST010"}
    e = log()[0]
    assert e["tool"] == "log_feedback" and e["role"] == "teen" and e["text"].startswith("The last")


def test_feedback_validation(call):
    assert code(call("log_feedback", "ST010", "teen", student_id="ST010", text="  ")) == "invalid_request"
    assert code(call("log_feedback", "ST010", "teen", student_id="ST010", text="x" * 2001)) == "invalid_request"
    assert code(call("log_feedback", "ST010", "teen", student_id="ST011", text="hi")) == "forbidden"
    assert open("actions_log.jsonl").read() == ""


def test_coach_may_log_feedback_for_assigned_student(call):
    assert call("log_feedback", "C03", "coach", student_id="ST010", text="Great progress.")["ok"]
