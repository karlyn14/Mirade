"""Deterministic check on the facts a model says a message cites: a fact that contains distinctive numbers (21%, 23.8) is only
credited if one of those numbers actually appears in the message. Times of day (6:00) are ignored. A fact with no numbers
cannot be checked this way and is passed through unchanged, so this narrows false credits; it does not verify wording.
Limits: a message that cites the fact in words only ("twenty-one percent", "no real difference") is dropped by mistake."""
from __future__ import annotations
import re

_TIME = re.compile(r"\b\d{1,2}:\d{2}\b")
_NUM = re.compile(r"\d+(?:[.,]\d+)?")


def numbers_in(text: str) -> set:
    text = _TIME.sub(" ", text or "")
    return {n.replace(",", ".").rstrip("0").rstrip(".") if "." in n.replace(",", ".") else n for n in _NUM.findall(text)}


def anchored(fact_text: str, message: str) -> bool:
    need = numbers_in(fact_text)
    return True if not need else bool(need & numbers_in(message))


def verify(facts: dict, message: str, cited) -> tuple:
    """facts: {id: text}. Returns (kept ids, dropped ids)."""
    kept = [c for c in cited if c in facts and anchored(facts[c], message)]
    return kept, [c for c in cited if c not in kept]
