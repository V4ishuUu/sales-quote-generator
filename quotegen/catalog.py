"""Loading the product catalogue and pricing rules from JSON files."""

import json
from decimal import Decimal
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_catalog(path=None):
    """Return {sku: product} with unit prices converted to Decimal."""
    path = Path(path) if path else DATA_DIR / "price_list.json"
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    catalog = {}
    for product in raw["products"]:
        item = dict(product)
        item["unit_price"] = Decimal(item["unit_price"])
        catalog[item["sku"]] = item
    return catalog


def load_rules(path=None):
    """Return the pricing rules (discount tiers, GST, delivery, terms)."""
    path = Path(path) if path else DATA_DIR / "pricing_rules.json"
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)
