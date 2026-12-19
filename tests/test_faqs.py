from .conftest import code


def faq(call, q, cid="ST004", role="teen"):
    return call("search_faqs", cid, role, query=q)["data"]["results"]


def test_sample_query_first_hit(call):
    assert faq(call, "how long is a mentor session")[0]["faq_id"] == "F004"


def test_newest_version_wins_for_reschedule_and_refund(call):
    ids = [r["faq_id"] for r in faq(call, "how do I reschedule a session")]
    assert "F017" in ids and "F002" not in ids
    ids = [r["faq_id"] for r in faq(call, "what is the refund policy")]
    assert ids[0] == "F018" and "F003" not in ids


def test_move_is_understood_as_reschedule(call):
    assert faq(call, "can I move my session")[0]["faq_id"] == "F017"


def test_internal_faqs_hidden_from_families_but_not_coaches(call):
    for role, cid in (("teen", "ST004"), ("parent", "P005")):
        assert faq(call, "escalation SLA", cid, role) == []
        assert faq(call, "retention discount coach", cid, role) == []
    assert faq(call, "escalation SLA", "C03", "coach")[0]["faq_id"] == "F021"


def test_unrelated_query_returns_nothing(call):
    assert faq(call, "what is the capital of France") == []


def test_empty_query_is_invalid(call):
    assert code(call("search_faqs", "ST004", "teen", query="  ")) == "invalid_request"
    assert code(call("search_faqs", "ST004", "teen")) == "invalid_request"


def test_results_carry_updated_at(call):
    assert all("updated_at" in r for r in faq(call, "workshops"))
