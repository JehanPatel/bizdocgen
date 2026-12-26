"""Normalization helpers for incoming vendor invoice records."""

from __future__ import annotations

from datetime import datetime
from typing import Any

SUPPORTED_CURRENCIES = {"USD", "EUR", "GBP"}
DEFAULT_CURRENCY = "USD"
FX_RATES_TO_USD = {
    "USD": 1.0,
    "EUR": 1.09,
    "GBP": 1.27,
}
ACCEPTED_DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%m-%d-%Y")


def normalize_currency(raw_currency: str | None) -> str:
    """Standardize currency codes and fall back to USD when missing."""
    if not raw_currency:
        return DEFAULT_CURRENCY
    code = raw_currency.strip().upper()
    if code not in SUPPORTED_CURRENCIES:
        raise ValueError(f"Unsupported currency code: {code}")
    return code


def convert_to_usd(amount: float, currency: str) -> float:
    """Convert an invoice amount into USD using the configured policy rates."""
    rate = FX_RATES_TO_USD[currency]
    return round(amount * rate, 2)


def normalize_date(raw_date: str) -> str:
    """Convert accepted date strings into standard ISO format (YYYY-MM-DD)."""
    cleaned = raw_date.strip()
    for fmt in ACCEPTED_DATE_FORMATS:
        try:
            parsed = datetime.strptime(cleaned, fmt)
            return parsed.strftime("%Y-%m-%d")
        except ValueError:
            continue
    raise ValueError(f"Unrecognized invoice date format: {cleaned}")


def normalize_invoice(record: dict[str, Any]) -> dict[str, Any]:
    """Produce a standardized invoice record ready for policy validation."""
    currency = normalize_currency(record.get("currency"))
    raw_amount = float(record.get("amount", 0.0))
    raw_tax = float(record.get("tax_amount", 0.0))
    invoice_date = normalize_date(str(record.get("invoice_date", "")))

    return {
        "invoice_id": str(record.get("invoice_id", "")).strip().upper(),
        "vendor_id": str(record.get("vendor_id", "")).strip().upper(),
        "invoice_date": invoice_date,
        "currency": currency,
        "original_amount": round(raw_amount, 2),
        "amount_usd": convert_to_usd(raw_amount, currency),
        "tax_amount_usd": convert_to_usd(raw_tax, currency),
        "tax_id": str(record.get("tax_id", "")).strip().upper(),
        "description": " ".join(str(record.get("description", "")).split()),
    }
