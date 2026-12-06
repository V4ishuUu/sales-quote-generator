"""Pricing engine: quantity discounts, delivery charge and GST.

All money is handled with Decimal and rounded half-up to 2 places, so totals
always add up exactly to what is printed on the quotation.
"""

from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def money(value):
    """Round a value to 2 decimal places (half up)."""
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def format_inr(value):
    """Format with Indian digit grouping, e.g. 1234567.5 -> '12,34,567.50'."""
    value = money(value)
    sign = "-" if value < 0 else ""
    whole, frac = f"{abs(value):.2f}".split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    return f"{sign}{whole}.{frac}"


def discount_percent(qty, tiers):
    """Return the discount % for a line quantity (highest matching tier wins)."""
    best = Decimal("0")
    best_min = 0
    for tier in tiers:
        tier_min = int(tier["min_qty"])
        if qty >= tier_min and tier_min >= best_min:
            best, best_min = Decimal(str(tier["percent"])), tier_min
    return best


def build_quote(items, customer, catalog, rules, number="DRAFT", today=None, warnings=None, source="rules"):
    """Price a list of {"sku", "qty"} items and return a JSON-serialisable quote."""
    today = today or date.today()
    tiers = rules["discount_tiers"]
    lines = []
    subtotal = Decimal("0")
    total_discount = Decimal("0")

    for item in items:
        product = catalog[item["sku"]]
        qty = int(item["qty"])
        unit_price = product["unit_price"]
        gross = money(unit_price * qty)
        pct = discount_percent(qty, tiers)
        discount = money(gross * pct / 100)
        net = gross - discount
        subtotal += net
        total_discount += discount
        lines.append({
            "sku": product["sku"],
            "name": product["name"],
            "qty": qty,
            "unit_price": str(money(unit_price)),
            "gross": str(gross),
            "discount_percent": str(pct.normalize()),
            "discount_amount": str(discount),
            "net": str(net),
        })

    delivery_rule = rules["delivery"]
    free_above = Decimal(delivery_rule["free_above"])
    delivery = Decimal("0") if subtotal >= free_above else money(delivery_rule["flat_fee"])
    taxable = subtotal + delivery
    gst_rate = Decimal(rules["gst_percent"])
    gst = money(taxable * gst_rate / 100)
    total = taxable + gst

    return {
        "number": number,
        "date": today.isoformat(),
        "valid_until": (today + timedelta(days=int(rules["validity_days"]))).isoformat(),
        "currency": rules["currency"],
        "company": rules["company"],
        "customer": customer,
        "lines": lines,
        "totals": {
            "subtotal": str(money(subtotal)),
            "total_discount": str(money(total_discount)),
            "delivery": str(money(delivery)),
            "taxable": str(money(taxable)),
            "gst_percent": str(gst_rate.normalize()),
            "gst": str(gst),
            "total": str(money(total)),
        },
        "terms": rules["terms"],
        "warnings": list(warnings or []),
        "source": source,
    }
