"""Adds a finished video to the online dashboard as a draft. Runs on the host, for "app.website add-video"."""
import json
import sys

from sqlalchemy import select

from .businesses import BUSINESSES
from .db import ContentItem, SessionLocal, init_db


def add(v: dict) -> int:
    if v["business"] not in BUSINESSES:
        sys.exit("Unknown business")
    init_db()
    with SessionLocal() as db:
        there = db.scalar(select(ContentItem).where(ContentItem.media_path == v["file"]))
        if there:  # the connection dropped and the request was sent again
            return there.id
        item = ContentItem(business=v["business"], kind="video", title=v["title"], caption=v["caption"],
                           hashtags=v["hashtags"], media_path=v["file"], status="pending")
        db.add(item)
        db.commit()
        return item.id


if __name__ == "__main__":
    print("Added as draft", add(json.load(sys.stdin)))
