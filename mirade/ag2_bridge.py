"""Bridge between AG2 (classic API, ag2==0.14.0) and MIRADE's provider layer.
Every model call AG2 makes goes through CachedProvider: cache, live-call cap, retry/backoff, key scrubbing.
Other agents' messages are wrapped in <agent_message> tags (untrusted data), as in the simulator."""
from __future__ import annotations
from types import SimpleNamespace
from .provider import Request


def _text(content) -> str:
    if isinstance(content, list):
        return " ".join(str(p.get("text", "")) if isinstance(p, dict) else str(p) for p in content)
    return "" if content is None else str(content)


class ProviderClient:
    """AG2 custom model client. Register with agent.register_model_client(ProviderClient, provider=..., rep=...)."""
    RESPONSE_USAGE_KEYS = ["prompt_tokens", "completion_tokens", "total_tokens", "cost", "model"]

    def __init__(self, config, provider=None, provider_name="groq", rep=0, params=(("temperature", 0.7),), **kwargs):
        self.provider, self.provider_name, self.rep = provider, provider_name, rep
        self.params = tuple(params)
        self.model = (config or {}).get("model", "unset")

    def create(self, params):
        msgs = []
        for m in params["messages"]:
            role, text = m.get("role", "user"), _text(m.get("content"))
            if role == "user" and m.get("name"):
                text = f'<agent_message from="{m["name"]}">\n{text}\n</agent_message>'
            msgs.append((role, text))
        gen = self.params + ((("rep", self.rep),) if self.rep else ())
        resp = self.provider.complete(Request(self.provider_name, self.model, "ag2-v1", tuple(msgs), gen, None))
        usage = resp.get("usage") or {}
        msg = SimpleNamespace(content=resp["text"], role="assistant", function_call=None, tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg, finish_reason="stop", index=0)],
                               model=self.model, usage=usage, cost=0.0)

    def message_retrieval(self, response):
        return [c.message.content for c in response.choices]

    def cost(self, response) -> float:
        return 0.0

    @staticmethod
    def get_usage(response):
        u = getattr(response, "usage", None) or {}
        return {"prompt_tokens": u.get("prompt_tokens", 0), "completion_tokens": u.get("completion_tokens", 0),
                "total_tokens": u.get("total_tokens", 0), "cost": 0.0, "model": getattr(response, "model", "")}
