"""Automatic checks: no model calls, only facts read from each website, its git history, Google Play
and the connected accounts (connectors.py).

analytics     runs daily and saves the numbers
weekly_check  runs weekly, saves the numbers and turns every problem into a to-do
"""
import json
import re
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import select

from ..businesses import BUSINESSES
from ..publisher import read_ts_posts
from ..config import settings
from ..connectors import collect as collect_connected
from ..db import BlogPost, SessionLocal

UA = {"User-Agent": "SideBusinessAgent/0.1"}
BLOG_COMMIT = re.compile(r"^blog:\s*add\s+([a-z0-9-]+)", re.IGNORECASE)
TRACKERS = ("googletagmanager", "google-analytics", "gtag(", "_vercel/insights", "plausible", "clarity.ms", "posthog")
MAX_PAGES = 25


def _get(url: str, **kw) -> httpx.Response:
    return httpx.get(url, timeout=25, follow_redirects=True, headers=UA, **kw)


def _host(url: str) -> str:
    return urlparse(url).netloc.lower().removeprefix("www.")


def _has_tracking(html: str, soup: BeautifulSoup, site: str) -> bool:
    """Some sites add the tag from their own JavaScript, so look there when the page itself has none."""
    if any(t in html for t in TRACKERS):
        return True
    scripts = [urljoin(f"{site}/", s["src"]) for s in soup.find_all("script", src=True)]
    for url in [u for u in scripts if _host(u) == _host(site)][:25]:
        try:
            if re.search(r"[\"']G-[A-Z0-9]{8,12}[\"']", _get(url).text):
                return True
        except httpx.HTTPError:
            continue
    return False


def sitemap_urls(site: str) -> list[str]:
    resp = _get(f"{site}/sitemap.xml")
    if resp.status_code != 200:
        return []
    return [u.strip() for u in re.findall(r"<loc>\s*([^<]+)", resp.text)]


class Report:
    def __init__(self):
        self.metrics: list[dict] = []
        self.checks: list[dict] = []
        self.items: list[dict] = []
        self.connections: list[dict] = []
        self.skipped: list[str] = []

    def metric(self, source: str, name: str, value: float):
        self.metrics.append({"source": source, "name": name, "value": float(value)})

    def check(self, ok: bool, problem: str, fix: str, severity: str = "medium", source: str = "website"):
        """Record a check. `problem` stays the same every week, so it also identifies the to-do."""
        self.checks.append({"ok": bool(ok), "finding": problem, "suggestion": fix, "severity": severity, "source": source})


