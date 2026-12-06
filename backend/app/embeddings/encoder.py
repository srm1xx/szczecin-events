"""Lazy-loaded multilingual MiniLM encoder (384-d) via fastembed.

Original thesis plan mentioned intfloat/multilingual-e5-small (also 384-d); fastembed
ships the MiniLM multilingual model at the same dimensionality, so the pgvector schema
stays unchanged.
"""

from __future__ import annotations

import logging
import threading
from functools import lru_cache

from app.core.config import EMBEDDING_DIM

log = logging.getLogger(__name__)

MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
_lock = threading.Lock()
_model = None


def _get_model():
    global _model
    if _model is not None:
        return _model
    with _lock:
        if _model is not None:
            return _model
        from fastembed import TextEmbedding

        log.info("Loading embedding model %s …", MODEL_NAME)
        _model = TextEmbedding(model_name=MODEL_NAME)
        return _model


def embed_passages(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    model = _get_model()
    cleaned = [text.strip() or "event" for text in texts]
    vectors = [list(map(float, vec)) for vec in model.embed(cleaned)]
    for vec in vectors:
        if len(vec) != EMBEDDING_DIM:
            raise RuntimeError(f"Expected {EMBEDDING_DIM}-d embeddings, got {len(vec)}")
    return vectors


def embed_queries(texts: list[str]) -> list[list[float]]:
    return embed_passages(texts)


@lru_cache(maxsize=1)
def model_ready() -> bool:
    try:
        embed_passages(["ping"])
        return True
    except Exception:
        log.exception("Embedding model failed to load")
        return False


def event_text(title: str, description: str | None, category: str | None = None) -> str:
    parts = [title]
    if category:
        parts.append(category)
    if description:
        parts.append(description[:1200])
    return "\n".join(parts)
