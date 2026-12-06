"""SQLite persistence: sequential quote numbers and a log of every quote."""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class QuoteStore:
    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS quotes (
                       number TEXT PRIMARY KEY,
                       year INTEGER NOT NULL,
                       seq INTEGER NOT NULL,
                       created_at TEXT NOT NULL,
                       customer_name TEXT,
                       customer_email TEXT,
                       total TEXT NOT NULL,
                       enquiry_text TEXT,
                       quote_json TEXT NOT NULL,
                       UNIQUE (year, seq)
                   )"""
            )

    def _connect(self):
        # One short-lived connection per call keeps the store safe under Flask threads.
        conn = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        return _Owned(conn)

    def create(self, build, enquiry_text="", now=None):
        """Allocate the next quote number, build the quote with it, and save it atomically."""
        now = now or datetime.now(timezone.utc)
        year = now.year
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute("SELECT COALESCE(MAX(seq), 0) FROM quotes WHERE year = ?", (year,)).fetchone()
                seq = row[0] + 1
                number = f"Q-{year}-{seq:04d}"
                quote = build(number)
                customer = quote.get("customer", {})
                conn.execute(
                    "INSERT INTO quotes (number, year, seq, created_at, customer_name, customer_email, total,"
                    " enquiry_text, quote_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (number, year, seq, now.isoformat(), customer.get("name", ""), customer.get("email", ""),
                     quote["totals"]["total"], enquiry_text, json.dumps(quote)),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return quote

    def get(self, number):
        with self._connect() as conn:
            row = conn.execute("SELECT quote_json FROM quotes WHERE number = ?", (number,)).fetchone()
        return json.loads(row[0]) if row else None

    def recent(self, limit=20):
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT number, created_at, customer_name, total FROM quotes ORDER BY year DESC, seq DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
        return [
            {"number": r[0], "created_at": r[1], "customer_name": r[2] or "", "total": r[3]}
            for r in rows
        ]


class _Owned:
    """Context manager that closes a per-call connection."""

    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self.conn

    def __exit__(self, *exc):
        self.conn.close()
