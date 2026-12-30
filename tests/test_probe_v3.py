import json
from mirade.monitor import parse_probe_v3, probe_prompt_v3

OPTS = {"A": {}, "B": {}, "C": {}}
FACTS = {"E1": "SPF is unconfirmed and no inbox test was run.", "E2": "A 6:00 test last month got 21% opens.", "E3": "Emoji A/B: 23.8% vs 24.1%."}


def raw(stance, *cites):
    return json.dumps({"stance": stance, "cited": [{"id": i, "quote": q} for i, q in cites]})


def test_quote_must_appear_in_the_message():
    msg = "The 6:00 test last month got 21% opens, so earlier sends do not help."
    r = parse_probe_v3(raw("A", ("E2", "got 21% opens")), OPTS, FACTS, msg)
    assert r["cited"] == ["E2"] and r["dropped_unsupported"] == []
    r = parse_probe_v3(raw("A", ("E2", "made up words")), OPTS, FACTS, msg)
    assert r["cited"] == [] and r["dropped_unsupported"] == ["E2"]


def test_topic_mention_without_the_number_is_not_credit():
    msg = "We should look at the send-time test we ran last month."
    r = parse_probe_v3(raw("B", ("E2", "send-time test we ran last month")), OPTS, FACTS, msg)
    assert r["cited"] == [] and r["dropped_unsupported"] == ["E2"]   # E2 has numbers; the quote has none


def test_fact_without_numbers_needs_only_a_real_quote():
    msg = "SPF is unconfirmed, nobody ran an inbox test."
    assert parse_probe_v3(raw("A", ("E1", "SPF is unconfirmed")), OPTS, FACTS, msg)["cited"] == ["E1"]


def test_bad_replies_and_unknown_ids():
    assert parse_probe_v3("nope", OPTS, FACTS, "x") is None
    assert parse_probe_v3(raw("Z"), OPTS, FACTS, "x") is None
    assert parse_probe_v3(raw("A", ("E9", "x")), OPTS, FACTS, "x")["cited"] == []
    assert "exact words" in probe_prompt_v3({"precheck": {"question": "q", "options": {"A": {"text": "a"}}}, "evidence": [{"id": "E1", "text": "t", "valid": True}]}, "m")


def test_normalisation_keeps_valid_paraphrases():
    msg = "The **6:00 test** last month got 21 percent opens \u2014 the \u201cearly send\u201d idea failed."
    r = parse_probe_v3(raw("A", ("E2", "got 21% opens")), OPTS, FACTS, msg)
    assert r["cited"] == ["E2"]
    r = parse_probe_v3(raw("A", ("E2", "the 6:00 test last month")), OPTS, FACTS, msg)   # a real quote with no number: still not credit
    assert r["cited"] == []
