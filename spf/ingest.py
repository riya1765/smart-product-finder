"""Step 1 of the pipeline: load messy CSV files and turn them into clean products.

    Flipkart CSV --> clean DataFrame --> products
    Amazon CSV   --> clean DataFrame --> products
"""
from __future__ import annotations

import hashlib
import html
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

from . import config

_TAG_RE = re.compile(r"<[^>]+>")
_SPEC_RE = re.compile(r'"key"=>"(.*?)",\s*"value"=>"(.*?)"')
_NUM_RE = re.compile(r"\d+(?:\.\d+)?")
# Shop slogans add no meaning, and the prices inside descriptions can be out of date.
_SLOGAN_RE = re.compile(
    r"[^.]*\b(?:flipkart|genuine products|free shipping|cash on delivery|replacement guarantee)\b[^.]*\.?", re.I
)
_OLD_PRICE_RE = re.compile(r"(?:price:\s*)?(?:for\s+|at\s+)?rs\.?\s*[\d,]+", re.I)


# ---------- small cleaning helpers (each one is unit tested) ----------

def parse_price(raw) -> float | None:
    """'₹1,299' / 'Rs. 1299' / 'INR 1,299' / '1299.00' -> 1299.0 ; '' -> None"""
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return None
    s = str(raw).replace(",", "")
    m = _NUM_RE.search(s)
    return float(m.group()) if m else None


def clean_text(raw) -> str:
    """Remove HTML tags/entities and squash whitespace."""
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return ""
    # NFKC turns decorative letters (𝗗𝗲𝗹𝗹) into normal ones (Dell), so they can be searched
    s = unicodedata.normalize("NFKC", html.unescape(str(raw)))
    s = _TAG_RE.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def clean_description(raw) -> str:
    """clean_text, minus slogans and old prices."""
    # Prices go first: the dot in "Rs. 379" would otherwise look like the end of a sentence.
    text = _OLD_PRICE_RE.sub(" ", re.sub(r"flipkart\.com", "flipkart", clean_text(raw), flags=re.I))
    return re.sub(r"\s+", " ", _SLOGAN_RE.sub(" ", text)).strip(" .,-")[:1500]


def parse_specs(raw) -> dict[str, str]:
    """Flipkart-style '{"key"=>"Battery", "value"=>"30 hours"}' blob -> dict."""
    if not isinstance(raw, str):
        return {}
    return {k.strip(): v.strip() for k, v in _SPEC_RE.findall(raw)}


def parse_category(raw) -> tuple[str, str]:
    """'["Home >> Kitchen >> Drinkware"]' -> ('Home > Kitchen > Drinkware', 'Drinkware')"""
    if not isinstance(raw, str):
        return "", ""
    s = raw.strip().strip("[]").strip('"')
    parts = [p.strip() for p in s.split(">>") if p.strip()]
    return " > ".join(parts), (parts[-1] if parts else "")


def parse_rating(raw) -> float | None:
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def smart_title(name: str) -> str:
    """Fix ALL CAPS / all lower names but keep things like 'USB-C', '4K'."""
    if name.isupper() or name.islower():
        return " ".join(w if any(c.isdigit() for c in w) else w.capitalize() for w in name.split())
    return name


# ---------- main steps ----------

