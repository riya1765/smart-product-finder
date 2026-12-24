"""Step 3: filter in SQL, then search in one of four modes.

    keyword        BM25: shared words
    vector         embeddings: similar meaning
    hybrid         keyword + vector, merged with Reciprocal Rank Fusion
    hybrid_rerank  the top 30 of hybrid, reordered by a cross-encoder
"""
import re
from functools import lru_cache

from spf import config
from spf.bm25 import bm25_scores
from spf.db import pool
from spf.embeddings import embed_query
from spf.models import ParsedQuery, Product
from spf.query_parser import parse_query
from spf.rerank import rerank_scores

MODES = ("keyword", "vector", "hybrid", "hybrid_rerank")
LIMIT_SQL = {
    "max_price": "price <= %(max_price)s",
    "min_price": "price >= %(min_price)s",
    "category": "category = %(category)s",
    "min_rating": "rating >= %(min_rating)s",
    "brand": "lower(brand) = lower(%(brand)s)",
}


def _source(query: ParsedQuery) -> str:
    """The table to search. With limits on, a smaller table holding only allowed products.

    MATERIALIZED makes PostgreSQL filter first. Otherwise the HNSW index could pick the
    30 nearest products, throw away the expensive ones, and leave us with almost nothing.
    """
    rules = [LIMIT_SQL[name] for name in query.limits()]
    where = f" WHERE {' AND '.join(rules)}" if rules else ""
    kind = "MATERIALIZED" if rules else "NOT MATERIALIZED"
    return f"WITH allowed AS {kind} (SELECT * FROM products{where}) "


def keyword_ids(conn, query: ParsedQuery) -> list[str]:
    """BM25 ranking of the products that respect the limits."""
    ranked = [pid for pid, _ in bm25_scores(query.text)]
    if query.limits():
        allowed = {r["id"] for r in conn.execute(_source(query) + "SELECT id FROM allowed", query.model_dump())}
        ranked = [pid for pid in ranked if pid in allowed]
    return ranked[: config.CANDIDATES]


def fulltext_ids(conn, query: ParsedQuery) -> list[str]:
    """The earlier keyword search, inside PostgreSQL. It is not one of the four modes; it is kept
    because it needs no index in memory. A product may match any of the words, not all of them.

    Rare words count more: in "something for my curtains" only "curtains" says what is wanted.
    weight = ln(all products / products with this word), the "IDF" idea that BM25 also uses.
    The array says how much a match counts in: description, specs, category and brand, name.
    """
    sql = _source(query) + """,
        words AS (
            SELECT quote_literal(word)::tsquery AS word
            FROM unnest(tsvector_to_array(to_tsvector('english', %(text)s))) AS word
        ),
        weighted AS (
            SELECT word, ln((SELECT count(*) FROM products)::float / greatest(count(p.id), 1)) AS weight
            FROM words LEFT JOIN products p ON p.search_text @@ word GROUP BY word
        )
        SELECT a.id FROM allowed a JOIN weighted w ON a.search_text @@ w.word
        GROUP BY a.id
        ORDER BY sum(w.weight * ts_rank('{0.2, 0.4, 0.6, 1.0}', a.search_text, w.word)) DESC, a.id
        LIMIT %(n)s"""
    return [r["id"] for r in conn.execute(sql, {**query.model_dump(), "n": config.CANDIDATES})]


def vector_ids(conn, query: ParsedQuery, vector) -> list[str]:
    """Nearest products by meaning. <=> is cosine distance in pgvector."""
    conn.execute(f"SET hnsw.ef_search = {config.CANDIDATES * 2}")  # look wider: more accurate
    sql = _source(query) + "SELECT id FROM allowed ORDER BY embedding <=> %(v)s LIMIT %(n)s"
    return [r["id"] for r in conn.execute(sql, {**query.model_dump(), "v": vector, "n": config.CANDIDATES})]


def fuse(*rankings: list[str]) -> list[str]:
    """Reciprocal Rank Fusion: each list gives a product 1 / (60 + its position).

    It uses positions only, because keyword scores and vector distances are on
    different scales and cannot simply be added.
    """
    scores: dict[str, float] = {}
    for ranking in rankings:
        for position, pid in enumerate(ranking, start=1):
            scores[pid] = scores.get(pid, 0) + 1 / (config.RRF_K + position)
    return sorted(scores, key=lambda pid: (-scores[pid], pid))


def rank(query: ParsedQuery, mode: str = config.SEARCH_MODE) -> list[str]:
    """Product IDs, best first."""
    if mode not in MODES:
        raise ValueError(f"Unknown mode {mode!r}. Choose one of {', '.join(MODES)}.")
    if not re.search(r"\w", query.text):  # "?? !!" has nothing to search for
        return []
    with pool().connection() as conn:
        if mode == "keyword":
            return keyword_ids(conn, query)
        by_meaning = vector_ids(conn, query, embed_query(query.text))
        if mode == "vector":
            return by_meaning
        merged = fuse(keyword_ids(conn, query), by_meaning)
    if mode == "hybrid":
        return merged
    return rerank(query.text, merged[: config.RERANK_TOP])


def rerank(text: str, ids: list[str]) -> list[str]:
    """The same products in a new order: best cross-encoder score first."""
    products = fetch(ids, text)
    # Name and category only: about 6 times faster than the full text, and no worse on the tuning queries
    scores = rerank_scores(text, [f"{p.name}. {p.category_path}" for p in products])
    order = sorted(range(len(ids)), key=lambda i: (-scores[i], i))
    return [ids[i] for i in order]


def fetch(ids: list[str], text: str) -> list[Product]:
    """Full products in the given order, with their similarity to the text."""
    with pool().connection() as conn:
        rows = conn.execute(
            """SELECT id, name, brand, category, category_path, price, rating, description, specs, source,
                      1 - (embedding <=> %(v)s) AS similarity
               FROM products WHERE id = ANY(%(ids)s)""",
            {"v": embed_query(text), "ids": ids},
        ).fetchall()
    by_id = {r["id"]: Product(**r) for r in rows}
    return [by_id[i] for i in ids]


def search(
    query: str | ParsedQuery, mode: str = config.SEARCH_MODE, k: int = 5, min_score: float = -1
) -> list[Product]:
    """The k best products for a sentence, in any of the four modes.

    min_score removes products that are not similar enough. The app uses it; the default keeps all.
    """
    if isinstance(query, str):
        query = parse_query(query, *vocabulary())
    return [p for p in fetch(rank(query, mode), query.text) if p.similarity >= min_score][:k]


@lru_cache(maxsize=1)
def vocabulary() -> tuple[list[str], list[str], set[str]]:
    """Known categories, brands and words, read once from the database."""
    with pool().connection() as conn:
        categories = [r["category"] for r in conn.execute("SELECT DISTINCT category FROM products ORDER BY 1")]
        brands = [r["name"] for r in conn.execute("SELECT name FROM brands")]
        # 'simple' keeps whole words ("headphones"), where 'english' would shorten them ("headphon").
        # A word used by fewer than 3 products may itself be a typo.
        words = conn.execute(
            """SELECT word FROM ts_stat(
                   'SELECT to_tsvector(''simple'', name || '' '' || category_path || '' '' || description) FROM products')
               WHERE ndoc >= 3"""
        )
        return categories, brands, {r["word"] for r in words}
