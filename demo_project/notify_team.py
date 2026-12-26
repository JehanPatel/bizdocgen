"""Subprocess-invoked exception notification script for Accounts Payable."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ALERT_WEBHOOK_URL = "https://alerts.internal.example.com/ap-exceptions"
ESCALATION_TEAM_EMAIL = "ap-exceptions@example.com"
AUDIT_LOG_FILE = "output/exception_alerts.log"
HIGH_VALUE_ALERT_USD = 25000.0


def build_alert_message(summary: dict) -> str:
    """Format a plain-text escalation summary for the finance operations team."""
    rejected = summary.get("rejected_count", 0)
    dual = summary.get("dual_approval_count", 0)
    batch_id = summary.get("batch_id", "UNKNOWN")
    priority = "HIGH" if summary.get("max_exception_usd", 0) >= HIGH_VALUE_ALERT_USD else "NORMAL"

    return (
        f"[{priority}] AP Invoice Batch {batch_id}: "
        f"{rejected} rejected, {dual} awaiting dual executive approval. "
        f"Notify: {ESCALATION_TEAM_EMAIL}"
    )


def main() -> int:
    if len(sys.argv) < 2:
        print("No summary file provided for alert notification.", file=sys.stderr)
        return 1

    summary_path = Path(sys.argv[1])
    if not summary_path.is_file():
        print(f"Alert summary file not found: {summary_path}", file=sys.stderr)
        return 1

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    message = build_alert_message(summary)

    log_path = Path(AUDIT_LOG_FILE)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).isoformat()
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(f"{timestamp} | {ALERT_WEBHOOK_URL} | {message}\n")

    print(message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
