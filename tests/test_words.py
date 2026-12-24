import pytest

from spf.words import simplify

KNOWN = {"headphones", "bluetooth", "necklace", "watch", "chain", "curtain", "paired"}


@pytest.mark.parametrize("text, expected", [
    ("blutooth hedphones", "bluetooth headphones"),
    ("neklace", "necklace"),
    ("ghar ke liye parda", "home curtain"),
    ("chai mug", "chai mug"),  # too short to correct
    ("zzzzzz", "zzzzzz"),  # nothing close
    ("iphone15", "iphone15"),  # model names are left alone
    ("parked", "parked"),  # a real word is not a typo, even if no product uses it
    ("ke liye", "ke liye"),
])
def test_simplify(text, expected):
    assert simplify(text, KNOWN) == expected
