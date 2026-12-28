"""Blog Agent: writes one SEO blog post as a draft, using the website-blog-publisher skill. You review and publish it."""
import re
from datetime import date

import httpx

from ..businesses import BUSINESSES
from ..llm import complete
from ..publisher import read_ts_posts
from .base import fetch_site_text, load_skill, parse_json, with_retry
from .checks import sitemap_urls

ADAPTER = """
## Running inside the Side Business Backstage backend

You are running inside an automated backend. You cannot browse, search, run commands, read files or use git.
Follow the skill above with these changes:
- Step 0: use the SITE PROFILE in the user message if there is one; otherwise work it out from the SITE CONTENT.
- Step 1: do not search. Pick a how-to topic that serves the site's ambition and is not in ALREADY COVERED.
- Step 2: use a number only if it appears in the site content; skip the hook stat otherwise. Never invent statistics,
  studies, clients, results or product features.
- Link only to URLs listed under SITE PAGES, written as Markdown links.
- Steps 4-6: do not save, commit or push anything. The owner reviews the draft and publishes it.
- Reply with ONLY a JSON object (no prose, no code fence) with these keys: "title", "slug", "meta_description",
  "primary_keyword", "keywords" (3-5 strings), "category" (one of CATEGORIES if given), "body" (the full post in Markdown, starting at the first paragraph, without the title). Split the post
  into 3-5 sections with "## " headings, plus "## Frequently asked questions".
"""
LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)[^)]*\)")


def keep_known_links(body: str, allowed: set[str]) -> str:
    """Turn links to pages that don't exist on the site into plain text."""
    return LINK.sub(lambda m: m.group(0) if m.group(2).rstrip("/") in allowed else m.group(1), body)


def published_profile(biz: dict) -> str:
    """The site profile and list of covered topics that the blog skill keeps in the site's repo."""
    blog = biz.get("blog")
    if not blog or "posts" not in blog:  # every post is in the database, so ALREADY COVERED lists them
        return ""
    try:
        resp = httpx.get(f"https://raw.githubusercontent.com/{biz['repo']}/{blog['branch']}/{blog.get('topics', blog['posts'])}", timeout=20)
        if resp.status_code != 200:
            return ""
        return resp.text[:9000] if "topics" in blog else "\n".join(f"- {p['title']}" for p in read_ts_posts(resp.text)[:60])
    except httpx.HTTPError:
        return ""


def run(business: str, recent_titles: list[str] | None = None, **_) -> dict:
    biz = BUSINESSES[business]
    site = biz.get("site")
    if not site:
        raise ValueError(f"{biz['name']} has no website to write for")

    try:
        pages = [u for u in sitemap_urls(site) if u.startswith(site)]
    except Exception:
        pages = []
    pages = pages or [site]
    user = (
        f"BUSINESS: {biz['name']}\nSITE: {site}\nTODAY: {date.today().isoformat()}\n"
        f"SITE PAGES:\n" + "\n".join(pages[:40]) + "\n\n"
        f"ALREADY COVERED:\n{chr(10).join(recent_titles or []) or 'nothing yet'}\n\n"
        + (f"CATEGORIES: {', '.join(biz['blog']['categories'])}\n\n" if biz.get("blog") else "")
        + (f"SITE PROFILE AND POSTS ALREADY PUBLISHED:\n{profile}\n\n" if (profile := published_profile(biz)) else "")
        + f"SITE CONTENT:\n{fetch_site_text(site)}"
    )
    system = load_skill("website-blog-publisher") + ADAPTER

    def attempt(tier: str):
        res = complete(system, user, tier=tier, max_tokens=8000, json_mode=True)
        parsed = parse_json(res.text)
        if not parsed.get("title") or len((parsed.get("body") or "").split()) < 500:
            raise ValueError("The draft was too short or had no title")
        if parsed["body"].count("\n## ") < 3:
            raise ValueError("The draft had no section headings")
        return res, parsed

    result, data = with_retry(attempt)
    body = keep_known_links(data["body"], {u.rstrip("/") for u in pages} | {site})
    return {
        "llm": result,
        "summary": f"Blog draft: {data['title']}",
        "items": [
            {
                "kind": "blog_post",
                "title": data["title"],
                "caption": body,
                "extra": {k: data.get(k) for k in ("slug", "meta_description", "primary_keyword", "keywords", "category")},
            }
        ],
    }
