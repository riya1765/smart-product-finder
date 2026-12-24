"""Reranking with a cross-encoder.

The embedding model reads the query and the product separately. A cross-encoder reads both
together, so it can judge the match better. It is far too slow for 5,000 products, so it only
reorders a short list that another search has already found.
"""
from functools import lru_cache

from spf import config


@lru_cache(maxsize=1)
def _model():
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    return TextCrossEncoder(config.RERANK_MODEL, cache_dir=config.EMBED_CACHE, specific_model_path=config.RERANK_PATH)


def rerank_scores(query: str, texts: list[str]) -> list[float]:
    """One score per text. Higher means a better match."""
    return [float(s) for s in _model().rerank(query, texts)]
