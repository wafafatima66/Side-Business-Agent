"""Copies the dashboard's history from your computer to the online database (python -m app.website move)."""
import json
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import DateTime, delete, func, insert, select, text

from .db import Connection, ContentItem, Metric, ReviewFinding, Run, SessionLocal, engine, init_db, only_one

TABLES = [Run, ContentItem, ReviewFinding, Connection, Metric]  # posts and messages are online already


def dump(path: str) -> dict:
    with SessionLocal() as db:
        data = {t.__tablename__: [r.to_dict() for r in db.scalars(select(t).order_by(t.id))] for t in TABLES}
    Path(path).write_text(json.dumps(data, default=lambda d: d.isoformat()), encoding="utf-8")
    return {name: len(rows) for name, rows in data.items()}


def load(path: str) -> None:
    init_db()
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    with only_one("checks", wait=True), SessionLocal() as db:
        automatic = select(Run.id).where(Run.agent.in_(["analytics", "weekly_check"]))  # these are in the history too
        if db.scalar(select(func.count(ContentItem.id)).where(ContentItem.run_id.is_(None) | ContentItem.run_id.not_in(automatic))):
            sys.exit("The online dashboard already has content, so nothing was moved")
        for t in TABLES:
            db.execute(delete(t))  # only results of the first automatic checks, which the history replaces
            dates = [c.name for c in t.__table__.columns if isinstance(c.type, DateTime)]
            rows = [{**r, **{d: datetime.fromisoformat(r[d]) for d in dates if r[d]}} for r in data[t.__tablename__]]
            if rows:
                db.execute(insert(t), rows)
            if engine.dialect.name == "postgresql":  # new rows must continue after the copied ids
                db.execute(text(f"SELECT setval(pg_get_serial_sequence('{t.__tablename__}','id'), (SELECT COALESCE(MAX(id),0)+1 FROM {t.__tablename__}), false)"))
        db.commit()
    print("Moved: " + ", ".join(f"{len(rows)} {name.replace('_', ' ')}" for name, rows in data.items()))


if __name__ == "__main__":
    load(sys.argv[1])
