# Build Plan: GTM Intelligence Platform ("Signal-to-Growth")

**Created:** 2026-03-17
**Approach:** Incremental — ship a working MVP first, then layer on sophistication.

---

## 0. Reconciling PRD vs TRD

The PRD describes the full product vision (FastAPI, HTMX, PostgreSQL, background polling, Celery). The TRD describes a pragmatic local-first MVP (SQLite, manual script, minimal server). This plan **starts with the TRD scope** and graduates toward the PRD in later phases.

| Decision Point | Phase 1 (MVP) | Phase 2+ (Growth) |
|---|---|---|
| Database | SQLite (`leads.db`) | PostgreSQL (if needed) |
| Backend | FastAPI (minimal, serves UI + API) | FastAPI (async, background tasks) |
| Frontend | HTMX + Tailwind CDN | Same, refined |
| Reddit polling | Manual script (`engine.py`) | Background task on interval |
| AI model | OpenAI GPT-4o | Same |

**Key call:** We use FastAPI from day one (not Flask) since the PRD specifies it and it costs us nothing extra. We use HTMX from day one for the same reason. SQLite stays until there's a concrete reason to migrate.

---

## Phase 1 — Foundation & MVP (Core Build)

### Step 1: Project Scaffolding & Environment

**Goal:** Runnable project structure with dependency management.

- Initialize the project directory structure:
  ```
  tmw_ai_social_marketer/
  ├── Requirements/          # Already exists
  ├── engine.py              # Reddit scraper + AI scorer/drafter
  ├── app.py                 # FastAPI server (serves UI + handles API)
  ├── db.py                  # Database init, connection helper, queries
  ├── models.py              # Pydantic models / data structures
  ├── config.py              # Loads .env, exposes settings
  ├── templates/
  │   └── index.html         # HTMX + Tailwind UI
  ├── static/                # (optional) any local CSS/JS overrides
  ├── leads.db               # SQLite database (git-ignored)
  ├── .env                   # Credentials (git-ignored)
  ├── .env.example           # Template for required env vars
  ├── .gitignore
  ├── pyproject.toml         # Project metadata + dependencies
  └── README.md
  ```
- Create `pyproject.toml` with dependencies:
  - `fastapi`, `uvicorn[standard]` — web server
  - `jinja2` — template rendering for HTMX partials
  - `praw` — Reddit API
  - `openai` — LLM calls
  - `python-dotenv` — env loading
  - `aiosqlite` (or just `sqlite3` stdlib) — database
- Create `.env.example` with all required keys (no values).
- Create `.gitignore` (ignore `.env`, `leads.db`, `__pycache__/`, `.venv/`).

**Deliverable:** `uv run uvicorn app:app` starts without error; empty page loads at `localhost:8000`.

---

### Step 2: Database Layer (`db.py`)

**Goal:** SQLite schema + helper functions for all CRUD operations.

- **Schema — `leads` table:**
  ```sql
  CREATE TABLE IF NOT EXISTS leads (
      id              INTEGER PRIMARY KEY AUTOINCREMENT,
      reddit_id       TEXT UNIQUE NOT NULL,
      subreddit       TEXT NOT NULL,
      source_url      TEXT,
      author          TEXT,
      content         TEXT NOT NULL,
      intent_category TEXT DEFAULT 'GENERAL',   -- HIGH_INTENT | PAIN_POINT | GENERAL
      relevance_score REAL DEFAULT 0,            -- 0–10
      ai_draft        TEXT,
      status          TEXT DEFAULT 'PENDING',    -- PENDING | APPROVED | REJECTED | POSTED
      created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
      updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
  );
  ```
- Implement functions:
  - `init_db()` — creates table if not exists.
  - `upsert_lead(lead)` — insert or ignore (dedup by `reddit_id`).
  - `get_leads(status=None)` — fetch leads, optionally filtered, ordered by `relevance_score DESC`.
  - `update_lead_status(reddit_id, status)` — change status.
  - `update_lead_draft(reddit_id, new_draft)` — save edited draft.
- Call `init_db()` on app startup.

**Deliverable:** Unit-testable DB layer; `leads.db` auto-created on first run.

---

### Step 3: Configuration (`config.py`)

**Goal:** Centralized, validated settings.

