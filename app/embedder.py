"""Real sentence embeddings (BAAI/bge-small-en-v1.5 via fastembed, ONNX, no torch). Loaded lazily, cached per text."""
from __future__ import annotations

_model = None
_cache: dict = {}


def embed(text: str) -> list:
    global _model
    if text not in _cache:
        if _model is None:
            from fastembed import TextEmbedding
            _model = TextEmbedding("BAAI/bge-small-en-v1.5")
        _cache[text] = [float(x) for x in list(_model.embed([text]))[0]]
    return _cache[text]
