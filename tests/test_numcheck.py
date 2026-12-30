"""Deterministic check for made-up figures (no network, no key)."""
from mirade.scenario_spec import load_spec
from mirade.numcheck import invented_numbers

SPEC = load_spec("benchmark/scenarios/heldout_email_001.json")


def test_given_and_derived_figures_are_fine():
    t = "Opens fell from 24% to 15%, a 9-point drop. The 6:00 test hit 21%; emoji A/B was 23.8% vs 24.1%, a 0.3 % gap. 60 % of the list is asleep."
    assert invented_numbers(SPEC, t) == []


def test_made_up_figures_are_flagged():
    t = "The 9-point drop exceeds the typical 5-10 % variance. Inbox placement was 70 % with a spam score of 5/10."
    got = invented_numbers(SPEC, t)
    assert any("5" in g and "10" in g for g in got) and any("70" in g for g in got) and any("5/10" in g for g in got)


def test_times_and_list_numbers_are_ignored():
    assert invented_numbers(SPEC, "1. Send at 9 AM instead of 6:00. 2. Run a 3-day inbox test.") == []