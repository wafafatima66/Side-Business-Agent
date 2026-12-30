"""Who is calling: checks the Firebase login token that Patchlet's app sends as "Authorization: Bearer <token>".

Firebase handles sign-up, passwords and resets. Here a token is only checked against Google's public certificates.
"""
import json
import re
import threading
import time
from datetime import datetime

from fastapi import Header, HTTPException
from google.auth.exceptions import TransportError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from sqlalchemy import update
from sqlalchemy.dialects import postgresql, sqlite

from .db import PatchletUser, SessionLocal, engine
from .public_api import _too_many

PROJECT = "patchlet"
ISSUER = f"https://securetoken.google.com/{PROJECT}"
PER_MINUTE = 120


class _Answer:
    status = 200

    def __init__(self, data: bytes):
        self.data = data


class Certificates:
    """Google's certificates, kept for as long as Google says they are good (a few hours)."""

    def __init__(self):
        self.lock, self.answer, self.until = threading.Lock(), None, 0.0

    def fetch(self, url: str) -> tuple[bytes, float]:
        """The certificates, and for how many seconds to keep them."""
        got = google_requests.Request()(url, method="GET", timeout=10)
        if got.status != 200 or not isinstance(json.loads(got.data), dict):
            raise TransportError("Google didn't send its certificates")
        age = re.search(r"max-age=(\d+)", got.headers.get("Cache-Control", ""))
        return got.data, min(int(age[1]) if age else 3600, 86400)

    def __call__(self, url: str, method: str = "GET", **_) -> _Answer:
        with self.lock:
            if not self.answer or time.monotonic() > self.until:
                try:
                    data, seconds = self.fetch(url)
                except TransportError:
                    raise
                except Exception:
                    raise TransportError("Google's certificates can't be read") from None
                self.answer, self.until = _Answer(data), time.monotonic() + seconds
            return self.answer


certificates = Certificates()


def check(authorization: str) -> dict:
    """What a valid token says: uid, email and name. Otherwise a 401, or a 503 when Google can't be reached."""
    kind, _, token = authorization.partition(" ")
    if kind.lower() != "bearer" or not token.strip():
        raise HTTPException(401, "Please log in.")
    try:
        claims = id_token.verify_firebase_token(token.strip(), certificates, audience=PROJECT, clock_skew_in_seconds=10)
    except TransportError:
        raise HTTPException(503, "Your login can't be checked right now. Try again in a minute.") from None
    except Exception:  # a made-up token can break the check in many ways, and all of them mean no
        raise HTTPException(401, "Your login isn't valid any more. Please log in again.") from None
    uid = claims.get("sub")
    if claims.get("iss") != ISSUER or not isinstance(uid, str) or not 0 < len(uid) <= 128:
        raise HTTPException(401, "Your login isn't valid any more. Please log in again.")
    text = {key: str(claims.get(key) or "").replace("\0", "").strip() for key in ("email", "name")}
    return {"uid": uid, "email": text["email"][:320], "name": text["name"][:200]}


def insert_new(model):
    """An insert that does nothing when the row is already there, so two requests at the same moment can't clash."""
    return (postgresql if engine.dialect.name == "postgresql" else sqlite).insert(model).on_conflict_do_nothing()


def seen(who: dict) -> str:
    """Create or update the person this token belongs to."""
    with SessionLocal() as db:
        now = datetime.utcnow()
        db.execute(insert_new(PatchletUser).values(uid=who["uid"], email=who["email"], name=who["name"], page_order=[], created_at=now, last_seen_at=now))
        news = {"last_seen_at": now, **({"email": who["email"]} if who["email"] else {})}
        db.execute(update(PatchletUser).where(PatchletUser.uid == who["uid"]).values(**news))
        if who["name"]:
            db.execute(update(PatchletUser).where(PatchletUser.uid == who["uid"], PatchletUser.name == "").values(name=who["name"]))
        db.commit()
    return who["uid"]


def person(authorization: str = Header("")) -> str:
    """The uid of the caller. The only place an endpoint may get it from."""
    who = check(authorization)
    if _too_many(f"patchlet person {who['uid']}", PER_MINUTE):
        raise HTTPException(429, "Too many requests. Try again in a minute.")
    return seen(who)


def maybe_person(authorization: str = Header("")) -> str | None:
    """For the contact form, which also works without a login."""
    try:
        return seen(check(authorization)) if authorization else None
    except HTTPException:
        return None
