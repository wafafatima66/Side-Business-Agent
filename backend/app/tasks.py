"""The to-do list and its history: when each problem was found, fixed, came back or was ignored, and by whom.

The online database is the one everybody sees: the dashboard on your computer reads and changes that list through the
endpoints here (X-Admin-Key). Until the host runs a version that has them, it uses the database on this computer.
"""
import time
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from . import website
from .businesses import BUSINESSES
from .config import settings
from .db import ReviewFinding, SessionLocal, TaskEvent
from .public_api import _admin

router = APIRouter(prefix="/api/v1/{site}/tasks", tags=["to-dos"], dependencies=[Depends(_admin)])
ACTIONS = {"open": "reopened", "done": "fixed", "ignored": "ignored"}


class TaskStatus(BaseModel):
    status: Literal["open", "done", "ignored"]


class Check(BaseModel):
    ok: bool
    finding: str
    suggestion: str | None = None
    severity: str = "medium"
    source: str = "website"


def log(db, task: ReviewFinding, action: str, by: str) -> None:
    """action: found, fixed, reopened or ignored. by: you or check."""
    db.flush()  # a new task gets its id here
    db.add(TaskEvent(task_id=task.id, action=action, by=by))


def _with_history(db, tasks: list[ReviewFinding]) -> list[dict]:
    events: dict[int, list] = {}
    for e in db.scalars(select(TaskEvent).where(TaskEvent.task_id.in_([t.id for t in tasks])).order_by(TaskEvent.id)):
        events.setdefault(e.task_id, []).append({"action": e.action, "by": e.by, "at": e.at})
    return [{**t.to_dict(), "events": events.get(t.id, [])} for t in tasks]


@router.get("")
def list_tasks(site: str) -> list[dict]:
    """One business's to-dos, or everyone's with "all"."""
    if site != "all" and site not in BUSINESSES:
        raise HTTPException(404, "Not found")
    with SessionLocal() as db:
        q = select(ReviewFinding).order_by(ReviewFinding.created_at.desc())
        return _with_history(db, list(db.scalars(q if site == "all" else q.where(ReviewFinding.business == site))))


@router.post("/{task_id}/status")
def set_status(site: str, task_id: int, body: TaskStatus) -> dict:
    with SessionLocal() as db:
        task = db.scalar(select(ReviewFinding).where(ReviewFinding.id == task_id, ReviewFinding.business == site).with_for_update())
        if not task:
            raise HTTPException(404, "Not found")
        if task.status != body.status:
            task.status = body.status
            log(db, task, ACTIONS[body.status], "you")
        db.commit()
        return _with_history(db, [task])[0]


@router.post("/checks")
def receive_checks(site: str, body: list[Check]) -> dict:
    """Results of a weekly check that ran on another computer."""
    if site not in BUSINESSES:
        raise HTTPException(404, "Not found")
    with SessionLocal() as db:
        save_checks(db, site, [c.model_dump() for c in body])
        db.commit()
    return {"saved": len(body)}


def save_checks(db, business: str, checks: list[dict]) -> None:
    """Failed checks open a to-do (or reopen it), passed ones close it. Ignored ones stay ignored."""
    week = datetime.now(ZoneInfo(settings.timezone)).strftime("%G-W%V")
    for c in checks:
        task = db.scalar(select(ReviewFinding).where(ReviewFinding.business == business, ReviewFinding.finding == c["finding"]))
        if c["ok"]:
            if task and task.status == "open":
                task.status = "done"
                log(db, task, "fixed", "check")
            continue
        if not task:
            task = ReviewFinding(business=business, finding=c["finding"], status="open")
            db.add(task)
            action = "found"
        else:
            action = "reopened" if task.status == "done" else None
            if action:
                task.status = "open"
        task.week, task.severity, task.suggestion, task.source = week, c["severity"], c["suggestion"], c["source"]
        if action:
            log(db, task, action, "check")


_shared = {"yes": False, "asked": 0.0}


def shared() -> bool:
    """Whether to use the online list. Asks the host again every 5 minutes while its version is too old for it."""
    if not website.online():
        return False
    if not _shared["yes"] and (not _shared["asked"] or time.monotonic() - _shared["asked"] > 300):
        try:
            website.call("GET", "all/tasks")
            _shared["yes"] = True
        except website.TooOld:
            _shared["asked"] = time.monotonic()
    return _shared["yes"]


def send_checks(business: str, checks: list[dict]) -> None:
    if checks and shared():
        website.call("POST", f"{business}/tasks/checks", json=[Check(**c).model_dump() for c in checks])
