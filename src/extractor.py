
import re

from src.normalizer import normalize_date, normalize_amount


def _next_nonempty_line(lines, index):
    """Return the next non-empty line after the supplied index."""
    for next_index in range(index + 1, len(lines)):
        if lines[next_index].strip():
            return lines[next_index].strip()

    return None


def find_value(patterns, text):
    """Find the first matching captured value."""
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if match:
            return match.group(1).strip()

    return None


def find_labeled_text(text, labels):
    """Extract a text value appearing beside or below its label."""
    lines = text.splitlines()

    for index, line in enumerate(lines):
        match = re.match(
            rf"^\s*(?:{labels})\s*[:#\-]?\s*(.*?)\s*$",
            line,
            re.IGNORECASE,
        )

        if not match:
            continue

        value = match.group(1).strip()

        if value:
            return value

        next_line = _next_nonempty_line(lines, index)

        if next_line:
            return next_line

    return None


def find_labeled_amount(text, labels, use_last=False):
    """Find a monetary value beside a label or on the next line."""
    amount_pattern = (
        r"[-+]?\s*\(?\s*(?:₹|Rs\.?|INR|USD|\$|EUR|€|GBP|£)?"
        r"\s*\d[\d,]*(?:\.\d{1,2})?\s*\)?"
    )

    lines = text.splitlines()

    for index, line in enumerate(lines):
        match = re.match(
            rf"^\s*(?:{labels})\b\s*[:\-]?\s*(.*)$",
            line,
            re.IGNORECASE,
        )

        if not match:
            continue

        remainder = match.group(1).strip()
        amounts = re.findall(amount_pattern, remainder)

        if amounts:
            return amounts[-1] if use_last else amounts[0]

        # Support table layouts where the amount is on the next line.
        next_line = _next_nonempty_line(lines, index)

        if next_line:
            amounts = re.findall(amount_pattern, next_line)

            if amounts:
                return amounts[-1] if use_last else amounts[0]

    return None


def label_exists(text, labels):
    """Check whether a financial field label appears in the invoice."""
    return any(
        re.match(
            rf"^\s*(?:{labels})\b",
            line,
            re.IGNORECASE,
        )
        for line in text.splitlines()
    )


def extract_line_items(text):
    """Extract line items from inline and multiline invoice layouts."""

    items = []
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    ignored = (
        "subtotal", "sub total", "grand total", "total", "tax", "tak",
        "vat", "gst", "discount", "shipping", "freight", "delivery",
        "invoice", "description", "quantity", "qty", "unit price",
        "amount", "customer", "address", "payment", "thank you",
        "sku:", "sales invoice", "shipping method", "payment method",
        "field", "value", "calculation", "due date", "invoice date",
        "invoice number", "bill to",
    )

    amount_pattern = (
        r"[-+]?\s*\(?\s*(?:₹|Rs\.?|INR|USD|\$|EUR|€|GBP|£)?"
        r"\s*\d[\d,]*(?:\.\d{1,2})?\s*\)?"
    )

    def get_amounts(line):
        matches = re.findall(amount_pattern, line)
        values = []

        for match in matches:
            result = normalize_amount(match)

            if result["value"] is not None:
                values.append(result["value"])

        return values

    def is_ignored(line):
        lower = line.lower().strip()

        return (
            any(lower.startswith(word) for word in ignored)
            or lower.startswith("%")
            or lower.startswith("http")
        )

    def add_item(description, quantity, unit_price, line_total):
        description = description.strip(" :-\t")

        if not description or not re.search(r"[A-Za-z]", description):
            return

        items.append({
            "description": description,
            "quantity": quantity,
            "unit_price": unit_price,
            "line_total": line_total,
        })

    i = 0

    while i < len(lines):
        line = lines[i]

        if is_ignored(line):
            i += 1
            continue

        # Format: 5x Product Name ($150 ea)
        quantity_match = re.match(
            r"^(\d+(?:\.\d+)?)\s*[xX×]\s*(.+?)"
            r"\s*\(\s*\$?\s*([\d,.]+)\s*(?:ea|each)?\s*\)\s*$",
            line,
            re.IGNORECASE,
        )

        if quantity_match:
            quantity = float(quantity_match.group(1))
            description = quantity_match.group(2).strip()

            unit_price = normalize_amount(
                quantity_match.group(3)
            )["value"]

            line_total = None

            if i + 1 < len(lines):
                next_amounts = get_amounts(lines[i + 1])

                if len(next_amounts) == 1:
                    line_total = next_amounts[0]
                    i += 1

            if line_total is None and unit_price is not None:
                line_total = round(quantity * unit_price, 2)

            add_item(description, quantity, unit_price, line_total)

            i += 1
            continue

        # Inline format: Description Quantity Unit Price Total
        inline_match = re.match(
            rf"^(.+?)\s+(\d+(?:\.\d+)?)\s+"
            rf"\$?\s*({amount_pattern})"
            rf"(?:\s+\$?\s*({amount_pattern}))?$",
            line,
            re.IGNORECASE,
        )

        if inline_match:
            description = inline_match.group(1).strip()
            quantity = float(inline_match.group(2))

            unit_price = normalize_amount(
                inline_match.group(3)
            )["value"]

            line_total = (
                normalize_amount(inline_match.group(4))["value"]
                if inline_match.group(4)
                else round(quantity * unit_price, 2)
            )

            add_item(description, quantity, unit_price, line_total)

            i += 1
            continue

        # Multiline format:
        # Description
        # Quantity
        # Unit Price | Total

        if re.search(r"[A-Za-z]", line) and not get_amounts(line):
            description_parts = [line]
            j = i + 1

            if (
                j < len(lines)
                and re.search(r"[A-Za-z]", lines[j])
                and not get_amounts(lines[j])
                and not is_ignored(lines[j])
            ):
                description_parts.append(lines[j])
                j += 1

            if j < len(lines) and re.fullmatch(
                r"\d+(?:\.\d+)?", lines[j]
            ):
                quantity = float(lines[j])
                j += 1

                if j < len(lines):
                    amounts = get_amounts(lines[j])

                    if len(amounts) >= 2:
                        add_item(
                            " ".join(description_parts),
                            quantity,
                            amounts[0],
                            amounts[1],
                        )

                        i = j + 1
                        continue

                    if len(amounts) == 1:
                        add_item(
                            " ".join(description_parts),
                            quantity,
                            amounts[0],
                            round(quantity * amounts[0], 2),
                        )

                        i = j + 1
                        continue

        i += 1

    return items


