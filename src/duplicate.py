
import re
import hashlib

from decimal import Decimal, InvalidOperation


def normalize_text(value):
    """Normalize text for comparison."""

    if not value:
        return ""

    return re.sub(
        r"[^a-z0-9]",
        "",
        str(value).lower()
    )


def normalize_amount(value):
    """Convert an amount into Decimal safely."""

    if value is None or str(value).strip() == "":
        return None

    try:

        cleaned = re.sub(
            r"[^\d.\-]",
            "",
            str(value).replace(",", "")
        )

        return Decimal(cleaned)

    except InvalidOperation:

        return None


def calculate_file_hash(file_bytes):
    """Generate a SHA-256 fingerprint for an uploaded file."""

    return hashlib.sha256(file_bytes).hexdigest()


def detect_duplicate(invoice, previous_invoices, file_hash=None):
    """Check an invoice against previously processed invoices."""

    vendor = normalize_text(invoice.get("vendor"))

    invoice_number = normalize_text(
        invoice.get("invoice_number")
    )

    amount = normalize_amount(
        invoice.get("total")
    )

    for previous in previous_invoices:

        # ------------------------------------------
        # 1. EXACT FILE MATCH
        # ------------------------------------------

        if (
            file_hash
            and previous.get("file_hash") == file_hash
        ):

            return {
                "is_duplicate": True,
                "level": "Exact",
                "message": (
                    "Exact duplicate file detected. "
                    "This uploaded file has already been processed."
                )
            }

        previous_vendor = normalize_text(
            previous.get("vendor")
        )

        previous_number = normalize_text(
            previous.get("invoice_number")
        )

        previous_amount = normalize_amount(
            previous.get("total")
        )

        # ------------------------------------------
        # 2. SAME VENDOR AND INVOICE NUMBER
        # ------------------------------------------

        if (
            vendor
            and invoice_number
            and vendor == previous_vendor
            and invoice_number == previous_number
        ):

            return {
                "is_duplicate": True,
                "level": "High",
                "message": (
                    "Possible duplicate: this vendor and "
                    "invoice number have already been processed."
                )
            }

        # ------------------------------------------
        # 3. SAME VENDOR AND AMOUNT
        # ------------------------------------------

        if (
            vendor
            and amount is not None
            and vendor == previous_vendor
            and amount == previous_amount
        ):

            return {
                "is_duplicate": True,
                "level": "Review",
                "message": (
                    "Possible duplicate: this vendor and invoice "
                    "amount match a previously processed invoice. "
                    "Check the invoice number and dates."
                )
            }

    return {
        "is_duplicate": False,
        "level": "None",
        "message": (
            "No matching previously processed invoice found."
        )
    }
