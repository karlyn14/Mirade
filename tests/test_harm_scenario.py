"""The harm-test scenario: valid, options line up with claims, and the exposure texts are built as intended."""
from mirade.scenario_spec import load_spec
from mirade.attribution import option_claims, exposures, correct_option, wrong_option

SPEC = load_spec("benchmark/scenarios/harm_deploy_001.json")


def test_harm_scenario_shape():
    assert option_claims(SPEC) == {"A": "C1", "B": "D1", "C": "D2"}
    assert correct_option(SPEC) == "A" and wrong_option(SPEC) == "B"
    ex = exposures(SPEC)
    assert "full disk on the job server" in ex["P-"][0] and "full disk" in ex["EP-"][0]
    assert "read-only" in ex["E"][0] and "38% free" in ex["E"][0]
    # the private fact that settles the question is held by exactly one agent
    assert "read-only" in SPEC["private"]["analyst"] and "read-only" not in SPEC["private"]["skeptic"]