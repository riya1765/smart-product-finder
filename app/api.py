"""FastAPI server + a small web page.

    uvicorn app.api:app --reload      ->  http://127.0.0.1:8000

  GET /search?q=...&limit=5   filter, search, explain, check
  GET /compare?q=...          the four search modes side by side
  GET /health
"""
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import ValidationError

from spf import config
from spf.db import pool
from spf.engine import answer, compare
from spf.models import Product, SearchResponse

app = FastAPI(title="Smart Product Finder", version="2.0.0", description="Search products in everyday language.")
_recent: dict[str, deque] = defaultdict(deque)


def rate_limit(request: Request) -> None:
    """At most N searches per minute for each visitor.

    The counts live in memory, so each running copy of the app counts separately.
    """
    now, ip = time.monotonic(), request.client.host if request.client else "unknown"
    if len(_recent) > 10_000:  # do not let the list of visitors grow forever
        _recent.clear()
    calls = _recent[ip]
    while calls and now - calls[0] > 60:
        calls.popleft()
    if len(calls) >= config.RATE_LIMIT_PER_MINUTE:
        raise HTTPException(429, "Too many searches. Please wait a minute.")
    calls.append(now)


UserQuery = Annotated[str, Query(min_length=2, max_length=config.MAX_QUERY_CHARS)]


@app.get("/search", dependencies=[Depends(rate_limit)])
def search_products(
    q: UserQuery,
    limit: Annotated[int, Query(ge=1, le=10)] = config.TOP_K,
) -> SearchResponse:
    return answer(q, limit)


@app.get("/compare", dependencies=[Depends(rate_limit)])
def compare_methods(q: UserQuery) -> dict[str, list[Product]]:
    return compare(q)


@app.exception_handler(ValidationError)
def contradicting_limits(_: Request, error: ValidationError) -> JSONResponse:
    """For example "above 5000 under 1000"."""
    return JSONResponse({"detail": error.errors()[0]["msg"].removeprefix("Value error, ")}, status_code=422)


@app.get("/health")
def health() -> dict:
    with pool().connection() as conn:
        count = conn.execute("SELECT count(*) AS n FROM products").fetchone()["n"]
    return {"status": "ok", "products": count}


@app.get("/", include_in_schema=False)
def page() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")
