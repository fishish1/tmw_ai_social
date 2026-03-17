"""
engine.py — Reddit discovery + OpenAI scoring/drafting pipeline.

Usage:
    python engine.py            # Discover new leads AND run AI analysis
    python engine.py --scan     # Only discover (skip AI)
    python engine.py --analyze  # Only run AI on un-analyzed leads
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from typing import Optional

import praw
from openai import OpenAI

from config import settings
from db import (
    get_leads_without_analysis,
    init_db,
    update_lead_ai_analysis,
    update_lead_status,
    upsert_lead,
)
from models import Lead, LeadStatus

# ── Constants ────────────────────────────────────────────────────────

AUTO_REJECT_THRESHOLD = 3.0  # Leads scored below this are auto-rejected

SYSTEM_PROMPT = """\
You are drafting Reddit replies on behalf of Brian, the founder of TextMe LLC. \
TextMe LLC makes TextMeWeather and TextMeAvy — SMS-based weather and avalanche \
forecasts that work without cell data or internet. Users text a number and get \
a forecast back via SMS, which is perfect for backcountry areas with no signal.

Your job:
1. Classify the Reddit post's intent toward weather/outdoor-safety tools.
2. Score the relevance from 0 to 10 (10 = perfect fit for TextMe).
3. Draft a helpful, transparent Reddit reply following the rules below.

Compliance rules (non-negotiable):
- ALWAYS include a clear founder disclosure when mentioning TextMe products. \
  Use natural language like "Full disclosure — I'm the founder of TextMeWeather, \
  so I'm biased, but..." or "I built a tool for exactly this situation — \
  worth mentioning I'm the maker so take it with that context."
- NEVER mention TextMe without this disclosure. Reddit bans accounts for \
  undisclosed self-promotion.
- If the relevance score is below 5, do NOT mention TextMe at all — just \
  write a genuinely helpful reply as an experienced backcountry enthusiast.

Brand voice rules:
- Be genuinely helpful first. Lead with real information or empathy.
- Sound like an experienced backcountry enthusiast who happens to have \
  built a relevant tool — not a marketer.
- Reference specific details from the user's post.
- Keep it concise (2-5 sentences). Never rambling or promotional.
- No exclamation points. No "Great question!" No hype language.

