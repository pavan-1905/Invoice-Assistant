
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation


def normalize_date(value, day_first=None):
    """
    Convert supported date formats to YYYY-MM-DD.

    day_first:
        True  = DD/MM/YYYY
        False = MM/DD/YYYY
        None  = infer only when unambiguous.

    Ambiguous dates are not silently converted.
    """

    if not value or not str(value).strip():
        return {
            "value": None,
            "status": "missing",
            "original": value
        }

    value = str(value).strip()

    formats = [
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%d-%b-%Y",
        "%d-%B-%Y",
        "%d %b %Y",
        "%d %B %Y",
        "%b %d, %Y",
        "%B %d, %Y",
    ]

    for fmt in formats:
        try:
            parsed = datetime.strptime(value, fmt)
            return {
                "value": parsed.strftime("%Y-%m-%d"),
                "status": "normalised",
                "original": value
            }
        except ValueError:
            continue

    numeric_formats = [
        "%d/%m/%Y", "%m/%d/%Y",
        "%d-%m-%Y", "%m-%d-%Y",
        "%d.%m.%Y", "%m.%d.%Y"
    ]

    for separator in ["/", "-", "."]:
        parts = value.split(separator)

        if len(parts) != 3:
            continue

        try:
            first, second, year = map(int, parts)

            if year < 100:
                year += 2000 if year < 50 else 1900

            if first > 12:
                parsed = datetime(year, second, first)
            elif second > 12:
                parsed = datetime(year, first, second)
            elif first == second:
                parsed = datetime(year, first, second)
            elif day_first is True:
                parsed = datetime(year, second, first)
            elif day_first is False:
                parsed = datetime(year, first, second)
            else:
                return {
                    "value": None,
                    "status": "ambiguous",
                    "original": value
                }

            return {
                "value": parsed.strftime("%Y-%m-%d"),
                "status": "normalised",
                "original": value
            }

        except ValueError:
            return {
                "value": None,
                "status": "invalid",
                "original": value
            }

    return {
        "value": None,
        "status": "unrecognised",
        "original": value
    }


def normalize_amount(value, decimal_separator=None):
    """
    Normalise common international monetary number formats.

    Examples:
        1,250.50 -> 1250.50
        1.250,50 -> 1250.50
        (250.00) -> -250.00

    Ambiguous separator formats are flagged.
    """

    if value is None or not str(value).strip():
        return {
            "value": None,
            "status": "missing",
            "original": value
        }

    original = str(value).strip()

    negative = (
        original.startswith("(") and original.endswith(")")
    ) or original.startswith("-")

    cleaned = re.sub(
        r"[^\d.,]",
        "",
        original
    )

    if not cleaned:
        return {
            "value": None,
            "status": "invalid",
            "original": original
        }

    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")

    elif "," in cleaned:
        parts = cleaned.split(",")

        if decimal_separator == ",":
            cleaned = cleaned.replace(".", "").replace(",", ".")
        elif decimal_separator == ".":
            cleaned = cleaned.replace(",", "")
        elif len(parts[-1]) == 2:
            cleaned = cleaned.replace(",", ".")
        elif len(parts[-1]) == 3 and len(parts) > 1:
            cleaned = cleaned.replace(",", "")
        else:
            return {
                "value": None,
                "status": "ambiguous",
                "original": original
            }

    elif "." in cleaned:
        parts = cleaned.split(".")

        if len(parts) > 2:
            if len(parts[-1]) == 2:
                cleaned = "".join(parts[:-1]) + "." + parts[-1]
            else:
                cleaned = "".join(parts)

        elif len(parts) == 2 and len(parts[-1]) == 3:
            return {
                "value": None,
                "status": "ambiguous",
                "original": original
            }

    try:
        amount = Decimal(cleaned)

        if negative:
            amount = -abs(amount)

        return {
            "value": float(amount.quantize(Decimal("0.01"))),
            "status": "normalised",
            "original": original
        }

    except InvalidOperation:
        return {
            "value": None,
            "status": "invalid",
            "original": original
        }


def normalize_currency(value):
    """Identify common currency symbols and codes."""

    if not value:
        return None

    text = str(value).upper()

    currencies = {
        "₹": "INR",
        "RS.": "INR",
        "RS ": "INR",
        "INR": "INR",
        "$": "USD",
        "USD": "USD",
        "€": "EUR",
        "EUR": "EUR",
        "£": "GBP",
        "GBP": "GBP",
        "¥": "JPY_OR_CNY",
    }

    for symbol, code in currencies.items():
        if symbol in text:
            return code

    return None
