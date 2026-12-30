"""The public API your websites call: published blog posts and the contact form.

Runs as part of the dashboard's backend, or alone on the web host (website-api/main.py). Host it alone: the
dashboard's own endpoints have no login, so app.main must not be put online.

    GET  /api/v1/{site}/posts           published posts, newest first, without their content
    GET  /api/v1/{site}/posts/{slug}    one full post
    POST /api/v1/{site}/contact         saves a contact form message (needs the site's X-Api-Key, or
                                        for a static site, one of the addresses in contact_from)

The dashboard uses the rest, with the X-Admin-Key: PUT and DELETE a post, and read, mark and delete messages.
"""
import re
import secrets
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path as FilePath
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Path, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, select

from .businesses import BUSINESSES
from .config import Settings
from .db import POST_FIELDS, BlogPost, ContactMessage, SessionLocal, init_db

router = APIRouter(prefix="/api/v1", tags=["websites"])
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MESSAGES_PER_MINUTE = 20
MESSAGES_PER_VISITOR = 3  # a minute, for forms that send from the browser
_recent: dict[str, deque] = defaultdict(deque)


class ContactForm(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field("", max_length=200)
    email: str = Field("", max_length=320)
    phone: str = Field("", max_length=40)
    company: str = Field("", max_length=200)
    package: str = Field("", max_length=200)
    timeline: str = Field("", max_length=200)
    message: str = Field("", max_length=5000)
    website: str = Field("", max_length=500)  # a hidden field people never see; only bots fill it in


class PostIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str | None = Field(None, max_length=1000)
    author: str | None = Field(None, max_length=128)
    date: str = Field(pattern=r"^\d{4}-\d\d-\d\d$")
    updated: str = Field(pattern=r"^\d{4}-\d\d-\d\d$")
    readTime: str | None = Field(None, max_length=32)
    category: str | None = Field(None, max_length=64)
    excerpt: str | None = Field(None, max_length=2000)
    meta: str | None = Field(None, max_length=128)
    keywords: list[str] = []
    faq: list[dict[str, str]] = []
    content: str = Field(min_length=1, max_length=500_000)


class MessageStatus(BaseModel):
    status: Literal["new", "read"]


def visitor(request: Request) -> str:
    """The visitor's address as the web server saw it: the last one, as earlier ones can be made up."""
    seen = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
    return (seen or (request.client.host if request.client else "") or "unknown")[:64]


PATCHLET = "/api/v1/patchlet"
# What Patchlet's website and app may call (patchlet.py). Everything else under PATCHLET is only for the dashboard.
PATCHLET_APP = re.compile(PATCHLET + r"/(journal(/pages/[^/]+)?|activity(/day|/download)?|leaderboard(/me)?|contact)")


class ContactCORS:
    """Lets the browsers of static sites call their own contact endpoint, and Patchlet's call its app endpoints. Nothing else."""

    def __init__(self, app):
        self.app = app
        self.sites = {f"/api/v1/{site}/contact": CORSMiddleware(app, allow_origins=biz["contact_from"], allow_methods=["POST"], allow_headers=["Content-Type"])
                      for site, biz in BUSINESSES.items() if biz.get("contact_from")}
        self.patchlet = CORSMiddleware(app, allow_origins=BUSINESSES["patchlet"]["contact_from"], allow_methods=["GET", "POST", "PUT", "DELETE"],
                                       allow_headers=["Authorization", "Content-Type"])

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        app = self.patchlet if PATCHLET_APP.fullmatch(path) else self.sites.get(path, self.app)
        await app(scope, receive, send)


def _too_many(who: str, limit: int) -> bool:
    now = time.monotonic()
    if len(_recent) > 5000:  # forget visitors who are long gone
        for key in [k for k, times in _recent.items() if not times or now - times[-1] > 60]:
            del _recent[key]
    seen = _recent[who]
    while seen and now - seen[0] > 60:
        seen.popleft()
    if len(seen) >= limit:
        return True
    seen.append(now)
    return False


def admin_key_ok(given: str) -> bool:
    key = Settings().website_admin_key.strip()
    return bool(key) and secrets.compare_digest(given.encode(), key.encode())


def _admin(x_admin_key: str = Header("")):
    if not admin_key_ok(x_admin_key):
        raise HTTPException(401, "Wrong or missing X-Admin-Key")


def _site(site: str, feature: str) -> dict:
    biz = BUSINESSES.get(site)
    on = biz and (biz.get("contact") if feature == "contact" else (biz.get("blog") or {}).get("store") == "database")
    if not on:
        raise HTTPException(404, "Not found")
    return biz


def _refuse(status: int, error: str) -> JSONResponse:
    return JSONResponse({"success": False, "error": error}, status_code=status)


@router.get("/{site}/posts")
def list_posts(site: str, response: Response, limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0),
               category: str | None = None):
    _site(site, "blog")
    where = [BlogPost.business == site] + ([BlogPost.category == category] if category else [])
    with SessionLocal() as db:
        total = db.scalar(select(func.count()).select_from(BlogPost).where(*where))
        posts = db.scalars(select(BlogPost).where(*where).order_by(BlogPost.date.desc(), BlogPost.id.desc()).limit(limit).offset(offset))
        response.headers["Cache-Control"] = "public, max-age=60"
        return {"posts": [p.public(full=False) for p in posts], "total": total}