def _website(r: Report, biz: dict):
    site = biz["site"]
    start = time.time()
    try:
        resp = _get(site)
        up = resp.status_code == 200
    except httpx.HTTPError:
        up = False
    r.check(up, "Website is down", f"Open {site} and check the latest deployment on your host.", "high")
    if not up:
        r.metric("website", "health_score", 0)
        return
    ms = (time.time() - start) * 1000
    r.metric("website", "response_ms", round(ms))
    r.check(ms < 3000, "Homepage is slow to respond", "It took over 3 seconds. Check server work and cold starts on the homepage.")

    soup = BeautifulSoup(resp.text, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else ""
    desc_tag = soup.find("meta", attrs={"name": "description"})
    desc = (desc_tag.get("content") or "").strip() if desc_tag else ""
    h1s = soup.find_all("h1")
    canonical = soup.find("link", rel="canonical")
    no_alt = [i for i in soup.find_all("img") if i.get("alt") is None]

    r.check(15 <= len(title) <= 65, "Homepage title is the wrong length for Google",
            f"It is {len(title)} characters; aim for 15 to 65. Now: \"{title[:90]}\"")
    r.check(50 <= len(desc) <= 165, "Homepage meta description needs work",
            f"It is {len(desc)} characters; aim for 50 to 165 so Google shows all of it.")
    r.check(len(h1s) == 1, "Homepage should have exactly one H1 heading", f"It has {len(h1s)}.", "low")
    r.check(canonical and _host(canonical.get("href") or "") in ("", _host(site)), "Homepage canonical link is missing or wrong",
            f"Add <link rel=\"canonical\"> pointing to {site}. Now: {canonical.get('href') if canonical else 'none'}")
    r.check(soup.find("meta", property="og:image"), "No share image for social links",
            "Add an og:image so links shared on WhatsApp, Facebook and Instagram show a picture.")
    r.check(soup.find("script", type="application/ld+json"), "No structured data on the homepage",
            "Add JSON-LD (Organization or SoftwareApplication) so Google understands the business.", "low")
    r.check(not no_alt, "Homepage images have no alt text", f"{len(no_alt)} image(s) need a short description.", "low")
    r.check(_has_tracking(resp.text, soup, site), "No visitor tracking found on the homepage",
            "Add Google Analytics, otherwise you can't see how many people visit.")

    robots = _get(f"{site}/robots.txt")
    r.check(robots.status_code == 200, "robots.txt is missing", "Add one that allows crawling and links to the sitemap.", "low")

    urls = sitemap_urls(site)
    r.check(urls, "Sitemap is missing", "Add sitemap.xml so Google can find every page.", "high")
    if urls:
        own = [u for u in urls if _host(u) == _host(site)]
        wrong = [u for u in urls if u not in own]
        r.check(not wrong, "Sitemap lists the wrong web address",
                f"{len(wrong)} of {len(urls)} links point elsewhere, e.g. {wrong[0] if wrong else ''}. "
                "Set the site URL environment variable on your host and redeploy.", "high")
        r.metric("website", "pages", len(urls))
        broken = []
        for url in own[:MAX_PAGES]:
            try:
                if _get(url).status_code >= 400:
                    broken.append(url)
            except httpx.HTTPError:
                broken.append(url)
        r.check(not broken, "Some pages in the sitemap don't open", "Fix or remove: " + ", ".join(broken[:5]), "high")
        if "blog" in biz["agents"]:
            r.check(any("/blog/" in u for u in own), "No blog posts in the sitemap",
                    "Add each post's URL to the sitemap. If the site has no blog yet, add a blog section first.")

    done = [c for c in r.checks if c["source"] == "website"]
    r.metric("website", "health_score", round(100 * sum(c["ok"] for c in done) / len(done)))


def _blog(r: Report, biz: dict):
    """Published posts, from the site's posts file or its git history."""
    blog = biz.get("blog") or {}
    if blog.get("store") == "database":
        with SessionLocal() as db:
            days = db.scalars(select(BlogPost.date).where(BlogPost.business == biz["key"])).all()
        return _blog_dates(r, [datetime.fromisoformat(d).replace(tzinfo=timezone.utc) for d in days])
    if blog.get("posts", "").endswith(".ts"):
        resp = _get(f"https://raw.githubusercontent.com/{biz['repo']}/{blog['branch']}/{blog['posts']}")
        resp.raise_for_status()
        dates = []
        for post in read_ts_posts(resp.text):
            when = datetime.fromisoformat(post["date"]).replace(tzinfo=timezone.utc)
            dates.append(when)
            r.items.append({
                "kind": "blog_post", "title": post["title"], "url": f"{biz['site']}/blog/{post['slug']}/",
                "external_id": f"post:{post['slug']}", "status": "posted", "extra": {"slug": post["slug"], "date": post["date"]},
                "created_at": when.replace(tzinfo=None),
            })
        return _blog_dates(r, dates)
    headers = {"Accept": "application/vnd.github+json", **UA}
    if settings.github_token:
        headers["Authorization"] = f"Bearer {settings.github_token}"
    since = datetime.now(timezone.utc) - timedelta(days=90)
    resp = httpx.get(f"https://api.github.com/repos/{biz['repo']}/commits", timeout=25, headers=headers,
                     params={"per_page": 100, "since": since.strftime("%Y-%m-%dT%H:%M:%SZ")})
    resp.raise_for_status()
    dates = []
    for commit in resp.json():
        match = BLOG_COMMIT.match(commit["commit"]["message"])
        if not match:
            continue
        slug = match.group(1)
        when = commit["commit"]["author"]["date"]
        dates.append(datetime.fromisoformat(when.replace("Z", "+00:00")))
        r.items.append({
            "kind": "blog_post", "title": slug.replace("-", " ").capitalize(), "url": f"{biz['site']}/blog/{slug}",
            "external_id": commit["sha"], "status": "posted", "extra": {"slug": slug, "date": when},
            "created_at": dates[-1].astimezone(timezone.utc).replace(tzinfo=None),
        })
    _blog_dates(r, dates)


def _blog_dates(r: Report, dates: list[datetime]):
    now = datetime.now(timezone.utc)
    r.metric("blog", "blog_posts_30d", sum(d > now - timedelta(days=30) for d in dates))
    r.check(any(d > now - timedelta(days=7) for d in dates), "No new blog post in the last 7 days",
            "Press Create blog post, review the draft and publish it.", source="blog")


def _play(r: Report, biz: dict):
    url = f"https://play.google.com/store/apps/details?id={biz['play_package']}&hl=en&gl=US"
    resp = _get(url)
    r.check(resp.status_code == 200, "App is not visible on Google Play", f"Open {url} and check Play Console.", "high", "play")
    if resp.status_code != 200:
        return
    rating, count = None, 0
    for tag in BeautifulSoup(resp.text, "html.parser").find_all("script", type="application/ld+json"):
        try:
            agg = json.loads(tag.string or "{}").get("aggregateRating") or {}
        except (ValueError, AttributeError):
            continue
        if agg.get("ratingValue"):
            rating, count = float(agg["ratingValue"]), int(agg.get("ratingCount") or 0)
    r.metric("play", "play_ratings", count)
    if rating:
        r.metric("play", "play_rating", round(rating, 2))
        r.check(rating >= 4, "Google Play rating is below 4", f"It is {rating:.1f}. Read the newest reviews and reply to them.", "high", "play")
    r.check(count > 0, "No ratings showing on Google Play", "Ask a few happy users for a rating, or add an in-app review prompt.", source="play")


def _accounts(r: Report, biz: dict):
    """Private numbers from connected accounts. What can't be read becomes a weekly reminder."""
    metrics, r.connections = collect_connected(biz)
    r.metrics += metrics
    state = {c["platform"]: c for c in r.connections}
    for c in r.connections:
        r.check(c["status"] != "error", f"{c['label']} connection isn't working", c["detail"], "medium", "connection")

    idle = next((m["value"] for m in metrics if m["name"] == "ig_days_since_post"), None)
    if biz.get("instagram"):
        if idle is not None:
            r.check(idle <= 7, "No Instagram post in the last 7 days", f"The last one was {int(idle)} days ago." if idle < 999 else "Nothing posted yet.",
                    source="instagram")
        r.check(state["instagram"]["status"] == "connected", f"Weekly Instagram check: @{biz['instagram']}",
                "Post at least once this week, reply to comments and messages, and make sure the bio link works.", "low", "by_hand")


def _collect(business: str) -> Report:
    biz, r = {**BUSINESSES[business], "key": business}, Report()
    parts = []
    if biz.get("site"):
        parts.append(("website", _website))
    if biz.get("repo") and "blog" in biz["agents"]:
        parts.append(("blog history", _blog))
    if biz.get("play_package"):
        parts.append(("Google Play", _play))
    for name, fn in parts:
        try:
            fn(r, biz)
        except Exception as exc:  # one source failing must not lose the others; its old to-dos stay as they are
            r.skipped.append(f"{name} ({type(exc).__name__})")
    if parts and len(r.skipped) == len(parts):
        raise RuntimeError("Couldn't read any source: " + ", ".join(r.skipped))
    _accounts(r, biz)
    return r


def _note(r: Report) -> str:
    return f". Couldn't read: {', '.join(r.skipped)}" if r.skipped else ""


def analytics(business: str, **_) -> dict:
    r = _collect(business)
    return {"llm": None, "summary": f"Saved {len(r.metrics)} numbers{_note(r)}", "items": r.items, "metrics": r.metrics,
            "connections": r.connections}


def weekly_check(business: str, **_) -> dict:
    r = _collect(business)
    auto = [c for c in r.checks if c["source"] != "by_hand"]
    bad = sum(not c["ok"] for c in auto)
    return {"llm": None, "summary": f"{len(auto)} checks, {bad} need work{_note(r)}", "items": r.items,
            "metrics": r.metrics, "checks": r.checks, "connections": r.connections}
