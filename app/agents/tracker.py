"""Sales / Conversion Tracker Agent
=====================================
Logs every workflow activity (email sent, reply received, conversion) to
tracker.csv and generates a monthly performance summary.
"""

import csv
import logging
from datetime import datetime, timezone
from pathlib import Path

from app import config

logger = logging.getLogger(__name__)

TRACKER_FIELDS = [
    "timestamp", "event", "lead_id", "lead_name", "lead_email",
    "amount", "notes",
]


# ─── helpers ──────────────────────────────────────────────────────────────────

def _append_event(row: dict) -> None:
    write_header = not config.TRACKER_CSV.exists() or config.TRACKER_CSV.stat().st_size == 0
    with config.TRACKER_CSV.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=TRACKER_FIELDS, extrasaction="ignore")
        if write_header:
            writer.writeheader()
        writer.writerow(row)


def _read_events() -> list[dict]:
    if not config.TRACKER_CSV.exists():
        return []
    with config.TRACKER_CSV.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ─── public API ───────────────────────────────────────────────────────────────

def log_event(event: str, lead: dict, amount: float = 0.0, notes: str = "") -> None:
    """Log a tracker event (email_sent, reply_received, converted, etc.)."""
    row = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "lead_id": lead.get("id", ""),
        "lead_name": lead.get("name", ""),
        "lead_email": lead.get("email", ""),
        "amount": str(amount),
        "notes": notes,
    }
    _append_event(row)
    logger.info("Logged event '%s' for lead %s", event, lead.get("id", "?"))


def get_monthly_summary(year: int | None = None, month: int | None = None) -> dict:
    """Return a summary dict for the given year/month (defaults to current month)."""
    now = datetime.now(timezone.utc)
    year = year or now.year
    month = month or now.month

    events = _read_events()
    monthly = [
        e for e in events
        if e.get("timestamp", "").startswith(f"{year}-{month:02d}")
    ]

    emails_sent = sum(1 for e in monthly if e["event"] == "email_sent")
    replies = sum(1 for e in monthly if e["event"] == "reply_received")
    conversions = sum(1 for e in monthly if e["event"] == "converted")
    revenue = sum(float(e.get("amount", 0) or 0) for e in monthly if e["event"] == "converted")

    return {
        "year": year,
        "month": month,
        "emails_sent": emails_sent,
        "replies": replies,
        "conversions": conversions,
        "revenue": revenue,
        "monthly_target": config.MONTHLY_TARGET,
        "target_pct": round(revenue / config.MONTHLY_TARGET * 100, 1) if config.MONTHLY_TARGET else 0,
        "total_events": len(monthly),
    }


def get_all_events() -> list[dict]:
    return _read_events()
