"""What runs by itself while the backend is on: analytics every day and the to-do check every week.

Content is never created here; you start that from the dashboard. Instead of fixed times, this looks every
30 minutes (and at start-up) for checks that are due, so a laptop that was off simply catches up.
"""
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select

from .businesses import BUSINESSES
from .config import settings
from .db import Run, SessionLocal, only_one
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


def run_due_checks() -> None:
    with only_one("checks") as mine:
        if mine:
            _run_due_checks()


def _run_due_checks() -> None:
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
