"""Step 1 of the four-mode test: collect results for a person to mark.

For every query it mixes the top 5 of ALL four modes, removes duplicates, shuffles them, and
does not say which mode found what. That keeps the marking fair to every mode.

Usage: python -m eval.export_to_label
Writes eval/to_label.csv and eval/label.html (the same rows, easier to click through).
"No match" queries are left out: the catalogue was searched to make sure that no product fits.
"""
import csv
import json
import random

from spf import config
from spf.db import pool
from spf.search import MODES, search

HERE = config.ROOT / "eval"
DEPTH = 5
COLUMNS = ["query_id", "query", "product_id", "name", "price", "category", "details", "label"]


def details(product) -> str:
    specs = ", ".join(f"{k}: {v}" for k, v in list(product.specs.items())[:5])
    return " | ".join(x for x in (specs, product.description[:140]) if x)


def rows() -> list[dict]:
    result = []
    for item in json.loads((HERE / "search_queries.json").read_text(encoding="utf-8")):
        if item["type"] == "no_match":
            continue
        found = {p.id: p for mode in MODES for p in search(item["query"], mode, DEPTH)}
        ids = sorted(found)
        random.Random(item["id"]).shuffle(ids)
        for pid in ids:
            p = found[pid]
            result.append(dict(zip(COLUMNS, [
                item["id"], item["query"], p.id, p.name, p.price, p.category_path, details(p), ""], strict=True)))
    # The first 10 are in random order. After that, final queries come first, always from the type with the
    # fewest marks so far. So a person can stop early and still have a fair mix. The order was fixed
    # before any mark was seen.
    order = json.loads((HERE / "label_order.json").read_text(encoding="utf-8"))
    order += [q for q in dict.fromkeys(r["query_id"] for r in result) if q not in order]
    return sorted(result, key=lambda r: order.index(r["query_id"]))


if __name__ == "__main__":
    data = rows()
    with (HERE / "to_label.csv").open("w", encoding="utf-8-sig", newline="") as f:  # -sig: Excel then shows ₹ and é
        writer = csv.DictWriter(f, COLUMNS)
        writer.writeheader()
        writer.writerows(data)
    # "<" is escaped so that a product text cannot end the script tag early.
    text = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    page = (HERE / "label_template.html").read_text(encoding="utf-8").replace("/*ROWS*/[]", text)
    (HERE / "label.html").write_text(page, encoding="utf-8")
    pool().close()
    print(f"{len(data)} rows from {len({r['query_id'] for r in data})} queries -> eval/to_label.csv and eval/label.html")
