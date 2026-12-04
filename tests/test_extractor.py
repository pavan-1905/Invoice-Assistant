
from src.extractor import extract_line_items


def test_multiline_invoice_table():
    text = """Description Quantit
y
Unit price Total
Office Desks
2
$300.00 $600.00
Office
Chairs
5
$50.00 $250.00
"""

    result = extract_line_items(text)

    assert len(result) == 2

    assert result[0] == {
        "description": "Office Desks",
        "quantity": 2,
        "unit_price": 300.0,
        "line_total": 600.0
    }

    assert result[1] == {
        "description": "Office Chairs",
        "quantity": 5,
        "unit_price": 50.0,
        "line_total": 250.0
    }


def test_quantity_based_invoice():
    text = """5x Ergonomic Desk Chairs ($150 ea)
$750.00
10x Reams A4 Paper ($10 ea)
$100.00
"""

    result = extract_line_items(text)

    assert len(result) == 2

    assert result[0]["description"] == "Ergonomic Desk Chairs"
    assert result[0]["quantity"] == 5
    assert result[0]["unit_price"] == 150.0
    assert result[0]["line_total"] == 750.0

    assert result[1]["description"] == "Reams A4 Paper"
    assert result[1]["quantity"] == 10
    assert result[1]["unit_price"] == 10.0
    assert result[1]["line_total"] == 100.0


def test_empty_invoice():
    result = extract_line_items("")

    assert result == []
