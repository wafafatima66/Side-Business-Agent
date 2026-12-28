"""Instagram Agent: one 1080x1080 infographic + SEO caption per run, using the retro-site-infographic skill."""
import os
import re
import uuid
from urllib.parse import urlparse

from ..businesses import BUSINESSES
from ..config import settings
from ..llm import complete
from ..render import render_post
from ..templates import ICONS, STYLES, check_words, pick_style
from .base import fetch_site_text, load_skill, parse_json, with_retry

# The skill was written for Claude chat (it can browse and run commands). In the backend it can't,
# so this adapter tells the model what changes. The skill itself stays untouched.
ADAPTER = """
## Running inside the Side Business Backstage backend

You are running inside an automated backend, not in Claude chat. You cannot browse, search, run commands,
read files or ask questions. Follow the skill above with these changes:
- Step 1: use the SITE CONTENT in the user message instead of reading a codebase or fetching the site.
- Step 2: do not search. Never use a statistic, price or number that is not in the site content.
- Steps 4-6: skip them. The backend has ready-made designs and adds the brand name and web address itself.
  You write only the words on the image. Every design fits exactly 3 steps.
- Choose a problem that is clearly different from the RECENT TOPICS.
- Reply with ONLY a JSON object (no prose, no code fence) with these keys:
  "topic": the post's title for our own list
  "primary_keyword"
  "image": {
    "headline": the problem, at most 55 characters, no emoji
    "highlight": the 1-2 most important words, copied exactly from the headline
    "why": one sentence, at most 100 characters
    "steps": exactly 3 of {"label": at most 22 characters, "text": at most 50 characters, "icon": one of ICONS}
    "cta": the action, at most 26 characters, such as "Create your gallery"
  }
  "caption", "alt_text", "hashtags" (array of strings)
- The steps describe what the reader does with the product, and must be true according to the site content.
- Put hashtags only in "hashtags", never in "caption".
- If the caption shows a web address, copy the one in SITE exactly. Never invent or shorten it.

ICONS: """ + ", ".join(ICONS) + "\n"

DOMAIN = re.compile(r"\b(?:[a-z0-9-]+\.)+(?:com|app|net|org|io|co|shop|store|dev)\b", re.IGNORECASE)
NUMBER = re.compile(r"\d[\d,.]*(?<![,.])")
KNOWN_DOMAINS = {"instagram.com", "whatsapp.com", "facebook.com", "messenger.com", "tiktok.com"}


def check_facts(text: str, site: str, site_text: str) -> None:
    """Reject web addresses the business doesn't own and numbers its website doesn't mention (models invent both)."""
    allowed = KNOWN_DOMAINS | {urlparse(site).netloc.lower().removeprefix("www.")}
    wrong = {d.lower().removeprefix("www.") for d in DOMAIN.findall(text)} - allowed
    if wrong:
        raise ValueError(f"Draft shows a web address that isn't yours: {', '.join(sorted(wrong))}")
    numbers = {n for n in NUMBER.findall(text) if not (n.isdigit() and int(n) <= 10)} - set(NUMBER.findall(site_text))
    if numbers:
        raise ValueError(f"Draft uses numbers that aren't on the website: {', '.join(sorted(numbers))}")


def strip_hashtags(caption: str | None) -> str | None:
    """Drop hashtags from the end of the caption; the queue adds the hashtags list itself."""
    return re.sub(r"(?:\s+#\w+)+\s*$", "", caption) if caption else caption


def skill_prompt() -> str:
    """The skill without its design steps, which the templates replace."""
    skill = load_skill("retro-site-infographic")
    start, end = skill.find("## Step 4"), skill.find("## Step 7")
    return (skill[:start] + skill[end:] if 0 < start < end else skill) + ADAPTER


def run(business: str, recent_styles: list[str] | None = None, recent_topics: list[str] | None = None, **_) -> dict:
    biz = BUSINESSES[business]
    if not biz.get("site"):
        raise ValueError(f"{biz['name']} has no website to base a post on")

    site_text = fetch_site_text(biz["site"])
    user = (
        f"BUSINESS: {biz['name']}\n"
        f"SITE: {biz['site']}\n"
        f"INSTAGRAM: @{biz.get('instagram') or ''}\n"
        f"RECENT TOPICS: {'; '.join(recent_topics or []) or 'none'}\n\n"
        f"SITE CONTENT:\n{site_text}"
    )
    system = skill_prompt()
    problem = ""  # what was wrong with the first try, so the second one can fix it

    def attempt(tier: str):
        nonlocal problem
        res = complete(system, user + problem, tier=tier, max_tokens=6000, json_mode=True)
        try:
            parsed = parse_json(res.text)
            words = check_words(parsed.get("image") or {})
            if not parsed.get("caption"):
                raise ValueError("The draft has no caption")
            shown = [words["headline"], words["why"], words["cta"], *(f"{s['label']} {s['text']}" for s in words["steps"])]
            check_facts(" ".join([*shown, parsed["caption"], parsed.get("alt_text") or ""]), biz["site"], site_text)
        except ValueError as exc:
            problem = f"\n\nYOUR LAST DRAFT WAS REJECTED: {exc}. Fix this."
            raise
        return res, parsed, words

    result, data, words = with_retry(attempt)
    style = pick_style(recent_styles or [])
    filename = make_image(business, style, words)

    return {
        "llm": result,
        "summary": f"Infographic in '{STYLES[style]['name']}' style: {data.get('topic')}",
        "items": [
            {
                "kind": "instagram_post",
                "title": data.get("topic") or words["headline"],
                "caption": strip_hashtags(data["caption"]),
                "alt_text": data.get("alt_text"),
                "hashtags": data.get("hashtags"),
                "media_path": filename,
                "extra": {"style": style, "primary_keyword": data.get("primary_keyword"), "words": words},
            }
        ],
    }


def make_image(business: str, style: str, words: dict) -> str:
    """Draw the post in one of the ready-made designs. Uses no AI. Returns the file name."""
    biz = BUSINESSES[business]
    filename = f"{business}-{uuid.uuid4().hex[:8]}.png"
    domain = urlparse(biz["site"]).netloc.removeprefix("www.")
    render_post(style, words, biz.get("brand", biz["name"]), domain, os.path.join(settings.media_dir, filename))
    return filename
