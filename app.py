"""
app.py — FastAPI server: serves the dashboard and handles lead actions.

Run with:
    uvicorn app:app --reload --port 8000
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from config import settings
from db import (
    get_lead_by_reddit_id,
    get_lead_counts,
    get_leads,
    init_db,
    update_lead_draft,
    update_lead_status,
)
from engine import build_reddit_client, post_reply
from models import LeadStatus

# ── App setup ────────────────────────────────────────────────────────

app = FastAPI(title="Signal-to-Growth", version="0.1.0")

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

# Optional static files directory
static_dir = Path(__file__).parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.on_event("startup")
def startup():
    init_db()


# ── Template helpers ─────────────────────────────────────────────────

def _score_color(score: float) -> str:
    if score >= 7:
        return "green"
    elif score >= 4:
        return "yellow"
    return "red"


def _intent_color(cat: str) -> str:
    return {
        "HIGH_INTENT": "red",
        "PAIN_POINT": "amber",
        "GENERAL": "slate",
    }.get(cat, "slate")


# Register filters for Jinja2
templates.env.filters["score_color"] = _score_color
templates.env.filters["intent_color"] = _intent_color


# ── Routes: Pages ────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request, status: str | None = None):
    """Main dashboard — full page load."""
    leads = get_leads(status=status)
    counts = get_lead_counts()
    total = sum(counts.values())
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "leads": leads,
            "counts": counts,
            "total": total,
            "active_filter": status,
        },
    )


# ── Routes: HTMX Partials ───────────────────────────────────────────

@app.get("/leads", response_class=HTMLResponse)
async def get_leads_partial(request: Request, status: str | None = None):
    """Return just the lead list HTML fragment (for HTMX swaps)."""
    leads = get_leads(status=status)
    counts = get_lead_counts()
    total = sum(counts.values())
    return templates.TemplateResponse(
        "partials/lead_list.html",
        {
            "request": request,
            "leads": leads,
            "counts": counts,
            "total": total,
            "active_filter": status,
        },
    )


# ── Routes: Lead Actions ────────────────────────────────────────────

@app.post("/leads/{reddit_id}/save", response_class=HTMLResponse)
async def save_draft(request: Request, reddit_id: str, draft: str = Form(...)):
    """Save an edited draft without posting."""
    success = update_lead_draft(reddit_id, draft)
    if not success:
        raise HTTPException(status_code=404, detail="Lead not found")

    lead = get_lead_by_reddit_id(reddit_id)
    return templates.TemplateResponse(
        "partials/lead_card.html",
        {"request": request, "lead": lead, "flash": "Draft saved ✓"},
    )


@app.post("/leads/{reddit_id}/reject", response_class=HTMLResponse)
async def reject_lead(request: Request, reddit_id: str):
    """Mark a lead as rejected."""
    success = update_lead_status(reddit_id, LeadStatus.REJECTED)
    if not success:
        raise HTTPException(status_code=404, detail="Lead not found")

    # Return empty string so HTMX removes the card
    return HTMLResponse(content="", status_code=200)


@app.post("/leads/{reddit_id}/post", response_class=HTMLResponse)
async def post_to_reddit(
    request: Request,
    reddit_id: str,
    draft: str = Form(...),
):
    """Post the response to Reddit and update status."""
    lead = get_lead_by_reddit_id(reddit_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    final_text = draft

    # Save the final text first
    update_lead_draft(reddit_id, final_text)

    try:
        settings.require_reddit()
        reddit = build_reddit_client()
        reply_url = post_reply(reddit, reddit_id, final_text)
        update_lead_status(reddit_id, LeadStatus.POSTED)

        lead = get_lead_by_reddit_id(reddit_id)
        return templates.TemplateResponse(
            "partials/lead_card.html",
            {"request": request, "lead": lead, "flash": f"Posted! {reply_url}"},
        )

    except SystemExit:
        # require_reddit() calls sys.exit — catch it in web context
        raise HTTPException(status_code=500, detail="Reddit credentials not configured in .env")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Reddit posting failed: {e}")


@app.post("/leads/{reddit_id}/approve", response_class=HTMLResponse)
async def approve_lead(request: Request, reddit_id: str):
    """Mark a lead as approved (without posting yet)."""
    success = update_lead_status(reddit_id, LeadStatus.APPROVED)
    if not success:
        raise HTTPException(status_code=404, detail="Lead not found")

    lead = get_lead_by_reddit_id(reddit_id)
    return templates.TemplateResponse(
        "partials/lead_card.html",
        {"request": request, "lead": lead, "flash": "Approved ✓"},
    )
