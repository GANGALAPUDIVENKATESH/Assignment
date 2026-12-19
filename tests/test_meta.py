import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def test_tools_endpoint_lists_all_eight_with_schemas(client):
    tools = client.get("/tools").json()
    assert {t["name"] for t in tools} == {"list_students", "get_roadmap", "list_sessions", "get_progress", "search_faqs",
                                          "reschedule_session", "escalate_to_coach", "log_feedback"}
    for t in tools:
        assert len(t["description"]) > 60 and t["parameters"]["type"] == "object"
        for r in t["parameters"]["required"]:
            assert r in t["parameters"]["properties"]


def test_sample_calls_match(client):
    """Every example in data/sample_calls.json. Action tools: ids may differ, so compare keys that are fixed."""
    for ex in json.loads((DATA / "sample_calls.json").read_text()):
        client.post("/reset")
        got = client.post(f"/tools/{ex['tool']}", json=ex["request"]).json()
        want = ex["response"]
        if ex["tool"] == "search_faqs":
            assert got["ok"] and got["data"]["results"][0] == want["data"]["results"][0], ex["tool"]
        elif ex["tool"] in ("escalate_to_coach", "log_feedback"):
            k = "task" if ex["tool"] == "escalate_to_coach" else "feedback"
            assert got["ok"] and {a: b for a, b in got["data"][k].items() if not a.endswith("_id") or a != list(want["data"][k])[0]} \
                == {a: b for a, b in want["data"][k].items() if a != list(want["data"][k])[0]}
        else:
            assert got == want, ex["tool"]


def test_original_data_dir_is_never_modified(client, call):
    before = (DATA / "sessions.json").read_bytes()
    call("reschedule_session", "P014", "parent", session_id="S005", new_datetime="2026-12-28T17:30:00+05:30")
    assert (DATA / "sessions.json").read_bytes() == before


def test_corrupt_data_gives_error_not_a_guess(client, call, monkeypatch):
    from app import data_manager as dm
    (dm.STATE / "roadmaps.json").write_text("{broken")
    r = call("get_roadmap", "ST001", "teen", student_id="ST001")
    assert r["ok"] is False and r["error"]["code"] == "not_found"
    client.post("/reset")
    assert call("get_roadmap", "ST001", "teen", student_id="ST001")["ok"]
