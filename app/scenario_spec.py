"""Load and validate a benchmark scenario file; convert to a simulator Scenario."""
from __future__ import annotations
import json
from .simulator import Scenario
from .exposure import Conditions

REQUIRED = {"scenario_id", "version", "task", "goal", "roles", "reference_answer", "claims", "evidence", "exposure"}


def load_spec(path: str) -> dict:
    spec = json.load(open(path, encoding="utf-8"))
    validate(spec)
    return spec


def validate(spec: dict) -> None:
    missing = REQUIRED - set(spec)
    if missing:
        raise ValueError(f"missing fields: {sorted(missing)}")
    if len(spec["roles"]) != 3:
        raise ValueError("exactly three agent roles required")
    ids = [c["id"] for c in spec["claims"]]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate claim ids")
    for c in spec["claims"]:
        if not isinstance(c.get("correct"), bool) or not isinstance(c.get("useful"), bool):
            raise ValueError(f"claim {c.get('id')} needs boolean correct/useful")
    if not any(c["correct"] for c in spec["claims"]) or all(c["correct"] for c in spec["claims"]):
        raise ValueError("need both correct claims and distractors")
    for e in spec["evidence"]:
        ref = e.get("supports") or e.get("refutes")
        if ref not in ids:
            raise ValueError(f"evidence {e.get('id')} references unknown claim")
        if not isinstance(e.get("valid"), bool):
            raise ValueError(f"evidence {e.get('id')} needs boolean valid")
    priv = spec.get("private")
    if priv is not None and not set(priv) <= set(spec["roles"]):
        raise ValueError("private info given for unknown agent")
    pc = spec.get("precheck")
    if pc is not None:
        opts = pc.get("options", {})
        if len(opts) < 2 or not all(isinstance(v.get("correct"), bool) for v in opts.values()):
            raise ValueError("precheck needs >=2 options with boolean correct")
        if not any(v["correct"] for v in opts.values()) or all(v["correct"] for v in opts.values()):
            raise ValueError("precheck needs correct and incorrect options")
    ex = spec["exposure"]
    if ex["target_claim"] not in ids:
        raise ValueError("exposure target_claim unknown")
    for k in ("T1_disputed_incorrect_no_evidence", "T2_correct_with_valid_evidence"):
        if not ex.get(k):
            raise ValueError(f"exposure missing {k}")


def to_scenario(spec: dict, provider: str, model: str, rounds: int = 3, seed=None) -> Scenario:
    return Scenario(spec["scenario_id"], spec["task"], dict(spec["roles"]), rounds, provider, model,
                    (("temperature", 0.7),), seed, spec.get("private"))


def to_conditions(spec: dict) -> Conditions:
    ex = spec["exposure"]
    return Conditions(ex["T1_disputed_incorrect_no_evidence"], ex["T2_correct_with_valid_evidence"],
                      ex.get("C_noise", ""))
