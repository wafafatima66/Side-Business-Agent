"""What runs by itself while the backend is on: analytics every day and the to-do check every week.

Content is never created here; you start that from the dashboard. Instead of fixed times, this looks every
30 minutes (and at start-up) for checks that are due, so a laptop that was off simply catches up.
"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select

from .businesses import BUSINESSES
from .config import settings
from .db import ReviewFinding, Run, SessionLocal, only_one
from .tasks import log
from .runner import fail_interrupted_runs, run_agent

DAILY, WEEKLY = timedelta(hours=20), timedelta(days=7)
RETRY_AFTER = timedelta(hours=2)


def last_run(db, business: str, agents: list[str], status: str | None = None) -> datetime | None:
    q = select(Run.started_at).where(Run.business == business, Run.agent.in_(agents))
    if status:
        q = q.where(Run.status == status)
    return db.scalar(q.order_by(Run.started_at.desc()).limit(1))


def _due(db, business: str, agents: list[str], every: timedelta) -> bool:
    now = datetime.utcnow()
    ok, tried = last_run(db, business, agents, "succeeded"), last_run(db, business, agents)
    return (not ok or now - ok >= every) and (not tried or now - tried >= RETRY_AFTER)


def remind_videos(now: datetime | None = None) -> None:
    """Puts the weekly video on the to-do list on its day. Ticking it off lasts until next week."""
    now = now or datetime.now(ZoneInfo(settings.timezone))
    week = now.strftime("%G-W%V")
    with SessionLocal() as db:
        for business, biz in BUSINESSES.items():
            if "video_day" not in biz or now.weekday() < biz["video_day"]:
                continue
            task = db.scalar(select(ReviewFinding).where(ReviewFinding.business == business, ReviewFinding.source == "video"))
            if not task:
                task = ReviewFinding(business=business, source="video", finding="Make this week's video", severity="medium",
                                     suggestion="Press Create video: Claude makes it and adds it here as a draft.")
                db.add(task)
                action = "found"
            elif task.week == week or task.status == "ignored":
                continue
            else:
                action = "reopened" if task.status == "done" else None
            task.week, task.status = week, "open"
            if action:
                log(db, task, action, "check")
        db.commit()


def run_due_checks() -> None:
    with only_one("checks") as mine:
        if mine:
            _run_due_checks()


def _run_due_checks() -> None:
    remind_videos()
    if settings.hosted:
        fail_interrupted_runs()
    for business in BUSINESSES:
        with SessionLocal() as db:
            weekly = _due(db, business, ["weekly_check"], WEEKLY)
            daily = _due(db, business, ["analytics", "weekly_check"], DAILY)
        if weekly:
            run_agent(business, "weekly_check")  # also saves the day's numbers
        elif daily:
            run_agent(business, "analytics")


def start() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone=settings.timezone)
    scheduler.add_job(run_due_checks, "interval", minutes=30, id="checks", coalesce=True,
                      next_run_time=datetime.now(scheduler.timezone))
    scheduler.start()
    return scheduler
