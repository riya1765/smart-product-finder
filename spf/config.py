"""All settings in one place. Override any of them with environment variables
(or a .env file in the project root)."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

try:  # optional
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:
    pass


DATA_DIR = ROOT / "data"
SAMPLE_CSV = DATA_DIR / "products_raw.csv"  # small made-up catalogue: tests and the 40-query benchmark
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://finder:finder@localhost:5432/finder")

EMBED_MODEL = os.getenv("SPF_EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
EMBED_CACHE = os.getenv("EMBED_CACHE", str(ROOT / ".models"))
EMBED_PATH = os.getenv("SPF_EMBED_PATH") or None  # a folder with the model files, for use without internet
EMBED_DIM = 384

# LLM for the reasons: "none" (plain facts), "groq", "openai" or "ollama".
# Pick the model with SPF_LLM_MODEL.
LLM_PROVIDER = os.getenv("SPF_LLM", "none").lower()
LLM_MODEL = os.getenv("SPF_LLM_MODEL", "")

TOP_K = int(os.getenv("SPF_TOP_K", "5"))

# The reranker reorders the best results of hybrid search
RERANK_MODEL = os.getenv("SPF_RERANK_MODEL", "Xenova/ms-marco-MiniLM-L-6-v2")
RERANK_PATH = os.getenv("SPF_RERANK_PATH") or None  # a folder with the model files, for use without internet
RERANK_TOP = 30

# How a normal search works: keyword, vector, hybrid or hybrid_rerank (best quality in eval/modes_results.md)
SEARCH_MODE = os.getenv("SPF_SEARCH_MODE", "hybrid_rerank")
CANDIDATES = 30  # how many results each search method hands to the fusion step
RRF_K = 60  # standard Reciprocal Rank Fusion constant
# Products less similar than this to the query are treated as "not a match".
# Chosen on an earlier set of tuning queries. A weak point: see "Limitations" in the README.
MIN_SCORE = float(os.getenv("SPF_MIN_SCORE", "0.25"))

MAX_QUERY_CHARS = 200
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "20"))
