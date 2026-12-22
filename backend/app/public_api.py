"""The public API your websites call: published blog posts and the contact form.

Runs as part of the dashboard's backend, or alone on the web host (website-api/main.py). Host it alone: the
dashboard's own endpoints have no login, so app.main must not be put online.

    GET  /api/v1/{site}/posts           published posts, newest first, without their content
    GET  /api/v1/{site}/posts/{slug}    one full post
    POST /api/v1/{site}/contact         saves a contact form message (needs the site's X-Api-Key)

The dashboard uses the rest, with the X-Admin-Key: PUT and DELETE a post, and read, mark and delete messages.
"""
import re
import secrets
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path as FilePath
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Path, Query, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, select

from .businesses import BUSINESSES
from .config import Settings
from .db import POST_FIELDS, BlogPost, ContactMessage, SessionLocal, init_db

router = APIRouter(prefix="/api/v1", tags=["websites"])
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MESSAGES_PER_MINUTE = 20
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


def _admin(x_admin_key: str = Header("")):
    key = Settings().website_admin_key.strip()
    if not key or not secrets.compare_digest(x_admin_key.encode(), key.encode()):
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
def contact(site: str, form: ContactForm, x_api_key: str = Header("")):
    biz = _site(site, "contact")
    key = (getattr(Settings(), biz["api_key"]) or "").strip()
    if not key:
        return _refuse(503, f"The contact form isn't set up yet: add {biz['api_key'].upper()} to .env")
    if not secrets.compare_digest(x_api_key.encode(), key.encode()):
        return _refuse(401, "Wrong or missing X-Api-Key")
    if not EMAIL.match(form.email) or not form.message:
        return _refuse(400, "A valid email and a message are required.")
    if form.website:
        return {"success": True}  # don't tell the bot it was caught
    seen, now = _recent[site], time.monotonic()
    while seen and now - seen[0] > 60:
        seen.popleft()
    if len(seen) >= MESSAGES_PER_MINUTE:
        return _refuse(429, "Too many messages. Try again in a minute.")
    seen.append(now)
    with SessionLocal() as db:
        db.add(ContactMessage(business=site, **form.model_dump(exclude={"website"})))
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
def list_messages(site: str):
    return messages_of(site)


def messages_of(site: str) -> dict:
    biz = _site(site, "contact")
    with SessionLocal() as db:
        q = select(ContactMessage).where(ContactMessage.business == site).order_by(ContactMessage.created_at.desc()).limit(300)
        return {"ready": bool(getattr(Settings(), biz["api_key"])), "messages": [m.to_dict() for m in db.scalars(q)]}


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


_version_file = FilePath(__file__).parent.parent / "VERSION"  # written by website.py's pack, read once at start
VERSION = _version_file.read_text().strip() if _version_file.exists() else "local"


@app.get("/health")
def health():
    return {"ok": True, "version": VERSION}
