"""Render a quote dictionary as a clean, printable PDF using ReportLab."""

from datetime import date
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .pricing import format_inr

INK = colors.HexColor("#1B2A41")
MUTED = colors.HexColor("#5B6573")
LINE = colors.HexColor("#CBD2DC")
TINT = colors.HexColor("#EEF1F5")
ACCENT = colors.HexColor("#0E7C7B")

# The built-in PDF fonts have no rupee glyph, so amounts are written as "Rs.".
CUR = "Rs."


def _fmt_date(iso):
    return date.fromisoformat(iso).strftime("%d %b %Y")


def _amt(value):
    return f"{format_inr(Decimal(value))}"


def render_quote_pdf(quote):
    """Return the PDF bytes for a quote."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=16 * mm, bottomMargin=18 * mm,
        title=f"Quotation {quote['number']}", author=quote["company"]["name"],
    )
    base = getSampleStyleSheet()["Normal"]
    body = ParagraphStyle("body", parent=base, fontName="Helvetica", fontSize=9.5, leading=13, textColor=INK)
    small = ParagraphStyle("small", parent=body, fontSize=8.5, leading=11.5, textColor=MUTED)
    bold = ParagraphStyle("bold", parent=body, fontName="Helvetica-Bold")
    right = ParagraphStyle("right", parent=body, alignment=TA_RIGHT)
    right_bold = ParagraphStyle("right_bold", parent=right, fontName="Helvetica-Bold")
    title = ParagraphStyle("title", parent=body, fontName="Helvetica-Bold", fontSize=22, leading=26, textColor=INK)
    company = ParagraphStyle("company", parent=body, fontName="Helvetica-Bold", fontSize=12, leading=15)
    head = ParagraphStyle("head", parent=body, fontName="Helvetica-Bold", fontSize=8.5, textColor=colors.white)
    head_right = ParagraphStyle("head_right", parent=head, alignment=TA_RIGHT)

    def p(text, style=body):
        return Paragraph(escape(str(text)), style)

    co, cust = quote["company"], quote["customer"]
    story = []

    header = Table(
        [[Paragraph(escape(co["name"]), company), Paragraph("Quotation", ParagraphStyle("t", parent=title, alignment=TA_RIGHT))],
         [p(co.get("tagline", ""), small), ""],
         [p(co.get("address", ""), small), ""],
         [p(f"{co.get('email', '')}   {co.get('phone', '')}", small), ""]],
        colWidths=[95 * mm, 79 * mm],
    )
    header.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ("SPAN", (1, 0), (1, 3)), ("VALIGN", (1, 0), (1, 3), "TOP"),
    ]))
    story += [header, Spacer(1, 7 * mm)]

    bill_lines = [p("Prepared for", small)]
    for key in ("name", "company", "city", "email", "phone"):
        if cust.get(key):
            bill_lines.append(p(cust[key], bold if key == "name" else body))
    if len(bill_lines) == 1:
        bill_lines.append(p("Customer details not provided", body))

    meta = Table(
        [[p("Quote number", small), p(quote["number"], right_bold)],
         [p("Date", small), p(_fmt_date(quote["date"]), right)],
         [p("Valid until", small), p(_fmt_date(quote["valid_until"]), right)]],
        colWidths=[28 * mm, 40 * mm],
    )
    meta.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]))
    info = Table([[bill_lines, meta]], colWidths=[100 * mm, 74 * mm])
    info.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    story += [info, Spacer(1, 7 * mm)]

    rows = [[Paragraph("Item", head), Paragraph("Qty", head_right), Paragraph(f"Unit price ({CUR})", head_right),
             Paragraph("Disc.", head_right), Paragraph(f"Amount ({CUR})", head_right)]]
    for line in quote["lines"]:
        disc = f"{line['discount_percent']}%" if Decimal(line["discount_percent"]) else "-"
        rows.append([
            [p(line["name"], body), p(line["sku"], small)],
            p(line["qty"], right), p(_amt(line["unit_price"]), right), p(disc, right), p(_amt(line["net"]), right),
        ])
    items = Table(rows, colWidths=[78 * mm, 14 * mm, 32 * mm, 14 * mm, 36 * mm], repeatRows=1)
    items.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), INK),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LINEBELOW", (0, 1), (-1, -1), 0.5, LINE),
    ]))
    story += [items, Spacer(1, 4 * mm)]

    t = quote["totals"]
    total_rows = [[p("Subtotal (after discounts)", body), p(_amt(t["subtotal"]), right)]]
    if Decimal(t["total_discount"]):
        total_rows.insert(0, [p("Volume discount applied", small), p(f"- {_amt(t['total_discount'])}", ParagraphStyle("sr", parent=small, alignment=TA_RIGHT))])
    total_rows.append([p("Delivery", body), p(_amt(t["delivery"]) if Decimal(t["delivery"]) else "Free", right)])
    total_rows.append([p(f"GST ({t['gst_percent']}%)", body), p(_amt(t["gst"]), right)])
    total_rows.append([p(f"Total ({CUR})", ParagraphStyle("tb", parent=bold, fontSize=11)),
                       p(_amt(t["total"]), ParagraphStyle("tr", parent=right_bold, fontSize=11))])
    totals = Table(total_rows, colWidths=[52 * mm, 36 * mm], hAlign="RIGHT")
    totals.setStyle(TableStyle([
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LINEABOVE", (0, -1), (-1, -1), 1, ACCENT),
        ("BACKGROUND", (0, -1), (-1, -1), TINT),
    ]))
    story += [totals, Spacer(1, 8 * mm)]

    if quote.get("warnings"):
        story.append(p("Notes for the sales team: " + " ".join(quote["warnings"]), small))
        story.append(Spacer(1, 4 * mm))
    story.append(p("Terms", bold))
    story.append(Spacer(1, 1.5 * mm))
    for term in quote["terms"]:
        story.append(p(f"\u2022 {term}", small))

    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(18 * mm, 10 * mm, f"{quote['number']}  |  {co['name']}")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
