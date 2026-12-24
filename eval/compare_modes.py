"""Compares the four search modes and saves every number.

Usage: python -m eval.compare_modes
Reads  eval/search_queries.json, eval/ai_labels.csv (marks by an AI model)
       and eval/labels.csv (marks by a person for some of the queries, used as a check)
Writes eval/modes_results.json and eval/modes_results.md
"""
import json
import platform
import time
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import mean

from eval.ai_label import MODEL, agreement, read_marks
from eval.metrics import percentile
from eval.metrics_graded import hit_rate, ndcg, reciprocal_rank
from spf import config
from spf.bm25 import bm25_scores
from spf.db import pool
from spf.embeddings import embed_query
from spf.query_parser import parse_query
from spf.rerank import rerank_scores
from spf.search import MODES, fetch, rank, vocabulary

HERE = config.ROOT / "eval"
K = 5
TIMED_ROUNDS = 4  # 100 queries x 4 = 400 timed searches for each mode


def cpu_name() -> str:
    info = Path("/proc/cpuinfo")
    if info.exists():
        for line in info.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor()


def by_query(marks: dict[tuple[str, str], int]) -> dict[str, dict[str, int]]:
    labels = defaultdict(dict)
    for (query_id, product_id), mark in marks.items():
        labels[query_id][product_id] = mark
    return labels


def allowed(query: dict, price: float) -> bool:
    """The true limits are written by hand in search_queries.json, so this also catches parsing mistakes."""
    return query.get("min_price", 0) <= price <= query.get("max_price", float("inf"))


def confidence(query, mode: str) -> float:
    """One number for "how sure is this mode that it found something"."""
    ids = rank(query, mode)[:K]
    if not ids:
        return float("-inf")
    if mode == "keyword":
        return dict(bm25_scores(query.text))[ids[0]]
    products = fetch(ids, query.text)
    if mode == "hybrid_rerank":
        return rerank_scores(query.text, [f"{products[0].name}. {products[0].category_path}"])[0]
    return max(p.similarity for p in products)


def choose_cut_off(real: list[float], impossible: list[float]) -> float:
    """The cut-off that is right most often on the tuning queries. Both groups count equally."""
    def quality(cut: float) -> float:
        return mean(s >= cut for s in real) + mean(s < cut for s in impossible)

    values = sorted({*real, *impossible})
    candidates = [values[0]] + [(a + b) / 2 for a, b in zip(values, values[1:], strict=False)]
    return max(candidates, key=quality)


def time_searches(queries: list[str], mode: str) -> list[float]:
    """Milliseconds from the typed text to the ranked product IDs."""
    known = vocabulary()
    for text in queries[:10]:  # warm-up: loads the models and fills the database cache
        rank(parse_query(text, *known), mode)
    times = []
    for _ in range(TIMED_ROUNDS):
        for text in queries:
            embed_query.cache_clear()  # each search must do its full work
            start = time.perf_counter()
            rank(parse_query(text, *known), mode)
            times.append((time.perf_counter() - start) * 1000)
    return times


