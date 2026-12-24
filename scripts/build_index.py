"""Load the products and their vectors into PostgreSQL. This replaces the existing tables.

    python -m scripts.build_index [--if-empty] [--sample]
"""
import argparse
import json

import psycopg

from spf import config
from spf.db import load
from spf.ingest import clean_dataframe, load_raw, to_products


def already_loaded() -> bool:
    try:
        with psycopg.connect(config.DATABASE_URL) as conn:
            return conn.execute("SELECT count(*) FROM products").fetchone()[0] > 0
    except psycopg.errors.UndefinedTable:
        return False


def read_products(sample: bool) -> list[dict]:
    files = sorted(config.DATA_DIR.glob("products_*.jsonl"))
    if sample or not files:
        print("Using the small made-up sample catalogue.")
        return to_products(clean_dataframe(load_raw()), "Sample data")
    # splitlines() would also split on rare characters that can appear inside a product text
    return [json.loads(line) for f in files for line in f.read_text(encoding="utf-8").split("\n") if line]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--if-empty", action="store_true", help="do nothing if products are already loaded")
    ap.add_argument("--sample", action="store_true", help="load the made-up sample catalogue")
    args = ap.parse_args()
    if args.if_empty and already_loaded():
        print("Database already has products, nothing to do.")
    else:
        products = read_products(args.sample)
        load(products)
        print(f"Loaded {len(products)} products.")
