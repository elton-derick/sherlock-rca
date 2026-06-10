"""Embedding helper."""
from __future__ import annotations

import hashlib
import math
from typing import Iterable

from openai import OpenAI

from sherlock.config import get_settings


_client: OpenAI | None = None


def _real_client() -> OpenAI | None:
    global _client
    s = get_settings()
    if not s.openai_api_key:
        return None
    if _client is None:
        _client = OpenAI(api_key=s.openai_api_key)
    return _client


def _fallback(text: str, dim: int = 384) -> list[float]:
    """Deterministic, low-quality fallback used in offline tests."""
    h = hashlib.sha256(text.encode("utf-8")).digest()
    out: list[float] = []
    while len(out) < dim:
        h = hashlib.sha256(h).digest()
        for b in h:
            out.append((b - 127.5) / 127.5)
            if len(out) == dim:
                break
    n = math.sqrt(sum(x * x for x in out)) or 1.0
    return [x / n for x in out]


def embed(text: str) -> list[float]:
    c = _real_client()
    if c is None:
        return _fallback(text)
    s = get_settings()
    r = c.embeddings.create(model=s.openai_embed_model, input=text)
    return r.data[0].embedding


def embed_batch(texts: Iterable[str]) -> list[list[float]]:
    return [embed(t) for t in texts]
