"""All the steps together: understand -> filter and search -> explain -> check."""
from spf import config
from spf.models import ParsedQuery, Product, SearchResponse
from spf.query_parser import parse_query
from spf.rag import explain
from spf.search import MODES, fetch, rank, search, vocabulary

LABELS = {"category": "category", "brand": "brand", "min_rating": "minimum rating"}


def suggest(query: ParsedQuery) -> str:
    """Step 6: nothing matched. Find ONE limit that would help if it were removed."""
    for name, value in query.limits().items():
        found = search(query.model_copy(update={name: None}), min_score=config.MIN_SCORE)
        if not found:
            continue
        if name == "max_price":
            return f"Nothing matches within ₹{value:,.0f}. The closest matches start at ₹{min(p.price for p in found):,.0f}."
        if name == "min_price":
            return f"Nothing matches above ₹{value:,.0f}. The closest matches go up to ₹{max(p.price for p in found):,.0f}."
        return f"Nothing matches with {LABELS[name]} “{value}”. Try removing the {LABELS[name]}."
    return "We don't have a product like that. Try describing it in other words."


def answer(text: str, limit: int = 5) -> SearchResponse:
    query = parse_query(text, *vocabulary())
    products = search(query, k=limit, min_score=config.MIN_SCORE)
    return SearchResponse(
        understood=query,
        results=explain(text, products),
        message=None if products else suggest(query),
    )


def compare(text: str, k: int = 5) -> dict[str, list[Product]]:
    """The same query in each search mode, for the "Compare" button."""
    query = parse_query(text, *vocabulary())
    return {mode: fetch(rank(query, mode)[:k], query.text) for mode in MODES}
