import pandas as pd

from spf.ingest import (
    balanced_sample,
    clean_amazon,
    clean_dataframe,
    clean_description,
    clean_text,
    filterable_brands,
    load_raw,
    parse_category,
    parse_price,
    parse_specs,
    smart_title,
    to_products,
)


def test_parse_price_formats():
    assert parse_price("₹1,299") == 1299
    assert parse_price("Rs. 1299") == 1299
    assert parse_price("INR 12,999") == 12999
    assert parse_price("1299.00") == 1299
    assert parse_price("") is None
    assert parse_price(float("nan")) is None


def test_clean_text_strips_html_and_space():
    assert clean_text("<b>Key Features:</b><br>Great   mug<br/>\n\n") == "Key Features: Great mug"
    assert clean_text("Tom &amp; Jerry") == "Tom & Jerry"


def test_parse_specs_and_category():
    blob = '{"product_specification"=>[{"key"=>"Battery", "value"=>"30 hours"}, {"key"=>"ANC", "value"=>"Yes"}]}'
    assert parse_specs(blob) == {"Battery": "30 hours", "ANC": "Yes"}
    assert parse_category('["Home >> Kitchen >> Drinkware"]') == ("Home > Kitchen > Drinkware", "Drinkware")


def test_smart_title():
    assert smart_title("VOLTIX POWER BANK 2.0") == "Voltix Power Bank 2.0"
    assert smart_title("Voltix USB-C Hub") == "Voltix USB-C Hub"


def test_clean_dataframe_removes_junk():
    raw = load_raw()
    df = clean_dataframe(raw)
    assert len(df) < len(raw)                 # duplicates + nameless rows dropped
    assert (df["name"] != "").all()
    assert df["id"].is_unique
    assert df["price"].notna().mean() > 0.95  # almost every price parsed
    assert not df["description"].str.contains("<").any()


def test_old_prices_and_slogans_are_removed():
    text = clean_description("Soft cotton shirt. Buy at Flipkart.com for Rs. 379. Price: Rs. 400")
    assert text == "Soft cotton shirt"


def test_products_always_have_a_price(products):
    assert all(p["price"] > 0 for p in products)
    assert len({p["id"] for p in products}) == len(products)


def test_amazon_rows():
    row = {"asin": "B0X", "product_title": "Zeno 15.6&amp;quot; Laptop", "product_price": "₹49,750", "currency": "INR",
           "product_star_rating": "4.1", "search_category": "laptops"}
    other = {**row, "asin": "B0Y", "currency": "EUR"}
    unrated = {**row, "asin": "B0Z", "product_star_rating": "0"}
    df = clean_amazon(pd.DataFrame([row, row, other, unrated]))
    assert list(df["id"]) == ["B0X", "B0Z"]  # duplicate and foreign price dropped
    assert df.loc[0, ["name", "brand", "price", "rating"]].tolist() == ['Zeno 15.6" Laptop', "Zeno", 49750, 4.1]
    assert pd.isna(df.loc[1, "rating"])


def test_sample_is_spread_over_categories(products):
    categories = {p["category"] for p in products}
    assert {p["category"] for p in balanced_sample(products, len(categories))} == categories


def test_a_colour_word_is_not_used_as_a_brand():
    def shelf(brand, names):
        return [{"name": name, "brand": brand, "description": ""} for name in names]

    products = shelf("Black", ["Black wallet"] * 3) + shelf("Lumo", ["Black lamp"] * 4) + shelf("Solo", ["Solo cup"])
    assert filterable_brands(products) == ["lumo"]  # "solo" has too few products to be sure


def test_real_data_quirks():
    assert clean_description("Shirt. Only genuine products at Flipkart.com. 30 day replacement") == "Shirt. 30 day replacement"
    assert clean_text("𝗗𝗲𝗹𝗹 Laptop") == "Dell Laptop"


def test_category_keeps_real_levels():
    row = {"id": "1", "name": "Zeno Slim Laptop 14", "brand": "Zeno", "price": 10, "rating": None, "description": "", "specs": {}}
    paths = ["Computers > Laptop", "Computers > Zeno Slim Lap..."]
    products = to_products(pd.DataFrame([{**row, "category_path": p, "price": n} for n, p in enumerate(paths, 1)]), "test")
    assert [p["category_path"] for p in products] == ["Computers > Laptop", "Computers"]
