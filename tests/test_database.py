
import src.database as database


def test_database_operations(tmp_path, monkeypatch):

    # Use a temporary database instead of the real application database.
    test_database_path = tmp_path / "test_invoices.db"

    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        test_database_path
    )

    database.initialize_database()

    sample_invoice = {
        "file_hash": "test_hash_001",
        "filename": "test_invoice.pdf",
        "vendor": "Test Vendor",
        "invoice_number": "TEST-001",
        "invoice_date": "2026-12-01",
        "due_date": "2026-12-31",
        "subtotal": "100.00",
        "tax": "10.00",
        "total": "110.00",
        "line_items": [],
        "verification_status": "Ready for clerk approval",
        "payment_status": "Paid",
        "payment_date": "2026-12-04"
    }

    database.save_invoice(sample_invoice)

    saved_invoice = database.get_invoice_by_hash(
        "test_hash_001"
    )

    assert saved_invoice is not None
    assert saved_invoice["vendor"] == "Test Vendor"
    assert saved_invoice["invoice_number"] == "TEST-001"
    assert saved_invoice["payment_status"] == "Paid"
    assert saved_invoice["payment_date"] == "2026-12-04"

    invoices = database.get_all_invoices()

    assert len(invoices) == 1
    assert invoices[0]["file_hash"] == "test_hash_001"


def test_database_updates_existing_invoice(tmp_path, monkeypatch):

    test_database_path = tmp_path / "test_invoices.db"

    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        test_database_path
    )

    database.initialize_database()

    invoice = {
        "file_hash": "test_hash_002",
        "filename": "invoice.pdf",
        "vendor": "Original Vendor",
        "invoice_number": "INV-002",
        "invoice_date": "2026-12-01",
        "due_date": "2026-12-31",
        "subtotal": "200.00",
        "tax": "20.00",
        "total": "220.00",
        "line_items": [],
        "verification_status": "Ready for clerk approval",
        "payment_status": "Unpaid",
        "payment_date": None
    }

    database.save_invoice(invoice)

    # Update the same invoice using the same file hash.
    invoice["vendor"] = "Updated Vendor"
    invoice["payment_status"] = "Paid"
    invoice["payment_date"] = "2026-12-04"

    database.save_invoice(invoice)

    saved_invoice = database.get_invoice_by_hash(
        "test_hash_002"
    )

    assert saved_invoice["vendor"] == "Updated Vendor"
    assert saved_invoice["payment_status"] == "Paid"
    assert saved_invoice["payment_date"] == "2026-12-04"

    # The update should not create a second record.
    assert len(database.get_all_invoices()) == 1


def test_get_invoice_by_unknown_hash(tmp_path, monkeypatch):

    test_database_path = tmp_path / "test_invoices.db"

    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        test_database_path
    )

    database.initialize_database()

    result = database.get_invoice_by_hash(
        "nonexistent_hash"
    )

    assert result is None
