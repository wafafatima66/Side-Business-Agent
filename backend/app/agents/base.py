"""Helpers every agent uses."""
import json
import re
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

from ..config import settings


def load_skill(name: str) -> str:
    """Read a Claude skill's instructions so the agent can follow them as its system prompt."""
    return (Path(settings.skills_dir) / name / "SKILL.md").read_text(encoding="utf-8")


def fetch_site_text(url: str, limit: int = 6000) -> str:
    """Title, meta description and visible text of a page, trimmed to `limit` characters."""
    resp = httpx.get(url, timeout=20, follow_redirects=True, headers={"User-Agent": "SideBusinessAgent/0.1"})
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.decompose()
    title = soup.title.get_text(strip=True) if soup.title else ""
    meta = soup.find("meta", attrs={"name": "description"})
    description = meta.get("content", "") if meta else ""
    body = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))
    return f"TITLE: {title}\nDESCRIPTION: {description}\nTEXT: {body}"[:limit]


def parse_json(text: str) -> dict:
    """Pull the JSON object out of a model reply, even if it is wrapped in a code fence."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("Model reply had no JSON object")
    return json.loads(text[start : end + 1])


def with_retry(attempt):
    """Run attempt(tier); if the draft is broken, try once more on the smart tier."""
    try:
        return attempt(settings.default_tier)
    except Exception:
        if settings.default_tier == "smart" or not settings.fallback_to_smart:
            raise
        return attempt("smart")
