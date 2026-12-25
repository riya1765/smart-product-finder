"""Measures the AI-written reasons (the RAG step) on the final test queries.

How many reasons pass the fact check in spf/rag.py, and does the model remove the right products?
Uses the products that are loaded, and only queries they can answer.

Usage: SPF_LLM=groq python -m eval.check_reasons
Writes eval/reasons_results.json and eval/reasons_results.md
"""
import json
import time

from eval.ai_label import read_marks
from eval.metrics import percentile
from spf import config
from spf.db import pool
from spf.llm import DEFAULT_MODELS
from spf.query_parser import parse_query
from spf.rag import _chain, _record, is_supported
from spf.search import search, vocabulary

HERE = config.ROOT / "eval"
MARKS = {"marked_wrong": 0, "marked_partly": 1, "marked_correct": 2, "not_marked": None}
SECONDS_BETWEEN = 20  # the free plan allows about 8,000 tokens a minute


def ask(query: str, products: list):
    """The same call as in spf.rag.explain, with patience for the free limit."""
    for attempt in range(4):
        try:
            start = time.perf_counter()
            answer = _chain().invoke({"query": query, "products": "\n".join(map(_record, products))})
            return answer, time.perf_counter() - start
        except Exception as error:  # noqa: BLE001 - counted below as a failed call
            print(f"    attempt {attempt + 1}: {type(error).__name__}: {str(error)[:200]}", flush=True)
            time.sleep(30)
    return None, None


def measure() -> dict:
    marks = read_marks(HERE / "ai_labels.csv")
    with pool().connection() as conn:
        loaded = {r["id"] for r in conn.execute("SELECT id FROM products")}
    answerable = {q for (q, pid), mark in marks.items() if mark == 2 and pid in loaded}
    items = json.loads((HERE / "search_queries.json").read_text(encoding="utf-8"))
    items = [q for q in items if q["split"] == "final" and q["id"] in answerable]
    known, details, seconds, failed = vocabulary(), [], [], 0
    for number, item in enumerate(items, start=1):
        products = search(parse_query(item["query"], *known))
        answer, took = ask(item["query"], products)
        if answer is None:
            failed += 1
            continue
        seconds.append(took)
        given = {i.product_id: i for i in answer.items}
        for p in products:
            r = given.get(p.id)
            details.append({
                "query": item["query"], "product_id": p.id, "mark": marks.get((item["id"], p.id)),
                "reason": r.reason if r else None, "evidence": r.evidence if r else None,
                "fits": r.fits if r else None, "supported": bool(r and is_supported(r, p))})
        print(f"{number} of {len(items)}  {item['query']}", flush=True)
        time.sleep(SECONDS_BETWEEN)
    written = [d for d in details if d["reason"]]
    removed = [d for d in details if d["fits"] is False]
    return {
        "model": config.LLM_MODEL or DEFAULT_MODELS.get(config.LLM_PROVIDER), "products": len(loaded), "queries": len(items),
        "failed_queries": failed, "results": len(details), "reasons_written": len(written),
        "passed_fact_check": sum(d["supported"] for d in written),
        "removed_as_wrong_kind": {name: sum(d["mark"] == mark for d in removed) for name, mark in MARKS.items()},
        "wrong_kind_in_total": sum(d["mark"] == 0 for d in details),
        "p50_s": percentile(seconds, 50) if seconds else None, "p95_s": percentile(seconds, 95) if seconds else None,
        "details": details,
    }


def markdown(r: dict) -> str:
    out = r["removed_as_wrong_kind"]
    lines = [
        "# AI-written reasons", "",
        f"{r['queries']} final queries on {r['products']} products, model {r['model']}. Failed calls: {r['failed_queries']}.", "",
        f"- Reasons written: {r['reasons_written']} for {r['results']} results",
        f"- Passed the fact check: {r['passed_fact_check']} of {r['reasons_written']}. "
        "The others were replaced by plain database facts.",
        f"- Removed as the wrong kind of product: {sum(out.values())}. Of these, {out['marked_wrong']} were marked wrong, "
        f"{out['marked_partly']} partly, {out['marked_correct']} correct, {out['not_marked']} had no mark.",
        f"- Wrong products among all results: {r['wrong_kind_in_total']}",
    ]
    if r["p50_s"] is not None:
        lines.append(f"- Time for one call: p50 {r['p50_s']:.2f} s, p95 {r['p95_s']:.2f} s")
    return "\n".join([*lines, ""])


if __name__ == "__main__":
    if config.LLM_PROVIDER == "none":
        raise SystemExit("Choose a model first, for example SPF_LLM=groq")
    results = measure()
    (HERE / "reasons_results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (HERE / "reasons_results.md").write_text(markdown(results), encoding="utf-8")
    print(markdown(results))
    if results["failed_queries"]:
        raise SystemExit(f"{results['failed_queries']} queries got no answer from the model")
