"""Tests for AutoAgent workflow components."""

import csv
import os
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Ensure the repo root is on sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _tmp_data_dir(tmp_path, monkeypatch):
    """Redirect all data I/O to a temporary directory for each test."""
    from app import config
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "LEADS_CSV", tmp_path / "leads.csv")
    monkeypatch.setattr(config, "TRACKER_CSV", tmp_path / "tracker.csv")
    monkeypatch.setattr(config, "GENERATED_SITES_DIR", tmp_path / "generated_sites")
    (tmp_path / "generated_sites").mkdir(exist_ok=True)
    yield


@pytest.fixture
def sample_leads():
    return [
        {
            "id": "abc123",
            "name": "Acme Corp",
            "email": "contact@acme.com",
            "phone": "555-1234",
            "website": "https://acme.com",
            "source_url": "https://yellowpages.com",
            "collected_at": "2024-01-15T08:00:00+00:00",
            "status": "new",
            "notes": "",
        },
        {
            "id": "def456",
            "name": "No Email Co",
            "email": "",
            "phone": "555-5678",
            "website": "",
            "source_url": "https://example.com",
            "collected_at": "2024-01-15T08:01:00+00:00",
            "status": "new",
            "notes": "",
        },
    ]


# ─── lead_collector ───────────────────────────────────────────────────────────

class TestLeadCollector:
    def test_append_and_read_leads(self, sample_leads):
        from app.agents.lead_collector import _append_leads, get_all_leads
        from app import config

        added = _append_leads(config.LEADS_CSV, sample_leads)
        assert added == 2

        loaded = get_all_leads()
        assert len(loaded) == 2
        assert loaded[0]["name"] == "Acme Corp"

    def test_no_duplicates(self, sample_leads):
        from app.agents.lead_collector import _append_leads
        from app import config

        _append_leads(config.LEADS_CSV, sample_leads)
        added_again = _append_leads(config.LEADS_CSV, sample_leads)
        assert added_again == 0  # duplicates should not be added

    def test_update_lead_status(self, sample_leads):
        from app.agents.lead_collector import _append_leads, update_lead_status, get_all_leads
        from app import config

        _append_leads(config.LEADS_CSV, sample_leads)
        ok = update_lead_status("abc123", "contacted", "sent email")
        assert ok is True

        leads = get_all_leads()
        lead = next(l for l in leads if l["id"] == "abc123")
        assert lead["status"] == "contacted"
        assert lead["notes"] == "sent email"

    def test_update_nonexistent_lead(self):
        from app.agents.lead_collector import update_lead_status
        assert update_lead_status("nonexistent", "contacted") is False

    def test_scrape_generic_extracts_mailto(self):
        """_scrape_generic should find mailto: links."""
        from app.agents.lead_collector import _scrape_generic

        html = """<html><body>
        <a href="mailto:test@example.com">test@example.com</a>
        </body></html>"""

        with patch("requests.get") as mock_get:
            mock_resp = MagicMock()
            mock_resp.text = html
            mock_resp.raise_for_status = MagicMock()
            mock_get.return_value = mock_resp

            leads = _scrape_generic("https://example.com")

        assert len(leads) == 1
        assert leads[0]["email"] == "test@example.com"

    def test_scrape_generic_handles_request_error(self):
        """_scrape_generic should return [] on network error (no exception raised)."""
        import requests as req_lib
        from app.agents.lead_collector import _scrape_generic

        with patch("requests.get", side_effect=req_lib.ConnectionError("down")):
            leads = _scrape_generic("https://broken.example")

        assert leads == []


# ─── site_generator ───────────────────────────────────────────────────────────

class TestSiteGenerator:
    def test_generate_site_creates_html(self, sample_leads, tmp_path, monkeypatch):
        from app.agents import site_generator
        from app import config

        monkeypatch.setattr(config, "GENERATED_SITES_DIR", tmp_path / "sites")
        (tmp_path / "sites").mkdir()

        site_dir = site_generator.generate_site(sample_leads[0])
        index = site_dir / "index.html"
        assert index.exists()
        content = index.read_text(encoding="utf-8")
        assert "Acme Corp" in content

    def test_generate_sites_for_new_leads_skips_no_email(self, sample_leads, tmp_path, monkeypatch):
        """Lead with no email should not get a site generated."""
        from app.agents import site_generator
        from app import config

        monkeypatch.setattr(config, "GENERATED_SITES_DIR", tmp_path / "sites")
        (tmp_path / "sites").mkdir()

        count = site_generator.generate_sites_for_new_leads(sample_leads)
        # Only lead[0] has email, lead[1] does not
        assert count == 1


# ─── tracker ──────────────────────────────────────────────────────────────────

