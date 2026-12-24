"""BM25 keyword ranking: products that share words with the query.

Rare words count more, repeating a word helps less and less, and a long description gets no
unfair advantage. The index lives in memory. It is built once from the database.
"""
import re
from functools import lru_cache

from py_rust_stemmers import SnowballStemmer
from rank_bm25 import BM25Okapi

from spf.db import pool

_stemmer = SnowballStemmer("english")
_STOP = set(
    "a an the and or for to of in on at my i me is it with without that this be can can't cannot "
    "want need some something all from when by so too very are am do does your you get after".split()
)


def tokenize(text: str) -> list[str]:
    """'Curtains for my window' -> ['curtain', 'window']"""
    return [_stemmer.stem_word(t) for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOP]


@lru_cache(maxsize=1)
def _index() -> tuple[list[str], BM25Okapi]:
    with pool().connection() as conn:
        # Without the top category level: "Bags, Wallets & Belts" would make every bag match "wallet".
        rows = conn.execute(
            """SELECT id, concat_ws(' ', name, brand, substr(category_path, length(category) + 1), description,
                      (SELECT string_agg(value, ' ') FROM jsonb_each_text(specs))) AS text
               FROM products ORDER BY id"""
        ).fetchall()
    return [r["id"] for r in rows], BM25Okapi([tokenize(r["text"]) for r in rows])


def bm25_scores(text: str) -> list[tuple[str, float]]:
    """(product ID, score) for every product that shares a word with the text, best first."""
    ids, index = _index()
    scores = index.get_scores(tokenize(text))
    found = [(ids[i], float(scores[i])) for i in scores.nonzero()[0]]
    return sorted(found, key=lambda pair: (-pair[1], pair[0]))
