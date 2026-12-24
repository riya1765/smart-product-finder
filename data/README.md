# Data

| File | Source | Licence shown on Kaggle | In Git |
|---|---|---|---|
| `products_flipkart_1.jsonl`, `products_flipkart_2.jsonl` | [Flipkart E-commerce Dataset](https://www.kaggle.com/datasets/atharvjairath/flipkart-ecommerce-dataset), 2015-16 | CC0: Public Domain | yes |
| `products_recent.jsonl` | [Amazon India Multi-Category Product Dataset](https://www.kaggle.com/datasets/indrajeetbadhel/real-time-amazon-india-product-data), 2026 electronics | Other: educational and research use, check the source's terms | no |
| `products_raw.csv` | Made up by `generate_catalog.py` | - | yes |

- To rebuild these, download both datasets from Kaggle and run `python -m scripts.prepare_data`.
- Changes made: cleaned text, removed shop slogans, duplicates and products without a price, and took a balanced
  sample of the Flipkart categories. Old Flipkart phones, laptops and cameras are left out when the 2026 data is used.
- Prices were already in rupees, so no conversion rate was used. The page shows where each price comes from.
- `products_raw.csv` and `eval_queries.json` are used by the tests and by `scripts/evaluate_sample.py`.
