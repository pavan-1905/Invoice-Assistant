
import json
import sqlite3
from pathlib import Path


# Project database location
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATABASE_PATH = DATA_DIR / "invoices.db"

# Backward compatibility with existing application code
DB_PATH = DATABASE_PATH


def get_connection():
    """Create a database connection with dictionary-like rows."""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    return connection


def serialize_json(value, default):
    """Convert Python data into JSON for SQLite storage."""
    if value is None:
        value = default

    return json.dumps(value)


def deserialize_json(value, default):
    """Convert stored JSON back into Python data."""
    if not value:
        return default

    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return default


def initialize_database():
    """Create the invoice table and migrate older databases."""
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_hash TEXT UNIQUE,
                filename TEXT,
                vendor TEXT,
                invoice_number TEXT,
                invoice_date TEXT,
                due_date TEXT,
                subtotal TEXT,
                tax TEXT,
                total TEXT,
                line_items TEXT,
                verification_status TEXT,
                payment_status TEXT DEFAULT 'Unpaid',
                payment_date TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        existing_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(invoices)"
            ).fetchall()
        }

        new_columns = {
            "discount": "TEXT",
            "shipping": "TEXT",
            "original_fields": "TEXT",
            "normalization_status": "TEXT",
            "financial_field_status": "TEXT",
        }

        for column, data_type in new_columns.items():
            if column not in existing_columns:
                connection.execute(
                    f"ALTER TABLE invoices ADD COLUMN {column} {data_type}"
                )


def save_invoice(invoice):
    """Insert a new invoice or update an existing file-hash record."""
    initialize_database()

    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO invoices (
                file_hash,
                filename,
                vendor,
                invoice_number,
                invoice_date,
                due_date,
                subtotal,
                tax,
                total,
                line_items,
                verification_status,
                payment_status,
                payment_date,
                discount,
                shipping,
                original_fields,
                normalization_status,
                financial_field_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(file_hash) DO UPDATE SET
                filename = excluded.filename,
                vendor = excluded.vendor,
                invoice_number = excluded.invoice_number,
                invoice_date = excluded.invoice_date,
                due_date = excluded.due_date,
                subtotal = excluded.subtotal,
                tax = excluded.tax,
                total = excluded.total,
                line_items = excluded.line_items,
                verification_status = excluded.verification_status,
                payment_status = excluded.payment_status,
                payment_date = excluded.payment_date,
                discount = excluded.discount,
                shipping = excluded.shipping,
                original_fields = excluded.original_fields,
                normalization_status = excluded.normalization_status,
                financial_field_status = excluded.financial_field_status,
                updated_at = CURRENT_TIMESTAMP
        """, (
            invoice.get("file_hash"),
            invoice.get("filename"),
            invoice.get("vendor"),
            invoice.get("invoice_number"),
            invoice.get("invoice_date"),
            invoice.get("due_date"),
            invoice.get("subtotal"),
            invoice.get("tax"),
            invoice.get("total"),
            serialize_json(invoice.get("line_items"), []),
            invoice.get("verification_status"),
            invoice.get("payment_status", "Unpaid"),
            invoice.get("payment_date"),
            invoice.get("discount"),
            invoice.get("shipping"),
            serialize_json(invoice.get("original_fields"), {}),
            serialize_json(invoice.get("normalization_status"), {}),
            serialize_json(invoice.get("financial_field_status"), {}),
        ))

        return cursor.lastrowid


def convert_row_to_invoice(row):
    """Convert a SQLite row into a regular Python dictionary."""
    if row is None:
        return None

    invoice = dict(row)

    invoice["line_items"] = deserialize_json(
        invoice.get("line_items"), []
    )
    invoice["original_fields"] = deserialize_json(
        invoice.get("original_fields"), {}
    )
    invoice["normalization_status"] = deserialize_json(
        invoice.get("normalization_status"), {}
    )
    invoice["financial_field_status"] = deserialize_json(
        invoice.get("financial_field_status"), {}
    )

    return invoice


def get_all_invoices():
    """Retrieve all invoices, newest first."""
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT *
            FROM invoices
            ORDER BY created_at DESC, id DESC
        """).fetchall()

    return [convert_row_to_invoice(row) for row in rows]


def get_invoice_by_hash(file_hash):
    """Retrieve an invoice using its file fingerprint."""
    with get_connection() as connection:
        row = connection.execute("""
            SELECT *
            FROM invoices
            WHERE file_hash = ?
        """, (file_hash,)).fetchone()

    return convert_row_to_invoice(row)
