from types import SimpleNamespace

import pytest

from spf import config
from spf import rag as ex
from spf.models import Product

LAPTOP = Product(id="p1", name="Zeno Slim 14 Laptop", brand="Zeno", category="Computers", category_path="Computers > Laptops",
                 price=48990, description="Light laptop for college", specs={"RAM": "8 GB"}, source="test")


@pytest.mark.parametrize("reason, evidence, ok", [
    ("Light laptop with 8 GB RAM", "Light laptop for college", True),
    ("Costs only ₹48,990", "8 GB", True),
    ("Costs only ₹38,990", "8 GB", False),             # wrong price
    ("Costs Rs. 14", "8 GB", False),                   # a real number, but not the price
    ("Has 16 GB RAM", "Light laptop", False),          # wrong spec
    ("Has a touchscreen", "bright touchscreen", False),  # the quote is not in the record
    ("Great laptop", "", False),
])
def test_reason_must_match_the_record(reason, evidence, ok):
    assert ex.is_supported(ex.Reason(product_id="p1", reason=reason, evidence=evidence), LAPTOP) is ok


def use_llm(monkeypatch, invoke):
    monkeypatch.setattr(config, "LLM_PROVIDER", "fake")
    monkeypatch.setattr(ex, "_chain", lambda: SimpleNamespace(invoke=invoke))


def test_invented_products_and_facts_are_dropped(monkeypatch):
    items = [
        ex.Reason(product_id="invented", reason="Amazing", evidence="Light laptop"),
        ex.Reason(product_id="p1", reason="Has 64 GB RAM", evidence="Light laptop"),
    ]
    use_llm(monkeypatch, lambda _: ex.Reasons(items=items))
    results = ex.explain("laptop", [LAPTOP])
    assert [r.product.id for r in results] == ["p1"]
    assert results[0].reason == ex.plain_reason(LAPTOP)


def test_search_still_works_when_the_llm_is_down(monkeypatch):
    def broken(_):
        raise TimeoutError

    use_llm(monkeypatch, broken)
    assert "8 GB" in ex.explain("laptop", [LAPTOP])[0].reason


def test_llm_can_remove_a_wrong_kind_of_product(monkeypatch):
    item = ex.Reason(product_id="p1", fits=False, reason="This is a laptop", evidence="Light laptop")
    use_llm(monkeypatch, lambda _: ex.Reasons(items=[item]))
    assert ex.explain("washing machine", [LAPTOP]) == []
