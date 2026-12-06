"""Flask app: paste an enquiry, get an instant quotation (JSON + PDF)."""

import os
from pathlib import Path

from flask import Flask, Response, jsonify, render_template, request

from quotegen.catalog import load_catalog, load_rules
from quotegen.parser import ai_available, parse_enquiry
from quotegen.pdf import render_quote_pdf
from quotegen.pricing import build_quote
from quotegen.store import QuoteStore

MIN_TEXT, MAX_TEXT = 10, 5000


def create_app(db_path=None, use_ai=None):
    """Application factory. use_ai: None=auto, True=try AI first, False=rules only."""
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024

    catalog = load_catalog()
    rules = load_rules()
    db_path = db_path or os.environ.get("QUOTEGEN_DB") or Path(app.instance_path) / "quotes.db"
    store = QuoteStore(db_path)

    @app.get("/")
    def index():
        return render_template("index.html", ai_enabled=(ai_available() if use_ai is None else bool(use_ai)))

    @app.get("/api/catalog")
    def api_catalog():
        return jsonify([
            {"sku": p["sku"], "name": p["name"], "unit_price": str(p["unit_price"])}
            for p in catalog.values()
        ])

    @app.post("/api/enquiry")
    def api_enquiry():
        data = request.get_json(silent=True) or {}
        text = str(data.get("text") or "").strip()
        if len(text) < MIN_TEXT:
            return jsonify(error="Paste the customer's enquiry (at least a sentence)."), 400
        if len(text) > MAX_TEXT:
            return jsonify(error=f"Enquiry is too long (limit {MAX_TEXT} characters)."), 400

        parsed = parse_enquiry(text, catalog, use_ai=use_ai)
        if not parsed["items"]:
            return jsonify(
                error="No products from the catalogue were found in this enquiry.",
                parsed=parsed,
            ), 422

        quote = store.create(
            lambda number: build_quote(
                parsed["items"], parsed["customer"], catalog, rules,
                number=number, warnings=parsed["warnings"], source=parsed["source"],
            ),
            enquiry_text=text,
        )
        return jsonify(quote), 201

    @app.get("/api/quotes")
    def api_quotes():
        return jsonify(store.recent(20))

    @app.get("/api/quotes/<number>")
    def api_quote(number):
        quote = store.get(number)
        if quote is None:
            return jsonify(error="Quote not found."), 404
        return jsonify(quote)

    @app.get("/api/quotes/<number>/pdf")
    def api_quote_pdf(number):
        quote = store.get(number)
        if quote is None:
            return jsonify(error="Quote not found."), 404
        return Response(
            render_quote_pdf(quote),
            mimetype="application/pdf",
            headers={"Content-Disposition": f'inline; filename="{number}.pdf"'},
        )

    @app.errorhandler(413)
    def too_large(_):
        return jsonify(error="Request too large."), 413

    return app


if __name__ == "__main__":
    create_app().run(debug=os.environ.get("FLASK_DEBUG") == "1")
