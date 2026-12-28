"""The numbers the README reports must match the saved result files. Skipped when a result file is not present (for example in a fresh clone without them)."""
import json, os, pytest
D = os.path.join(os.path.dirname(os.path.dirname(__file__)), "experiments", "support_check")
# file -> (check missed, check bad, check false flags, check good, judge missed, judge bad, judge false flags, judge good)
EXPECTED = {
    "test-groq-openai_gpt-oss-20b.json": (1, 19, 0, 10, 2, 19, 0, 10),     # AI labels, R8 excluded
    "test-groq-human1.json": (2, 21, 0, 9, 3, 21, 0, 9),                   # one human labeller, all 30 cases
    "test-ollama-llama3.2_3b.json": (12, 19, 1, 10, 1, 19, 5, 10),         # local 3B, AI labels, R8 excluded
}


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_saved_result_matches_the_readme(name):
    path = os.path.join(D, name)
    if not os.path.exists(path):
        pytest.skip(f"{name} not present")
    s = json.load(open(path, encoding="utf-8"))["summary"]
    got = (s["check"]["slipped"], s["check"]["bad_n"], s["check"]["false_flags"], s["check"]["good_n"],
           s["judge"]["slipped"], s["judge"]["bad_n"], s["judge"]["false_flags"], s["judge"]["good_n"])
    assert got == EXPECTED[name]
    assert s["prompt_hash"] == "388e59da90c1bcd5"
