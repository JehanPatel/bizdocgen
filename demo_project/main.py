"""Main orchestrator for the daily Accounts Payable invoice processing batch."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from utils.transformer import normalize_invoice
from validator import validate_invoice

INPUT_BATCH_FILE = "data/daily_invoices.json"
APPROVED_LEDGER_FILE = "output/approved_invoices.json"
REVIEW_QUEUE_FILE = "output/review_queue.json"
REJECTED_REPORT_FILE = "output/rejected_invoices.json"
EXCEPTION_SUMMARY_FILE = "output/exception_summary.json"
NOTIFIER_SCRIPT = "notify_team.py"


def load_batch(batch_path: Path) -> list[dict[str, Any]]:
    """Read incoming daily vendor invoices from the intake folder."""
    if not batch_path.is_file():
        return []
    return json.loads(batch_path.read_text(encoding="utf-8"))


def save_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def trigger_exception_alert(summary_path: Path) -> None:
    """Invoke the standalone notification script when exceptions require attention."""
    script_path = Path(__file__).resolve().parent / NOTIFIER_SCRIPT
    subprocess.run(
        [sys.executable, str(script_path), str(summary_path)],
        check=True,
    )


def process_daily_batch(batch_id: str = "BATCH-DAILY") -> dict[str, Any]:
    """Normalize, validate, route, and report on the daily vendor invoice batch."""
    records = load_batch(Path(INPUT_BATCH_FILE))
    seen_keys: set[tuple[str, str]] = set()

    approved: list[dict[str, Any]] = []
    review_queue: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []

    for raw_record in records:
        try:
            normalized = normalize_invoice(raw_record)
        except ValueError as exc:
            rejected.append(
                {
                    "raw_record": raw_record,
                    "status": "REJECTED",
                    "reasons": [str(exc)],
                }
            )
            continue

        status, reasons = validate_invoice(normalized, seen_keys)
        enriched = {**normalized, "status": status, "reasons": reasons}

        if status == "AUTO_APPROVED":
            approved.append(enriched)
        elif status in ("MANAGER_REVIEW", "DUAL_APPROVAL"):
            review_queue.append(enriched)
        else:
            rejected.append(enriched)

    save_json(Path(APPROVED_LEDGER_FILE), approved)
    save_json(Path(REVIEW_QUEUE_FILE), review_queue)
    save_json(Path(REJECTED_REPORT_FILE), rejected)

    dual_count = sum(1 for item in review_queue if item["status"] == "DUAL_APPROVAL")
    max_exception = max(
        (item.get("amount_usd", 0.0) for item in rejected + review_queue),
        default=0.0,
    )

    summary = {
        "batch_id": batch_id,
        "total_received": len(records),
        "auto_approved_count": len(approved),
        "review_queue_count": len(review_queue),
        "dual_approval_count": dual_count,
        "rejected_count": len(rejected),
        "max_exception_usd": max_exception,
    }

    if rejected or dual_count > 0:
        summary_path = Path(EXCEPTION_SUMMARY_FILE)
        save_json(summary_path, summary)
        trigger_exception_alert(summary_path)

    return summary


if __name__ == "__main__":
    result = process_daily_batch()
    print(json.dumps(result, indent=2))
