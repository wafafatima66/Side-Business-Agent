"""Copies My Product Shelf's sellers, shops, products and requests from Neon into the database of the computer it runs on.

    python -m app.import_product_shelf [--dry-run] [--replace] < DATA.json

DATA.json is what read_neon() gives. Neon itself is only read. Use it through: python -m app.website import-product-shelf

Every run is all or nothing. When sellers are here already it needs --replace, which puts a fresh copy in their place.
Once the website saves here instead of in Neon it always refuses, as a copy would then undo what sellers did.
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import DateTime, delete, func, select

from .db import SessionLocal, ShelfProduct, ShelfRequest, ShelfSession, ShelfShop, ShelfUser, init_db
from .product_shelf import OURS

# Neon's table -> ours, with parents first. The columns have the same names, written like userId and user_id.
TABLES = {"User": ShelfUser, "Session": ShelfSession, "Shop": ShelfShop, "Product": ShelfProduct, "ProductLimitRequest": ShelfRequest}


class ImportProblem(Exception):
    """Safe to show: never holds an address of a database or what is in it."""


def _camel(name: str) -> str:
    return re.sub(r"_(.)", lambda m: m[1].upper(), name)


def read_neon(env_file: Path) -> dict[str, list[dict]]:
    """Everything in Product Shelf's Neon database, found through DATABASE_URL in that project's .env."""
    import psycopg
    from psycopg.rows import dict_row
    found = re.search(r"^DATABASE_URL=[\"']?([^\"'\r\n]+)", env_file.read_text(encoding="utf-8"), re.MULTILINE) if env_file.is_file() else None
    if not found:
        raise ImportProblem(f"There is no DATABASE_URL in {env_file}")
    url = urlsplit(found[1])
    options = urlencode([(k, v) for k, v in parse_qsl(url.query) if k in ("sslmode", "channel_binding")])  # the rest is only for Prisma
    try:
        with psycopg.connect(urlunsplit(url._replace(query=options)), connect_timeout=20, row_factory=dict_row) as conn:
            conn.isolation_level, conn.read_only = psycopg.IsolationLevel.REPEATABLE_READ, True  # all tables as they were at one moment
            data = {name: conn.execute(f'SELECT * FROM "{name}"').fetchall() for name in TABLES}
    except psycopg.Error as exc:
        raise ImportProblem(f"Couldn't read Neon ({type(exc).__name__})") from None
    return json.loads(json.dumps(data, default=lambda at: at.isoformat()))


def _rows(data: dict) -> dict[type, list[dict]]:
    out = {}
    for name, model in TABLES.items():
        out[model] = [{c.name: datetime.fromisoformat(row[_camel(c.name)]) if isinstance(c.type, DateTime) else row[_camel(c.name)]
                       for c in model.__table__.columns} for row in data[name]]
        for row in out[model]:  # SQLite wouldn't notice text that is too long, PostgreSQL would stop halfway
            for c in model.__table__.columns:
                if isinstance(row[c.name], str) and len(row[c.name]) > c.type.length:
                    raise ImportProblem(f"{name} {row['id']}: {c.name} is longer than {c.type.length} characters")
    return out


def run(data: dict, replace: bool = False, dry_run: bool = False) -> dict[str, int]:
    rows = _rows(data)
    init_db()
    with SessionLocal() as db:
        newest = {row["id"]: row["updated_at"] for row in rows[ShelfShop]}
        used = any(db.scalar(select(func.count()).select_from(m).where(m.id.startswith(OURS, autoescape=True))) for m in TABLES.values())
        used = used or any(at > newest.get(shop, at) for shop, at in db.execute(select(ShelfShop.id, ShelfShop.updated_at)))
        if used:
            raise ImportProblem("Nothing was changed: Product Shelf already saves here, so a copy from Neon would undo what sellers did")
        if db.scalar(select(func.count()).select_from(ShelfUser)):
            if not replace:
                raise ImportProblem("Nothing was changed: there is a copy here already. Add --replace for a fresh one")
            for model in reversed(TABLES.values()):
                db.execute(delete(model))
        for model, some in rows.items():
            db.add_all(model(**row) for row in some)
            db.flush()
        counted = {name: db.scalar(select(func.count()).select_from(model)) for name, model in TABLES.items()}
        db.rollback() if dry_run else db.commit()
    return counted


if __name__ == "__main__":
    try:
        done = run(json.load(sys.stdin), "--replace" in sys.argv, "--dry-run" in sys.argv)
    except ImportProblem as exc:
        sys.exit(str(exc))
    print("DRY RUN, nothing was changed" if "--dry-run" in sys.argv else "Done")
    print("\n".join(f"  {name}: {n}" for name, n in done.items()))
