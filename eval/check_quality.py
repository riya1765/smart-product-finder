"""Fails if search got worse. GitHub runs it on every push.

It uses only the public Flipkart products, because the 2026 file may not be shared. So its numbers
are lower or higher than those in modes_results.md: compare them only with eval/baseline.json.
A result nobody has marked counts as wrong. After a big change, export and mark again.

Usage: python -m eval.check_quality          compare with the baseline
       python -m eval.check_quality --save   make today's numbers the new baseline
"""
import json
import sys
from statistics import mean

from eval.ai_label import read_marks
from eval.metrics_graded import hit_rate
from spf import config
from spf.db import pool
from spf.query_parser import parse_query
from spf.search import MODES, rank, vocabulary

HERE = config.ROOT / "eval"
BASELINE = HERE / "baseline.json"
ALLOWED_DROP = 0.03  # 3 percentage points


def measure() -> dict:
    items = json.loads((HERE / "search_queries.json").read_text(encoding="utf-8"))
    marks = read_marks(HERE / "ai_labels.csv")
    with pool().connection() as conn:
        loaded = {r["id"] for r in conn.execute("SELECT id FROM products")}
    # Only queries that these products can answer
    answerable = {query_id for (query_id, product_id), mark in marks.items() if mark == 2 and product_id in loaded}
    queries = [q for q in items if q["id"] in answerable]
    known = vocabulary()
    return {
        "products": len(loaded), "queries": len(queries),
        "hit_rate_at_5": {
            mode: mean(hit_rate([marks.get((q["id"], pid), 0) for pid in rank(parse_query(q["query"], *known), mode)[:5]])
                       for q in queries)
            for mode in MODES},
    }


def problems(now: dict, baseline: dict) -> list[str]:
    if (now["products"], now["queries"]) != (baseline["products"], baseline["queries"]):
        return ["The products or queries changed, so the baseline no longer fits. Check the change, then run with --save."]
    return [f"{mode}: {now['hit_rate_at_5'][mode]:.3f} is more than 3 points below {before:.3f}"
            for mode, before in baseline["hit_rate_at_5"].items() if now["hit_rate_at_5"][mode] < before - ALLOWED_DROP]


if __name__ == "__main__":
    result = measure()
    print(json.dumps(result, indent=1))
    if "--save" in sys.argv:
        BASELINE.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    elif found := problems(result, json.loads(BASELINE.read_text(encoding="utf-8"))):
        sys.exit("\n".join(found))
