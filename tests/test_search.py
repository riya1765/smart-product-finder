import pytest

from spf import config
from spf.bm25 import bm25_scores, tokenize
from spf.db import pool
from spf.engine import answer, compare
from spf.models import ParsedQuery
from spf.search import MODES, fulltext_ids, fuse, rank, search


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("budget", [100, 499, 999, 2500, 50_000])
def test_a_product_above_the_budget_is_never_returned(products, mode, budget):
    """The most important promise of this app, checked in every search mode."""
    price = {p["id"]: p["price"] for p in products}
    query = ParsedQuery(text="black shoes bag lamp speaker", max_price=budget)
    ids = rank(query, mode)
    assert all(price[i] <= budget for i in ids)
    affordable = {i for i, value in price.items() if value <= budget}
    if mode == "vector":  # vector search ranks everything, so the list is only short if few products are allowed
        assert len(ids) == min(len(affordable), config.CANDIDATES)
    assert all(p.price <= budget for p in search(query, mode, k=10))


def test_budget_holds_from_sentence_to_answer():
    response = answer("bluetooth speaker under 2k")
    assert "Speaker" in response.results[0].product.name
    assert all(r.product.price <= 2000 for r in response.results)


def test_brand_limit():
    assert {r.product.brand for r in answer("kairo speaker").results} == {"Kairo"}


def test_every_mode_finds_an_easy_product():
    assert all("Yoga Mat" in found[0].name for found in compare("yoga mat").values())


def test_fusion_prefers_products_found_by_both_methods():
    assert fuse(["a", "b"], ["c", "b"])[0] == "b"


def test_says_no_and_suggests_one_limit():
    response = answer("yoga mat under 10")
    assert response.results == []
    assert "₹10" in response.message and "start at" in response.message


def test_says_no_when_the_product_does_not_exist():
    response = answer("submarine")
    assert response.results == []
    assert "don't have" in response.message


def test_symbols_do_not_break_the_search():
    assert answer("yoga mat' & | ! :* () --").results
    assert answer("?? !!").results == []


def test_same_interface_for_every_mode():
    for mode in MODES:
        found = search("yoga mat under 5000", mode, k=3)
        assert 0 < len(found) <= 3
        assert "Yoga Mat" in found[0].name
    with pytest.raises(ValueError):
        search("yoga mat", "magic")


def test_reranking_only_reorders_the_hybrid_results():
    query = ParsedQuery(text="black running shoes")
    assert set(rank(query, "hybrid_rerank")) == set(rank(query, "hybrid")[: config.RERANK_TOP])


def test_bm25_ranks_by_shared_words():
    assert tokenize("Curtains for my window") == ["curtain", "window"]
    scores = dict(bm25_scores("yoga mats"))
    names = {p.id: p.name for p in search("yoga mats", "keyword", k=1)}
    assert max(scores, key=scores.get) in names
    assert bm25_scores("zzzz") == []


def test_earlier_fulltext_search_still_works():
    with pool().connection() as conn:
        assert fulltext_ids(conn, ParsedQuery(text="yoga mat"))