def extract_invoice_fields(text):
    """Extract and normalise standard invoice fields."""

    # Invoice number: supports both inline and separate-line layouts.
    invoice_number = find_labeled_text(
        text,
        r"(?:Invoice|Bill)\s*(?:Number|No\.?|#)|"
        r"Reference\s*(?:Number|No\.?)",
    )

    # Dates: supports both inline and separate-line layouts.
    invoice_date_raw = find_labeled_text(
        text,
        r"Invoice\s*Date|Date\s*of\s*Invoice|Issued\s*On|"
        r"Billing\s*Date|Order\s*Date",
    )

    due_date_raw = find_labeled_text(
        text,
        r"Due\s*Date|Payment\s*Due|Pay\s*By|Due\s*On",
    )

    invoice_date_result = normalize_date(invoice_date_raw)
    due_date_result = normalize_date(due_date_raw)

    # Financial field labels.
    subtotal_labels = (
        r"Sub\s*Total|Subtotal|Net\s*Amount|Net\s*Total|Taxable\s*Value"
    )

    tax_labels = r"Sales\s*Tax|Tax|Tak|VAT|GST"
    discount_labels = r"Discount|Less"
    shipping_labels = (
        r"Shipping(?:\s*&\s*Handling)?|Freight|Delivery"
    )

    total_labels = (
        r"Grand\s*Total|Total\s*Due|Amount\s*Due|"
        r"Amount\s*Payable|Invoice\s*Total|Balance\s*Due|Total"
    )

    # Amounts can appear on the same line or the following line.
    subtotal_raw = find_labeled_amount(text, subtotal_labels)

    tax_raw = find_labeled_amount(text, tax_labels)

    discount_raw = find_labeled_amount(
        text,
        discount_labels,
        use_last=True,
    )

    shipping_raw = find_labeled_amount(text, shipping_labels)

    total_raw = find_labeled_amount(
        text,
        total_labels,
        use_last=True,
    )

    # Vendor detection.
    vendor = None

    ignored_vendor_lines = {
        "invoice", "sales invoice", "tax invoice", "bill",
        "customer", "customer name", "address", "description",
        "field", "value", "calculation",
    }

    for line in text.splitlines():
        candidate = re.sub(r"^[^A-Za-z]+", "", line).strip()

        if (
            candidate
            and candidate.lower() not in ignored_vendor_lines
            and not re.search(r"\d", candidate)
            and len(candidate) > 2
            and not candidate.lower().startswith(
                ("invoice number", "order date", "due date")
            )
        ):
            vendor = candidate
            break

    def parse_amount(raw):
        if raw is None:
            return None

        result = normalize_amount(raw)
        return result["value"]

    subtotal_value = parse_amount(subtotal_raw)
    tax_value = parse_amount(tax_raw)
    discount_value = parse_amount(discount_raw)
    shipping_value = parse_amount(shipping_raw)
    total_value = parse_amount(total_raw)

    # Represent discounts as negative values for calculations.
    if discount_value is not None:
        discount_value = -abs(discount_value)

    def financial_status(raw_value, parsed_value, labels):
        if raw_value is not None and parsed_value is not None:
            return "present"

        if label_exists(text, labels):
            return "uncertain"

        return "absent"

    financial_field_status = {
        "subtotal": financial_status(
            subtotal_raw, subtotal_value, subtotal_labels
        ),
        "tax": financial_status(
            tax_raw, tax_value, tax_labels
        ),
        "discount": financial_status(
            discount_raw, discount_value, discount_labels
        ),
        "shipping": financial_status(
            shipping_raw, shipping_value, shipping_labels
        ),
        "total": financial_status(
            total_raw, total_value, total_labels
        ),
    }

    return {
        "vendor": vendor,
        "invoice_number": invoice_number,
        "invoice_date": invoice_date_result["value"],
        "due_date": due_date_result["value"],
        "subtotal": subtotal_value,
        "tax": tax_value,
        "discount": discount_value,
        "shipping": shipping_value,
        "total": total_value,
        "line_items": extract_line_items(text),

        "original_fields": {
            "invoice_date": invoice_date_raw,
            "due_date": due_date_raw,
            "subtotal": subtotal_raw,
            "tax": tax_raw,
            "discount": discount_raw,
            "shipping": shipping_raw,
            "total": total_raw,
        },

        "normalization_status": {
            "invoice_date": invoice_date_result["status"],
            "due_date": due_date_result["status"],
        },

        "financial_field_status": financial_field_status,
    }
