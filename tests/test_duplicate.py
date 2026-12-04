
from src.duplicate import detect_duplicate


def test_exact_duplicate_invoice():
    invoice = {
        "vendor": "Acme Office Supplies Ltd",
        "invoice_number": "INV-2026-001",
        "total": "935.00"
    }

    previous_invoices = [
        {
            "vendor": "Acme Office Supplies Ltd",
            "invoice_number": "INV-2026-001",
            "total": "935.00"
        }
    ]

    result = detect_duplicate(
        invoice,
        previous_invoices
    )

    assert result["is_duplicate"] is True


def test_possible_duplicate_same_vendor_and_amount():
    invoice = {
        "vendor": "Acme Office Supplies Ltd",
        "invoice_number": "INV-2026-002",
        "total": "935.00"
    }

    previous_invoices = [
        {
            "vendor": "Acme Office Supplies Ltd",
            "invoice_number": "INV-2026-001",
            "total": "935.00"
        }
    ]

    result = detect_duplicate(
        invoice,
        previous_invoices
    )

    assert result["is_duplicate"] is True


def test_non_duplicate_invoice():
    invoice = {
        "vendor": "Metro Power and Water",
        "invoice_number": "MPW-88410",
        "total": "3450.00"
    }

    previous_invoices = [
        {
            "vendor": "Acme Office Supplies Ltd",
            "invoice_number": "INV-2026-001",
            "total": "935.00"
        }
    ]

    result = detect_duplicate(
        invoice,
        previous_invoices
    )

    assert result["is_duplicate"] is False
