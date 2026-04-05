"""Lead Collector Agent
======================
Scrapes business leads from configurable sources and appends them to leads.csv.
Each lead record contains: name, email (best-effort), phone, website, source_url,
collected_at, status (new | contacted | converted).
"""

import csv
import hashlib
import logging
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from app import config

logger = logging.getLogger(__name__)

LEAD_FIELDS = ["id", "name", "email", "phone", "website", "source_url", "collected_at", "status", "notes"]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36"
    )
}


# ─── helpers ──────────────────────────────────────────────────────────────────

def _load_existing_ids(csv_path: Path) -> set[str]:
    if not csv_path.exists():
        return set()
    with csv_path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return {row["id"] for row in reader if "id" in row}


def _append_leads(csv_path: Path, leads: list[dict]) -> int:
    """Append new leads; return count of newly added rows."""
    existing_ids = _load_existing_ids(csv_path)
    new_leads = [l for l in leads if l["id"] not in existing_ids]
    if not new_leads:
        return 0

    write_header = not csv_path.exists() or csv_path.stat().st_size == 0
    with csv_path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=LEAD_FIELDS, extrasaction="ignore")
        if write_header:
            writer.writeheader()
        writer.writerows(new_leads)
    return len(new_leads)


def _make_id(name: str, source_url: str) -> str:
    return hashlib.md5(f"{name}{source_url}".encode()).hexdigest()[:12]


def _extract_email(text: str) -> str:
    match = re.search(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", text)
    return match.group(0) if match else ""


def _extract_phone(text: str) -> str:
    match = re.search(r"(\+?1[\s.-]?)?(\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4})", text)
    return match.group(0).strip() if match else ""


# ─── scrapers ─────────────────────────────────────────────────────────────────

def _scrape_yellowpages(url: str) -> list[dict]:
    leads: list[dict] = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except Exception as exc:
        logger.warning("YellowPages fetch failed for %s: %s", url, exc)
        return leads

    soup = BeautifulSoup(resp.text, "html.parser")
    for card in soup.select(".result"):
        name_tag = card.select_one(".business-name")
        if not name_tag:
            continue
        name = name_tag.get_text(strip=True)
        phone = card.select_one(".phone")
        phone_text = phone.get_text(strip=True) if phone else ""
        website_tag = card.select_one("a.track-visit-website")
        website = website_tag.get("href", "") if website_tag else ""
        card_text = card.get_text(" ", strip=True)
        email = _extract_email(card_text)

        leads.append({
            "id": _make_id(name, url),
            "name": name,
            "email": email,
            "phone": phone_text or _extract_phone(card_text),
            "website": website,
            "source_url": url,
            "collected_at": datetime.now(timezone.utc).isoformat(),
            "status": "new",
            "notes": "",
        })
    return leads


def _scrape_generic(url: str) -> list[dict]:
    """Generic scraper: grab any <a href="mailto:..."> and surrounding context."""
    leads: list[dict] = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except Exception as exc:
        logger.warning("Generic fetch failed for %s: %s", url, exc)
        return leads

    soup = BeautifulSoup(resp.text, "html.parser")
    for a_tag in soup.find_all("a", href=re.compile(r"^mailto:")):
        email = a_tag["href"].replace("mailto:", "").split("?")[0].strip()
        if not email:
            continue
        # try to find a nearby name
        parent_text = a_tag.find_parent().get_text(" ", strip=True) if a_tag.find_parent() else ""
        name = a_tag.get_text(strip=True) or parent_text[:60] or email
        leads.append({
            "id": _make_id(email, url),
            "name": name,
            "email": email,
            "phone": _extract_phone(parent_text),
            "website": "",
            "source_url": url,
            "collected_at": datetime.now(timezone.utc).isoformat(),
            "status": "new",
            "notes": "",
        })
    return leads


# ─── public API ───────────────────────────────────────────────────────────────

def collect_leads(sources: list[str] | None = None) -> int:
    """Run lead collection from all configured sources.

    Returns the number of *new* leads added to leads.csv.
    """
    sources = sources or config.LEAD_SOURCES
    all_leads: list[dict] = []

    for url in sources:
        logger.info("Collecting leads from %s", url)
        try:
            from urllib.parse import urlparse
            hostname = urlparse(url).hostname or ""
        except Exception:
            hostname = ""
        if hostname == "www.yellowpages.com" or hostname == "yellowpages.com":
            leads = _scrape_yellowpages(url)
        else:
            leads = _scrape_generic(url)
        logger.info("  → %d leads found", len(leads))
        all_leads.extend(leads)
        time.sleep(2)  # be polite

    added = _append_leads(config.LEADS_CSV, all_leads)
    logger.info("Lead collection done. %d new leads saved.", added)
    return added


def get_all_leads() -> list[dict]:
    """Return all leads from CSV as list of dicts."""
    if not config.LEADS_CSV.exists():
        return []
    with config.LEADS_CSV.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def update_lead_status(lead_id: str, status: str, notes: str = "") -> bool:
    """Update the status of a lead in-place. Returns True if found."""
    leads = get_all_leads()
    found = False
    for lead in leads:
        if lead["id"] == lead_id:
            lead["status"] = status
            if notes:
                lead["notes"] = notes
            found = True
            break
    if not found:
        return False

    with config.LEADS_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=LEAD_FIELDS)
        writer.writeheader()
        writer.writerows(leads)
    return True
