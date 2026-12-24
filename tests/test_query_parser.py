import pytest
from pydantic import ValidationError

from spf.query_parser import parse_query


@pytest.mark.parametrize("text, low, high", [
    ("light laptop for college under 50k", None, 50_000),
    ("shoes below Rs. 1,500", None, 1500),
    ("shoes under 500 rupees", None, 500),
    ("not more than 800 bag", None, 800),
    ("laptop within 1.5 lakh", None, 150_000),
    ("watch above 2000", 2000, None),
    ("watch between 2 and 5k", 2000, 5000),
    ("bag from 500 to 1000", 500, 1000),
    ("gift around 1000", 750, 1250),
    ("500 se kam wali tshirt", None, 500),
    ("2 hazaar ke andar joote", None, 2000),
    ("1000 tak ka bag", None, 1000),
    ("above 500 under 900 shirt", 500, 900),
    # Numbers that are not prices
    ("bag under 5 kg", None, None),
    ("tv above 32 inch", None, None),
    ("pack of 3 socks", None, None),
    ("suitcase under 10kg", None, None),
])
def test_price_limits(text, low, high):
    parsed = parse_query(text)
    assert (parsed.min_price, parsed.max_price) == (low, high)


def test_price_words_are_removed_from_the_search_text():
    assert parse_query("light laptop under 50k").text == "light laptop"


def test_contradicting_limits_are_rejected():
    with pytest.raises(ValidationError):
        parse_query("above 5000 under 1000")


def test_brand_and_category():
    parsed = parse_query("Zeno shoes in footwear", ["Footwear"], ["Zeno", "Zen"])
    assert (parsed.brand, parsed.category) == ("Zeno", "Footwear")
    assert parse_query("footwear for men", ["Footwear"], []).category is None


def test_rating():
    parsed = parse_query("headphones between 1000 and 5000 rated 4+")
    assert (parsed.min_price, parsed.max_price, parsed.min_rating, parsed.text) == (1000, 5000, 4, "headphones")
    assert parse_query("4 star mixer").min_rating == 4