class TestTracker:
    def test_log_and_read_events(self, sample_leads):
        from app.agents.tracker import log_event, get_all_events

        log_event("email_sent", sample_leads[0])
        log_event("converted", sample_leads[0], amount=500.0)

        events = get_all_events()
        assert len(events) == 2
        assert events[0]["event"] == "email_sent"
        assert events[1]["event"] == "converted"

    def test_monthly_summary(self, sample_leads, monkeypatch):
        from app.agents.tracker import log_event, get_monthly_summary
        from app import config

        monkeypatch.setattr(config, "MONTHLY_TARGET", 1000.0)

        log_event("email_sent", sample_leads[0])
        log_event("reply_received", sample_leads[0])
        log_event("converted", sample_leads[0], amount=500.0)

        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        summary = get_monthly_summary(now.year, now.month)

        assert summary["emails_sent"] == 1
        assert summary["replies"] == 1
        assert summary["conversions"] == 1
        assert summary["revenue"] == 500.0
        assert summary["target_pct"] == 50.0

    def test_empty_tracker(self):
        from app.agents.tracker import get_monthly_summary
        summary = get_monthly_summary(2020, 1)
        assert summary["revenue"] == 0
        assert summary["emails_sent"] == 0


# ─── email_agent ──────────────────────────────────────────────────────────────

class TestEmailAgent:
    def test_send_outreach_skips_if_no_smtp(self, sample_leads, monkeypatch):
        from app.agents import email_agent
        from app import config

        monkeypatch.setattr(config, "SMTP_USER", "")
        monkeypatch.setattr(config, "SMTP_PASSWORD", "")

        sent = email_agent.send_outreach_emails(sample_leads)
        assert sent == 0

    def test_send_outreach_skips_leads_without_email(self, monkeypatch):
        from app.agents import email_agent
        from app import config

        monkeypatch.setattr(config, "SMTP_USER", "test@example.com")
        monkeypatch.setattr(config, "SMTP_PASSWORD", "pass")

        leads_no_email = [
            {"id": "x1", "name": "NoEmail", "email": "", "status": "new", "website": ""},
        ]

        with patch("app.agents.email_agent._smtp_connection") as mock_smtp:
            mock_server = MagicMock()
            mock_smtp.return_value = mock_server
            sent = email_agent.send_outreach_emails(leads_no_email)

        assert sent == 0

    def test_send_outreach_only_new_leads(self, sample_leads, monkeypatch):
        from app.agents import email_agent
        from app import config

        monkeypatch.setattr(config, "SMTP_USER", "test@example.com")
        monkeypatch.setattr(config, "SMTP_PASSWORD", "pass")
        monkeypatch.setattr(config, "FROM_EMAIL", "test@example.com")
        monkeypatch.setattr(config, "FROM_NAME", "Test")
        monkeypatch.setattr(config, "BUSINESS_NAME", "TestCo")
        monkeypatch.setattr(config, "BUSINESS_URL", "https://test.co")

        # Mark first lead as already contacted
        contacted_leads = [dict(sample_leads[0], status="contacted"), sample_leads[1]]

        with patch("app.agents.email_agent._smtp_connection") as mock_smtp:
            mock_server = MagicMock()
            mock_smtp.return_value = mock_server
            sent = email_agent.send_outreach_emails(contacted_leads)

        # Only new leads with email qualify; contacted_leads[0] is "contacted",
        # contacted_leads[1] has no email → 0 sent
        assert sent == 0


# ─── orchestrator ─────────────────────────────────────────────────────────────

class TestOrchestrator:
    def test_run_with_retry_succeeds(self):
        from app.orchestrator import _run_with_retry

        call_count = {"n": 0}

        def flaky():
            call_count["n"] += 1
            if call_count["n"] < 2:
                raise RuntimeError("transient")
            return "ok"

        result = _run_with_retry(flaky, "flaky_step", retries=3)
        assert result == "ok"
        assert call_count["n"] == 2

    def test_run_with_retry_exhausts_and_alerts(self, monkeypatch):
        from app.orchestrator import _run_with_retry
        from app.agents import email_agent

        alerts = []
        monkeypatch.setattr(email_agent, "send_alert", lambda s, b: alerts.append(s))

        def always_fail():
            raise RuntimeError("always fails")

        with pytest.raises(RuntimeError):
            _run_with_retry(always_fail, "bad_step", retries=2)

        assert len(alerts) == 1
        assert "bad_step" in alerts[0]

    def test_scheduler_has_expected_jobs(self):
        from app.orchestrator import create_scheduler

        scheduler = create_scheduler()
        job_ids = {job.id for job in scheduler.get_jobs()}
        assert "daily_lead_collection" in job_ids
        assert "reply_check" in job_ids
        assert "monthly_report" in job_ids
        # Scheduler is only started inside the FastAPI lifespan, not here.
        # Just verify jobs are registered without starting the background thread.