@router.get("/{site}/posts/{slug}")
def get_post(site: str, slug: str, response: Response):
    _site(site, "blog")
    with SessionLocal() as db:
        post = db.scalar(select(BlogPost).where(BlogPost.business == site, BlogPost.slug == slug))
        if not post:
            raise HTTPException(404, "Not found")
        response.headers["Cache-Control"] = "public, max-age=60"
        return post.public()


@router.post("/{site}/contact", status_code=201)
def contact(site: str, form: ContactForm, request: Request, x_api_key: str = Header(""), origin: str = Header("")):
    return save_contact(site, form, request, x_api_key, origin)


def save_contact(site: str, form: ContactForm, request: Request, x_api_key: str, origin: str, uid: str | None = None):
    biz = _site(site, "contact")
    from_browser = biz.get("contact_from")
    key = "" if from_browser else (getattr(Settings(), biz["api_key"]) or "").strip()
    if from_browser:
        if origin not in from_browser:
            return _refuse(403, "This form only works on its own website.")
    elif not key:
        return _refuse(503, f"The contact form isn't set up yet: add {biz['api_key'].upper()} to .env")
    elif not secrets.compare_digest(x_api_key.encode(), key.encode()):
        return _refuse(401, "Wrong or missing X-Api-Key")
    if not EMAIL.match(form.email) or not form.message:
        return _refuse(400, "A valid email and a message are required.")
    if form.website:
        return {"success": True}  # don't tell the bot it was caught
    if (from_browser and _too_many(f"{site} {visitor(request)}", MESSAGES_PER_VISITOR)) or _too_many(site, MESSAGES_PER_MINUTE):
        return _refuse(429, "Too many messages. Try again in a minute.")
    with SessionLocal() as db:
        db.add(ContactMessage(business=site, uid=uid, **form.model_dump(exclude={"website"})))
        db.commit()
    return {"success": True}


@router.put("/{site}/posts/{slug}", dependencies=[Depends(_admin)])
def put_post(site: str, body: PostIn, slug: str = Path(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=200)):
    """Add a post, or replace the one with this slug."""
    _site(site, "blog")
    with SessionLocal() as db:
        post = db.scalar(select(BlogPost).where(BlogPost.business == site, BlogPost.slug == slug))
        if not post:
            post = BlogPost(business=site, slug=slug)
            db.add(post)
        for key, col in POST_FIELDS.items():
            if key != "slug":
                setattr(post, col, getattr(body, key))
        post.updated = body.updated
        db.commit()
        return post.public()


@router.delete("/{site}/posts/{slug}", dependencies=[Depends(_admin)])
def delete_post(site: str, slug: str):
    _site(site, "blog")
    with SessionLocal() as db:
        gone = db.execute(delete(BlogPost).where(BlogPost.business == site, BlogPost.slug == slug)).rowcount
        db.commit()
        return {"deleted": gone}


def _message(db, site: str, message_id: int) -> ContactMessage:
    message = db.get(ContactMessage, message_id)
    if not message or message.business != site:
        raise HTTPException(404, "Not found")
    return message


@router.get("/{site}/messages", dependencies=[Depends(_admin)])
def list_messages(site: str, kind: str | None = None, source: str | None = None, limit: int = Query(300, ge=1, le=10_000)):
    return messages_of(site, kind, source, limit)


def messages_of(site: str, kind: str | None = None, source: str | None = None, limit: int = 300) -> dict:
    """The newest messages. total counts every message that fits the filters, unread every new one."""
    biz = _site(site, "contact")
    mine = ContactMessage.business == site
    where = [mine] + ([ContactMessage.kind == kind] if kind else []) + ([ContactMessage.source == source] if source else [])
    count = select(func.count(ContactMessage.id))
    with SessionLocal() as db:
        q = select(ContactMessage).where(*where).order_by(ContactMessage.created_at.desc(), ContactMessage.id.desc()).limit(limit)
        return {"ready": bool(biz.get("contact_from") or getattr(Settings(), biz["api_key"])), "messages": [m.to_dict() for m in db.scalars(q)],
                "total": db.scalar(count.where(*where)), "unread": db.scalar(count.where(mine, ContactMessage.status == "new"))}


@router.post("/{site}/messages/{message_id}/status", dependencies=[Depends(_admin)])
def mark_message(site: str, message_id: int, body: MessageStatus):
    with SessionLocal() as db:
        message = _message(db, site, message_id)
        message.status = body.status
        db.commit()
        return message.to_dict()


@router.delete("/{site}/messages/{message_id}", dependencies=[Depends(_admin)])
def delete_message(site: str, message_id: int):
    with SessionLocal() as db:
        db.delete(_message(db, site, message_id))
        db.commit()
        return {"deleted": message_id}


@asynccontextmanager
async def _lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Side-Business API", lifespan=_lifespan)
app.include_router(router)
app.add_middleware(ContactCORS)


_version_file = FilePath(__file__).parent.parent / "VERSION"  # written by website.py's pack, read once at start
VERSION = _version_file.read_text().strip() if _version_file.exists() else "local"


@app.get("/health")
def health():
    return {"ok": True, "version": VERSION}
