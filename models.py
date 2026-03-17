"""
Pydantic models for leads and API request/response shapes.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# ── Enums ────────────────────────────────────────────────────────────

class IntentCategory(str, Enum):
    HIGH_INTENT = "HIGH_INTENT"
    PAIN_POINT = "PAIN_POINT"
    GENERAL = "GENERAL"


class LeadStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    POSTED = "POSTED"


# ── Core lead model ─────────────────────────────────────────────────

class Lead(BaseModel):
    id: Optional[int] = None
    reddit_id: str
    subreddit: str
    source_url: str = ""
    author: str = ""
    content: str
    intent_category: IntentCategory = IntentCategory.GENERAL
    relevance_score: float = Field(default=0.0, ge=0, le=10)
    ai_draft: Optional[str] = None
    status: LeadStatus = LeadStatus.PENDING
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


# ── API request models ──────────────────────────────────────────────

class SaveDraftRequest(BaseModel):
    draft: str


class PostRequest(BaseModel):
    final_text: str


# ── AI response shape ───────────────────────────────────────────────

class AIAnalysis(BaseModel):
    intent_category: IntentCategory
    relevance_score: float = Field(ge=0, le=10)
    draft_response: str