def evaluate() -> dict:
    items = json.loads((HERE / "search_queries.json").read_text(encoding="utf-8"))
    parsed = {q["id"]: parse_query(q["query"], *vocabulary()) for q in items}
    ai, person = read_marks(HERE / "ai_labels.csv"), read_marks(HERE / "labels.csv")
    labels, person_labels = by_query(ai), by_query(person)
    final = [q for q in items if q["split"] == "final"]
    scored = [q for q in final if q["type"] != "no_match"]
    if unmarked := [q["query"] for q in scored if q["id"] not in labels]:
        raise SystemExit(f"Not marked yet: {unmarked}. Run python -m eval.ai_label")
    both = [q["id"] for q in scored if q["id"] in person_labels]
    with pool().connection() as conn:
        price = {r["id"]: float(r["price"]) for r in conn.execute("SELECT id, price FROM products")}

    modes, details = {}, []
    for mode in MODES:
        found = {q["id"]: rank(parsed[q["id"]], mode)[:K] for q in items}
        per_query = {}
        for q in scored:
            known = labels[q["id"]]
            if missing := [pid for pid in found[q["id"]] if pid not in known]:
                raise SystemExit(f"{mode}, '{q['query']}': results without a mark: {missing}. Export and mark again.")
            marks = [known[pid] for pid in found[q["id"]]]
            per_query[q["id"]] = {
                "hit": hit_rate(marks), "mrr": reciprocal_rank(marks), "ndcg": ndcg(marks, list(known.values())), "marks": marks}
        by_type = defaultdict(list)
        for q in scored:
            by_type[q["type"]].append(per_query[q["id"]]["hit"])

        sure = {q["id"]: confidence(parsed[q["id"]], mode) for q in items}
        def group(split, impossible, scores=sure):
            return [scores[q["id"]] for q in items if q["split"] == split and (q["type"] == "no_match") == impossible]
        cut = choose_cut_off(group("tune", False), group("tune", True))

        limited = [(q, pid) for q in items for pid in found[q["id"]] if "max_price" in q or "min_price" in q]
        times = time_searches([q["query"] for q in items], mode)
        modes[mode] = {
            "hit_rate_at_5": mean(r["hit"] for r in per_query.values()),
            "mrr_at_5": mean(r["mrr"] for r in per_query.values()),
            "ndcg_at_5": mean(r["ndcg"] for r in per_query.values()),
            # The same queries scored twice: does the winner depend on who made the marks?
            "check_hits": {"queries": len(both), "ai": int(sum(per_query[i]["hit"] for i in both)),
                           "person": int(sum(hit_rate([person_labels[i][p] for p in found[i]]) for i in both))},
            "hits_by_type": {t: [int(sum(v)), len(v)] for t, v in sorted(by_type.items())},
            "no_match_cut_off": cut,
            "no_match_correct": [sum(s < cut for s in group("final", True)), len(group("final", True))],
            "real_queries_refused": [sum(s < cut for s in group("final", False)), len(group("final", False))],
            "outside_price_limit": [sum(not allowed(q, price[pid]) for q, pid in limited), len(limited)],
            "p50_ms": percentile(times, 50), "p95_ms": percentile(times, 95), "timed_searches": len(times),
        }
        details += [{"mode": mode, "query": q["query"], "id": q["id"], **per_query[q["id"]]} for q in scored]
    return {
        "date": str(date.today()), "products": len(price), "queries": len(items), "final_queries": len(final),
        "scored_queries": len(scored), "marks_in_scored_queries": sum(len(labels[q["id"]]) for q in scored),
        "marked_by": MODEL, "agreement": agreement(ai, person),
        "machine": f"{cpu_name()}, {platform.system()}", "embedding_model": config.EMBED_MODEL, "reranker": config.RERANK_MODEL,
        "modes": modes, "per_query": details,
    }


def markdown(r: dict) -> str:
    n = r["scored_queries"]
    lines = [
        "# Four search modes compared", "",
        f"{r['products']} products, {r['queries']} test queries, {r['date']}. Machine: {r['machine']}.", "",
        f"Quality: {n} final queries whose results were marked by the AI model {r['marked_by']} "
        "(2 = correct, 1 = partly, 0 = wrong). "
        f"One query changes Hit Rate@5 by {100 / n:.1f} points, so small differences mean little.", "", r["agreement"], "",
        "| Mode | Hit Rate@5 | MRR@5 | NDCG@5 | p50 | p95 |", "|---|---|---|---|---|---|"]
    for name, m in r["modes"].items():
        lines.append(f"| {name} | {m['hit_rate_at_5']:.3f} | {m['mrr_at_5']:.3f} | {m['ndcg_at_5']:.3f} "
                     f"| {m['p50_ms']:.1f} ms | {m['p95_ms']:.1f} ms |")
    types = list(next(iter(r["modes"].values()))["hits_by_type"])
    lines += ["", "Hit Rate@5 by query type (queries with a correct result / queries):", "",
              "| Mode | " + " | ".join(types) + " |", "|---" * (len(types) + 1) + "|"]
    for name, m in r["modes"].items():
        lines.append(f"| {name} | " + " | ".join("{}/{}".format(*m["hits_by_type"][t]) for t in types) + " |")
    lines += ["", "Saying \"no good match\", with a cut-off chosen on the tuning queries:", "",
              "| Mode | No-match queries refused (good) | Real queries refused (bad) | Results outside the price limit |",
              "|---|---|---|---|"]
    for name, m in r["modes"].items():
        lines.append(f"| {name} | {m['no_match_correct'][0]} of {m['no_match_correct'][1]} | {m['real_queries_refused'][0]} of "
                     f"{m['real_queries_refused'][1]} | {m['outside_price_limit'][0]} of {m['outside_price_limit'][1]} |")
    checked = next(iter(r["modes"].values()))["check_hits"]["queries"]
    lines += ["", f"Check: Hit Rate@5 on the {checked} final queries that a person also marked:", "",
              "| Mode | With the AI marks | With the person's marks |", "|---|---|---|"]
    for name, m in r["modes"].items():
        lines.append(f"| {name} | {m['check_hits']['ai']}/{checked} | {m['check_hits']['person']}/{checked} |")
    timed = next(iter(r["modes"].values()))["timed_searches"]
    speed = (f"Speed: from typed text to ranked product IDs, {timed} timed searches per mode after warm-up, "
             "one user, database on the same machine, no LLM.")
    return "\n".join([*lines, "", speed, ""])


if __name__ == "__main__":
    results = evaluate()
    (HERE / "modes_results.json").write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    (HERE / "modes_results.md").write_text(markdown(results), encoding="utf-8")
    pool().close()
    print(markdown(results))
