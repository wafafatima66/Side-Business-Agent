"""Publishes an approved blog draft. Only runs when you press Publish.

Code Craft Space and Product Shelf: the post is saved in the blog database, and the website reads it through public_api.py.
Patchlet: the post is committed to its GitHub repo as building blocks in a TypeScript file, and the host then
deploys the site by itself. (publish() can also add HTML posts to a JSON file in a repo.)
"""
import base64
import html
import json
import re
from datetime import date

import markdown
from bs4 import BeautifulSoup
from sqlalchemy import delete, select

from . import website
from .businesses import BUSINESSES
from .config import Settings
from .connectors import Problem, _call
from .db import POST_FIELDS, BlogPost, ContentItem

GITHUB = "https://api.github.com/repos"
FAQ = re.compile(r"^##\s+(?:frequently asked questions|faq)\s*$(.*?)(?=^##\s|\Z)", re.IGNORECASE | re.MULTILINE | re.DOTALL)
QUESTION = re.compile(r"^###\s+(.+?)\s*$\n(.*?)(?=^###\s|\Z)", re.MULTILINE | re.DOTALL)


def _plain(md: str) -> str:
    """Markdown to the text a reader sees. Google wants FAQ markup to match the page."""
    text = re.sub(r"<[^>]+>", "", markdown.markdown(html.escape(md, quote=False)))
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def to_html(md: str) -> str:
    """Markdown to HTML. Raw HTML in the draft is escaped, so a draft can't put scripts on the site."""
    safe = re.sub(r"^&gt; ?", "> ", html.escape(md, quote=False), flags=re.MULTILINE)  # keep quotes
    out = markdown.markdown(safe, extensions=["sane_lists"])
    return re.sub(r">\n+<", "><", out).replace("\n", " ")


def _slug(item: ContentItem, taken: list[str]) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", ((item.extra or {}).get("slug") or item.title).lower()).strip("-")
    if not slug:
        raise Problem("This draft has no usable web address (slug)")
    if slug in taken:
        raise Problem(f"A post with the address {slug} is already on the site")
    return slug


POSTS_START = "export const POSTS: Post[] = [\n"
TS_POST = re.compile(r'^    slug: ("(?:[^"\\]|\\.)*"),[^\n]*\n    title: ("(?:[^"\\]|\\.)*"),.*?^    date: "(\d{4}-\d\d-\d\d)"', re.MULTILINE | re.DOTALL)


def read_ts_posts(source: str) -> list[dict]:
    """Slug, title and date of every post in Patchlet's posts.ts."""
    return [{"slug": json.loads(s), "title": json.loads(t), "date": d} for s, t, d in TS_POST.findall(source)]


def to_blocks(md: str, site: str) -> list[dict]:
    """Markdown to Patchlet's building blocks. They hold plain text, so outside links become source lines."""
    blocks = []
    for el in BeautifulSoup(to_html(md), "html.parser").find_all(recursive=False):
        text = " ".join(el.get_text(" " if el.name == "table" else "").split())
        if not text or el.name in ("h1", "hr"):
            continue
        if el.name in ("ul", "ol"):
            blocks.append({"t": el.name, "x": [" ".join(li.get_text("").split()) for li in el.find_all("li", recursive=False)]})
        else:
            blocks.append({"t": "h2" if el.name[0] == "h" else "tip" if el.name == "blockquote" else "p", "x": text})
        blocks += [{"t": "src", "label": a.get_text(), "href": a["href"]} for a in el.find_all("a", href=re.compile("^https://"))
                   if not a["href"].startswith(site)]
    return blocks + [{"t": "cta"}]


def add_ts_post(source: str, item: ContentItem, site: str) -> tuple[str, dict]:
    """posts.ts with the new post first. Every text goes through json.dumps, so a draft can't add code."""
    posts = read_ts_posts(source)
    if source.count(POSTS_START) != 1 or not posts:
        raise Problem("Patchlet's posts file has changed shape, so nothing was published")
    extra, q = item.extra or {}, lambda v: json.dumps(v, ensure_ascii=False)
    post = {"slug": _slug(item, [p["slug"] for p in posts]), "title": item.title, "date": date.today().isoformat()}
    lines = ["  {", f"    slug: {q(post['slug'])},", f"    title: {q(item.title)},",
             f"    description: {q(extra.get('meta_description') or _plain(item.caption)[:155])},",
             f"    date: {q(post['date'])},", f"    tags: {q([extra.get('category') or 'Journaling'])},", "    body: ["]
    for b in to_blocks(item.caption.strip(), site):
        if isinstance(b.get("x"), list):
            lines += [f"      {{ t: {q(b['t'])}, x: [", *(f"        {q(x)}," for x in b["x"]), "      ] },"]
        else:
            lines.append("      { " + ", ".join(f"{k}: {q(v)}" for k, v in b.items()) + " },")
    lines += ["    ],", "  },", ""]
    return source.replace(POSTS_START, POSTS_START + "\n".join(lines)), post


