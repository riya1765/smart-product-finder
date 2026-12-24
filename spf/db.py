"""Step 2: store products and their vectors in PostgreSQL (pgvector)."""
import atexit
from functools import lru_cache

from pgvector.psycopg import register_vector
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from spf import config
from spf.embeddings import embed, product_text

SCHEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector;
DROP TABLE IF EXISTS products, brands;
CREATE TABLE products (
    id            text PRIMARY KEY,
    name          text NOT NULL,
    brand         text NOT NULL,
    category      text NOT NULL,
    category_path text NOT NULL,
    price         numeric(12, 2) NOT NULL CHECK (price > 0),
    rating        numeric(2, 1),  -- NULL = nobody rated it yet
    description   text NOT NULL,
    specs         jsonb NOT NULL,
    source        text NOT NULL,
    embedding     vector({config.EMBED_DIM}) NOT NULL,
    -- Full-text column. A match in the name (weight A) counts more than one in the description (D).
    search_text   tsvector GENERATED ALWAYS AS (
        setweight(to_tsvector('english', name), 'A') ||
        -- Without the top level: "Bags, Wallets & Belts" would make every bag match "wallet".
        setweight(to_tsvector('english', substr(category_path, length(category) + 1) || ' ' || brand), 'B') ||
        setweight(jsonb_to_tsvector('english', specs, '["string"]'), 'C') ||
        setweight(to_tsvector('english', description), 'D')
    ) STORED
);
CREATE TABLE brands (name text PRIMARY KEY);
"""
# Built after the rows are in: that is faster than updating the indexes row by row.
INDEXES = """
CREATE INDEX ON products USING hnsw (embedding vector_cosine_ops);
CREATE INDEX ON products USING gin (search_text);
CREATE INDEX ON products (price);
CREATE INDEX ON products (category);
ANALYZE products;
"""


@lru_cache(maxsize=1)
def pool() -> ConnectionPool:
    """Reuse connections. Opening a new one for every search would be slow."""
    connections = ConnectionPool(
        config.DATABASE_URL,
        min_size=1,
        max_size=4,
        kwargs={"row_factory": dict_row},
        configure=register_vector,
        check=ConnectionPool.check_connection,  # a free hosted database sleeps and drops connections
        open=True,
    )
    atexit.register(connections.close)  # otherwise scripts wait several seconds before they exit
    return connections


def load(products: list[dict]) -> None:
    """Rebuild the tables from scratch. All or nothing: a failure keeps the old data."""
    import psycopg

    from spf.ingest import filterable_brands  # needs pandas, which the running app does not

    vectors = embed([product_text(p) for p in products])
    with psycopg.connect(config.DATABASE_URL) as conn:
        conn.execute(SCHEMA)
        register_vector(conn)
        with conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO products
                   (id, name, brand, category, category_path, price, rating, description, specs, source, embedding)
                   VALUES (%(id)s, %(name)s, %(brand)s, %(category)s, %(category_path)s,
                           %(price)s, %(rating)s, %(description)s, %(specs)s, %(source)s, %(embedding)s)""",
                [{**p, "specs": Jsonb(p["specs"]), "embedding": v} for p, v in zip(products, vectors, strict=True)],
            )
            cur.executemany("INSERT INTO brands VALUES (%s)", [(b,) for b in filterable_brands(products)])
        conn.execute(INDEXES)
