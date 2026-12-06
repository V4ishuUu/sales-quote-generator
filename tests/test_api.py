import pytest

from app import create_app


@pytest.fixture()
def client(tmp_path):
    app = create_app(db_path=tmp_path / "quotes.db", use_ai=False)
    return app.test_client()


def test_end_to_end_quote_and_pdf(client):
    text = open("examples/sample_enquiry.txt", encoding="utf-8").read()
    res = client.post("/api/enquiry", json={"text": text})
    assert res.status_code == 201
    quote = res.get_json()
    assert quote["number"].startswith("Q-") and quote["number"].endswith("0001")
    assert len(quote["lines"]) == 5

    pdf = client.get(f"/api/quotes/{quote['number']}/pdf")
    assert pdf.status_code == 200
    assert pdf.mimetype == "application/pdf"
    assert pdf.data.startswith(b"%PDF")

    assert client.get(f"/api/quotes/{quote['number']}").get_json()["totals"] == quote["totals"]


def test_quote_numbers_increment(client):
    first = client.post("/api/enquiry", json={"text": "need 2 routers please"}).get_json()["number"]
    second = client.post("/api/enquiry", json={"text": "need 3 headsets please"}).get_json()["number"]
    assert first.endswith("0001") and second.endswith("0002")
    assert [q["number"] for q in client.get("/api/quotes").get_json()] == [second, first]


def test_validation_errors(client):
    assert client.post("/api/enquiry", json={"text": "hi"}).status_code == 400
    assert client.post("/api/enquiry", json={"text": "x" * 5001}).status_code == 400
    assert client.post("/api/enquiry", data="not json").status_code == 400
    unknown = client.post("/api/enquiry", json={"text": "do you sell fresh vegetables?"})
    assert unknown.status_code == 422
    assert unknown.get_json()["parsed"]["items"] == []


def test_unknown_quote_is_404(client):
    assert client.get("/api/quotes/Q-1999-0001").status_code == 404
    assert client.get("/api/quotes/Q-1999-0001/pdf").status_code == 404


def test_markup_in_enquiry_is_escaped_in_pdf(client):
    text = "Need 2 routers. I am Bob <b>Evil</b> & <script>x</script> email bob@example.com"
    res = client.post("/api/enquiry", json={"text": text})
    assert res.status_code == 201
    assert client.get(f"/api/quotes/{res.get_json()['number']}/pdf").data.startswith(b"%PDF")


def test_index_and_catalog(client):
    assert client.get("/").status_code == 200
    assert len(client.get("/api/catalog").get_json()) >= 10
