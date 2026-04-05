"""Site Generator Agent
=======================
For each new lead that does not yet have a generated site, produce a
ready-to-host static HTML website under data/generated_sites/<lead_id>/.
"""

import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from app import config

logger = logging.getLogger(__name__)

_TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates" / "client_site"


def _jinja_env() -> Environment:
    return Environment(loader=FileSystemLoader(str(_TEMPLATE_DIR)), autoescape=True)


def generate_site(lead: dict) -> Path:
    """Generate a static website for *lead* and return the output directory."""
    site_dir = config.GENERATED_SITES_DIR / lead["id"]
    site_dir.mkdir(parents=True, exist_ok=True)

    env = _jinja_env()
    context = {
        "business_name": lead.get("name", "Your Business"),
        "phone": lead.get("phone", ""),
        "email": lead.get("email", ""),
        "website": lead.get("website", ""),
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "agency_name": config.BUSINESS_NAME,
        "agency_url": config.BUSINESS_URL,
    }

    # Render index.html
    html = env.get_template("index.html").render(**context)
    (site_dir / "index.html").write_text(html, encoding="utf-8")

    # Copy stylesheet
    src_css = _TEMPLATE_DIR / "style.css"
    dst_css = site_dir / "style.css"
    if src_css.exists() and not dst_css.exists():
        shutil.copy(src_css, dst_css)

    logger.info("Generated site for lead %s → %s", lead["id"], site_dir)
    return site_dir


def generate_sites_for_new_leads(leads: list[dict]) -> int:
    """Generate sites for all *new* leads. Returns count of sites created."""
    count = 0
    for lead in leads:
        if lead.get("status") == "new" and lead.get("email"):
            site_dir = config.GENERATED_SITES_DIR / lead["id"]
            if not site_dir.exists():
                generate_site(lead)
                count += 1
    logger.info("Generated %d new client sites.", count)
    return count