- Use `pydantic-settings` (or plain `python-dotenv`) to load:
  - `REDDIT_CLIENT_ID`
  - `REDDIT_CLIENT_SECRET`
  - `REDDIT_USERNAME`
  - `REDDIT_PASSWORD`
  - `REDDIT_USER_AGENT` (default: `"signal-to-growth/0.1 by {REDDIT_USERNAME}"`)
  - `OPENAI_API_KEY`
  - `OPENAI_MODEL` (default: `"gpt-4o"`)
  - `DATABASE_PATH` (default: `"leads.db"`)
  - `TARGET_SUBREDDITS` (comma-separated, default: `"backcountry,skiing,hiking"`)
  - `KEYWORDS` (comma-separated, default: `"offline weather,no cell service,TextMeWeather,best weather app"`)
- Fail fast with clear error messages if required credentials are missing.

**Deliverable:** `from config import settings` works everywhere.

---

### Step 4: Reddit Discovery Engine (`engine.py` — Part 1)

**Goal:** Scan subreddits, find keyword matches, store raw leads.

- Initialize a PRAW `Reddit` instance from config.
- For each subreddit in `TARGET_SUBREDDITS`:
  - Fetch recent posts (`.new(limit=50)` or `.search(query=keyword)`).
  - Fetch recent comments via subreddit comment stream or search.
  - For each post/comment matching any keyword:
    - Skip if `reddit_id` already exists in DB (dedup).
    - Store as a new lead with status `PENDING`, empty `ai_draft`.
- Add CLI feedback: print count of new leads found per subreddit.
- Handle PRAW rate limits gracefully (sleep/retry).

**Deliverable:** `python engine.py` populates `leads.db` with real Reddit data.

---

### Step 5: AI Scoring & Drafting (`engine.py` — Part 2)

**Goal:** Classify intent, score relevance, generate draft responses.

- After discovery, iterate over all leads where `ai_draft IS NULL`:
  - Send the lead's `content` to OpenAI with a structured prompt that returns JSON:
    ```json
    {
      "intent_category": "HIGH_INTENT | PAIN_POINT | GENERAL",
      "relevance_score": 8.5,
      "draft_response": "Hey, I actually built something..."
    }
    ```
  - The system prompt should encode:
    - TextMe brand voice (helpful, technical, non-spammy).
    - Product context (SMS-based weather/avalanche forecasts, works offline).
    - Instruction to reference specifics from the user's post.
    - Instruction to never sound like an ad.
  - Update the lead record with the AI output.
- Handle OpenAI rate limits (exponential backoff).
- Skip leads scored below a configurable threshold (e.g., < 4) — mark as `REJECTED` automatically.

**Deliverable:** `python engine.py` now fills in `intent_category`, `relevance_score`, and `ai_draft` for all new leads.

---

### Step 6: FastAPI Server (`app.py`)

**Goal:** Serve the UI and expose API endpoints for the dashboard.

- **Startup:** Call `init_db()`.
- **Routes:**

  | Method | Path | Purpose | Returns |
  |--------|------|---------|---------|
  | GET | `/` | Serve main dashboard | Full `index.html` |
  | GET | `/leads` | Fetch leads list (HTMX partial) | HTML fragment of lead cards |
  | GET | `/leads?status=PENDING` | Filtered leads | HTML fragment |
  | POST | `/leads/{reddit_id}/approve` | Post to Reddit + set POSTED | HTMX swap (updated card) |
  | POST | `/leads/{reddit_id}/reject` | Set status → REJECTED | HTMX swap (remove card) |
  | POST | `/leads/{reddit_id}/save` | Save edited draft text | HTMX swap (confirmation) |
  | POST | `/leads/{reddit_id}/post` | Submit to Reddit via PRAW | HTMX swap (status badge) |

- Use Jinja2 templates with HTMX partials (one base template, one partial for lead cards).
- The `/leads/{reddit_id}/post` endpoint:
  - Reads `final_text` from form body.
  - Uses PRAW to `submission.reply()` or `comment.reply()`.
  - Updates lead status to `POSTED`.
  - Returns updated card HTML.

**Deliverable:** All endpoints functional; Swagger docs at `/docs`.

---

### Step 7: Dashboard UI (`templates/index.html`)

**Goal:** Clean, functional internal tool UI.

- **Layout (Tailwind CSS via CDN):**
  - Header: "Signal-to-Growth — GTM Intelligence"
  - Filter tabs/buttons: All | Pending | Approved | Rejected | Posted
  - Lead count badge per status