def build_post(item: ContentItem, posts: list[dict], blog: dict) -> dict:
    extra = item.extra or {}
    today = date.fromisoformat(extra["date"]) if extra.get("date") else date.today()  # a post put back keeps its date
    slug = _slug(item, [p["slug"] for p in posts])
    body = item.caption.strip()
    minutes = max(1, round(len(body.split()) / 200))
    faq_block = FAQ.search(body)
    faq = [{"q": _plain(q), "a": _plain(a)} for q, a in QUESTION.findall(faq_block.group(1).strip() + "\n")] if faq_block else []
    description = extra.get("meta_description") or _plain(body)[:155]
    categories = [*blog.get("categories", []), *(p["category"] for p in posts)]
    post = {
        "slug": slug,
        "title": item.title,
        "description": description,
        "author": blog["author"],
        "date": today.isoformat(),
        "readTime": f"{minutes} min",
        "category": extra.get("category") if extra.get("category") in categories or not categories else categories[0],
        "excerpt": description,
        "meta": f"{today:%B %Y} | {minutes} min read",
        "keywords": extra.get("keywords") or [k for k in [extra.get("primary_keyword")] if k],
        "faq": faq,
        "content": to_html(body),
    }
    return {k: v for k, v in post.items() if v != []}


def add_topic_row(topics: str, post: dict, keyword: str) -> str:
    """New row at the top of the Posts table, newest first."""
    cell = lambda v: str(v or "").replace("|", "/")
    row = f"| {post['date']} | {post['slug']} | {cell(post['title'])} | {cell(keyword)} |  |"
    lines = topics.split("\n")
    for i, line in enumerate(lines):
        if re.match(r"^\|[-\s|]+\|\s*$", line):
            return "\n".join(lines[: i + 1] + [row] + lines[i + 1:])
    return topics


def publish_to_database(db, item: ContentItem) -> dict:
    """Add the post to the blog database. The caller commits."""
    biz = BUSINESSES[item.business]
    if item.kind != "blog_post" or not item.caption:
        raise Problem("Only blog drafts can be published")
    if item.status == "posted":
        raise Problem("This post is already published")
    posts = [p.public(full=False) for p in db.scalars(
        select(BlogPost).where(BlogPost.business == item.business).order_by(BlogPost.date.desc(), BlogPost.id.desc()))]
    post = build_post(item, posts, biz["blog"])
    row = BlogPost(business=item.business, updated=date.today().isoformat(), **{col: post.get(key) for key, col in POST_FIELDS.items()})
    db.add(row)
    if website.online():
        website.push(row)  # if this fails, the caller never commits, so both sides stay the same
    return {"url": f"{biz['site']}/blog/{post['slug']}", "external_id": f"db:{item.business}:{post['slug']}", "slug": post["slug"], "date": post["date"]}


def unpublish_from_database(db, item: ContentItem) -> None:
    """Take the post off the site and turn it back into a draft. The caller commits."""
    if item.status != "posted" or not (item.external_id or "").startswith("db:"):
        raise Problem("Only posts published to the blog database can be unpublished here")
    if website.online():
        website.call("DELETE", f"{item.business}/posts/{item.extra['slug']}")
    db.execute(delete(BlogPost).where(BlogPost.business == item.business, BlogPost.slug == item.extra["slug"]))
    item.status, item.url, item.external_id = "pending", None, None


def publish(item: ContentItem) -> dict:
    """Commit the post. Returns its live URL and the commit id."""
    biz = BUSINESSES[item.business]
    blog = biz.get("blog")
    if item.kind != "blog_post" or not item.caption:
        raise Problem("Only blog drafts can be published")
    if item.status == "posted":
        raise Problem("This post is already published")
    if not blog:
        raise Problem(f"{biz['name']} has no blog section on its website yet, so there is nowhere to publish")
    token = Settings().github_token
    if not token:
        raise Problem("Add GITHUB_TOKEN to .env first. It needs Contents: read and write on this repo")

    headers = {"Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}"}
    repo = f"{GITHUB}/{biz['repo']}"

    def api(method, path, **kw):
        return _call(method, f"{repo}/{path}", headers=headers, **kw).json()

    head = api("GET", f"git/ref/heads/{blog['branch']}")["object"]["sha"]
    base_tree = api("GET", f"git/commits/{head}")["tree"]["sha"]
    files = {t["path"]: t["sha"] for t in api("GET", f"git/trees/{base_tree}", params={"recursive": 1})["tree"]}

    def read(path):
        return base64.b64decode(api("GET", f"git/blobs/{files[path]}")["content"]).decode("utf-8")

    raw = read(blog["posts"])
    if blog["posts"].endswith(".ts"):
        source, post = add_ts_post(raw, item, biz["site"])
        changes = {blog["posts"]: source}
    else:
        data = json.loads(raw)
        post = build_post(item, data["posts"], blog)
        data["posts"].insert(0, post)
        changes = {blog["posts"]: json.dumps(data, indent=2, ensure_ascii=False) + ("\n" if raw.endswith("\n") else "")}
    if blog.get("topics") in files:
        changes[blog["topics"]] = add_topic_row(read(blog["topics"]), post, (item.extra or {}).get("primary_keyword"))

    tree = api("POST", "git/trees", json={"base_tree": base_tree, "tree": [
        {"path": p, "mode": "100644", "type": "blob", "content": c} for p, c in changes.items()]})["sha"]
    commit = api("POST", "git/commits", json={
        "message": f"blog: add {post['slug']} + technical SEO", "tree": tree, "parents": [head]})["sha"]
    # Not forced: if someone pushed in the meantime, GitHub refuses and nothing is lost.
    api("PATCH", f"git/refs/heads/{blog['branch']}", json={"sha": commit, "force": False})
    return {"url": f"{biz['site']}/blog/{post['slug']}", "external_id": f"post:{post['slug']}" if blog["posts"].endswith(".ts") else commit, "slug": post["slug"], "date": post["date"]}
