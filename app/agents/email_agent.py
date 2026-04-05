"""Email Agent
=============
Sends personalised outreach emails to new leads and handles basic reply
detection by polling the configured mailbox (IMAP).

Outbound mail uses SMTP (e.g. Gmail SMTP + App Password).
Inbound reply detection uses imaplib on the same Gmail account.
"""

import csv
import imaplib
import logging
import smtplib
import ssl
from datetime import datetime, timezone
from email import message_from_bytes
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from app import config

logger = logging.getLogger(__name__)

_TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates" / "email"


def _jinja_env() -> Environment:
    return Environment(loader=FileSystemLoader(str(_TEMPLATE_DIR)), autoescape=True)


# ─── helpers ──────────────────────────────────────────────────────────────────

def _smtp_connection() -> smtplib.SMTP:
    context = ssl.create_default_context()
    server = smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=30)
    server.ehlo()
    server.starttls(context=context)
    server.login(config.SMTP_USER, config.SMTP_PASSWORD)
    return server


def _render_html(template_name: str, context: dict) -> str:
    env = _jinja_env()
    return env.get_template(template_name).render(**context)


def _build_message(to_email: str, to_name: str, subject: str, html_body: str) -> MIMEMultipart:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"{config.FROM_NAME} <{config.FROM_EMAIL}>"
    msg["To"] = f"{to_name} <{to_email}>"
    msg.attach(MIMEText(html_body, "html", "utf-8"))
    return msg


# ─── public API ───────────────────────────────────────────────────────────────

def send_outreach_emails(leads: list[dict]) -> int:
    """Send outreach emails to all *new* leads that have an email address.

    Returns the number of emails sent successfully.
    """
    if not config.SMTP_USER or not config.SMTP_PASSWORD:
        logger.warning("SMTP credentials not configured – skipping email sending.")
        return 0

    new_leads = [l for l in leads if l.get("status") == "new" and l.get("email")]
    if not new_leads:
        logger.info("No new leads with email – nothing to send.")
        return 0

    sent = 0
    try:
        server = _smtp_connection()
    except Exception as exc:
        logger.error("SMTP connection failed: %s", exc)
        raise

    try:
        for lead in new_leads:
            context = {
                "recipient_name": lead["name"],
                "agency_name": config.BUSINESS_NAME,
                "agency_url": config.BUSINESS_URL,
                "lead_website": lead.get("website", ""),
            }
            html_body = _render_html("outreach.html", context)
            msg = _build_message(
                to_email=lead["email"],
                to_name=lead["name"],
                subject=f"We built a free demo site for {lead['name']}",
                html_body=html_body,
            )
            try:
                server.sendmail(config.FROM_EMAIL, lead["email"], msg.as_string())
                sent += 1
                logger.info("Sent outreach email to %s <%s>", lead["name"], lead["email"])
            except smtplib.SMTPException as exc:
                logger.warning("Failed to send to %s: %s", lead["email"], exc)
    finally:
        try:
            server.quit()
        except Exception:
            pass

    logger.info("Outreach complete. %d/%d emails sent.", sent, len(new_leads))
    return sent


def send_alert(subject: str, body: str) -> None:
    """Send an alert / report email to the configured ALERT_EMAIL."""
    if not config.SMTP_USER or not config.SMTP_PASSWORD or not config.ALERT_EMAIL:
        logger.warning("Alert email not configured – skipping alert: %s", subject)
        return
    try:
        server = _smtp_connection()
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"{config.FROM_NAME} <{config.FROM_EMAIL}>"
        msg["To"] = config.ALERT_EMAIL
        msg.attach(MIMEText(body, "plain", "utf-8"))
        server.sendmail(config.FROM_EMAIL, config.ALERT_EMAIL, msg.as_string())
        server.quit()
        logger.info("Alert sent: %s", subject)
    except Exception as exc:
        logger.error("Failed to send alert '%s': %s", subject, exc)


# ─── Reply handler (IMAP polling) ────────────────────────────────────────────

def check_replies(leads: list[dict]) -> list[dict]:
    """Poll IMAP inbox for replies from known lead email addresses.

    Returns list of leads that replied (with status updated to 'replied').
    Uses Gmail IMAP; requires IMAP enabled in Gmail settings.
    """
    if not config.SMTP_USER or not config.SMTP_PASSWORD:
        logger.warning("IMAP credentials not configured – skipping reply check.")
        return []

    lead_email_map = {l["email"].lower(): l for l in leads if l.get("email")}
    if not lead_email_map:
        return []

    replied: list[dict] = []
    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com", timeout=30)
        mail.login(config.SMTP_USER, config.SMTP_PASSWORD)
        mail.select("inbox")

        _status, data = mail.search(None, "UNSEEN")
        if _status != "OK" or not data[0]:
            mail.logout()
            return []

        for num in data[0].split():
            _s, msg_data = mail.fetch(num, "(RFC822)")
            if _s != "OK":
                continue
            raw = msg_data[0][1] if isinstance(msg_data[0], tuple) else b""
            email_msg = message_from_bytes(raw)
            from_header = email_msg.get("From", "").lower()
            for lead_email, lead in lead_email_map.items():
                if lead_email in from_header and lead["status"] not in ("converted", "replied"):
                    replied.append(lead)
                    logger.info("Reply detected from %s", lead_email)
                    break

        mail.logout()
    except Exception as exc:
        logger.warning("IMAP check failed: %s", exc)

    return replied
