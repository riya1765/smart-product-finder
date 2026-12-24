import pytest
from fastapi.testclient import TestClient

from app import api as main
from spf import config

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def forget_visitors():
    main._recent.clear()


def test_search_and_health(products):
    body = client.get("/search", params={"q": "speaker under 2k"}).json()
    assert body["understood"]["max_price"] == 2000
    assert body["results"]
    assert client.get("/health").json() == {"status": "ok", "products": len(products)}


def test_compare_shows_four_modes():
    assert set(client.get("/compare", params={"q": "yoga mat"}).json()) == {"keyword", "vector", "hybrid", "hybrid_rerank"}


def test_bad_input_gets_a_clear_error():
    assert client.get("/search", params={"q": "x" * 201}).status_code == 422
    response = client.get("/search", params={"q": "above 5000 under 1000"})
    assert response.status_code == 422
    assert "minimum price" in response.json()["detail"]


def test_rate_limit(monkeypatch):
    monkeypatch.setattr(config, "RATE_LIMIT_PER_MINUTE", 2)
    codes = [client.get("/search", params={"q": "lamp"}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_page_loads():
    assert "Smart Product Finder" in client.get("/").text
