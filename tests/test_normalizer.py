
from src.normalizer import (
    normalize_date,
    normalize_amount,
    normalize_currency
)


def test_month_name_date():
    result = normalize_date("Dec 11, 2026")
    assert result["value"] == "2026-12-11"


def test_iso_date():
    result = normalize_date("2026/12/11")
    assert result["value"] == "2026-12-11"


def test_day_first_date():
    result = normalize_date("13/12/2026")
    assert result["value"] == "2026-12-13"


def test_ambiguous_date():
    result = normalize_date("04/05/2026")
    assert result["status"] == "ambiguous"


def test_explicit_day_first():
    result = normalize_date("04/05/2026", day_first=True)
    assert result["value"] == "2026-05-04"


def test_us_day_order():
    result = normalize_date("04/05/2026", day_first=False)
    assert result["value"] == "2026-04-05"


def test_us_amount():
    result = normalize_amount("$1,250.50")
    assert result["value"] == 1250.50


def test_european_amount():
    result = normalize_amount("1.250,50")
    assert result["value"] == 1250.50


def test_negative_amount():
    result = normalize_amount("(250.00)")
    assert result["value"] == -250.00


def test_currency():
    assert normalize_currency("₹1,500") == "INR"
    assert normalize_currency("$500") == "USD"
