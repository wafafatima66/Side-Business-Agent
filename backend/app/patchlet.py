"""Patchlet's own API: journals, streaks, downloads, the leaderboard and its contact form (docs/patchlet-api.md).

The app sends the person's Firebase token, and the person always comes from that token, never from the request.
What the dashboard shows of this is in patchlet_owner.py.
"""
import base64
import binascii
import json
import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query, Request
from pydantic import AfterValidator, BaseModel, BeforeValidator, Field
from sqlalchemy import case, delete, func, select, update
from sqlalchemy.exc import IntegrityError

from .answers import AppRoute
from .db import ContactMessage, PatchletDay, PatchletDownload, PatchletPage, PatchletUser, SessionLocal
from .patchlet_login import insert_new, maybe_person, person
from .public_api import PATCHLET, ContactForm, save_contact

MAX_PICTURE, MAX_AVATAR, MAX_ITEMS, MAX_META = 1024 * 1024, 100 * 1024, 1024 * 1024, 100 * 1024
KINDS = ("image", "pdf", "book", "print", "share")


router = APIRouter(prefix=PATCHLET, tags=["patchlet"], route_class=AppRoute)
Person = Annotated[str, Depends(person)]


# --- What the app may send ---

def _line(value: str) -> str:
    """One line of text without invisible control characters."""
    return " ".join("".join(" " if unicodedata.category(c) == "Cc" else c for c in value).split())


def _real_day(value: str) -> str:
    try:
        if date.fromisoformat(value).isoformat() == value:
            return value
    except ValueError:
        pass
    raise ValueError("The day must be a real date like 2026-12-30.")


Day = Annotated[str, AfterValidator(_real_day)]
PageId = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")]


def json_size(value) -> int:
    return len(json.dumps(value, ensure_ascii=False).encode(errors="replace"))


def _type(data: bytes) -> str | None:
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return "jpeg" if data[:3] == b"\xff\xd8\xff" else None