def load_raw(path: Path | str = config.SAMPLE_CSV) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Turn the messy Flipkart export into one clean row per product."""
    out = pd.DataFrame()
    out["id"] = df["uniq_id"].str.strip()
    out["name"] = df["product_name"].map(clean_text).map(smart_title)
    cats = df["product_category_tree"].map(parse_category)
    out["category_path"] = cats.map(lambda c: c[0])
    out["category"] = cats.map(lambda c: c[1])
    out["brand"] = df["brand"].map(clean_text)
    out["mrp"] = df["retail_price"].map(parse_price)
    out["price"] = df["discounted_price"].map(parse_price)
    # if the sale price is missing, fall back to MRP
    out["price"] = out["price"].fillna(out["mrp"])
    out["description"] = df["description"].map(clean_description)
    out["specs"] = df["product_specifications"].map(parse_specs)
    out["rating"] = df["product_rating"].map(parse_rating)
    if "type_id" in df.columns:  # ground-truth label, only used for evaluation
        out["type_id"] = df["type_id"]

    # brand missing? the first word of the name is usually the brand
    missing_brand = out["brand"] == ""
    out.loc[missing_brand, "brand"] = out.loc[missing_brand, "name"].str.split().str[0].fillna("")

    out = out[out["name"] != ""]                       # drop rows without a name
    out = out.drop_duplicates(subset=["id"])           # exact duplicate rows
    out = out.drop_duplicates(subset=["name", "price", "description"])  # same product, new id
    return out.reset_index(drop=True)


def clean_amazon(df: pd.DataFrame) -> pd.DataFrame:
    """The same clean columns, from the Amazon India export (no description or specs there)."""
    df = df[(df["currency"] == "INR") & (df["product_title"].str.strip() != "")]
    out = pd.DataFrame()
    out["id"] = df["asin"].str.strip()
    # Some titles were escaped twice: &amp;quot; -> &quot; -> "
    out["name"] = df["product_title"].map(html.unescape).map(clean_text)
    out["category"] = df["search_category"].map(clean_text).map(str.title)
    out["category_path"] = "Electronics > " + out["category"]
    out["brand"] = out["name"].str.split().str[0].str.strip(",.-|")
    out["price"] = df["product_price"].map(parse_price)
    out["description"] = ""
    out["specs"] = [{} for _ in range(len(df))]
    # 0 or empty means that nobody has rated the product yet
    out["rating"] = df["product_star_rating"].map(parse_rating).where(lambda r: r > 0)
    return out.drop_duplicates(subset=["id"]).reset_index(drop=True)


def to_products(df: pd.DataFrame, source: str) -> list[dict]:
    """Clean rows -> the products we store. Rows without a price cannot respect a budget, so they go."""
    products, seen = [], set()
    for row in df.to_dict("records"):
        # The same item is often listed many times, for example once per size.
        key = (row["name"].lower(), row["brand"].lower(), row["price"])
        if pd.isna(row["price"]) or row["price"] <= 0 or not row["category_path"] or key in seen:
            continue
        seen.add(key)
        path = row["category_path"].split(" > ")
        # In the Flipkart data the last level is often the product name again, cut off with "..."
        if len(path) > 1 and (path[-1].endswith("...") or path[-1] == row["name"]):
            path.pop()
        products.append({
            "id": row["id"],
            "name": row["name"],
            "brand": row["brand"],
            "category": path[0],
            "category_path": " > ".join(path),
            "price": float(row["price"]),
            "rating": float(row["rating"]) if pd.notna(row["rating"]) else None,
            "description": row["description"],
            "specs": row["specs"],
            "source": source,
        })
    return products


def drop_tiny_categories(products: list[dict], minimum: int = 20) -> list[dict]:
    """Tiny "categories" are really product names typed into the wrong column."""
    sizes = Counter(p["category"] for p in products)
    return [p for p in products if sizes[p["category"]] >= minimum]


def balanced_sample(products: list[dict], size: int) -> list[dict]:
    """Take products from each category in turn until we have enough.

    A plain random sample would be mostly clothes and jewellery.
    Sorting by a hash of the ID looks random but gives the same list every time.
    """
    groups = defaultdict(list)
    for p in sorted(products, key=lambda p: hashlib.md5(p["id"].encode()).hexdigest()):
        groups[p["category"]].append(p)
    picked = []
    while len(picked) < size and any(groups.values()):
        for name in sorted(groups):
            if groups[name] and len(picked) < size:
                picked.append(groups[name].pop(0))
    return picked


def filterable_brands(products: list[dict]) -> list[str]:
    """Brands we can safely detect inside a sentence.

    'Samsung' is safe. A brand called 'Black' is not: 'black shoes' is about colour.
    Rule: the brand needs at least 3 products, and its name must not appear in more products
    of OTHER brands than in its own. Smaller brands are still found by the normal search.
    """
    own = Counter(p["brand"].lower() for p in products)
    used_by = defaultdict(Counter)  # word -> how many products of each brand mention it
    for p in products:
        for word in set(re.findall(r"\w+", f"{p['name']} {p['description']}".lower())):
            used_by[word][p["brand"].lower()] += 1
    safe = set()
    for brand, count in own.items():
        words = re.findall(r"\w+", brand)
        # Judge a multi-word brand by its rarest word.
        others = [sum(used_by[w].values()) - used_by[w][brand] for w in words]
        if len(brand) >= 2 and count >= 3 and others and min(others) <= count:
            safe.add(brand)
    return sorted(safe)
