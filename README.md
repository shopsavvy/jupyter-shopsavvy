# ShopSavvy for Jupyter

Magic commands for product search and price comparison in Jupyter notebooks. Search products, compare prices, and view price history — all inline in your notebook.

## Install

```bash
pip install jupyter-shopsavvy
```

## Quick Start

```python
# Load the extension
%load_ext jupyter_shopsavvy

# Search for products
%shopsavvy_search AirPods Pro

# Compare prices across retailers
%shopsavvy_price B0D1XD1ZV3

# View price history
%shopsavvy_history B0D1XD1ZV3 --days 90

# Check API usage
%shopsavvy_usage
```

## Commands

| Command | Description |
|---------|-------------|
| `%shopsavvy_search <query>` | Search products by keyword (title, brand, barcode, ASIN) |
| `%shopsavvy_price <identifier>` | Compare current prices across retailers, lowest first |
| `%shopsavvy_history <identifier>` | Low / high / average price over a date range |
| `%shopsavvy_usage` | Check your API usage |

`<identifier>` can be a barcode (UPC/EAN/ISBN), Amazon ASIN, product URL, model number, or ShopSavvy product ID.

To remove the commands again, run `%unload_ext jupyter_shopsavvy`.

## Options

```python
# Limit search results
%shopsavvy_search iPhone 16 --limit 3

# Get raw JSON (useful for further processing)
%shopsavvy_search AirPods --json

# Custom history range
%shopsavvy_history B0D1XD1ZV3 --days 365
```

## JSON Output

Add `--json` to `%shopsavvy_search`, `%shopsavvy_price`, or `%shopsavvy_history` to get the raw API response back as a Python dict you can keep working with:

```python
result = %shopsavvy_search iPhone 16 --json --limit 5
titles = [p["title"] for p in result["data"]]
```

`%shopsavvy_history --json` returns one entry per product, each with its `offers`, and each offer with a `history` list of price points, newest first:

```python
history = %shopsavvy_history B0D1XD1ZV3 --days 90 --json
for product in history["data"]:
    for offer in product["offers"]:
        for point in offer["history"]:
            # currency is None on an archived point with no recorded currency;
            # availability is None when it was not observed
            print(offer["retailer"], point["timestamp"], point["price"], point["currency"], point["availability"])
```

## Configuration

Set your API key as an environment variable:

```python
import os
os.environ["SHOPSAVVY_API_KEY"] = "ss_live_your_key_here"
```

Get your API key at [shopsavvy.com/data](https://shopsavvy.com/data).

## License

MIT
