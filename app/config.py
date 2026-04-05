"""Central configuration loaded from environment / .env file."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env if present (ignored in production where env vars are set directly)
_root = Path(__file__).resolve().parent.parent
load_dotenv(_root / ".env", override=False)

# ── Email ──────────────────────────────────────────────────────────────────────
SMTP_HOST: str = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT: int = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER: str = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD: str = os.environ.get("SMTP_PASSWORD", "")
FROM_EMAIL: str = os.environ.get("FROM_EMAIL", SMTP_USER)
FROM_NAME: str = os.environ.get("FROM_NAME", "AutoAgent")
ALERT_EMAIL: str = os.environ.get("ALERT_EMAIL", SMTP_USER)

# ── Business ───────────────────────────────────────────────────────────────────
MONTHLY_TARGET: float = float(os.environ.get("MONTHLY_TARGET", "20000"))
BUSINESS_NAME: str = os.environ.get("BUSINESS_NAME", "AutoAgent Business")
BUSINESS_URL: str = os.environ.get("BUSINESS_URL", "https://example.com")

# ── Lead Scraping ──────────────────────────────────────────────────────────────
LEAD_SOURCES: list[str] = [
    s.strip()
    for s in os.environ.get(
        "LEAD_SOURCES",
        "https://www.yellowpages.com/search?search_terms=web+design&geo_location_terms=New+York",
    ).split(",")
    if s.strip()
]

# ── API / Dashboard ────────────────────────────────────────────────────────────
API_HOST: str = os.environ.get("API_HOST", "0.0.0.0")
API_PORT: int = int(os.environ.get("API_PORT", "8000"))
SECRET_KEY: str = os.environ.get("SECRET_KEY", "change_me_in_production")

# ── Scheduler ─────────────────────────────────────────────────────────────────
LEAD_COLLECT_HOUR: int = int(os.environ.get("LEAD_COLLECT_HOUR", "8"))
LEAD_COLLECT_MINUTE: int = int(os.environ.get("LEAD_COLLECT_MINUTE", "0"))
EMAIL_SEND_HOUR: int = int(os.environ.get("EMAIL_SEND_HOUR", "9"))
EMAIL_SEND_MINUTE: int = int(os.environ.get("EMAIL_SEND_MINUTE", "0"))
REPORT_DAY: int = int(os.environ.get("REPORT_DAY", "1"))

# Percentage of monthly target below which a warning is included in the report
REPORT_WARNING_THRESHOLD_PCT: float = float(os.environ.get("REPORT_WARNING_THRESHOLD_PCT", "50"))

# ── Paths ──────────────────────────────────────────────────────────────────────
DATA_DIR: Path = _root / "data"
DATA_DIR.mkdir(exist_ok=True)

LEADS_CSV: Path = DATA_DIR / "leads.csv"
TRACKER_CSV: Path = DATA_DIR / "tracker.csv"
GENERATED_SITES_DIR: Path = DATA_DIR / "generated_sites"
GENERATED_SITES_DIR.mkdir(exist_ok=True)
