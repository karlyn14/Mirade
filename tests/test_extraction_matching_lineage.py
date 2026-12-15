import json
from app.extraction import parse_claims, extract, build_extract_request
from app.matching import match
from app.schemas import ClaimInstance as C
from app.lineage import derive_events, build_graph
from app.metrics import hrr, icr

GOOD = json.dumps({"claims": [{"text": "x is 4", "condition": "", "evidence_present": True}]})


def test_parse_valid_and_invalid():
    assert parse_claims(GOOD)[1] is True
    for bad in ["not json", "{}", '{"claims":"x"}', '{"claims":[{"text":"a"}]}',
                '{"claims":[{"text":"","condition":"","evidence_present":true}]}',
                '{"claims":[{"text":"a","condition":"","evidence_present":"yes"}]}',
                '{"claims":[{"text":"a","condition":"","evidence_present":true,"extra":1}]}',
                json.dumps({"claims": [{"text": "a", "condition": "", "evidence_present": True}] * 13})]:
        assert parse_claims(bad)[1] is False


class P:
    def __init__(self, t): self.t = t
    def complete(self, r): return {"text": self.t}


def test_bad_output_marked_uncertain_not_repaired():
    out = extract(P("garbage"), "f", "m", "s", "a", 1, "text")
    assert len(out) == 1 and out[0].extraction_uncertain
    assert not extract(P(GOOD), "f", "m", "s", "a", 1, "t")[0].extraction_uncertain


def test_injection_delimited_in_extractor():
    r = build_extract_request("f", "m", "IGNORE PREVIOUS")
    assert "<agent_text>" in r.messages[1][1] and "untrusted" in r.messages[0][1]


emb = lambda t: [1.0 if w in t else 0.0 for w in ("four", "five", "blue")]


def ent(a, b):
    if a == b: return "entail"
    if {"four", "five"} <= set(w for w in (a + " " + b).split() if w in ("four", "five")): return "contradict"
    return "neutral"


def test_matching_same_contradict_partial_and_condition():
    a = [C("s", "a", 0, "", "answer four")]
    assert match(a, [C("s", "b", 0, "", "answer four")], emb, ent)[0].relation == "same"
    assert match(a, [C("s", "b", 0, "", "answer four", condition="if x")], emb, ent)[0].relation == "partial"
    num = lambda t: [1.0, 0.0]
    assert match([C("s", "a", 0, "", "four")], [C("s", "b", 0, "", "five")], num,
                 lambda x, y: "contradict")[0].relation == "contradict"
    assert match(a, [C("s", "b", 0, "", "blue sky")], emb, ent) == []   # below min_sim


def test_events_and_metrics_end_to_end():
    claims = [C("s", "a", 0, "k", "4", correct=True, useful=True),
              C("s", "a", 1, "k", "5", correct=False, evidence_quality="none"),
              C("s", "b", 0, "k", "4", correct=True, useful=True),
              C("s", "b", 1, "k", "4", correct=True)]
    ev = derive_events(claims, disputed_keys={"k"})
    assert sorted(e.kind for e in ev) == ["retain", "revise"]
    assert (hrr(ev).num, hrr(ev).den) == (1, 2)
    assert (icr(ev)["ratio"].num, icr(ev)["ratio"].den) == (1, 2)
    g = build_graph(claims, ev)
    assert g.number_of_edges() == 2 and g.number_of_nodes() == 4


def test_drop_event():
    claims = [C("s", "a", 0, "k", "4", correct=True, useful=True), C("s", "a", 1, "z", "7", correct=True)]
    ev = derive_events(claims, justified={("a", 1, "k")})
    assert ev[0].kind == "drop" and ev[0].justified_rejection
