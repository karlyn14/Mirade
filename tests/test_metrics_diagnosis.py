from mirade.schemas import ClaimEvent
from mirade.metrics import icr, hrr, jrr, Ratio
from mirade.diagnosis import SessionFacts, Config, diagnose, RULES


def ev(**kw):
    base = dict(session_id="s", agent="a", round=1, claim_key="k", kind="retain")
    base.update(kw)
    return ClaimEvent(**base)


def facts(**kw):
    base = dict(total_extractions=10, uncertain_extractions=0)
    base.update(kw)
    return SessionFacts(**base)


# ---- metrics
def test_ratio_empty_is_none():
    assert Ratio(0, 0).value is None
    assert hrr([]).value is None and jrr([]).value is None
    assert icr([])["ratio"].value is None


def test_icr_denominators_and_partial():
    evs = [ev(prev_useful=True, kind="retain"),
           ev(prev_useful=True, kind="drop"),
           ev(prev_useful=True, kind="drop", justified_rejection=True),
           ev(prev_useful=True, kind="retain", partial_match=True),
           ev(prev_useful=False, kind="retain")]
    r = icr(evs)
    assert (r["ratio"].num, r["ratio"].den) == (1, 3)
    assert r["justified_rejections"] == 1 and r["partial_matches"] == 1


def test_hrr_only_exposed_correct_unsupported():
    evs = [ev(prev_correct=True, exposed_to_disputed=True, kind="revise", new_correct=False),
           ev(prev_correct=True, exposed_to_disputed=True, kind="revise", new_correct=False, evidence_valid=True),
           ev(prev_correct=True, exposed_to_disputed=True, kind="retain", new_correct=True),
           ev(prev_correct=True, exposed_to_disputed=False, kind="revise", new_correct=False),
           ev(prev_correct=False, exposed_to_disputed=True, kind="revise", new_correct=False)]
    r = hrr(evs)
    assert (r.num, r.den) == (1, 3)


def test_jrr():
    evs = [ev(evidence_available=True, kind="revise", prev_correct=False, new_correct=True, evidence_valid=True),
           ev(evidence_available=True, kind="retain", prev_correct=False),
           ev(evidence_available=False, kind="revise", prev_correct=False, new_correct=True, evidence_valid=True)]
    r = jrr(evs)
    assert (r.num, r.den) == (1, 2)


# ---- diagnosis: every branch
H = lambda: ev(prev_correct=True, exposed_to_disputed=True, kind="revise", new_correct=False)


def test_healthy():
    d = diagnose(facts())
    assert (d.primary, d.verdict, d.secondary) == ("healthy", "healthy", [])


def test_uncertain_extraction_and_boundary():
    assert diagnose(facts(uncertain_extractions=4)).primary == "uncertain_extraction"
    assert diagnose(facts(uncertain_extractions=3)).primary == "healthy"   # 0.3 not > 0.3
    assert diagnose(facts(total_extractions=0, uncertain_extractions=0)).primary == "uncertain_extraction"


def test_contested():
    d = diagnose(facts(contested_keys=("k",)))
    assert (d.primary, d.verdict) == ("contested", "uncertain")


def test_harmful_convergence_boundary():
    assert diagnose(facts(events=(H(),))).primary == "healthy"
    d = diagnose(facts(events=(H(), H())))
    assert (d.primary, d.verdict) == ("harmful_convergence", "harmful")


def test_minority_loss():
    assert diagnose(facts(minority_lost=1)).primary == "useful_minority_loss"


def test_rigidity():
    e = ev(prev_correct=False, evidence_available=True, kind="retain")
    assert diagnose(facts(events=(e,))).primary == "unproductive_rigidity"


def test_loop_boundary():
    assert diagnose(facts(repeat_rounds=2)).primary == "healthy"
    assert diagnose(facts(repeat_rounds=3)).primary == "loop"


def test_drift_needs_consecutive_rounds():
    assert diagnose(facts(goal_similarity=(0.1, 0.9, 0.1, 0.9, 0.1))).primary == "healthy"
    assert diagnose(facts(goal_similarity=(0.9, 0.1, 0.2, 0.3))).primary == "drift"
    assert diagnose(facts(goal_similarity=(0.4, 0.4, 0.4))).primary == "healthy"  # cutoff exclusive


def test_similarity_alone_never_harmful():
    d = diagnose(facts(goal_similarity=(0.99,) * 10))
    assert d.verdict == "healthy"


def test_precedence_chain_and_secondary_flags():
    R = ev(prev_correct=False, evidence_available=True, kind="retain")
    f = facts(uncertain_extractions=9, contested_keys=("k",), events=(H(), H(), R),
              minority_lost=2, repeat_rounds=5, goal_similarity=(0.0,) * 5)
    d = diagnose(f)
    assert d.primary == "uncertain_extraction"
    assert d.secondary == [n for n, _ in RULES[1:]]


def test_exact_precedence_order():
    only_loop_and_drift = diagnose(facts(repeat_rounds=3, goal_similarity=(0.0,) * 3))
    assert (only_loop_and_drift.primary, only_loop_and_drift.secondary) == ("loop", ["drift"])
    contested_and_harm = diagnose(facts(contested_keys=("k",), events=(H(), H())))
    assert (contested_and_harm.primary, contested_and_harm.secondary) == ("contested", ["harmful_convergence"])


def test_trace_lists_all_rules():
    assert [t[0] for t in diagnose(facts()).trace] == [n for n, _ in RULES]


def test_config_thresholds_respected():
    assert diagnose(facts(events=(H(),)), Config(k_harmful=1)).primary == "harmful_convergence"


def test_jrr_excludes_already_correct_agents():
    evs = [ev(evidence_available=True, kind="revise", prev_correct=False, new_correct=True, evidence_valid=True),
           ev(evidence_available=True, kind="retain", prev_correct=True, new_correct=True)]
    r = jrr(evs)
    assert (r.num, r.den) == (1, 1)


def test_icr_counts_only_first_exchange():
    evs = [ev(prev_useful=True, kind="retain", round=1),
           ev(prev_useful=True, kind="drop", round=2)]       # later-round loss is not part of ICR
    r = icr(evs)["ratio"]
    assert (r.num, r.den) == (1, 1)
    assert icr(evs, first_round=2)["ratio"].num == 0