Respond with ONLY valid JSON in this exact format:
{
  "intent_category": "HIGH_INTENT" | "PAIN_POINT" | "GENERAL",
  "relevance_score": <float 0-10>,
  "draft_response": "<your drafted reply>"
}
"""


# ── Reddit Discovery ─────────────────────────────────────────────────

def build_reddit_client() -> praw.Reddit:
    """Create and return an authenticated PRAW Reddit instance."""
    return praw.Reddit(
        client_id=settings.reddit_client_id,
        client_secret=settings.reddit_client_secret,
        username=settings.reddit_username,
        password=settings.reddit_password,
        user_agent=settings.user_agent,
    )


def _matches_keywords(text: str, keywords: list[str]) -> bool:
    """Check if any keyword appears in the text (case-insensitive)."""
    text_lower = text.lower()
    return any(kw.lower() in text_lower for kw in keywords)


def discover_leads(reddit: praw.Reddit) -> int:
    """
    Scan target subreddits for posts/comments matching keywords.
    Returns count of new leads inserted.
    """
    keywords = settings.keyword_list
    new_count = 0

    for sub_name in settings.subreddit_list:
        print(f"  🔍  Scanning r/{sub_name} …")
        try:
            subreddit = reddit.subreddit(sub_name)

            # --- Search posts by keyword ---
            for keyword in keywords:
                try:
                    for submission in subreddit.search(keyword, sort="new", limit=25):
                        full_text = f"{submission.title} {submission.selftext}"
                        if not _matches_keywords(full_text, keywords):
                            continue

                        lead = Lead(
                            reddit_id=f"t3_{submission.id}",
                            subreddit=sub_name,
                            source_url=f"https://reddit.com{submission.permalink}",
                            author=str(submission.author) if submission.author else "[deleted]",
                            content=f"[{submission.title}]\n\n{submission.selftext}"[:2000],
                        )
                        if upsert_lead(lead):
                            new_count += 1

                except Exception as e:
                    print(f"    ⚠  Search error in r/{sub_name} for '{keyword}': {e}")

            # --- Scan recent comments ---
            try:
                for comment in subreddit.comments(limit=100):
                    if not comment.body or not _matches_keywords(comment.body, keywords):
                        continue

                    lead = Lead(
                        reddit_id=f"t1_{comment.id}",
                        subreddit=sub_name,
                        source_url=f"https://reddit.com{comment.permalink}",
                        author=str(comment.author) if comment.author else "[deleted]",
                        content=comment.body[:2000],
                    )
                    if upsert_lead(lead):
                        new_count += 1

            except Exception as e:
                print(f"    ⚠  Comment scan error in r/{sub_name}: {e}")

        except Exception as e:
            print(f"    ❌  Failed to access r/{sub_name}: {e}")

    return new_count


# ── AI Analysis ──────────────────────────────────────────────────────

def analyze_leads(client: OpenAI) -> int:
    """
    Run AI analysis on all leads that don't have a draft yet.
    Returns count of leads analyzed.
    """
    leads = get_leads_without_analysis()
    if not leads:
        print("  ✅  No leads to analyze.")
        return 0

    analyzed = 0
    for i, lead in enumerate(leads, 1):
        print(f"  🤖  Analyzing lead {i}/{len(leads)}: {lead.reddit_id} …")
        try:
            result = _call_openai(client, lead.content)
            if result:
                update_lead_ai_analysis(
                    reddit_id=lead.reddit_id,
                    intent_category=result["intent_category"],
                    relevance_score=result["relevance_score"],
                    ai_draft=result["draft_response"],
                )
                # Auto-reject low-relevance leads
                if result["relevance_score"] < AUTO_REJECT_THRESHOLD:
                    update_lead_status(lead.reddit_id, LeadStatus.REJECTED)
                    print(f"    ↳ Score {result['relevance_score']:.1f} — auto-rejected")
                else:
                    print(f"    ↳ Score {result['relevance_score']:.1f} — {result['intent_category']}")
                analyzed += 1
            else:
                print(f"    ⚠  No valid response for {lead.reddit_id}")

            # Respect rate limits
            time.sleep(0.5)

        except Exception as e:
            print(f"    ❌  Error analyzing {lead.reddit_id}: {e}")
            time.sleep(2)  # back off on errors

    return analyzed


def _call_openai(client: OpenAI, content: str) -> Optional[dict]:
    """Call OpenAI to classify and draft a response. Returns parsed dict or None."""
    try:
        response = client.chat.completions.create(
            model=settings.openai_model,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Analyze this Reddit post and draft a response:\n\n{content}"},
            ],
            temperature=0.7,
            max_tokens=500,
        )

        raw = response.choices[0].message.content
        if not raw:
            return None

        data = json.loads(raw)

        # Validate required fields
        if not all(k in data for k in ("intent_category", "relevance_score", "draft_response")):
            print(f"    ⚠  Missing fields in AI response: {list(data.keys())}")
            return None

        # Normalize intent_category
        cat = data["intent_category"].upper().replace(" ", "_")
        if cat not in ("HIGH_INTENT", "PAIN_POINT", "GENERAL"):
            cat = "GENERAL"
        data["intent_category"] = cat

        # Clamp score
        data["relevance_score"] = max(0, min(10, float(data["relevance_score"])))

        return data

    except json.JSONDecodeError as e:
        print(f"    ⚠  Failed to parse AI JSON: {e}")
        return None
    except Exception as e:
        print(f"    ⚠  OpenAI API error: {e}")
        return None


# ── Post to Reddit ───────────────────────────────────────────────────

def post_reply(reddit: praw.Reddit, reddit_id: str, text: str) -> str:
    """
    Post a reply to a Reddit submission or comment.
    Returns the URL of the new comment.
    """
    prefix, thing_id = reddit_id.split("_", 1)

    if prefix == "t3":
        # It's a submission
        submission = reddit.submission(id=thing_id)
        comment = submission.reply(text)
    elif prefix == "t1":
        # It's a comment
        parent_comment = reddit.comment(id=thing_id)
        comment = parent_comment.reply(text)
    else:
        raise ValueError(f"Unknown Reddit ID prefix: {prefix}")

    return f"https://reddit.com{comment.permalink}"


# ── CLI Entry Point ──────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Signal-to-Growth: Reddit lead discovery engine")
    parser.add_argument("--scan", action="store_true", help="Only scan Reddit (skip AI analysis)")
    parser.add_argument("--analyze", action="store_true", help="Only run AI on un-analyzed leads")
    args = parser.parse_args()

    # Default: do both
    do_scan = not args.analyze  # scan unless --analyze only
    do_analyze = not args.scan  # analyze unless --scan only

    print("\n🚀  Signal-to-Growth Engine\n")
    init_db()

    if do_scan:
        settings.require_reddit()
        print("\n📡  Phase 1: Reddit Discovery")
        reddit = build_reddit_client()
        new = discover_leads(reddit)
        print(f"\n  → {new} new leads found.\n")

    if do_analyze:
        settings.require_openai()
        print("🧠  Phase 2: AI Analysis")
        client = OpenAI(api_key=settings.openai_api_key)
        analyzed = analyze_leads(client)
        print(f"\n  → {analyzed} leads analyzed.\n")

    print("✅  Done.\n")


if __name__ == "__main__":
    main()
