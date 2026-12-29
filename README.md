# Automated Sales Enquiry & Instant Quotation Generator

Paste a customer's enquiry email or message and get back a priced quotation (on screen and as a PDF) in seconds.
The app finds the products and quantities in the text, applies volume discounts, delivery rules and GST, saves
the quote under a sequential number, and renders a printable PDF.

![Screenshot of the app](docs/screenshot.png)

A sample output is in [`docs/sample_quote.pdf`](docs/sample_quote.pdf).

## What it does

- **Reads free-text enquiries.** "We need 25 business laptops, ten 24 inch monitors and 2 network switches"
  becomes structured line items. It handles number words ("twenty five"), plurals, spec numbers
  ("16 GB laptops" is not 16 laptops) and styles such as `laptops: 10` or `monitors x 5`.
- **Extracts contact details:** name, company, email, phone and delivery city.
- **Prices accurately.** Quantity discount tiers, a flat delivery fee waived above a threshold, and GST.
  All money uses Python's `Decimal` with half-up rounding, and amounts use Indian digit grouping (12,34,567.50).
- **Produces a PDF quotation** with a quote number, date, validity date, line items, totals and terms.
- **Logs every quote** in SQLite with atomic, sequential numbers (`Q-2026-0001`, `Q-2026-0002`, ...).
- **Flags uncertainty** instead of guessing silently, for example "Quantity not stated; assumed 1".
- **Optional Claude mode:** if an API key is present, Claude extracts the enquiry first. Its output is
  validated against the catalogue, and the rule-based parser is the fallback.

## How it works

```mermaid
flowchart LR
    A[Enquiry text] --> B{Parser}
    B -->|default| C[Rules: alias matching + regex]
    B -->|API key set| D[Claude extraction]
    D -->|invalid or fails| C
    C --> E[Pricing engine]
    D --> E
    E --> F[(SQLite log)]
    E --> G[JSON quote]
    G --> H[PDF renderer]
```

| Module | Responsibility |
| --- | --- |
| `quotegen/parser.py` | Enquiry text to items and contact details (rules, plus optional Claude) |
| `quotegen/pricing.py` | Discount tiers, delivery, GST, rounding, INR formatting |
| `quotegen/pdf.py` | Quote to PDF with ReportLab |
| `quotegen/store.py` | SQLite log and sequential quote numbers |
| `quotegen/catalog.py` | Loads `data/price_list.json` and `data/pricing_rules.json` |
| `app.py` | Flask app and JSON API |

## Quick start

```bash
git clone <your-repo-url>
cd sales-quote-generator
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open [http://127.0.0.1:5000](https://sales-quote-generator.onrender.com/), click **Use a sample enquiry**, then **Generate quotation**.

### Run the tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

## API

```bash
# Create a quote from free text
curl -s -X POST localhost:5000/api/enquiry -H "Content-Type: application/json" \
  -d '{"text": "Need 12 laptops and 5 headsets, deliver to Pune. Contact Asha, asha@example.com"}'

# Download the PDF
curl -o quote.pdf localhost:5000/api/quotes/Q-2026-0001/pdf
```

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/enquiry` | Parse text, price it, save it, return the quote (201). 400 for bad input, 422 if no catalogue products are found |
| GET | `/api/quotes` | Most recent quotes |
| GET | `/api/quotes/<number>` | One quote as JSON |
| GET | `/api/quotes/<number>/pdf` | Quote as PDF |
| GET | `/api/catalog` | Products and prices |

## Configure it for your business

- **Products:** edit `data/price_list.json`. Each product has a SKU, price and a list of aliases used for matching.
- **Pricing:** edit `data/pricing_rules.json` for discount tiers, GST %, delivery fee, validity days, company
  details and terms. The sample company and prices are fictional.

## Claude mode (optional)

```bash
pip install -r requirements-ai.txt
export ANTHROPIC_API_KEY=your-key
python app.py
```

Set `QUOTEGEN_AI=off` to force rules-only, and `QUOTEGEN_MODEL` to choose the model (default `claude-haiku-5-5`).
The model only extracts items and contact details. **Prices are never produced by the model**; the pricing
engine always calculates them from the catalogue. Model output is checked (known SKUs, positive integer
quantities) and the enquiry is treated as data, not instructions. The validation and fallback logic is
covered by tests using a stub client; I have not included live API calls in the test suite.

## Design decisions

- **Decimal money, never floats**, so printed totals always add up.
- **Rules first, AI optional.** The app works offline and deterministically, and AI is an upgrade, not a dependency.
- **The model never sets prices.** It extracts, the engine calculates.
- **User text is escaped** everywhere it is rendered (DOM `textContent`, XML-escaped in the PDF).
- **Atomic quote numbering** using a SQLite `BEGIN IMMEDIATE` transaction.

## Known limitations and ideas

- The rule-based parser needs an alias for each product. Enquiries like "laptops 10 monitors 5" with no
  separator are ambiguous, and it will warn rather than guess.
- GST is one combined line; a real invoice would split CGST/SGST or IGST by state.
- No authentication, email sending or stock check. Possible next steps: send quotes by email, a CRM or
  Google Sheets export, an editable review step before sending, Docker, PostgreSQL.

## Licence

MIT, see [LICENSE](LICENSE).
