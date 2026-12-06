from quotegen.catalog import load_catalog
from quotegen.parser import (extract_customer, normalize, parse_enquiry, parse_with_claude,
                             parse_with_rules)

CATALOG = load_catalog()


def items(text):
    return {i["sku"]: i["qty"] for i in parse_with_rules(text, CATALOG)["items"]}


def test_sample_enquiry():
    text = open("examples/sample_enquiry.txt", encoding="utf-8").read()
    result = parse_with_rules(text, CATALOG)
    assert {i["sku"]: i["qty"] for i in result["items"]} == {
        "LAP-14": 25, "MON-24": 10, "KBM-CMB": 25, "SW-24P": 2, "RTR-AX": 1,
    }
    c = result["customer"]
    assert c["name"] == "Ravi Menon"
    assert c["email"] == "ravi.menon@acme-analytics.example"
    assert c["phone"] == "+91 98765 43210"
    assert c["city"] == "Pune"
    assert c["company"].startswith("Acme Analytics Pvt Ltd")
    assert result["warnings"] == []


def test_number_words_and_plurals():
    assert items("please quote twenty five docking stations and fifteen headsets") == {"DOC-UC": 25, "HDS-NC": 15}


def test_longest_alias_wins_over_generic_word():
    # "workstation laptop" must not be counted as a plain laptop
    assert items("we need 4 workstation laptops") == {"LAP-WS": 4}


def test_spec_numbers_are_not_quantities():
    assert items("5 laptops with 16 GB RAM") == {"LAP-14": 5}
    assert items("3 24-port switches") == {"SW-24P": 3}


def test_marker_style_quantities():
    assert items("laptops: 10, monitors x 5, ups (3)") == {"LAP-14": 10, "MON-24": 5, "UPS-1K": 3}


def test_missing_quantity_defaults_to_one_with_warning():
    result = parse_with_rules("need a router, email me at a@b.example", CATALOG)
    assert result["items"] == [{"sku": "RTR-AX", "qty": 1}]
    assert any("assumed 1" in w for w in result["warnings"])


def test_duplicate_mentions_are_merged():
    assert items("5 laptops now and 3 more laptops next month") == {"LAP-14": 8}


def test_no_products_found():
    assert parse_with_rules("hello, are you open on sunday?", CATALOG)["items"] == []


def test_thousands_separator():
    assert normalize("1,200 units") == "1200 units"
    assert items("1,200 headsets") == {"HDS-NC": 1200}


def test_contact_without_details():
    assert extract_customer("need 2 routers") == {"name": "", "company": "", "email": "", "phone": "", "city": ""}


# --- AI path, tested with a stub client (no network) -------------------------

class _Block:
    type = "text"

    def __init__(self, text):
        self.text = text


class _StubClient:
    def __init__(self, reply):
        self.reply = reply
        self.messages = self

    def create(self, **kwargs):
        assert "Enquiry:" in kwargs["messages"][0]["content"]
        return type("R", (), {"content": [_Block(self.reply)]})()


def test_ai_output_is_validated_against_catalogue():
    reply = ('```json\n{"customer": {"name": "Asha", "email": "a@b.example"},'
             ' "items": [{"sku": "LAP-14", "qty": 3}, {"sku": "FAKE-1", "qty": 9},'
             ' {"sku": "MON-24", "qty": -2}, {"sku": "RTR-AX", "qty": "7"}]}\n```')
    result = parse_with_claude("x", CATALOG, client=_StubClient(reply))
    assert result["source"] == "claude"
    assert result["items"] == [{"sku": "LAP-14", "qty": 3}]
    assert result["customer"]["name"] == "Asha"


def test_ai_failure_falls_back_to_rules():
    result = parse_enquiry("we need 4 routers", CATALOG, use_ai=True, client=_StubClient("not json"))
    assert result["source"] == "rules"
    assert result["items"] == [{"sku": "RTR-AX", "qty": 4}]
