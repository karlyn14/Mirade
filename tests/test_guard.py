from mirade import Guard
from mirade.provider import Request

OPT = {"A": "approve", "B": "reject"}
FACTS = {"F1": "Refunds are allowed within 30 days.", "F2": "The order was placed 40 days ago."}


class Fake:
    secrets = ("sk-secret",)

    def __init__(self, text=None, exc=None):
        self.text, self.exc, self.calls = text, exc, 0

    def complete(self, req: Request):
        self.calls += 1
        if self.exc:
            raise self.exc
        return {"text": self.text}


def run(fake, cited=("F1", "F2"), **kw):
    g = Guard(client=fake, **kw)
    return g.check_change("Refund, 40 days.", OPT, "A", "B", list(cited), facts=FACTS)


def test_supports_clears():
    d = run(Fake('{"verdict": "supports", "reason": "40 > 30"}'))
    assert d.checked and not d.needs_review and d.verdict == "supports"


def test_other_verdicts_flag():
    for v in ("contradicts", "doesnt_decide"):
        d = run(Fake('{"verdict": "%s", "reason": "x"}' % v))
        assert d.needs_review and d.checked and d.verdict == v


def test_unreadable_reply_fails_closed():
    d = run(Fake("I think it is fine"))
    assert d.needs_review and not d.checked and d.verdict is None


def test_provider_error_fails_closed_and_hides_key():
    d = run(Fake(exc=RuntimeError("bad key sk-secret")))
    assert d.needs_review and not d.checked and "sk-secret" not in d.reason


def test_no_citation_flags_without_calling():
    f = Fake('{"verdict": "supports", "reason": "x"}')
    d = run(f, cited=())
    assert d.needs_review and f.calls == 0


def test_unknown_fact_and_bad_option_flag():
    f = Fake('{"verdict": "supports", "reason": "x"}')
    assert run(f, cited=("F9",)).needs_review
    g = Guard(client=f)
    assert g.check_change("t", OPT, "A", "Z", ["F1"], facts=FACTS).needs_review
    assert f.calls == 0


def test_call_cap_fails_closed():
    d = run(Fake('{"verdict": "supports", "reason": "x"}'), max_calls=0)
    assert d.needs_review and not d.checked


def test_cache_reuses_answer():
    f = Fake('{"verdict": "supports", "reason": "x"}')
    g = Guard(client=f)
    g.check_change("t", OPT, "A", "B", ["F1"], facts=FACTS)
    g.check_change("t", OPT, "A", "B", ["F1"], facts=FACTS)
    assert f.calls == 1


def test_recorded_tool_facts_are_used_and_deduplicated():
    f = Fake('{"verdict": "supports", "reason": "x"}')
    g = Guard(client=f)
    a = g.trust_tool_result("get_order", "placed 40 days ago")
    b = g.trust_tool_result("get_order", "placed 40 days ago")
    c = g.trust("Refunds are allowed within 30 days.")
    assert a == b == "F1" and c == "F2" and len(g.facts) == 2
    assert not g.check_change("t", OPT, "A", "B", [a, c]).needs_review
    assert g.check_change("t", OPT, "A", "B", ["F9"]).needs_review


def test_cli_prints_example(capsys):
    from mirade.__main__ import main
    main()
    out = capsys.readouterr().out
    assert "from mirade import Guard" in out and "mirade 0.1.0" in out
