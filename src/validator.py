
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation


def parse_amount(value):
    """Convert an invoice amount into Decimal safely."""

    if value is None or str(value).strip() == "":
        return None

    try:
        cleaned = str(value).strip()

        # Handle negative amounts written as (100.00).
        is_negative = cleaned.startswith("(") and cleaned.endswith(")")
        cleaned = cleaned.strip("()")

        # Remove common currency symbols and codes.
        cleaned = re.sub(
            r"₹|Rs\.?|INR|USD|EUR|GBP|JPY|CNY|\$|€|£|¥",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )

        cleaned = cleaned.replace(",", "").strip()

        amount = Decimal(cleaned)

        if is_negative:
            amount = -abs(amount)

        return amount

    except (InvalidOperation, ValueError):
        return None


def parse_date(value):
    """Parse common invoice dates without guessing ambiguous dates."""

    if not value:
        return None

    value = str(value).strip()

    # ISO dates.
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        pass

    # Numeric dates: DD/MM/YYYY or MM/DD/YYYY.
    numeric_match = re.fullmatch(
        r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})",
        value
    )

    if numeric_match:
        first = int(numeric_match.group(1))
        second = int(numeric_match.group(2))
        year = int(numeric_match.group(3))

        # Both interpretations are possible.
        if first <= 12 and second <= 12 and first != second:
            return None

        # First component greater than 12 means DD/MM/YYYY.
        if first > 12:
            day, month = first, second

        # Second component greater than 12 means MM/DD/YYYY.
        elif second > 12:
            month, day = first, second

        # Equal components produce the same date either way.
        else:
            day, month = first, second

        try:
            return datetime(year, month, day).date()
        except ValueError:
            return None

    formats = [
        "%Y/%m/%d",
        "%d-%m-%Y",
        "%d.%m.%Y",
        "%d-%b-%Y",
        "%d-%B-%Y",
        "%d %b %Y",
        "%d %B %Y",
        "%b %d, %Y",
        "%B %d, %Y",
    ]

    for date_format in formats:
        try:
            return datetime.strptime(value, date_format).date()
        except ValueError:
            continue

    return None


def get_financial_field_state(invoice, field):
    """
    Determine whether a financial field is present, absent or uncertain.

    financial_field_status should be supplied by the extraction workflow.
    """

    field_status = invoice.get("financial_field_status", {})

    explicit_status = field_status.get(field)

    if explicit_status in ("present", "absent", "uncertain"):
        return explicit_status

    # A supplied amount is treated as present.
    if invoice.get(field) not in (None, ""):
        return "present"

    # Without extraction metadata, absence cannot be confirmed.
    return "uncertain"


def validate_invoice(invoice):
    """Validate required fields, dates and financial calculations."""

    issues = []
    checks = []

    # 1. Required fields

    required_fields = [
        "vendor",
        "invoice_number",
        "invoice_date",
        "total",
    ]

    missing_fields = [
        field
        for field in required_fields
        if invoice.get(field) is None
        or not str(invoice.get(field)).strip()
    ]

    if missing_fields:
        issues.append(
            "Missing required fields: "
            + ", ".join(missing_fields)
        )
        checks.append(("Required fields", "Failed"))
    else:
        checks.append(("Required fields", "Passed"))

    # 2. Date consistency

    invoice_date = parse_date(invoice.get("invoice_date"))
    due_date = parse_date(invoice.get("due_date"))

    date_failed = False
    date_needs_review = False

    normalization_status = invoice.get(
        "normalization_status", {}
    )

    if invoice.get("invoice_date") and not invoice_date:
        issues.append(
            "Invoice date is invalid or ambiguous. "
            "Please verify the original date."
        )
        date_failed = True

    if invoice.get("due_date") and not due_date:
        issues.append(
            "Due date is invalid or ambiguous. "
            "Please verify the original date."
        )
        date_failed = True

    if normalization_status.get("invoice_date") == "ambiguous":
        issues.append(
            "Invoice date format is ambiguous. "
            "Please confirm it manually."
        )
        date_needs_review = True

    if normalization_status.get("due_date") == "ambiguous":
        issues.append(
            "Due date format is ambiguous. "
            "Please confirm it manually."
        )
        date_needs_review = True

    if (
        invoice_date
        and due_date
        and due_date < invoice_date
    ):
        issues.append(
            "Due date is earlier than invoice date."
        )
        date_failed = True

    if date_failed:
        checks.append(("Date consistency", "Failed"))

    elif date_needs_review:
        checks.append(("Date consistency", "Needs review"))

    elif invoice_date:
        checks.append(("Date consistency", "Passed"))

    else:
        checks.append(("Date consistency", "Needs review"))

    # 3. Financial calculation
    #
    # Formula:
    # Subtotal + Discount + Tax + Shipping = Total
    #
    # The extractor represents discounts as negative values.

    financial_fields = [
        "subtotal",
        "tax",
        "discount",
        "shipping",
        "total",
    ]

    amounts = {
        field: parse_amount(invoice.get(field))
        for field in financial_fields
    }

    states = {
        field: get_financial_field_state(invoice, field)
        for field in financial_fields
    }

    # Subtotal and total must be available.
    # Tax, discount and shipping may genuinely be absent.
    required_amount_fields = ["subtotal", "total"]

    optional_amount_fields = ["tax", "discount", "shipping"]

    financial_review_reasons = []

    for field in required_amount_fields:

        if states[field] == "absent":
            financial_review_reasons.append(
                f"{field.capitalize()} is missing."
            )

        elif states[field] == "uncertain":
            financial_review_reasons.append(
                f"{field.capitalize()} could not be confirmed."
            )

        elif amounts[field] is None:
            financial_review_reasons.append(
                f"{field.capitalize()} is invalid."
            )

    for field in optional_amount_fields:

        if states[field] == "absent":
            # Only confirmed absence is treated as zero.
            amounts[field] = Decimal("0")

        elif states[field] == "uncertain":
            financial_review_reasons.append(
                f"{field.capitalize()} may be present "
                "but could not be extracted confidently."
            )

        elif amounts[field] is None:
            financial_review_reasons.append(
                f"{field.capitalize()} is present but its "
                "amount could not be read."
            )

    if financial_review_reasons:

        checks.append(("Total calculation", "Needs review"))

        issues.append(
            "Could not verify the invoice total: "
            + " ".join(financial_review_reasons)
        )

    else:

        calculated_total = (
            amounts["subtotal"]
            + amounts["discount"]
            + amounts["tax"]
            + amounts["shipping"]
        )

        if abs(calculated_total - amounts["total"]) <= Decimal("0.01"):

            checks.append(("Total calculation", "Passed"))

        else:

            checks.append(("Total calculation", "Failed"))

            issues.append(
                f"Calculated total = {calculated_total}, "
                f"but extracted total = {amounts['total']}. "
                "Expected: subtotal + discount + tax + shipping."
            )

    # 4. Overall verification status

    if any(
        status in ("Failed", "Needs review")
        for _, status in checks
    ):
        status = "Human review required"

    else:
        status = "Ready for clerk approval"

    return {
        "status": status,
        "checks": checks,
        "issues": issues,
    }
