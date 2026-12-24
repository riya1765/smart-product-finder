"""Tests use a separate database and a simple stand-in for the embedding model,
so they are fast, need no download and never touch the real data."""
import os
import re
import zlib

os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL", "postgresql://finder:finder@localhost:5432/finder_test")
os.environ["SPF_LLM"] = "none"
os.environ["SPF_MIN_SCORE"] = "0.2"

import numpy as np
import pytest

from scripts.build_index import read_products
from spf import config, db, embeddings, search


def fake_embed(texts):
    """Every word gets its own fixed random direction, and a text is the sum of its words.
    Texts that share words end up close; texts that share none end up almost at right angles."""
    vectors = []
    for text in texts:
        words = re.findall(r"[a-z]+", text.lower()) or ["empty"]
        v = sum(np.random.default_rng(zlib.crc32(w.rstrip("s").encode())).normal(size=config.EMBED_DIM) for w in words)
        vectors.append((v / np.linalg.norm(v)).astype(np.float32))
    return vectors


@pytest.fixture(scope="session")
def products():
    return read_products(sample=True)


@pytest.fixture(scope="session", autouse=True)
def database(products):
    db.embed = embeddings.embed = fake_embed
    # Stand-in reranker: the share of the query's words that the text contains
    search.rerank_scores = lambda query, texts: [
        sum(w in text.lower() for w in query.lower().split()) / len(query.split()) for text in texts
    ]
    db.load(products)
    yield
    db.pool().close()
