"""Brings Patchlet's journals over from Firebase, into the database of the computer it runs on.

    python -m app.import_patchlet DATA.json [--auth USERS.json] [--dry-run]

DATA.json:  {uid: {"profile": {name, avatar, order, created}, "pages": {page_id: {...}}}}
USERS.json: made by "firebase auth:export", only read for the email addresses.

Safe to run again: the page with the newer "updated" stays, and names, pictures and page orders that are here already
are kept. Finish importing before people use the new app: a page or person deleted here since then would come back.
"""
import argparse
import json
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import select

from .db import PatchletDay, PatchletPage, PatchletUser, SessionLocal, init_db
from .patchlet import MAX_AVATAR, MAX_PICTURE, _line, count_days, read_picture, to_data_url, utc_today

OWN = ("id", "kind", "date", "updated", "preview", "items", "flat")  # everything else on a page is its meta


def _number(value) -> int:
    return int(value) if isinstance(value, (int, float)) and 0 <= value <= 2**53 else 0


def _time(ms) -> datetime | None:
    ms = _number(ms)
    return datetime(1970, 1, 1) + timedelta(milliseconds=ms) if 0 < ms < 4_102_444_800_000 else None


def _day(value) -> str | None:
    try:
        return date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError:
        return None


def _page(page_id: str, raw: dict) -> dict:
    """A page from Firebase as columns. Raises ValueError when its picture can't be used."""
    kind = raw.get("kind") if raw.get("kind") in ("cover", "day", "back") else page_id if page_id in ("cover", "back") else "day"
    picture = read_picture(raw["preview"], MAX_PICTURE, "The picture") if raw.get("preview") else None
    return {"kind": kind, "date": _day(raw.get("date")), "updated": _number(raw.get("updated")), "meta": {k: v for k, v in raw.items() if k not in OWN},
            "picture": picture, "items": None if picture else raw.get("items") or []}


def _emails(file: str | None) -> dict[str, str]:
    if not file:
        return {}
    data = json.loads(Path(file).read_text(encoding="utf-8"))
    users = data.get("users", []) if isinstance(data, dict) else data
    return {u["localId"]: u["email"] for u in users if u.get("localId") and u.get("email")}


def _import_person(db, uid: str, raw: dict, email: str, count: Counter, problems: list[str]) -> None:
    profile, pages = raw.get("profile") or {}, raw.get("pages") or {}
    stamps = [t for t in (_time(p.get("updated")) for p in pages.values()) if t]
    created = _time(profile.get("created")) or min(stamps, default=None)
    me = db.scalar(select(PatchletUser).where(PatchletUser.uid == uid).with_for_update())
    new = me is None
    if new:
        start = created or datetime.utcnow()
        me = PatchletUser(uid=uid, email="", name="", page_order=[], created_at=start, last_seen_at=max([start, *stamps]))
        db.add(me)
        db.flush()
    before = (me.email, me.name, me.avatar, me.page_order, me.created_at)

    me.email = me.email or email[:320]
    me.name = me.name or _line(str(profile.get("name") or ""))[:200]
    if not me.avatar and profile.get("avatar"):
        try:
            me.avatar = to_data_url(read_picture(profile["avatar"], MAX_AVATAR, "The profile picture"))
        except ValueError as exc:
            problems.append(f"{uid}: {exc}")
    if created and created < me.created_at:
        me.created_at = created
    old_order = [str(i) for i in profile.get("order") or []]
    me.page_order = list(dict.fromkeys([*(me.page_order or []), *old_order]))
    changed = before != (me.email, me.name, me.avatar, me.page_order, me.created_at)
    count["people added" if new else "people updated" if changed else "people skipped"] += 1

    here = {p.page_id: p.updated for p in db.execute(select(PatchletPage.page_id, PatchletPage.updated).where(PatchletPage.uid == uid))}
    made: Counter = Counter()
    for page_id, old in pages.items():
        try:
            if not 0 < len(page_id) <= 64:
                raise ValueError("The page's id is too long")
            page = _page(page_id, old)
        except ValueError as exc:
            count["pages skipped"] += 1
            problems.append(f"{uid}, page {page_id[:64]}: {exc}")
            continue
        if page["kind"] == "day" and page["date"] and page["date"] <= (utc_today() + timedelta(days=1)).isoformat():
            made[page["date"]] += 1
        if page_id in here and here[page_id] >= page["updated"]:
            count["pages skipped"] += 1
            continue
        db.merge(PatchletPage(uid=uid, page_id=page_id, **page))
        count["pages updated" if page_id in here else "pages added"] += 1

    days = {d.day: d for d in db.scalars(select(PatchletDay).where(PatchletDay.uid == uid))}
    for day, n in made.items():
        if day not in days:
            db.add(PatchletDay(uid=uid, day=day, pages_made=n))
            count["days added"] += 1
        elif days[day].pages_made < n:
            days[day].pages_made = n
            count["days updated"] += 1
        else:
            count["days skipped"] += 1
    count_days(db, me)
    db.flush()


def run(data_file: str, auth_file: str | None = None, dry_run: bool = False) -> tuple[Counter, list[str]]:
    data, emails = json.loads(Path(data_file).read_text(encoding="utf-8")), _emails(auth_file)
    init_db()
    count, problems = Counter(), []
    with SessionLocal() as db:  # all or nothing
        for uid, raw in data.items():
            if not 0 < len(uid) <= 128:
                problems.append(f"{uid[:128]}: this isn't a Firebase user ID")
                continue
            _import_person(db, uid, raw or {}, emails.get(uid, ""), count, problems)
            db.expunge_all()  # pictures of people who are done don't need to stay in memory
        db.rollback() if dry_run else db.commit()
    return count, problems


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import Patchlet's journals from Firebase")
    parser.add_argument("data")
    parser.add_argument("--auth", help='the file made by "firebase auth:export", for the email addresses')
    parser.add_argument("--dry-run", action="store_true", help="only count, change nothing")
    args = parser.parse_args()
    counted, wrong = run(args.data, args.auth, args.dry_run)
    print("DRY RUN, nothing was changed" if args.dry_run else "Done")
    for what in ("people", "pages", "days"):
        print(f"  {what}: " + ", ".join(f"{counted[f'{what} {done}']} {done}" for done in ("added", "updated", "skipped")))
    if wrong:
        print(f"\n{len(wrong)} couldn't be brought over completely:", *wrong, sep="\n  ")
