"""Copies the posts a website keeps in its GitHub repo into the blog database. Safe to run again: it only adds new ones.

    python -m app.import_posts code-craft-space
"""
import sys

import httpx
from sqlalchemy import select

from .businesses import BUSINESSES
from .db import POST_FIELDS, BlogPost, SessionLocal, init_db


def import_posts(business: str) -> int:
    biz = BUSINESSES[business]
    resp = httpx.get(f"https://raw.githubusercontent.com/{biz['repo']}/{biz['blog']['branch']}/{biz['blog']['posts']}", timeout=30)
    resp.raise_for_status()
    with SessionLocal() as db:
        have = set(db.scalars(select(BlogPost.slug).where(BlogPost.business == business)))
        new = [p for p in reversed(resp.json()["posts"]) if p["slug"] not in have]  # oldest first, so ids follow the order
        db.add_all(BlogPost(business=business, updated=p["date"], **{col: p.get(key) for key, col in POST_FIELDS.items()}) for p in new)
        db.commit()
    return len(new)


if __name__ == "__main__":
    init_db()
    print(f"Added {import_posts(sys.argv[1])} posts")
