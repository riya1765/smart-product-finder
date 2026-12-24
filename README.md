# Smart Product Finder

Type what you need in everyday language, such as "light laptop for college under 50k" or "500 se kam wali tshirt",
and get matching products from a catalogue of real Flipkart and Amazon India listings.

The project started as [uday338/smart-product-finder](https://github.com/uday338/smart-product-finder) (LangChain + Chroma,
179 made-up products). This version uses real products and answers one question: **which search method works best?**

## Results

5,000 products, 100 test queries. Quality is scored on the 64 final queries that should have an answer.
Machine: Intel Xeon 2.10 GHz (CPU only), 400 timed searches per mode.

| Mode | Hit Rate@5 | MRR@5 | NDCG@5 | p50 | p95 |
|---|---|---|---|---|---|
| keyword (BM25) | 0.781 | 0.743 | 0.716 | 8.0 ms | 18.0 ms |
| vector | 0.781 | 0.701 | 0.693 | 8.8 ms | 23.3 ms |
| hybrid | 0.797 | 0.726 | 0.724 | 13.2 ms | 37.4 ms |
| **hybrid + reranking** (default) | **0.828** | **0.788** | **0.783** | 246.2 ms | 370.4 ms |

- Reranking scored highest but is about 19 times slower than hybrid. It gained only 2 queries out of 64 in Hit Rate@5,
  so the difference could be chance.
- Hybrid alone is not clearly better than keyword search: 1 query out of 64.
- No result broke a price limit (0 of 429).

Full numbers, also by query type: [eval/modes_results.md](eval/modes_results.md)

## How it works

```mermaid
flowchart LR
    U[Web page] --> F[FastAPI]
    F --> P[1. Read limits and fix spelling]
    P --> S[2. Filter by price, brand,<br>category, rating in SQL]
    S --> K[3a. BM25 keyword search]
    S --> V[3b. Vector search]
    K --> R[4. Merge with RRF]
    V --> R
    R --> X[5. Rerank the top 30]
    X --> E[6. Reasons from product facts]
    E --> U
    D[(PostgreSQL + pgvector)] --- S
```

| File | What it does |
|---|---|
| `spf/ingest.py`, `spf/db.py` | Clean the products and store them with their vectors |
| `spf/query_parser.py`, `spf/words.py` | Find the limits in a sentence, fix spelling |
| `spf/bm25.py`, `spf/embeddings.py`, `spf/rerank.py` | The three scoring methods |
| `spf/search.py` | The four search modes |
| `spf/engine.py`, `spf/rag.py` | All steps together, reasons, answer check |
| `app/` | API and web page |
| `eval/` | Test queries, marks, measurements |

## Run it

Python 3.12 and PostgreSQL with pgvector. The easiest way to get the database is Docker:

```
docker compose up -d db
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python -m scripts.build_index
uvicorn app.api:app
```

Open http://localhost:8000. Run the tests with `pytest`.

Git contains only the Flipkart products (4,175). The licence of the 825 Amazon products does not clearly allow sharing them:
see [data/README.md](data/README.md) for where to download them.

## How it is measured

1. `eval/search_queries.json` has 100 queries: names, descriptions, limits, misspellings, Hinglish, and 20 with no valid answer.
2. `python -m eval.export_to_label` mixes the top 5 of all four modes and hides which mode found what.
3. `python -m eval.ai_label` asks a language model (gpt-oss-120b) to mark each product: 2 correct, 1 partly, 0 wrong.
   A person marked 167 of the 824 results too. Both agree on "correct or not" for 147 of 167 (88.0%, kappa 0.47 on the 0/1/2 marks).
4. `python -m eval.compare_modes` measures everything and saves JSON and a table. It needs both product files.
5. `python -m eval.check_quality` runs on every push, on the Flipkart products only. It fails if Hit Rate@5 of any mode
   drops more than 3 percentage points below `eval/baseline.json`.

## Design decisions

- **Filter first, then search.** Limits are applied in SQL before the search, so a product above the budget can never appear.
- **Merge by position (RRF).** BM25 scores and vector distances are on different scales and cannot be added.
- **Rerank only 30 products.** The cross-encoder reads the query and each product together. That is accurate but slow.
- **PostgreSQL for everything.** Products, limits and vectors live in one place, with no separate vector database.

## Limitations

- Most marks come from a language model, and it is not always right. On the 13 final queries that a person also marked,
  vector search found 13 and reranking 12, so the order of the modes depends partly on who marks.
- Hinglish is weak: at best 7 of 12 queries. The models do not know words like "chappal" or "chhata".
- Saying "no good match" is weak: a cut-off that refuses 9 of 11 impossible queries also refuses 15 of 64 real ones.
- The app's own cut-off (`MIN_SCORE`) was chosen on an earlier set of queries, before reranking became the default.
- Prices are a snapshot: 2015-16 for Flipkart, 2026 for Amazon.
- Reasons are built from product facts. An optional LLM can write them (`SPF_LLM=groq`), but its quality is not measured.
- Rebuilding the vector index can change a few results: on the Flipkart products, Hit Rate@5 moved by 1 query of 48.
- Measured with one user at a time. The app is not hosted anywhere.
