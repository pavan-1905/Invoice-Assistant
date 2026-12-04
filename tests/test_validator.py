
from src.validator import validate_invoice


def test_valid_invoice():
    invoice = {
        "vendor": "Acme Office Supplies Ltd",
        "invoice_number": "INV-2026-001",
        "invoice_date": "2026-11-15",
        "due_date": "2026-12-15",
        "subtotal": "850.00",
        "tax": "85.00",
        "total": "935.00",
        "financial_field_status": {
            "subtotal": "present",
            "tax": "present",
            "discount": "absent",
            "shipping": "absent",
            "total": "present"
        }
    }

    result = validate_invoice(invoice)

    assert result["status"] == "Ready for clerk approval"


def test_incorrect_total():
    invoice = {
        "vendor": "Acme Office Supplies Ltd",
        "invoice_number": "INV-2026-001",
        "invoice_date": "2026-11-15",
        "due_date": "2026-12-15",
        "subtotal": "850.00",
        "tax": "85.00",
        "total": "900.00",
        "financial_field_status": {
            "subtotal": "present",
            "tax": "present",
            "discount": "absent",
            "shipping": "absent",
            "total": "present"
        }
    }

    result = validate_invoice(invoice)

    assert result["status"] == "Human review required"


def test_missing_invoice_number():
    invoice = {
        "vendor": "Acme Office Supplies Ltd",
        "invoice_number": "",
        "invoice_date": "2026-11-15",
        "due_date": "2026-12-15",
        "subtotal": "850.00",
        "tax": "85.00",
        "total": "935.00",
        "financial_field_status": {
            "subtotal": "present",
            "tax": "present",
            "discount": "absent",
            "shipping": "absent",
            "total": "present"
        }
    }

    result = validate_invoice(invoice)

    assert result["status"] == "Human review required"
