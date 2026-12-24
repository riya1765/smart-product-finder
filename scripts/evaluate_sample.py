"""Quick benchmark: the four search modes on the small made-up catalogue.
The main accuracy test, on real products, is eval/compare_modes.py.

Each query in data/eval_queries.json lists the product *types* that are a
correct answer. A retrieved product counts as relevant if its type is in that list.

Metrics (all averaged over queries, higher is better):
  Hit@k    did at least one relevant product show up in the top k?
  MRR      1 / rank of the first relevant product (0 if none in top k)
  nDCG@k   rewards putting relevant products near the top
  P@k      fraction of the top k that is relevant

It replaces the tables in the database, so point it at the test database:

    DATABASE_URL=postgresql://finder:finder@localhost:5432/finder_test python -m scripts.evaluate_sample
"""
import argparse
import json
import math
import sys
import time

from scripts.build_index import read_products
from spf import config
from spf.db import load
from spf.embeddings import embed_query
from spf.ingest import load_raw
from spf.query_parser import parse_query
from spf.search import MODES, fetch, rank

EVAL_QUERIES = config.DATA_DIR / "eval_queries.json"


def metrics(ranked_types: list[str], relevant: set[str], k: int) -> dict:
    rel = [1 if t in relevant else 0 for t in ranked_types[:k]]
    first = next((i for i, r in enumerate(rel) if r), None)
    dcg = sum(r / math.log2(i + 2) for i, r in enumerate(rel))
    # ideal: every slot relevant (each type has 2-4 products, so k<=5 is reachable for most)
    idcg = sum(1 / math.log2(i + 2) for i in range(k))
    return {
        "hit": 1.0 if first is not None else 0.0,
        "mrr": 1.0 / (first + 1) if first is not None else 0.0,
        "ndcg": dcg / idcg,
        "precision": sum(rel) / k,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=5)
    args = ap.parse_args()
    k = args.k

    if not config.DATABASE_URL.endswith("_test"):
        sys.exit("This replaces all products. Set DATABASE_URL to a database whose name ends in _test.")
    products = read_products(sample=True)
    load(products)
    raw = load_raw()
    type_of = dict(zip(raw["uniq_id"].str.strip(), raw["type_id"], strict=True))
    queries = json.loads(EVAL_QUERIES.read_text())
    modes = MODES
    embed_query("warm up")

    def find(text, mode, k):
        query = parse_query(text)
        return fetch(rank(query, mode)[:k], query.text)

    groups = {"all": queries,
              "keyword-style": [q for q in queries if q["style"] == "keyword"],
              "natural-language": [q for q in queries if q["style"] == "natural"]}

    per_query = {m: [] for m in modes}
    latency = {}
    for m in modes:
        t = time.perf_counter()
        for q in queries:
            embed_query.cache_clear()
            types = [type_of[p.id] for p in find(q["query"], m, k)]
            per_query[m].append(metrics(types, set(q["relevant"]), k))
        latency[m] = (time.perf_counter() - t) / len(queries) * 1000

    lines = [f"# Retrieval evaluation (k={k}, {len(queries)} queries, {len(products)} products)", ""]
    for gname, gq in groups.items():
        idx = [queries.index(q) for q in gq]
        lines += [f"## {gname} ({len(gq)} queries)", "",
                  f"| method | Hit@{k} | MRR | nDCG@{k} | P@{k} |", "|---|---|---|---|---|"]
        for m in modes:
            avg = {key: sum(per_query[m][i][key] for i in idx) / len(idx) for key in ["hit", "mrr", "ndcg", "precision"]}
            lines.append(f"| {m} | {avg['hit']:.2f} | {avg['mrr']:.2f} | {avg['ndcg']:.2f} | {avg['precision']:.2f} |")
        lines.append("")
    lines += ["## Average latency per query (ms, this machine)", "",
              "| method | ms |", "|---|---|"] + [f"| {m} | {latency[m]:.1f} |" for m in modes] + [""]

    # show where keyword lookup fails and semantic succeeds
    lines += ["## Examples where keyword lookup missed but semantic search found it", ""]
    for i, q in enumerate(queries):
        if per_query["keyword"][i]["hit"] == 0 and per_query["vector"][i]["hit"] == 1:
            top = find(q["query"], "vector", 1)[0].name
            lines.append(f"- \"{q['query']}\" -> {top}")
    lines.append("")
    lines += ["## Queries semantic search still misses (top 5)", ""]
    for i, q in enumerate(queries):
        if per_query["vector"][i]["hit"] == 0:
            got = [h.name for h in find(q['query'], 'vector', 3)]
            lines.append(f"- \"{q['query']}\" wanted {q['relevant']}, got {got}")

    report = "\n".join(lines)
    print(report)
    out = config.ROOT / "results" / "eval_sample.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(report + "\n")
    print(f"\nSaved -> {out}")


if __name__ == "__main__":
    main()