- **Lead Card Component:**
  - Subreddit badge + relevance score (color-coded: green ≥ 7, yellow ≥ 4, red < 4)
  - Intent category pill (HIGH_INTENT = red, PAIN_POINT = orange, GENERAL = gray)
  - Original post content (collapsed, expandable)
  - Link to original Reddit thread
  - Editable `<textarea>` with AI draft
  - Action buttons:
    - **"Save Draft"** → `hx-post="/leads/{id}/save"` (sends textarea content)
    - **"Approve & Post"** → `hx-post="/leads/{id}/post"` (sends textarea content, posts to Reddit)
    - **"Reject"** → `hx-post="/leads/{id}/reject"` (removes card with swap animation)
- **HTMX Behavior:**
  - `hx-get="/leads?status=PENDING"` on filter click → swaps lead list
  - `hx-target="#lead-list"` for list refreshes
  - `hx-target="closest .lead-card"` for individual card updates
  - `hx-swap="outerHTML"` for card replacements
  - `hx-confirm` on "Approve & Post" for safety

**Deliverable:** Fully interactive dashboard at `localhost:8000`.

---

## Phase 2 — Hardening & Automation

### Step 8: Error Handling & Edge Cases
- Graceful handling of: expired Reddit tokens, deleted posts, OpenAI timeouts.
- Flash messages / toast notifications in UI for success/failure feedback.
- Logging to file (`app.log`) with rotation.

### Step 9: Background Polling (Optional)
- Add a FastAPI background task or `apscheduler` job that runs `engine.py` logic every 15–30 minutes.
- Add a "Last Scanned" timestamp in the UI header.
- Add a manual "Scan Now" button in the dashboard.

### Step 10: Basic Auth / Security
- Add middleware or dependency for HTTP Basic Auth (username/password from `.env`).
- Ensure the tool is only accessible locally or behind auth.

---

## Phase 3 — Analytics & Refinement

### Step 11: Metrics & Tracking
- Add UTM parameters to links in AI drafts (e.g., `?utm_source=reddit&utm_campaign=signal`).
- Track: leads found per week, approval rate, post-to-click ratio.
- Simple stats section at top of dashboard.

### Step 12: Database Migration Path
- If lead volume justifies it, migrate from SQLite → PostgreSQL.
- Use `alembic` for schema migrations.

### Step 13: Prompt Tuning & A/B
- Store prompt templates in a `prompts/` directory.
- Log which prompt version generated each draft.
- Compare engagement rates across prompt versions.

---

## Build Order Summary

| Order | What | Est. Effort | Dependency |
|-------|------|-------------|------------|
| 1 | Project scaffolding + env | 30 min | None |
| 2 | Database layer | 45 min | Step 1 |
| 3 | Config module | 20 min | Step 1 |
| 4 | Reddit discovery | 1.5 hr | Steps 2, 3 |
| 5 | AI scoring + drafting | 1.5 hr | Steps 2, 3, 4 |
| 6 | FastAPI server + API | 1.5 hr | Steps 2, 3 |
| 7 | Dashboard UI | 2 hr | Step 6 |
| 8 | Error handling | 1 hr | Steps 4–7 |
| 9 | Background polling | 1 hr | Steps 4, 6 |
| 10 | Auth | 30 min | Step 6 |

**Total Phase 1 estimate: ~8 hours of implementation.**
Phases 2 and 3 are incremental and can be prioritized based on usage.

---

## Key Technical Decisions

1. **FastAPI over Flask** — PRD specifies it; async support is free; auto-docs are useful.
2. **HTMX over vanilla JS** — PRD specifies it; eliminates need for a JS build step; server-rendered partials keep logic in Python.
3. **SQLite first** — TRD is right that this is sufficient for a single-user local tool. Migration path to Postgres is straightforward if needed.
4. **`engine.py` as standalone script** — Can be run manually (TRD approach) AND imported as a module for background tasks (PRD approach). No code duplication.
5. **Structured JSON output from OpenAI** — Use `response_format={"type": "json_object"}` for reliable parsing of intent + score + draft in a single call.
6. **PRAW for both read and write** — One Reddit client library handles discovery and posting.

---

## Next Step

Confirm this plan looks right, then I'll start building from Step 1.
