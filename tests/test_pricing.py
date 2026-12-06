from datetime import date
from decimal import Decimal

import pytest

from quotegen.catalog import load_catalog, load_rules
from quotegen.pricing import build_quote, discount_percent, format_inr, money

CATALOG = load_catalog()
RULES = load_rules()


@pytest.mark.parametrize("qty,expected", [(1, 0), (9, 0), (10, 3), (24, 3), (25, 5), (49, 5), (50, 8), (500, 8)])
def test_discount_tiers(qty, expected):
    assert discount_percent(qty, RULES["discount_tiers"]) == Decimal(expected)


def test_money_rounds_half_up():
    assert money("1.005") == Decimal("1.01")
    assert money("2.004") == Decimal("2.00")


@pytest.mark.parametrize("value,expected", [
    ("999", "999.00"), ("1000", "1,000.00"), ("12345", "12,345.00"),
    ("123456", "1,23,456.00"), ("1234567.5", "12,34,567.50"),
])
def test_indian_grouping(value, expected):
    assert format_inr(Decimal(value)) == expected


def test_quote_totals_are_consistent():
    q = build_quote([{"sku": "LAP-14", "qty": 25}, {"sku": "MON-24", "qty": 10}], {}, CATALOG, RULES,
                    number="Q-1", today=date(2026, 11, 30))
    t = q["totals"]
    # 25 x 58,500 less 5% = 1,389,375 ; 10 x 9,800 less 3% = 95,060
    assert q["lines"][0]["net"] == "1389375.00"
    assert q["lines"][1]["net"] == "95060.00"
    assert t["subtotal"] == "1484435.00"
    assert t["total_discount"] == "76065.00"
    assert t["delivery"] == "0.00"
    assert t["gst"] == "267198.30"
    assert Decimal(t["total"]) == Decimal(t["subtotal"]) + Decimal(t["delivery"]) + Decimal(t["gst"])
    assert q["valid_until"] == "2026-12-15"


def test_delivery_charged_below_threshold_and_free_at_threshold():
    below = build_quote([{"sku": "RTR-AX", "qty": 2}], {}, CATALOG, RULES)  # 12,400
    assert below["totals"]["delivery"] == "1500.00"
    # GST applies to goods and delivery: (12,400 + 1,500) * 18% = 2,502
    assert below["totals"]["gst"] == "2502.00"

    exactly = build_quote([{"sku": "LAP-14", "qty": 1}], {}, CATALOG, RULES)  # 58,500 >= 50,000
    assert exactly["totals"]["delivery"] == "0.00"
