"""
Centralized configuration — loads .env and exposes validated settings.
"""

from __future__ import annotations

import sys
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Reddit
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_username: str = ""
    reddit_password: str = ""
    reddit_user_agent: str = ""

    # OpenAI
    openai_api_key: str = ""
    openai_model: str = "gpt-4o"

    # Database
    database_path: str = "leads.db"

    # Scanning
    target_subreddits: str = "backcountry,skiing,hiking"
    keywords: str = "offline weather,no cell service,TextMeWeather,best weather app,Dillon snow report"

    # App
    app_host: str = "127.0.0.1"
    app_port: int = 8000

    # ── Derived helpers ──────────────────────────────────────────────

    @property
    def subreddit_list(self) -> list[str]:
        return [s.strip() for s in self.target_subreddits.split(",") if s.strip()]

    @property
    def keyword_list(self) -> list[str]:
        return [k.strip() for k in self.keywords.split(",") if k.strip()]

    @property
    def user_agent(self) -> str:
        if self.reddit_user_agent:
            return self.reddit_user_agent
        return f"signal-to-growth/0.1 by {self.reddit_username}"

    # ── Validation helpers ───────────────────────────────────────────

    def require_reddit(self) -> None:
        """Abort with a clear message if Reddit creds are missing."""
        missing = []
        if not self.reddit_client_id:
            missing.append("REDDIT_CLIENT_ID")
        if not self.reddit_client_secret:
            missing.append("REDDIT_CLIENT_SECRET")
        if not self.reddit_username:
            missing.append("REDDIT_USERNAME")
        if not self.reddit_password:
            missing.append("REDDIT_PASSWORD")
        if missing:
            print(f"\n❌  Missing Reddit credentials in .env: {', '.join(missing)}")
            print("   See .env.example for the required keys.\n")
            sys.exit(1)

    def require_openai(self) -> None:
        """Abort with a clear message if OpenAI key is missing."""
        if not self.openai_api_key:
            print("\n❌  Missing OPENAI_API_KEY in .env")
            print("   Get one at https://platform.openai.com/api-keys\n")
            sys.exit(1)


# Singleton — import this everywhere
settings = Settings()
