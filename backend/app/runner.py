"""Runs one agent through the graph and records everything: the run, its cost and what it made."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select, update

from .config import settings
from .db import Breakdown, BlogPost, Connection, ContentItem, Metric, ReviewFinding, Run, SessionLocal
from .graph import graph


def _recent(db, business: str, kind: str, n: int) -> list[ContentItem]:
    return list(db.scalars(
        select(ContentItem)
        .where(ContentItem.business == business, ContentItem.kind == kind)
        .order_by(ContentItem.created_at.desc())
        .limit(n)
    ))


def _context(db, business: str, agent: str) -> dict:
    """What the agent should not repeat."""
    if agent == "instagram":
        rows = _recent(db, business, "instagram_post", 5)
        return {"recent_styles": [r.extra["style"] for r in rows if r.extra and r.extra.get("style")],
                "recent_topics": [r.title for r in rows if r.title]}
    if agent == "blog":
        published = db.scalars(select(BlogPost.title).where(BlogPost.business == business))
        return {"recent_titles": list(dict.fromkeys([r.title for r in _recent(db, business, "blog_post", 60) if r.title] + list(published)))}
    return {}


def month_spend(db) -> float:
    month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return db.scalar(select(func.coalesce(func.sum(Run.cost_usd), 0.0)).where(Run.started_at >= month_start)) or 0.0


def save_metrics(db, business: str, metrics: list[dict]) -> None:
    """One value per number per day: a newer value for the same day replaces the older one."""
    today = datetime.now(ZoneInfo(settings.timezone)).date().isoformat()
    for m in metrics:
        if "rows" in m:
            db.execute(delete(Breakdown).where(Breakdown.business == business, Breakdown.name == m["name"]))
            db.add(Breakdown(business=business, name=m["name"], rows=m["rows"]))
            continue
        day = m.get("date") or today
        db.execute(delete(Metric).where(Metric.business == business, Metric.source == m["source"],
                                        Metric.name == m["name"], Metric.date == day))
        db.add(Metric(business=business, **{**m, "date": day}))


def _save_checks(db, business: str, checks: list[dict]) -> None:
    """Failed checks open a to-do (or reopen it), passed ones close it. Ignored ones stay ignored."""
    week = datetime.now(ZoneInfo(settings.timezone)).strftime("%G-W%V")
    for c in checks:
        task = db.scalar(select(ReviewFinding).where(ReviewFinding.business == business, ReviewFinding.finding == c["finding"]))
        if c["ok"]:
            if task and task.status == "open":
                task.status = "done"
            continue
        if not task:
            task = ReviewFinding(business=business, finding=c["finding"], status="open")
            db.add(task)
        elif task.status == "done":
            task.status = "open"
        task.week, task.severity, task.suggestion, task.source = week, c["severity"], c["suggestion"], c["source"]


def _save_connections(db, business: str, states: list[dict]) -> None:
    if states:
        db.execute(delete(Connection).where(Connection.business == business))
        db.add_all(Connection(business=business, **s) for s in states)


def fail_interrupted_runs() -> None:
    """A run left as 'running' when the backend stopped will never finish. Online, another process may still be
    busy with it, so there only old ones count."""
    before = datetime.utcnow() - timedelta(minutes=30 if settings.hosted else 0)
    with SessionLocal() as db:
        db.execute(update(Run).where(Run.status == "running", Run.started_at <= before).values(
            status="failed", error="Stopped because the backend was closed", finished_at=datetime.utcnow()))
        db.commit()


def create_run(business: str, agent: str) -> int:
    with SessionLocal() as db:
        run = Run(business=business, agent=agent, status="running")
        db.add(run)
        db.commit()
        return run.id


def execute_run(run_id: int) -> None:
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        spent = month_spend(db)
        if spent >= settings.monthly_budget_usd:
            run.status = "failed"
            run.error = f"Monthly budget reached (${spent:.2f} of ${settings.monthly_budget_usd:.2f}). Raise MONTHLY_BUDGET_USD to continue."
            run.finished_at = datetime.utcnow()
            db.commit()
            return

        context = _context(db, run.business, run.agent)
        db.commit()  # don't hold a transaction open while the model writes
        try:
            out = graph.invoke({"business": run.business, "agent": run.agent, "context": context})
            result = out.get("result") or {}
            llm = result.get("llm")
            if llm:
                run.model = llm.model
                run.input_tokens = llm.input_tokens
                run.output_tokens = llm.output_tokens
                run.cache_read_tokens = llm.cache_read_tokens
                run.cost_usd = llm.cost_usd
                run.latency_s = llm.latency_s
            for item in result.get("items", []):
                ext = item.get("external_id")
                if ext and db.scalar(select(ContentItem).where(ContentItem.external_id == ext)):
                    continue  # already logged
                db.add(ContentItem(run_id=run.id, business=run.business, **item))
            save_metrics(db, run.business, result.get("metrics", []))
            _save_checks(db, run.business, result.get("checks", []))
            _save_connections(db, run.business, result.get("connections", []))
            run.summary = result.get("summary")
            run.status = "succeeded"
            run.finished_at = datetime.utcnow()
            db.commit()
        except Exception as exc:  # keep the error on the run so the dashboard shows it
            db.rollback()
            run.status = "failed"
            run.error = f"{type(exc).__name__}: {exc}"[:2000]
            run.finished_at = datetime.utcnow()
            db.commit()


def run_agent(business: str, agent: str) -> int:
    run_id = create_run(business, agent)
    execute_run(run_id)
    return run_id
