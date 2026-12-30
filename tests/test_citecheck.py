from mirade.citecheck import numbers_in, anchored, verify

E2, E3 = "A 6:00 test send last month reached 21% opens.", "Emoji A/B test: 23.8% vs 24.1% opens."
E1 = "SPF record unconfirmed on the new domain; no inbox placement test run."


def test_times_are_ignored_and_numbers_normalised():
    assert numbers_in(E2) == {"21"} and numbers_in("23,80 vs 24.1") == {"23.8", "24.1"} and numbers_in("sent at 6:00 and 9:30") == set()


def test_anchoring():
    assert anchored(E2, "the test reached 21 % opens") and anchored(E3, "23.8 versus 24.1")
    assert not anchored(E2, "60 % of the list is asleep at 6 AM, a 9 % drop") and not anchored(E3, "emojis have a small effect")
    assert anchored(E1, "anything at all")            # no numbers in the fact: cannot be checked, passes through


def test_verify_splits_kept_and_dropped():
    facts = {"E1": E1, "E2": E2, "E3": E3}
    assert verify(facts, "SPF is missing; the test reached 21%", ["E1", "E2", "E3"]) == (["E1", "E2"], ["E3"])
    assert verify(facts, "x", ["E9"]) == ([], ["E9"])