def read_picture(data_url: str, most: int, what: str) -> bytes:
    """The bytes of a data: address. Their own first bytes say what they are, not the name in front."""
    head, comma, body = data_url.partition(",")
    if not comma or not re.fullmatch(r"data:image/[a-z+.-]+;base64", head):
        raise ValueError(f"{what} must be sent as data:image/webp;base64,...")
    too_big = ValueError(f"{what} is too big: {most // 1024} KB at most.")
    if len(body) > most * 4 // 3 + 4:
        raise too_big
    try:
        data = base64.b64decode(body, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError(f"{what} can't be read.") from None
    if len(data) > most:
        raise too_big
    if not _type(data):
        raise ValueError(f"{what} must be a WebP or JPEG image.")
    return data


def to_data_url(data: bytes) -> str:
    return f"data:image/{_type(data)};base64,{base64.b64encode(data).decode()}"


class JournalIn(BaseModel):
    name: str | None = Field(None, max_length=200)
    avatar: str | None = None
    order: list[PageId] | None = Field(None, max_length=20_000)


class PageIn(BaseModel):
    id: PageId | None = None
    kind: Literal["cover", "day", "back"]
    date: Day | None = None
    updated: int = Field(ge=0, le=2**53)
    meta: dict = {}
    preview: str | None = None
    items: list | None = None


class DayIn(BaseModel):
    day: Day
    pages_made: int = Field(1, ge=1, le=1000)


class DownloadIn(BaseModel):
    event_id: str = Field(pattern=r"^[A-Za-z0-9_.:-]{1,64}$")
    day: Day
    kind: Literal["image", "pdf", "book", "print", "share"]
    pages: int = Field(1, ge=1, le=20_000)


class LeaderboardIn(BaseModel):
    join: bool
    nickname: str | None = Field(None, max_length=200)


def _or_none(value):
    return None if value == "" else value


class PatchletContact(ContactForm):
    kind: Annotated[Literal["question", "problem", "idea"] | None, BeforeValidator(_or_none)] = None
    source: Annotated[Literal["website", "app"] | None, BeforeValidator(_or_none)] = None
    app_version: str | None = Field(None, max_length=32)
    device: str | None = Field(None, max_length=200)


# --- Journal ---

def _mine(db, uid: str, lock: bool = True) -> PatchletUser:
    """The caller's own row. Locked while something changes, so two devices can't undo each other's work."""
    q = select(PatchletUser).where(PatchletUser.uid == uid)
    me = db.scalar(q.with_for_update() if lock else q)
    if not me:
        raise HTTPException(409, "This account was just deleted.")
    return me


def _journal(db, me: PatchletUser) -> dict:
    pages = db.execute(select(PatchletPage.page_id, PatchletPage.updated).where(PatchletPage.uid == me.uid))
    return {"name": me.name, "email": me.email, "avatar": me.avatar, "order": me.page_order or [], "pages": {i: updated for i, updated in pages}}


@router.get("/journal")
def get_journal(uid: Person):
    with SessionLocal() as db:
        return _journal(db, _mine(db, uid, lock=False))


@router.put("/journal")
def put_journal(uid: Person, body: JournalIn):
    sent = body.model_fields_set
    avatar = None
    if body.avatar:
        try:
            avatar = to_data_url(read_picture(body.avatar, MAX_AVATAR, "The profile picture"))
        except ValueError as exc:
            raise HTTPException(400, str(exc))
    with SessionLocal() as db:
        me = _mine(db, uid)
        if "name" in sent:
            if not (name := _line(body.name or "")):
                raise HTTPException(400, "The name can't be empty.")
            me.name = name
        if "avatar" in sent:
            me.avatar = avatar  # null or "" takes the picture away
        if body.order is not None:
            me.page_order = list(dict.fromkeys(body.order))
        db.commit()
        return _journal(db, me)


@router.delete("/journal")
def delete_person(uid: Person):
    with SessionLocal() as db:
        _mine(db, uid)
        for model in (PatchletPage, PatchletDay, PatchletDownload):
            db.execute(delete(model).where(model.uid == uid))
        db.execute(update(ContactMessage).where(ContactMessage.uid == uid).values(uid=None))
        db.execute(delete(PatchletUser).where(PatchletUser.uid == uid))
        db.commit()
    return {"success": True}


@router.get("/journal/pages/{page_id}")
def get_page(uid: Person, page_id: Annotated[PageId, Path()]):
    with SessionLocal() as db:
        page = db.get(PatchletPage, (uid, page_id))
        if not page:
            raise HTTPException(404, "This page doesn't exist.")
        content = {"preview": to_data_url(page.picture)} if page.picture else {"items": page.items or []}
        return {"id": page.page_id, "kind": page.kind, "date": page.date, "updated": page.updated, "meta": page.meta or {}, **content}


@router.put("/journal/pages/{page_id}")
def put_page(uid: Person, page_id: Annotated[PageId, Path()], body: PageIn):
    if body.id not in (None, page_id):
        raise HTTPException(400, "The page's id isn't the one in the address.")
    if bool(body.preview) == (body.items is not None):
        raise HTTPException(400, "Send the page's picture as preview, or its items if it is an old page. Not both.")
    if json_size(body.meta) > MAX_META or json_size(body.items) > MAX_ITEMS:
        raise HTTPException(413, "This page is too big to save.")
    try:
        picture = read_picture(body.preview, MAX_PICTURE, "The page's picture") if body.preview else None
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    with SessionLocal() as db:
        _mine(db, uid)
        page = db.get(PatchletPage, (uid, page_id))
        if page and page.updated > body.updated:
            raise HTTPException(409, "A newer version of this page is already saved.")
        if not page:
            page = PatchletPage(uid=uid, page_id=page_id)
            db.add(page)
        page.kind, page.date, page.updated, page.meta = body.kind, body.date, body.updated, body.meta
        page.picture, page.items = picture, body.items
        db.commit()
    return {"success": True, "id": page_id, "updated": body.updated}


@router.delete("/journal/pages/{page_id}")
def delete_page(uid: Person, page_id: Annotated[PageId, Path()]):
    """Also fine when the page is gone already, so the app can safely send it again."""
    with SessionLocal() as db:
        me = _mine(db, uid)
        db.execute(delete(PatchletPage).where(PatchletPage.uid == uid, PatchletPage.page_id == page_id))
        me.page_order = [i for i in me.page_order or [] if i != page_id]
        db.commit()
    return {"success": True}


# --- Days, streaks and downloads ---

def utc_today() -> date:
    return datetime.utcnow().date()


def streaks(days: list[str]) -> tuple[int, int, int]:
    """From every day of a person: the run that ends on the last one, the longest run, and how many days."""
    run = longest = 0
    before = None
    ordered = sorted({date.fromisoformat(d) for d in days})
    for d in ordered:
        run = run + 1 if before and d - before == timedelta(days=1) else 1
        longest, before = max(longest, run), d
    return run, longest, len(ordered)


def count_days(db, me: PatchletUser) -> None:
    """Work out the person's streak again. A late day can join two runs, so it always starts from all days."""
    db.flush()
    days = list(db.scalars(select(PatchletDay.day).where(PatchletDay.uid == me.uid)))
    me.current_streak, me.longest_streak, me.total_days = streaks(days)
    me.last_day = max(days, default=None)


def _yesterday(today: date | None = None) -> str:
    return ((today or utc_today()) - timedelta(days=1)).isoformat()


def current_now():
    """In a query: the streak as it is now. One whose last day is before yesterday is over."""
    return case((PatchletUser.last_day >= _yesterday(), PatchletUser.current_streak), else_=0)


def streak_of(me: PatchletUser, today: date | None = None) -> dict:
    alive = me.last_day and me.last_day >= _yesterday(today)
    return {"current_streak": me.current_streak if alive else 0, "longest_streak": me.longest_streak, "total_days": me.total_days}


def _recent_enough(day: str) -> None:
    if not timedelta(days=-3) <= date.fromisoformat(day) - utc_today() <= timedelta(days=1):
        raise HTTPException(400, "The day must be between 3 days ago and tomorrow.")


@router.post("/activity/day")
def add_day(uid: Person, body: DayIn):
    _recent_enough(body.day)
    with SessionLocal() as db:
        me = _mine(db, uid)
        day = db.get(PatchletDay, (uid, body.day))
        if day:
            day.pages_made = max(day.pages_made, body.pages_made)  # the day's total so far, so a resent one adds nothing
        else:
            db.add(PatchletDay(uid=uid, day=body.day, pages_made=body.pages_made))
            count_days(db, me)
        db.commit()
        return streak_of(me)


@router.post("/activity/download")
def add_download(uid: Person, body: DownloadIn):
    _recent_enough(body.day)
    with SessionLocal() as db:
        _mine(db, uid)
        new_id = db.scalar(insert_new(PatchletDownload).values(uid=uid, at=datetime.utcnow(), **body.model_dump()).returning(PatchletDownload.id))
        db.commit()
    return {"success": True, "counted": new_id is not None}


@router.get("/activity")
def get_activity(uid: Person, today: Annotated[Day | None, Query()] = None):
    """today: the person's own date. Without it the date in UTC decides whether the streak is still going."""
    if today and abs((date.fromisoformat(today) - utc_today()).days) > 1:
        raise HTTPException(400, "today must be today's date.")
    with SessionLocal() as db:
        me = _mine(db, uid, lock=False)
        days = db.scalars(select(PatchletDay.day).where(PatchletDay.uid == uid).order_by(PatchletDay.day.desc()).limit(366))
        counts = {kind: n for kind, n in db.execute(select(PatchletDownload.kind, func.count()).where(PatchletDownload.uid == uid).group_by(PatchletDownload.kind))}
        return {**streak_of(me, date.fromisoformat(today) if today else None), "days": sorted(days), "downloads": {k: counts.get(k, 0) for k in KINDS}}


# --- Leaderboard ---

# Refused anywhere in a nickname, also with spaces or numbers in between
RUDE = ("fuck", "bitch", "cunt", "nigger", "nigga", "faggot", "whore", "asshole", "bastard", "bullshit", "dickhead", "motherf", "penis",
        "vagina", "porn", "hitler", "madarchod", "bhenchod", "khanki")
# Refused as a whole word only, because they are also part of ordinary names and words
RUDE_WORDS = {"shit", "shitty", "ass", "arse", "dick", "cock", "pussy", "slut", "sex", "sexy", "tits", "boobs", "cum", "rape", "rapist", "nazi", "fag",
              "retard", "piss", "wank", "wanker", "twat", "choda", "chod", "magi", "chutiya"}
LEET = str.maketrans("013457", "oieast")


def nickname_key(nickname: str) -> str:
    return unicodedata.normalize("NFKC", nickname).casefold()


def _is_rude(nickname: str) -> bool:
    key = nickname_key(nickname)
    for text in (key, key.translate(LEET)):
        words = re.split(r"[\s_-]+", text)
        joined = "".join(words)
        short = re.sub(r"(.)\1+", r"\1", joined)  # fuuuck
        if any(rude in joined or rude in short for rude in RUDE) or RUDE_WORDS & {*words, joined}:
            return True
    return False


def check_nickname(raw: str) -> str:
    """The nickname as it will be shown, or a ValueError that says what is wrong with it."""
    nickname = re.sub(r" +", " ", unicodedata.normalize("NFKC", raw)).strip()
    if "@" in nickname or re.search(r"https?:|www|://|\.[a-z]{2,}|\bdot ?com\b", nickname, re.IGNORECASE):
        raise ValueError("A nickname can't be an email address or a link.")
    if sum(c.isdigit() for c in nickname) >= 7:
        raise ValueError("A nickname can't have a phone number in it.")
    if not 2 <= len(nickname) <= 20:
        raise ValueError("A nickname needs 2 to 20 characters.")
    # Letters of every language (with their accents and vowel signs) and numbers
    if not all(c in " -_" or unicodedata.category(c)[0] in "LM" or unicodedata.category(c) == "Nd" for c in nickname) or not any(c.isalnum() for c in nickname):
        raise ValueError("Use only letters, numbers, spaces, - and _ in a nickname.")
    if _is_rude(nickname):
        raise ValueError("Please choose a friendlier nickname.")
    return nickname


SHOWN = (PatchletUser.on_leaderboard.is_(True), PatchletUser.nickname_blocked.is_(False), PatchletUser.nickname.is_not(None))
By = Literal["current", "longest"]


def _days_by(by: By):
    return current_now() if by == "current" else PatchletUser.longest_streak


def leaders(db, by: By) -> list[dict]:
    """The top 20 with their uid, which only the dashboard may show."""
    days = _days_by(by)
    out = []
    for place, (uid, nickname, n) in enumerate(db.execute(
            select(PatchletUser.uid, PatchletUser.nickname, days).where(*SHOWN, days > 0).order_by(days.desc(), PatchletUser.nickname_key).limit(20)), 1):
        rank = out[-1]["rank"] if out and out[-1]["days"] == n else place
        out.append({"uid": uid, "rank": rank, "nickname": nickname, "days": n})
    return out


def _my_place(db, me: PatchletUser, by: By) -> dict:
    mine = streak_of(me)[f"{by}_streak"]
    rank = None
    if me.on_leaderboard and mine:
        rank = 1 + db.scalar(select(func.count()).select_from(PatchletUser).where(*SHOWN, _days_by(by) > mine))
    return {"rank": rank, "days": mine, "joined": me.on_leaderboard, "nickname": me.nickname, "nickname_blocked": me.nickname_blocked}


@router.get("/leaderboard")
def get_leaderboard(uid: Person, by: By = "current"):
    with SessionLocal() as db:
        people = [{key: p[key] for key in ("rank", "nickname", "days")} for p in leaders(db, by)]
        return {"by": by, "people": people, "me": _my_place(db, _mine(db, uid, lock=False), by)}


@router.put("/leaderboard/me")
def put_leaderboard_me(uid: Person, body: LeaderboardIn):
    with SessionLocal() as db:
        me = _mine(db, uid)
        if body.nickname and body.nickname.strip():
            try:
                nickname = check_nickname(body.nickname)
            except ValueError as exc:
                raise HTTPException(400, str(exc))
            key = nickname_key(nickname)
            if me.nickname_blocked and key == me.nickname_key:
                raise HTTPException(400, "This nickname was hidden. Please choose another one.")
            if key != me.nickname_key:
                me.nickname_blocked = False
            me.nickname, me.nickname_key = nickname, key
        if body.join and me.nickname_blocked:
            raise HTTPException(400, "Your nickname was hidden. Please choose another one.")
        if body.join and not me.nickname:
            raise HTTPException(400, "Choose a nickname first.")
        me.on_leaderboard = body.join
        try:
            db.commit()
        except IntegrityError:
            raise HTTPException(409, "Someone already has this nickname. Please choose another one.") from None
        return {"joined": me.on_leaderboard, "nickname": me.nickname, "nickname_blocked": me.nickname_blocked}


# --- Contact form ---

@router.post("/contact", status_code=201)
def patchlet_contact(form: PatchletContact, request: Request, uid: Annotated[str | None, Depends(maybe_person)], origin: str = Header("")):
    return save_contact("patchlet", form, request, "", origin, uid)
