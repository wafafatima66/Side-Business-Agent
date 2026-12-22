"""The dashboard's link to the website API when that runs on a web host.

With WEBSITE_API_URL set, publishing, unpublishing and contact messages go through the online API. Without it,
everything stays in the local database.

    python -m app.website keys                 make the two secret keys and data/host.env, the host's settings file
    python -m app.website pack                 make data/website-api.zip, the files to upload
    python -m app.website connect https://...  check the online API, send it all posts, then switch the dashboard over
"""
import re
import secrets
import sys
import zipfile
from pathlib import Path

import httpx
from sqlalchemy import select

from .businesses import BUSINESSES
from .config import Settings
from .db import BlogPost, SessionLocal

BACKEND = Path(__file__).resolve().parent.parent
ENV = BACKEND.parent / ".env"
HOST_ENV = BACKEND / "data" / "host.env"
ZIP = BACKEND / "data" / "website-api.zip"
HOSTED_FILES = ["__init__.py", "businesses.py", "config.py", "db.py", "public_api.py"]


class WebsiteError(Exception):
    """Safe to show on the dashboard; never contains a key."""


def online() -> bool:
    return bool(Settings().website_api_url)


def call(method: str, path: str, url: str | None = None, **kw):
    s = Settings()
    base = (url or s.website_api_url).rstrip("/")
    try:
        resp = httpx.request(method, f"{base}/api/v1/{path}", headers={"X-Admin-Key": s.website_admin_key}, timeout=25, **kw)
    except httpx.HTTPError as exc:
        raise WebsiteError(f"Couldn't reach the website API ({type(exc).__name__}). Nothing was changed") from None
    if resp.status_code == 401:
        raise WebsiteError("The website API refused the key. WEBSITE_ADMIN_KEY must be the same in .env and on the host")
    if resp.status_code >= 400:
        raise WebsiteError(f"The website API answered with error {resp.status_code}. Nothing was changed")
    return resp.json()


def push(post: BlogPost, url: str | None = None) -> None:
    call("PUT", f"{post.business}/posts/{post.slug}", url, json=post.public())


def _set_env(name: str, value: str) -> None:
    """Set one line in .env and leave every other line as it is."""
    text = ENV.read_text(encoding="utf-8") if ENV.exists() else ""
    line = f"{name}={value}"
    if re.search(rf"^{name}=", text, re.MULTILINE):
        text = re.sub(rf"^{name}=.*$", lambda _: line, text, flags=re.MULTILINE)
    else:
        text = f"{text.rstrip()}\n\n{line}\n"
    ENV.write_text(text, encoding="utf-8")


def keys() -> None:
    names = ["WEBSITE_ADMIN_KEY"] + [b["api_key"].upper() for b in BUSINESSES.values() if b.get("api_key")]
    for name in names:
        if not getattr(Settings(), name.lower()):
            _set_env(name, secrets.token_hex(32))
    if HOST_ENV.exists():
        print(f"{HOST_ENV} is already there, so it was left alone.")
        return
    values = "\n".join(f"{n}={getattr(Settings(), n.lower())}" for n in names)
    HOST_ENV.write_text("# Settings for the website API on the web host. Private: never share or commit this file.\n"
                        "# From the host's Databases page (PostgreSQL):\n"
                        f"DB_HOST=localhost\nDB_PORT=5432\nDB_NAME=\nDB_USER=\nDB_PASSWORD=\n\n# Made for you, don't change:\n{values}\n", encoding="utf-8")
    print(f"Done. The keys are in .env and in {HOST_ENV}. Fill in the DB_ lines there.")


def pack() -> None:
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ("main.py", "requirements.txt"):
            z.write(BACKEND.parent / "website-api" / name, name)
        for name in HOSTED_FILES:
            z.write(BACKEND / "app" / name, f"app/{name}")
    print(f"Made {ZIP}")


def connect(url: str) -> None:
    if not url.startswith("https://") and "//localhost" not in url and "//127.0.0.1" not in url:
        raise WebsiteError("Use the https:// address, so the keys can't be read on the way")
    sites = [k for k, b in BUSINESSES.items() if (b.get("blog") or {}).get("store") == "database"]
    for site in sites:
        call("GET", f"{site}/messages", url)  # proves the address and the key before anything is sent
    with SessionLocal() as db:
        posts = list(db.scalars(select(BlogPost).where(BlogPost.business.in_(sites)).order_by(BlogPost.date, BlogPost.id)))
        for post in posts:
            push(post, url)
    _set_env("WEBSITE_API_URL", url.rstrip("/"))
    print(f"Connected. {len(posts)} posts are online, and the dashboard now uses {url}")


if __name__ == "__main__":
    try:
        {"keys": keys, "pack": pack, "connect": connect}[sys.argv[1]](*sys.argv[2:])
    except WebsiteError as exc:
        sys.exit(str(exc))
