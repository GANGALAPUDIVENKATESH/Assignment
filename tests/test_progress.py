from .conftest import code


def test_inclusive_range_matches_sample(call):
    r = call("get_progress", "P012", "parent", student_id="ST012", **{"from": "2026-11-01", "to": "2026-12-21"})
    assert [e["log_id"] for e in r["data"]["entries"]] == ["L045", "L046", "L047", "L048"]


def test_boundaries_are_inclusive(call):
    r = call("get_progress", "P012", "parent", student_id="ST012", **{"from": "2026-12-05", "to": "2026-12-10"})
    assert [e["date"] for e in r["data"]["entries"]] == ["2026-12-05", "2026-12-10"]


def test_ddmmyyyy_dates_are_normalised(call):
    e = call("get_progress", "P002", "parent", student_id="ST002")["data"]["entries"]
    assert any(x["log_id"] == "L006" and x["date"] == "2026-12-17" for x in e)
    assert [x["date"] for x in e] == sorted(x["date"] for x in e)


def test_lowercase_student_id_in_data_is_found(call):
    assert any(e["log_id"] == "L010" for e in call("get_progress", "P003", "parent", student_id="ST003")["data"]["entries"])


def test_logged_by_not_exposed(call):
    assert all("logged_by" not in e for e in call("get_progress", "P001", "parent")["data"]["entries"])


def test_bad_dates(call):
    assert code(call("get_progress", "P001", "parent", **{"from": "17/12/2026"})) == "invalid_request"
    assert code(call("get_progress", "P001", "parent", **{"from": "2026-02-30"})) == "invalid_request"
    assert code(call("get_progress", "P001", "parent", **{"from": "2026-12-02", "to": "2026-12-01"})) == "invalid_request"


def test_student_with_no_entries_is_empty_list(call):
    assert call("get_progress", "P015", "parent", student_id="ST015")["data"]["entries"] == []
