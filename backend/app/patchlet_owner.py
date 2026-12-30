"""What the dashboard shows about Patchlet's people. Only with the X-Admin-Key, and never a journal picture."""
from datetime import date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select, union

from .config import settings
from .db import ContactMessage, PatchletDay, PatchletDownload, PatchletUser, SessionLocal
from .patchlet import KINDS, By, current_now, leaders, streak_of
from .public_api import PATCHLET, _admin

router = APIRouter(prefix=PATCHLET, tags=["patchlet dashboard"], dependencies=[Depends(_admin)])
LONGEST_RANGE = 366
U, D, L = PatchletUser, PatchletDay, PatchletDownload
Sort = Literal["name", "email", "joined", "last_seen", "pages", "downloads", "current", "longest"]


@router.get("/overview")
def overview(start: date, end: date) -> dict:
    """Totals, and one row per day from start to end. Active: made a page or downloaded one that day."""
    if not 0 <= (end - start).days < LONGEST_RANGE:
        raise HTTPException(400, f"Choose a period of 1 to {LONGEST_RANGE} days")
    midnight = datetime.now(ZoneInfo(settings.timezone)).replace(hour=0, minute=0, second=0, microsecond=0)
    today = midnight.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)  # times are kept in UTC
    with SessionLocal() as db:
        def per_day(model, value):
            q = select(model.day, value).where(model.day.between(start.isoformat(), end.isoformat())).group_by(model.day)
            return {day: n for day, n in db.execute(q)}

        both = union(select(D.uid, D.day), select(L.uid, L.day)).subquery()
        active = {day: n for day, n in db.execute(
            select(both.c.day, func.count()).where(both.c.day.between(start.isoformat(), end.isoformat())).group_by(both.c.day))}
        pages, downloads = per_day(D, func.sum(D.pages_made)), per_day(L, func.count())
        days = [(start + timedelta(days=i)).isoformat() for i in range((end - start).days + 1)]
        return {
            "people": db.scalar(select(func.count()).select_from(U)),
            "new_this_week": db.scalar(select(func.count()).select_from(U).where(U.created_at >= today - timedelta(days=6))),
            "active_today": db.scalar(select(func.count()).select_from(U).where(U.last_seen_at >= today)),
            "pages": db.scalar(select(func.coalesce(func.sum(D.pages_made), 0))),
            "downloads": db.scalar(select(func.count()).select_from(L)),
            "days": [{"day": d, "pages": pages.get(d, 0), "downloads": downloads.get(d, 0), "active": active.get(d, 0)} for d in days],
        }


@router.get("/people")
def people(search: str = Query("", max_length=200), sort: Sort = "last_seen", down: bool = True,
           limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)) -> dict:
    columns = {
        "joined": U.created_at, "last_seen": U.last_seen_at,
        "pages": select(func.coalesce(func.sum(D.pages_made), 0)).where(D.uid == U.uid).correlate(U).scalar_subquery(),
        "downloads": select(func.count(L.id)).where(L.uid == U.uid).correlate(U).scalar_subquery(),
        "current": current_now(), "longest": U.longest_streak,
    }
    order = columns[sort] if sort in columns else func.lower(U.name if sort == "name" else U.email)
    text = search.strip()
    where = [or_(U.name.icontains(text, autoescape=True), U.email.icontains(text, autoescape=True))] if text else []
    q = select(U.uid, U.name, U.email, *(column.label(name) for name, column in columns.items())).where(*where)
    with SessionLocal() as db:
        rows = db.execute(q.order_by(order.desc() if down else order.asc(), U.uid).limit(limit).offset(offset)).mappings()
        return {"total": db.scalar(select(func.count()).select_from(U).where(*where)), "people": [dict(r) for r in rows]}


@router.get("/people/{uid}")
def one_person(uid: str) -> dict:
    """A person and what they did on each day, the newest first."""
    with SessionLocal() as db:
        who = db.get(U, uid)
        if not who:
            raise HTTPException(404, "Not found")
        by_day: dict[str, dict] = {}

        def row(day: str) -> dict:
            return by_day.setdefault(day, {"day": day, "pages": 0, "downloads": dict.fromkeys(KINDS, 0)})

        for day, made in db.execute(select(D.day, D.pages_made).where(D.uid == uid)):
            row(day)["pages"] = made
        for day, kind, n in db.execute(select(L.day, L.kind, func.count()).where(L.uid == uid).group_by(L.day, L.kind)):
            row(day)["downloads"][kind] = n
        return {"uid": uid, "name": who.name, "email": who.email, "joined": who.created_at, "last_seen": who.last_seen_at, **streak_of(who),
                "nickname": who.nickname, "nickname_blocked": who.nickname_blocked, "on_leaderboard": who.on_leaderboard,
                "messages": db.scalar(select(func.count(ContactMessage.id)).where(ContactMessage.uid == uid)),
                "days": [by_day[d] for d in sorted(by_day, reverse=True)]}


@router.get("/streaks")
def streak_list(by: By = "current") -> dict:
    """The leaderboard as people see it, with the uid for the Hide button."""
    with SessionLocal() as db:
        return {"by": by, "people": leaders(db, by)}


@router.post("/people/{uid}/hide-nickname")
def hide_nickname(uid: str) -> dict:
    """Takes the person off the leaderboard until they choose another nickname."""
    with SessionLocal() as db:
        who = db.scalar(select(U).where(U.uid == uid).with_for_update())
        if not who or not who.nickname:
            raise HTTPException(404, "Not found")
        who.nickname_blocked, who.on_leaderboard = True, False
        db.commit()
        return {"hidden": uid}
