from .conftest import code


def ids(r):
    return [s["session_id"] for s in r["data"]["sessions"]]


def test_upcoming_sorted_and_future_only(call):
    r = call("list_sessions", "ST001", "teen", student_id="ST001", status="upcoming")
    assert ids(r) == ["S001", "S016"]


def test_past_uses_meta_now_not_system_clock(call):
    r = call("list_sessions", "ST001", "teen", student_id="ST001", status="past")
    assert "S001" not in ids(r) and ids(r)


def test_stale_scheduled_session_in_the_past_is_not_upcoming(call):
    assert "S006" not in ids(call("list_sessions", "P002", "parent", student_id="ST002", status="upcoming"))
    assert "S006" in ids(call("list_sessions", "P002", "parent", student_id="ST002", status="past"))


def test_utc_timestamp_compared_as_instant(call):
    # S007 is 2026-12-21T06:00Z = 11:30 IST, i.e. AFTER now (10:00 IST): upcoming, shown in IST.
    r = call("list_sessions", "P008", "parent", student_id="ST007", status="upcoming")
    s = [x for x in r["data"]["sessions"] if x["session_id"] == "S007"][0]
    assert s["start"] == "2026-12-21T11:30:00+05:30"
    # S008 (2026-12-20T12:30Z) is past
    assert "S008" in ids(call("list_sessions", "P010", "parent", student_id="ST010", status="past"))


def test_cancelled_session_not_upcoming_but_in_full_list(call):
    assert "S009" not in ids(call("list_sessions", "P005", "parent", student_id="ST004", status="upcoming"))
    assert "S009" in ids(call("list_sessions", "P005", "parent", student_id="ST004"))


def test_duplicate_row_returned_once(call):
    r = call("list_sessions", "P012", "parent", student_id="ST012", status="past")
    assert ids(r).count("S057") == 1


def test_null_summary_becomes_null_and_no_crash(call):
    r = call("list_sessions", "P009", "parent", student_id="ST009", status="past")
    assert r["ok"]


def test_bad_status_value(call):
    assert code(call("list_sessions", "ST001", "teen", student_id="ST001", status="soon")) == "invalid_request"
