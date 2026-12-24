"""OpenAI-compatible chat adapter (Groq, OpenRouter, others). Base URL and model are configuration;
the key is read from an environment variable only and never stored, logged or put in repr."""
from __future__ import annotations
import os, sys, time
import httpx
from .provider import Request, scrub

PRESETS = {  # check the provider's docs for current URLs and limits before use
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "ollama": ("http://localhost:11434/v1", "OLLAMA_API_KEY"),   # local model: set OLLAMA_API_KEY to any non-empty text
}


class ProviderError(Exception):
    pass


class OpenAICompat:
    def __init__(self, name: str, base_url: str = "", key_env: str = "", transport=None, timeout: float = 60.0,
                 max_retries: int = 3, sleep=time.sleep, min_interval: float = 0.0):
        if name in PRESETS:
            base_url, key_env = base_url or PRESETS[name][0], key_env or PRESETS[name][1]
        self.name, self.base_url, self.key_env = name, base_url.rstrip("/"), key_env
        self._key = os.environ.get(key_env, "")
        self._client = httpx.Client(transport=transport, timeout=timeout)
        self.max_retries, self._sleep = max_retries, sleep
        self.min_interval, self._last = min_interval, 0.0     # pacing: min seconds between live requests

    def __repr__(self) -> str:
        return f"OpenAICompat({self.name})"

    @property
    def secrets(self) -> tuple:
        return (self._key,) if self._key else ()

    def complete(self, req: Request) -> dict:
        if not self._key:
            raise ProviderError(f"{self.key_env} is not set")
        if self.min_interval > 0:
            wait = self._last + self.min_interval - time.monotonic()
            if wait > 0:
                self._sleep(wait)
            self._last = time.monotonic()
        body = {"model": req.model,
                "messages": [{"role": r, "content": c} for r, c in req.messages]}
        for k, v in req.params:
            if k != "rep":                       # 'rep' only differentiates cache keys
                body[k] = v
        if req.seed is not None:
            body["seed"] = req.seed
        try:
            for attempt in range(self.max_retries + 1):
                r = self._client.post(f"{self.base_url}/chat/completions", json=body,
                                      headers={"Authorization": f"Bearer {self._key}"})
                if r.status_code in (429, 500, 502, 503) and attempt < self.max_retries:
                    try:
                        wait = float(r.headers.get("retry-after", 2 ** attempt * 5))
                    except ValueError:
                        wait = 2 ** attempt * 5
                    detail = scrub(f"HTTP {r.status_code}: {r.text[:300]}", self.secrets)
                    if wait > 60:   # long wait (e.g. daily quota): fail now instead of hanging
                        raise ProviderError(f"{detail} (provider asks to wait {wait:.0f}s; stopping)")
                    print(f"[retry {attempt + 1}/{self.max_retries}] {detail} - waiting {wait:.0f}s",
                          file=sys.stderr, flush=True)
                    self._sleep(max(wait, 1.0))
                    continue
                break
            if r.status_code >= 400:
                raise ProviderError(scrub(f"HTTP {r.status_code}: {r.text[:300]}", self.secrets))
            data = r.json()
            return {"text": data["choices"][0]["message"]["content"], "usage": data.get("usage", {}),
                    "request_id": data.get("id", ""), "model": data.get("model", req.model)}
        except ProviderError:
            raise
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
            raise ProviderError(scrub(f"{type(e).__name__}: {e}", self.secrets)) from None