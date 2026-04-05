"""Workflow Orchestrator
========================
Coordinates all agents with scheduling, retry logic, self-healing, and
alert escalation when the monthly target is not being met.

Run this module directly to start the scheduler:
    python -m app.orchestrator
"""

import logging
import traceback
from datetime import datetime, timezone

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app import config
from app.agents import email_agent, lead_collector, site_generator, tracker

logger = logging.getLogger(__name__)

_MAX_RETRIES = 3


# ─── individual workflow steps ────────────────────────────────────────────────

def _run_with_retry(fn, step_name: str, retries: int = _MAX_RETRIES):
    """Execute *fn* up to *retries* times; send alert on final failure."""
    last_exc = None
    for attempt in range(1, retries + 1):
        try:
            result = fn()
            logger.info("Step '%s' succeeded (attempt %d).", step_name, attempt)
            return result
        except Exception as exc:
            last_exc = exc
            logger.warning(
                "Step '%s' failed (attempt %d/%d): %s",
                step_name, attempt, retries, exc,
            )

    # All retries exhausted – send alert
    body = (
        f"Step '{step_name}' failed after {retries} attempts.\n\n"
        f"Last error:\n{traceback.format_exc()}"
    )
    try:
        email_agent.send_alert(f"[AutoAgent] ⚠️ Step Failed: {step_name}", body)
    except Exception:
        logger.error("Could not send failure alert for step '%s'.", step_name)
    raise RuntimeError(f"Step '{step_name}' failed after {retries} retries.") from last_exc


# ─── orchestration jobs ───────────────────────────────────────────────────────

def run_daily_lead_collection():
    """Step 1: Collect leads → Step 2: Generate sites → Step 3: Send emails."""
    logger.info("=== Daily workflow starting ===")

    # 1. Collect leads
    def _collect():
        return lead_collector.collect_leads()

    new_count = _run_with_retry(_collect, "lead_collection")
    logger.info("New leads collected: %d", new_count)

    # 2. Generate sites for new leads
    leads = lead_collector.get_all_leads()
    new_leads = [l for l in leads if l.get("status") == "new"]

    def _gen_sites():
        return site_generator.generate_sites_for_new_leads(new_leads)

    sites_created = _run_with_retry(_gen_sites, "site_generation")
    logger.info("Sites generated: %d", sites_created)

    # 3. Send outreach emails
    def _send_emails():
        return email_agent.send_outreach_emails(new_leads)

    emails_sent = _run_with_retry(_send_emails, "email_outreach")
    logger.info("Emails sent: %d", emails_sent)

    # Track events
    for lead in new_leads[:emails_sent]:
        tracker.log_event("email_sent", lead)
        lead_collector.update_lead_status(lead["id"], "contacted")

    logger.info("=== Daily workflow complete ===")
    return {"new_leads": new_count, "sites": sites_created, "emails": emails_sent}


def run_reply_check():
    """Check inbox for replies and update lead statuses."""
    leads = lead_collector.get_all_leads()

    def _check():
        return email_agent.check_replies(leads)

    replied_leads = _run_with_retry(_check, "reply_check")
    for lead in replied_leads:
        lead_collector.update_lead_status(lead["id"], "replied")
        tracker.log_event("reply_received", lead)
        logger.info("Reply processed for %s", lead.get("name"))

    return len(replied_leads)


def run_monthly_report():
    """Generate and email the monthly performance report."""
    now = datetime.now(timezone.utc)
    summary = tracker.get_monthly_summary(now.year, now.month)

    subject = (
        f"[AutoAgent] Monthly Report – {now.strftime('%B %Y')} | "
        f"Revenue: ${summary['revenue']:,.0f} / ${summary['monthly_target']:,.0f} "
        f"({summary['target_pct']}%)"
    )
    body = (
        f"AutoAgent Monthly Performance Report\n"
        f"{'=' * 40}\n"
        f"Period : {now.strftime('%B %Y')}\n"
        f"Emails sent    : {summary['emails_sent']}\n"
        f"Replies        : {summary['replies']}\n"
        f"Conversions    : {summary['conversions']}\n"
        f"Revenue        : ${summary['revenue']:,.2f}\n"
        f"Monthly Target : ${summary['monthly_target']:,.2f}\n"
        f"Target %       : {summary['target_pct']}%\n"
    )

    if summary["target_pct"] < config.REPORT_WARNING_THRESHOLD_PCT:
        body += (
            "\n⚠️  WARNING: Less than 50% of target reached. "
            "Consider increasing lead sources or adjusting pricing.\n"
        )

    email_agent.send_alert(subject, body)
    logger.info("Monthly report sent: %s", subject)
    return summary


# ─── scheduler setup ─────────────────────────────────────────────────────────

def create_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone="UTC")

    # Daily lead collection + email outreach
    scheduler.add_job(
        run_daily_lead_collection,
        CronTrigger(hour=config.LEAD_COLLECT_HOUR, minute=config.LEAD_COLLECT_MINUTE),
        id="daily_lead_collection",
        replace_existing=True,
        max_instances=1,
    )

    # Reply check – every 2 hours
    scheduler.add_job(
        run_reply_check,
        CronTrigger(minute=0, hour="*/2"),
        id="reply_check",
        replace_existing=True,
        max_instances=1,
    )

    # Monthly report on configured day at 07:00 UTC
    scheduler.add_job(
        run_monthly_report,
        CronTrigger(day=config.REPORT_DAY, hour=7, minute=0),
        id="monthly_report",
        replace_existing=True,
        max_instances=1,
    )

    return scheduler


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    sched = create_scheduler()
    sched.start()
    logger.info("Scheduler started. Press Ctrl+C to exit.")
    try:
        import time
        while True:
            time.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        sched.shutdown()
