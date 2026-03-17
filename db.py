"""
SQLite database layer — schema init + CRUD helpers for leads.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Optional

from config import settings
from models import Lead, LeadStatus

# ── Schema ───────────────────────────────────────────────────────────

_SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    reddit_id       TEXT UNIQUE NOT NULL,
    subreddit       TEXT NOT NULL,
    source_url      TEXT DEFAULT '',
    author          TEXT DEFAULT '',
    content         TEXT NOT NULL,
    intent_category TEXT DEFAULT 'GENERAL',
    relevance_score REAL DEFAULT 0,
    ai_draft        TEXT,
    status          TEXT DEFAULT 'PENDING',
    created_at      TEXT DEFAULT (datetime('now')),
    updated_at      TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status);
CREATE INDEX IF NOT EXISTS idx_leads_reddit_id ON leads(reddit_id);
"""


# ── Connection helper ────────────────────────────────────────────────

@contextmanager
def get_db():
    """Yield a sqlite3 connection with row_factory set."""
    conn = sqlite3.connect(settings.database_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create tables if they don't exist yet."""
    with get_db() as conn:
        conn.executescript(_SCHEMA)
    print(f"✅  Database ready at {settings.database_path}")


# ── Row → Model helper ──────────────────────────────────────────────

def _row_to_lead(row: sqlite3.Row) -> Lead:
    d = dict(row)
    return Lead(**d)


# ── CRUD ─────────────────────────────────────────────────────────────

def upsert_lead(lead: Lead) -> bool:
    """Insert a lead; skip silently if reddit_id already exists.
    Returns True if a new row was inserted.
    """
    with get_db() as conn:
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO leads
                (reddit_id, subreddit, source_url, author, content,
                 intent_category, relevance_score, ai_draft, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                lead.reddit_id,
                lead.subreddit,
                lead.source_url,
                lead.author,
                lead.content,
                lead.intent_category.value,
                lead.relevance_score,
                lead.ai_draft,
                lead.status.value,
            ),
        )
        return cur.rowcount > 0


def get_leads(status: Optional[str] = None) -> list[Lead]:
    """Fetch leads, optionally filtered by status, ordered by relevance DESC."""
    with get_db() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM leads WHERE status = ? ORDER BY relevance_score DESC, created_at DESC",
                (status,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM leads ORDER BY relevance_score DESC, created_at DESC"
            ).fetchall()
    return [_row_to_lead(r) for r in rows]


def get_lead_by_reddit_id(reddit_id: str) -> Optional[Lead]:
    """Fetch a single lead by its Reddit ID."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM leads WHERE reddit_id = ?", (reddit_id,)
        ).fetchone()
    return _row_to_lead(row) if row else None


def update_lead_status(reddit_id: str, status: LeadStatus) -> bool:
    """Change a lead's status. Returns True if a row was updated."""
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE leads SET status = ?, updated_at = ? WHERE reddit_id = ?",
            (status.value, now, reddit_id),
        )
        return cur.rowcount > 0


def update_lead_draft(reddit_id: str, new_draft: str) -> bool:
    """Save an edited draft. Returns True if a row was updated."""
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE leads SET ai_draft = ?, updated_at = ? WHERE reddit_id = ?",
            (new_draft, now, reddit_id),
        )
        return cur.rowcount > 0


def update_lead_ai_analysis(
    reddit_id: str,
    intent_category: str,
    relevance_score: float,
    ai_draft: str,
) -> bool:
    """Update a lead with AI analysis results."""
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        cur = conn.execute(
            """
            UPDATE leads
            SET intent_category = ?, relevance_score = ?, ai_draft = ?, updated_at = ?
            WHERE reddit_id = ?
            """,
            (intent_category, relevance_score, ai_draft, now, reddit_id),
        )
        return cur.rowcount > 0


def get_leads_without_analysis() -> list[Lead]:
    """Fetch leads that haven't been analyzed by AI yet."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM leads WHERE ai_draft IS NULL ORDER BY created_at ASC"
        ).fetchall()
    return [_row_to_lead(r) for r in rows]


def get_lead_counts() -> dict[str, int]:
    """Return a dict of status → count."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) as cnt FROM leads GROUP BY status"
        ).fetchall()
    return {row["status"]: row["cnt"] for row in rows}
