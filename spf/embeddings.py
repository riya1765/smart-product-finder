"""Turns text into 384 numbers (a vector), so similar meanings end up close together.

fastembed runs the sentence-transformers model through ONNX. The vectors are the same
idea, but it does not need PyTorch, which keeps the cloud image small.
"""
from functools import lru_cache

import numpy as np

from spf import config


@lru_cache(maxsize=1)
def _model():
    from fastembed import TextEmbedding

    return TextEmbedding(config.EMBED_MODEL, cache_dir=config.EMBED_CACHE, specific_model_path=config.EMBED_PATH)


def embed(texts: list[str]) -> list[np.ndarray]:
    return list(_model().embed(texts))


@lru_cache(maxsize=256)
def embed_query(text: str) -> np.ndarray:
    """Remembers recent queries, because one search needs the same vector twice."""
    return embed([text])[0]


def product_text(p: dict) -> str:
    """The text we embed. Field labels help the model. Specs go last, because the model
    ignores text after its length limit and the description says more."""
    specs = "; ".join(f"{k}: {v}" for k, v in p["specs"].items())
    return (
        f"Product: {p['name']}\n"
        f"Brand: {p['brand']}\n"
        f"Category: {p['category_path']}\n"
        f"Description: {p['description']}\n"
        f"Specs: {specs}"
    )
