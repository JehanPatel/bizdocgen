"""Business rule validation for normalized vendor invoices."""

from __future__ import annotations

from typing import Any

AUTO_APPROVE_LIMIT_USD = 5000.0
DUAL_APPROVAL_LIMIT_USD = 25000.0
MAX_INVOICE_LIMIT_USD = 100000.0
TAX_TOLERANCE_USD = 2.0
EXPECTED_TAX_RATE = 0.08
EXEMPT_VENDORS = {"GOV-001", "NONPROFIT-014"}


def validate_invoice(
    invoice: dict[str, Any],
    seen_keys: set[tuple[str, str]],
) -> tuple[str, list[str]]:
    """Evaluate a normalized invoice against accounts payable policy rules.

    Returns a tuple of (decision_status, reasons), where decision_status is one of:
    'AUTO_APPROVED', 'MANAGER_REVIEW', 'DUAL_APPROVAL', or 'REJECTED'.
    """
    reasons: list[str] = []
    amount = invoice["amount_usd"]
    tax_amount = invoice["tax_amount_usd"]
    vendor_id = invoice["vendor_id"]
    invoice_id = invoice["invoice_id"]

    # Required identity checks
    if not invoice_id or not vendor_id:
        reasons.append("Missing vendor identifier or invoice reference number.")
        return "REJECTED", reasons

    # Duplicate invoice check
    dedup_key = (vendor_id, invoice_id)
    if dedup_key in seen_keys:
        reasons.append(
            f"Duplicate invoice detected for vendor {vendor_id} and reference {invoice_id}."
        )
        return "REJECTED", reasons
    seen_keys.add(dedup_key)

    # Positive amount & ceiling checks
    if amount <= 0:
        reasons.append("Invoice total must be greater than zero.")
        return "REJECTED", reasons

    if amount > MAX_INVOICE_LIMIT_USD:
        reasons.append(
            f"Invoice exceeds single-invoice maximum of ${MAX_INVOICE_LIMIT_USD:,.2f} USD."
        )
        return "REJECTED", reasons

    # Tax validation (skip for tax-exempt vendors)
    if vendor_id not in EXEMPT_VENDORS:
        if not invoice.get("tax_id"):
            reasons.append("Missing vendor tax registration number for non-exempt vendor.")
            return "REJECTED", reasons
        expected_tax = round(amount * EXPECTED_TAX_RATE, 2)
        if abs(tax_amount - expected_tax) > TAX_TOLERANCE_USD:
            reasons.append(
                f"Tax amount (${tax_amount:,.2f}) differs from expected 8% tax "
                f"(${expected_tax:,.2f}) by more than ${TAX_TOLERANCE_USD:,.2f} tolerance."
            )
            return "REJECTED", reasons

    # Approval tier routing
    if amount <= AUTO_APPROVE_LIMIT_USD:
        reasons.append(
            f"Within automatic approval threshold of ${AUTO_APPROVE_LIMIT_USD:,.2f} USD."
        )
        return "AUTO_APPROVED", reasons

    if amount <= DUAL_APPROVAL_LIMIT_USD:
        reasons.append(
            f"Requires single Finance Manager approval "
            f"(${AUTO_APPROVE_LIMIT_USD:,.2f} to ${DUAL_APPROVAL_LIMIT_USD:,.2f} USD)."
        )
        return "MANAGER_REVIEW", reasons

    reasons.append(
        f"Requires dual approval from Finance Manager and VP of Finance "
        f"(above ${DUAL_APPROVAL_LIMIT_USD:,.2f} USD)."
    )
    return "DUAL_APPROVAL", reasons
