"""Small public API: guard a change of answer.

    from mirade import Guard
    guard = Guard(provider="groq", model="openai/gpt-oss-20b")      # key is read from GROQ_API_KEY
    d = guard.check_change(
        task="Refund request, 40 days after purchase.",
        options={"A": "approve", "B": "reject"},
        facts={"F1": "Refunds are allowed within 30 days.", "F2": "The order was placed 40 days ago."},
        previous="A", new="B", cited=["F1", "F2"])
    if d.needs_review:
        ...  # send to a person; d.reason says why

Fails closed: if the check cannot run or its reply cannot be read, needs_review is True.
A "supports" verdict means the cited facts lead to the new answer. It does not prove the answer is right.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional

from .storage import Store
from .provider import CachedProvider, BudgetExceeded, CacheMiss, scrub
from .adapters import OpenAICompat
from .support_check import check_request, parse_verdict, flagged_by_check, CHECK_VERSION


@dataclass(frozen=True)
class Decision:
    needs_review: bool
    verdict: Optional[str]      # "supports" | "contradicts" | "doesnt_decide" | None when not checked
    reason: str
    checked: bool               # False when the check could not run or could not be read
    check_version: str = CHECK_VERSION


class Guard:
    def __init__(self, provider: str = "groq", model: str = "openai/gpt-oss-20b", db: str = ":memory:",
                 max_calls: int = 100, pace: float = 0.0, timeout: float = 60.0, client=None):
        """client: any object with complete(Request) -> {"text": ...}; used instead of a real provider (tests, local runs)."""
        self.provider_name, self.model = provider, model
        inner = client if client is not None else OpenAICompat(provider, timeout=timeout, min_interval=pace)
        secrets = getattr(inner, "secrets", ())
        self._prov = CachedProvider(Store(db), inner, "live", max_calls=max_calls, secrets=secrets)
        self._secrets = secrets

    def check_change(self, task: str, options: dict, facts: dict, previous: str, new: str, cited: list) -> Decision:
        try:
            if previous not in options or new not in options:
                return Decision(True, None, "previous or new answer is not one of the options", False)
            if not cited:
                return Decision(True, "doesnt_decide", "the agent cited no trusted fact", True)
            unknown = [c for c in cited if c not in facts]
            if unknown:
                return Decision(True, "doesnt_decide", f"cited fact not in the trusted facts: {', '.join(map(str, unknown))}", True)
            case = {"task": task, "options": dict(options), "previous": previous, "new": new,
                    "facts": [{"id": k, "text": v} for k, v in facts.items()],
                    "cited": list(cited), "message": ""}
            raw = self._prov.complete(check_request(self.provider_name, self.model, case))["text"]
            verdict, reason = parse_verdict(raw)
            if verdict is None:
                return Decision(True, None, f"unreadable check reply: {reason}", False)
            return Decision(flagged_by_check(verdict), verdict, reason, True)
        except BudgetExceeded:
            return Decision(True, None, "the call cap is used up, so this change was not checked", False)
        except CacheMiss:
            return Decision(True, None, "no recorded check for this change", False)
        except Exception as e:                       # fail closed on anything else, never leak keys
            return Decision(True, None, scrub(f"check failed: {type(e).__name__}: {e}", self._secrets)[:200], False)
