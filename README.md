# Signal-to-Growth — GTM Intelligence Platform

Automated Reddit lead discovery and engagement tool for TextMe LLC.

## Quick Start

```bash
# 1. Clone and enter the project
cd tmw_ai_social_marketer

# 2. Create your .env from the template
cp .env.example .env
# Then edit .env with your actual credentials

# 3. Install dependencies
pip install -e .

# 4. Scan Reddit for leads
python engine.py

# 5. Start the dashboard
uvicorn app:app --reload --port 8000
# Open http://localhost:8000
```

## Credentials Needed

| Key | Source |
|-----|--------|
| `REDDIT_CLIENT_ID` | https://www.reddit.com/prefs/apps (create a "script" app) |
| `REDDIT_CLIENT_SECRET` | Same page |
| `REDDIT_USERNAME` | Your Reddit account |
| `REDDIT_PASSWORD` | Your Reddit password |
| `OPENAI_API_KEY` | https://platform.openai.com/api-keys |

## Project Structure

```
engine.py        # Scan Reddit → score with AI → save to DB
app.py           # FastAPI server (serves dashboard + API)
db.py            # SQLite database layer
config.py        # Environment config loader
models.py        # Pydantic data models
templates/
  index.html     # HTMX + Tailwind dashboard
leads.db         # SQLite database (auto-created)
```
