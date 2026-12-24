"""Step 2: find the hard limits hidden in a normal sentence.

Plain rules, not an LLM: they are free, instant, and give the same answer every time.
"""
import re

from spf.models import ParsedQuery
from spf.words import simplify

# A number that may have ₹ in front and k / lakh behind: "₹1,500", "50k", "1.5 lakh"
AMOUNT = r"(?:₹|rs\.?|inr)?\s*(\d[\d,]*(?:\.\d+)?)(?![\d,.]*\d)\s*(k|thousand|hazaa?r|hajaa?r|lakhs?|lacs?)?\b"
# "under 5 kg" or "under 15 inch" is not a price.
NOT_A_UNIT = (
    r"(?!\s*-?\s*(?:kgs?|g|gm|grams?|ml|l|lit(?:er|re)s?|cms?|mm|m|met(?:er|re)s?|inch(?:es)?|ft|feet|gb|tb|mb|mah"
    r"|w|watts?|v|volts?|years?|yrs?|months?|days?|hours?|hrs?|stars?|pcs|pieces?|persons?|people)\b)"
)
CURRENCY = r"(?:\s*(?:rupees|rupaye|rupay|rs\.?|inr|/-))?"
MONEY = AMOUNT + NOT_A_UNIT + CURRENCY

BETWEEN = re.compile(rf"\b(?:between|from)\s+{MONEY}\s*(?:and|to|-|se)\s*{MONEY}", re.I)
AROUND = re.compile(rf"\b(?:around|about|approx(?:imately)?|near|lagbhag|roughly)\s+{MONEY}", re.I)
MAX_BEFORE = re.compile(
    r"(?:\b(?:under|undr|below|belw|less than|lower than|cheaper than|not more than|no more than|within|up ?to"
    rf"|max(?:imum)?|budget(?: is| of)?)|<)\s*:?\s*{MONEY}",
    re.I,
)
MAX_AFTER = re.compile(rf"{MONEY}\s*(?:se kam|se sast[ai]|ke andar|ke under|ke niche|ke neeche|tak|or less|max|budget)\b", re.I)
MIN_BEFORE = re.compile(rf"(?:\b(?:over|above|more than|at least|min(?:imum)?|starting(?: from)?)|>)\s*{MONEY}", re.I)
MIN_AFTER = re.compile(rf"{MONEY}\s*(?:se zyada|se jyada|se upar|se uper|or more)\b", re.I)

RATING = re.compile(
    r"\b(?:rated|ratings?)\s*(?:above|over|of|at least)?\s*([0-5](?:\.\d)?)\s*\+?(?:\s*stars?)?"
    r"|\b([0-5](?:\.\d)?)\s*\+?\s*stars?\b",
    re.I,
)

UNITS = {"k": 1e3, "t": 1e3, "h": 1e3, "l": 1e5}


def _rupees(number: str, unit: str | None) -> float:
    return float(number.replace(",", "")) * UNITS.get((unit or "").lower()[:1], 1)


def _find_prices(text: str) -> tuple[str, float | None, float | None]:
    """Returns the sentence without the price words, the minimum and the maximum."""
    if m := BETWEEN.search(text):
        low, high = _rupees(m[1], m[2]), _rupees(m[3], m[4])
        if m[4] and not m[2] and _rupees(m[1], m[4]) <= high:
            low = _rupees(m[1], m[4])  # "between 2 and 5k" means 2k to 5k
        return text.replace(m[0], " "), low, high
    if m := AROUND.search(text):
        middle = _rupees(m[1], m[2])
        return text.replace(m[0], " "), middle * 0.75, middle * 1.25
    low = high = None
    # The maximum goes first, so that "not more than 500" is not read as "more than 500".
    if m := MAX_BEFORE.search(text) or MAX_AFTER.search(text):
        high = _rupees(m[1], m[2])
        text = text.replace(m[0], " ")
    if m := MIN_BEFORE.search(text) or MIN_AFTER.search(text):
        low = _rupees(m[1], m[2])
        text = text.replace(m[0], " ")
    return text, low, high


def _find_name(text: str, names: list[str], prefix: str = "") -> str | None:
    """The longest known name that appears in the text as whole words."""
    for name in sorted(names, key=len, reverse=True):
        if re.search(rf"{prefix}(?<!\w){re.escape(name)}(?!\w)", text, re.I):
            return name
    return None


def parse_query(
    query: str, categories: list[str] = (), brands: list[str] = (), known_words: set[str] = frozenset()
) -> ParsedQuery:
    """Raises pydantic.ValidationError if the limits contradict each other."""
    rating = None
    if m := RATING.search(query):  # before the prices, so "rated above 4" is not read as 4 rupees
        rating = float(m[1] or m[2])
        query = query.replace(m[0], " ")
    text, low, high = _find_prices(query)
    text = re.sub(r"\s+", " ", text).strip(" ,.-") or query.strip()
    return ParsedQuery(
        text=simplify(text, known_words),
        min_price=low,
        max_price=high,
        # Only "in Footwear" is a hard category limit. "watch" alone could be a wall clock or a
        # smart watch, so there the search decides instead of a rule.
        category=_find_name(text, categories, prefix=r"\bin\s+(?:the\s+)?"),
        brand=_find_name(text, brands),
        min_rating=rating,
    )
