"""Raw Kaggle CSV files -> data/products_*.jsonl (see data/README.md for the links).

    python -m scripts.prepare_data --flipkart data/raw/flipkart_com-ecommerce_sample.csv
                                   --amazon data/raw/amazon_products.csv
"""
import argparse
import json
from collections import Counter

from spf.config import DATA_DIR
from spf.ingest import balanced_sample, clean_amazon, clean_dataframe, drop_tiny_categories, load_raw, to_products

TOTAL = 5000
# The Flipkart data is from 2015-16. Old phones and laptops would only confuse people next to new ones.
REPLACED_BY_AMAZON = {"Mobiles & Accessories", "Computers", "Cameras & Accessories", "Wearable Smart Devices"}


def write(name: str, products: list[dict]) -> None:
    path = DATA_DIR / name
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(p, ensure_ascii=False) + "\n" for p in products)
    print(f"\n{len(products)} products -> {path}")
    for category, n in Counter(p["category"] for p in products).most_common():
        print(f"{n:6}  {category}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--flipkart", required=True)
    ap.add_argument("--amazon", help="recent electronics (optional)")
    args = ap.parse_args()

    recent = to_products(clean_amazon(load_raw(args.amazon)), "Amazon India, 2026") if args.amazon else []
    older = drop_tiny_categories(to_products(clean_dataframe(load_raw(args.flipkart)), "Flipkart, 2015-16"))
    if recent:
        older = [p for p in older if p["category"] not in REPLACED_BY_AMAZON]
        write("products_recent.jsonl", recent)
    older = balanced_sample(older, TOTAL - len(recent))
    half = len(older) // 2 + 1  # two files, so each stays small enough for a browser upload
    write("products_flipkart_1.jsonl", older[:half])
    write("products_flipkart_2.jsonl", older[half:])
