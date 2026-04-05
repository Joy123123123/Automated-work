"""FastAPI Dashboard & API
==========================
Provides a mobile-friendly web dashboard + REST API endpoints so the user
can monitor and manage the workflow from any phone browser.

Start with:
    uvicorn app.main:app --host 0.0.0.0 --port 8000
"""

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import config
from app.agents import lead_collector, tracker
from app.orchestrator import (
    create_scheduler,
    run_daily_lead_collection,
    run_monthly_report,
    run_reply_check,
)

logger = logging.getLogger(__name__)

_scheduler = None

_templates_dir = str(config._root / "app" / "templates")


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _scheduler
    _scheduler = create_scheduler()
    _scheduler.start()
    logger.info("Background scheduler started.")
    yield
    if _scheduler:
        _scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped.")


app = FastAPI(
    title="AutoAgent Dashboard",
    description="Automated lead-to-client workflow API & dashboard",
    version="1.0.0",
    lifespan=lifespan,
)

# Static files (CSS/JS)
_static_dir = config._root / "app" / "static"
app.mount("/static", StaticFiles(directory=str(_static_dir)), name="static")

templates = Jinja2Templates(directory=_templates_dir)


# ─── Dashboard UI ─────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse, tags=["Dashboard"])
async def dashboard(request: Request):
    now = datetime.now(timezone.utc)
    summary = tracker.get_monthly_summary(now.year, now.month)
    leads = lead_collector.get_all_leads()
    recent_leads = sorted(
        leads, key=lambda l: l.get("collected_at", ""), reverse=True
    )[:10]
    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "summary": summary,
            "recent_leads": recent_leads,
            "total_leads": len(leads),
            "now": now.strftime("%Y-%m-%d %H:%M UTC"),
            "business_name": config.BUSINESS_NAME,
        },
    )


# ─── API Endpoints ─────────────────────────────────────────────────────────────

@app.get("/api/status", tags=["API"])
async def api_status():
    now = datetime.now(timezone.utc)
    summary = tracker.get_monthly_summary(now.year, now.month)
    leads = lead_collector.get_all_leads()
    status_counts: dict[str, int] = {}
    for lead in leads:
        s = lead.get("status", "unknown")
        status_counts[s] = status_counts.get(s, 0) + 1
    return {
        "ok": True,
        "timestamp": now.isoformat(),
        "summary": summary,
        "lead_counts": status_counts,
        "total_leads": len(leads),
    }


@app.get("/api/leads", tags=["API"])
async def api_leads(status: str | None = None, limit: int = 50):
    leads = lead_collector.get_all_leads()
    if status:
        leads = [l for l in leads if l.get("status") == status]
    leads = sorted(leads, key=lambda l: l.get("collected_at", ""), reverse=True)
    return {"leads": leads[:limit], "total": len(leads)}


@app.patch("/api/leads/{lead_id}", tags=["API"])
async def api_update_lead(lead_id: str, body: dict):
    status = body.get("status")
    notes = body.get("notes", "")
    if not status:
        raise HTTPException(status_code=400, detail="'status' field required")
    ok = lead_collector.update_lead_status(lead_id, status, notes)
    if not ok:
        raise HTTPException(status_code=404, detail="Lead not found")
    if status == "converted":
        leads = lead_collector.get_all_leads()
        lead = next((l for l in leads if l["id"] == lead_id), None)
        if lead:
            amount = float(body.get("amount", 0))
            tracker.log_event("converted", lead, amount=amount, notes=notes)
    return {"ok": True, "lead_id": lead_id, "new_status": status}


@app.get("/api/tracker", tags=["API"])
async def api_tracker(limit: int = 100):
    events = tracker.get_all_events()
    events = sorted(events, key=lambda e: e.get("timestamp", ""), reverse=True)
    return {"events": events[:limit], "total": len(events)}


@app.get("/api/report", tags=["API"])
async def api_report(year: int | None = None, month: int | None = None):
    now = datetime.now(timezone.utc)
    return tracker.get_monthly_summary(year or now.year, month or now.month)


# ─── Manual trigger endpoints ─────────────────────────────────────────────────

@app.post("/api/trigger/collect", tags=["Triggers"])
async def trigger_collect():
    """Manually trigger the daily lead collection workflow."""
    try:
        result = run_daily_lead_collection()
        return {"ok": True, "result": result}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/trigger/replies", tags=["Triggers"])
async def trigger_replies():
    """Manually check for email replies."""
    try:
        count = run_reply_check()
        return {"ok": True, "replies_found": count}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/trigger/report", tags=["Triggers"])
async def trigger_report():
    """Manually generate and email the monthly report."""
    try:
        summary = run_monthly_report()
        return {"ok": True, "summary": summary}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
