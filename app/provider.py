"""Cached provider: record once, replay offline. Budget cap, secret scrubbing, integrity hash.
Reproducible *session replay*, not reproducible generation."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import Protocol, Optional
from .storage import Store, sha256, canonical


class BudgetExceeded(Exception):
    pass


class CacheMiss(Exception):
    pass


@dataclass(frozen=True)
class Request:
    provider: str
    model: str                      # exact model id/version
    prompt_template_version: str
    messages: tuple                 # tuple of (role, content)
    params: tuple = ()              # sorted (k, v) generation params
    seed: Optional[int] = None

    def as_dict(self) -> dict:
        return {"provider": self.provider, "model": self.model,
                "prompt_template_version": self.prompt_template_version,
                "messages": [list(m) for m in self.messages],
                "params": [list(p) for p in self.params], "seed": self.seed}

    def key(self) -> str:
        return sha256(canonical(self.as_dict()))


class Provider(Protocol):
    def complete(self, req: Request) -> dict:
        """Return {'text': str, 'usage': {...}, 'request_id': str, ...}."""


_PATTERNS = [re.compile(p) for p in (
    r"sk-[A-Za-z0-9_\-]{16,}", r"AKIA[0-9A-Z]{16}", r"AIza[0-9A-Za-z_\-]{30,}",
    r"(?i)bearer\s+[A-Za-z0-9._\-]{16,}", r"(?i)(api[_-]?key|authorization)\s*[:=]\s*\S+", r"org_[A-Za-z0-9]{10,}")]


def scrub(value, secrets: tuple = ()):
    """Recursively redact known secrets and key-shaped strings before anything is persisted."""
    if isinstance(value, str):
        for s in secrets:
            if s:
                value = value.replace(s, "[REDACTED]")
        for p in _PATTERNS:
            value = p.sub("[REDACTED]", value)
        return value
    if isinstance(value, dict):
        return {k: scrub(v, secrets) for k, v in value.items()
                if str(k).lower() not in {"headers", "authorization", "api_key"}}
    if isinstance(value, (list, tuple)):
        return [scrub(v, secrets) for v in value]
    return value


class CachedProvider:
    """mode='live': call inner on miss (counts against max_calls). mode='replay': never calls inner."""

    def __init__(self, store: Store, inner: Optional[Provider] = None, mode: str = "replay",
                 max_calls: int = 0, secrets: tuple = ()):
        if mode not in ("live", "replay"):
            raise ValueError(mode)
        if mode == "live" and inner is None:
            raise ValueError("live mode needs a provider")
        self.store, self.inner, self.mode = store, inner, mode
        self.max_calls, self.secrets = max_calls, tuple(secrets)
        self.live_calls = 0
        self.hits = 0

    def complete(self, req: Request) -> dict:
        key = req.key()
        cached = self.store.cache_get(key)
        if cached is not None:
            self.hits += 1
            return cached
        if self.mode == "replay":
            raise CacheMiss(f"no recorded response for {key[:12]} (replay mode makes no outbound calls)")
        if self.live_calls >= self.max_calls:
            raise BudgetExceeded(f"live call cap {self.max_calls} reached")
        self.live_calls += 1
        resp = scrub(self.inner.complete(req), self.secrets)
        self.store.cache_put(key, scrub(req.as_dict(), self.secrets), resp)
        return resp
