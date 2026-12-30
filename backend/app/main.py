"""FastAPI backend for the dashboard."""
import os
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote, urlencode

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from . import google_signin, legal, login, patchlet, patchlet_owner, product_shelf, public_api, scheduler, shop, tasks, website
from .agents import AGENTS
from .agents.instagram import make_image
from .businesses import BUSINESSES
from .config import settings
from .db import Breakdown, Connection, ContentItem, Metric, Run, SessionLocal, init_db
from .connectors import Problem
from .llm import model_for
from .publisher import publish, publish_to_database, unpublish_from_database
from .runner import create_run, execute_run, fail_interrupted_runs
from .templates import STYLES

os.makedirs(settings.media_dir, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    fail_interrupted_runs()
    sched = scheduler.start() if settings.enable_scheduler else None
    yield
    if sched:
        sched.shutdown(wait=False)


app = FastAPI(title="Side Business Backstage", lifespan=lifespan, **({"docs_url": None, "redoc_url": None, "openapi_url": None} if settings.hosted else {}))
if settings.hosted:
    app.add_middleware(login.LoginRequired)
    app.include_router(login.router)
else:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
app.add_middleware(public_api.ContactCORS)
app.include_router(legal.router)
app.include_router(patchlet.router)  # before public_api, as it has its own contact form
app.include_router(patchlet_owner.router)
app.include_router(product_shelf.router)
app.include_router(product_shelf.owner)
app.include_router(public_api.router)
app.include_router(tasks.router)
app.include_router(shop.router)  # so the websites can be developed against this backend too
app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")


class RunRequest(BaseModel):
    business: str
    agent: str


class ContentEdit(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    caption: str = Field(min_length=1)


class StyleChange(BaseModel):
    style: str


class StatusUpdate(BaseModel):
    status: str


@app.get("/health")
def health():
    return {"ok": True, "version": public_api.VERSION}


@app.get("/businesses")
def businesses():
    return BUSINESSES


@app.post("/runs", status_code=202)
def start_run(req: RunRequest, later: BackgroundTasks):
    if req.business not in BUSINESSES or req.agent not in AGENTS:
        raise HTTPException(400, "Unknown business or agent")
    if settings.hosted and req.agent == "instagram":
        raise HTTPException(400, "Instagram images can't be made online yet. Use the dashboard on your computer for these")
    run_id = create_run(req.business, req.agent)
    later.add_task(execute_run, run_id)
    return {"id": run_id}


@app.get("/runs")
def list_runs(limit: int = 50):
    with SessionLocal() as db:
        return [r.to_dict() for r in db.scalars(select(Run).order_by(Run.started_at.desc()).limit(limit))]


@app.get("/runs/{run_id}")
def get_run(run_id: int):
    """One run and everything it made, so the dashboard can show the output."""
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        if not run:
            raise HTTPException(404, "Not found")
        items = db.scalars(select(ContentItem).where(ContentItem.run_id == run_id).order_by(ContentItem.created_at.desc()))
        return {**run.to_dict(), "items": [i.to_dict() for i in items]}


@app.get("/content")
def list_content(business: str | None = None, kind: str | None = None, limit: int = 100):
    with SessionLocal() as db:
        q = select(ContentItem).order_by(ContentItem.created_at.desc()).limit(limit)
        if business:
            q = q.where(ContentItem.business == business)
        if kind:
            q = q.where(ContentItem.kind == kind)
        return [r.to_dict() for r in db.scalars(q)]


@app.post("/content/{item_id}/status")
def set_content_status(item_id: int, body: StatusUpdate):
    if body.status not in {"pending", "approved", "posted", "rejected"}:
        raise HTTPException(400, "Bad status")
    with SessionLocal() as db:
        item = db.get(ContentItem, item_id)
        if not item:
            raise HTTPException(404, "Not found")
        item.status = body.status
        db.commit()
        return item.to_dict()


@app.post("/content/{item_id}/edit")
def edit_content(item_id: int, body: ContentEdit):
    with SessionLocal() as db:
        item = db.get(ContentItem, item_id)
        if not item:
            raise HTTPException(404, "Not found")
        if item.status == "posted":
            raise HTTPException(400, "Already published. Change it on the site instead")
        item.title, item.caption = body.title, body.caption
        db.commit()
        return item.to_dict()


@app.get("/styles")
def list_styles():
    return {key: s["name"] for key, s in STYLES.items()}


@app.post("/content/{item_id}/style")
def change_style(item_id: int, body: StyleChange):
    """Redraw an Instagram draft in another design, with the same words."""
    if body.style not in STYLES:
        raise HTTPException(400, "Unknown design")
    with SessionLocal() as db:
        item = db.get(ContentItem, item_id)
        if not item:
            raise HTTPException(404, "Not found")
        if item.status != "pending" or not (item.extra or {}).get("words"):
            raise HTTPException(400, "The design of this post can't be changed")
        try:
            item.media_path, old = make_image(item.business, body.style, item.extra["words"]), item.media_path
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        item.extra = {**item.extra, "style": body.style}
        db.commit()
        if old:
            (Path(settings.media_dir) / old).unlink(missing_ok=True)
        return item.to_dict()


@app.post("/content/{item_id}/publish")
def publish_content(item_id: int):
    """Put a blog draft on the website: in the blog database, or committed to the website's repo."""
    with SessionLocal() as db:
        item = db.get(ContentItem, item_id)
        if not item:
            raise HTTPException(404, "Not found")
        try:
            in_database = (BUSINESSES[item.business].get("blog") or {}).get("store") == "database"
            done = publish_to_database(db, item) if in_database else publish(item)
        except (Problem, website.WebsiteError) as exc:
            raise HTTPException(400, str(exc))
        # The external id stops the daily check from logging this post a second time.
        item.status, item.url, item.external_id = "posted", done["url"], done["external_id"]
        item.extra = {**(item.extra or {}), "slug": done["slug"], "date": done["date"]}
        db.commit()
        return item.to_dict()


@app.post("/content/{item_id}/unpublish")
def unpublish_content(item_id: int):
    with SessionLocal() as db:
        item = db.get(ContentItem, item_id)
        if not item:
            raise HTTPException(404, "Not found")
        try:
            unpublish_from_database(db, item)
        except (Problem, website.WebsiteError) as exc:
            raise HTTPException(400, str(exc))
        db.commit()
        return item.to_dict()


def _shared(business: str, method: str, path: str, local, **kw):
    """Messages, products and sales: from the online website API once it is connected, otherwise from this database."""
    if business not in BUSINESSES:
        raise HTTPException(404, "Not found")
    if not website.online():
        return local()
    try:
        return website.call(method, f"{business}/{path}", **kw)
    except website.WebsiteError as exc:
        raise HTTPException(502, str(exc))


@app.get("/messages")
def list_messages(business: str, kind: str | None = None, source: str | None = None, limit: int = Query(300, ge=1, le=10_000)):
    params = {k: v for k, v in {"kind": kind, "source": source, "limit": limit}.items() if v}
    return _shared(business, "GET", "messages", lambda: public_api.messages_of(business, kind, source, limit), params=params)


@app.post("/messages/{message_id}/status")
def set_message_status(message_id: int, business: str, body: public_api.MessageStatus):
    return _shared(business, "POST", f"messages/{message_id}/status", lambda: public_api.mark_message(business, message_id, body), json=body.model_dump())


@app.delete("/messages/{message_id}")
def delete_message(message_id: int, business: str):
    return _shared(business, "DELETE", f"messages/{message_id}", lambda: public_api.delete_message(business, message_id))


def _from_app(business: str, method: str, path: str, local, **kw):
    """The people of Patchlet and Product Shelf are in the online database, like the messages."""
    if not website.online():
        return local()
    try:
        return website.call(method, f"{business}/{path}", **kw)
    except website.TooOld:
        raise HTTPException(404, "Not found online. If the online version is older than this one, deploy it first")
    except website.WebsiteError as exc:
        raise HTTPException(502, str(exc))


@app.get("/patchlet/overview")
def patchlet_overview(start: date, end: date):
    return _from_app("patchlet", "GET", "overview", lambda: patchlet_owner.overview(start, end), params={"start": start.isoformat(), "end": end.isoformat()})


@app.get("/patchlet/people")
def patchlet_people(search: str = Query("", max_length=200), sort: patchlet_owner.Sort = "last_seen", down: bool = True,
                    limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)):
    return _from_app("patchlet", "GET", "people", lambda: patchlet_owner.people(search, sort, down, limit, offset),
                     params={"search": search, "sort": sort, "down": down, "limit": limit, "offset": offset})


@app.get("/patchlet/people/{uid}")
def patchlet_person(uid: str):
    return _from_app("patchlet", "GET", f"people/{quote(uid, safe='')}", lambda: patchlet_owner.one_person(uid))


@app.get("/patchlet/streaks")
def patchlet_streaks(by: patchlet.By = "current"):
    return _from_app("patchlet", "GET", "streaks", lambda: patchlet_owner.streak_list(by), params={"by": by})


@app.post("/patchlet/people/{uid}/hide-nickname")
def patchlet_hide_nickname(uid: str):
    return _from_app("patchlet", "POST", f"people/{quote(uid, safe='')}/hide-nickname", lambda: patchlet_owner.hide_nickname(uid))


@app.get("/product-shelf/sellers")
def product_shelf_sellers(search: str = Query("", max_length=200), limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)):
    return _from_app("product-shelf", "GET", "sellers", lambda: product_shelf.sellers(search, limit, offset),
                     params={"search": search, "limit": limit, "offset": offset})


@app.get("/shop")
def get_shop(business: str):
    return _shared(business, "GET", "shop", lambda: shop.overview(business))


@app.post("/shop/products")
def add_product(business: str, body: shop.ProductIn):
    return _shared(business, "POST", "shop/products", lambda: shop.add_product(business, body), json=body.model_dump())


@app.post("/shop/products/{product_id}")
def change_product(product_id: int, business: str, body: shop.ProductIn):
    return _shared(business, "POST", f"shop/products/{product_id}", lambda: shop.change_product(business, product_id, body), json=body.model_dump())


@app.delete("/shop/products/{product_id}")
def delete_product(product_id: int, business: str):
    return _shared(business, "DELETE", f"shop/products/{product_id}", lambda: shop.delete_product(business, product_id))


@app.post("/shop/sales")
def add_sale(business: str, body: shop.SaleIn):
    return _shared(business, "POST", "shop/sales", lambda: shop.add_sale(business, body), json=body.model_dump(mode="json"))


@app.delete("/shop/sales/{sale_id}")
def delete_sale(sale_id: int, business: str):
    return _shared(business, "DELETE", f"shop/sales/{sale_id}", lambda: shop.delete_sale(business, sale_id))


def _tasks(method: str, path: str, local, **kw):
    try:
        return website.call(method, path, **kw) if tasks.shared() else local()
    except website.TooOld:
        raise HTTPException(404, "Not found")
    except website.WebsiteError as exc:
        raise HTTPException(502, str(exc))


@app.get("/tasks")
def list_tasks():
    """Every to-do with its history."""
    return _tasks("GET", "all/tasks", lambda: tasks.list_tasks("all"))


@app.post("/tasks/{task_id}/status")
def set_task_status(task_id: int, business: str, body: tasks.TaskStatus):
    if business not in BUSINESSES:
        raise HTTPException(404, "Not found")
    return _tasks("POST", f"{business}/tasks/{task_id}/status", lambda: tasks.set_status(business, task_id, body), json=body.model_dump())


@app.get("/blog-posts")
def blog_posts(business: str):
    """How many posts are on the website now, and the date of the newest."""
    found = _shared(business, "GET", "posts", lambda: public_api.list_posts(business, Response(), 1, 0, None), params={"limit": 1})
    return {"total": found["total"], "newest": found["posts"][0]["date"] if found["posts"] else None}


@app.get("/analytics")
def analytics(days: int = 30):
    """Every business's numbers, oldest first, plus when the automatic checks last worked."""
    since = (datetime.utcnow() - timedelta(days=days)).date().isoformat()
    out = {}
    with SessionLocal() as db:
        for key in BUSINESSES:
            metrics: dict[str, list] = {}
            for m in db.scalars(select(Metric).where(Metric.business == key, Metric.date >= since).order_by(Metric.date)):
                if m.source == "blog" and "blog" not in BUSINESSES[key]["agents"]:
                    continue
                metrics.setdefault(m.name, []).append({"date": m.date, "value": m.value})
            out[key] = {
                "metrics": metrics,
                "breakdowns": {b.name: b.rows for b in db.scalars(select(Breakdown).where(Breakdown.business == key))},
                "connections": [c.to_dict() for c in db.scalars(select(Connection).where(Connection.business == key).order_by(Connection.id))],
                "last_update": scheduler.last_run(db, key, ["analytics", "weekly_check"], "succeeded"),
                "last_weekly_check": scheduler.last_run(db, key, ["weekly_check"], "succeeded"),
            }
    return out


DASHBOARD = "/connections" if settings.hosted else "http://localhost:3000/connections"


@app.get("/google/status")
def google_status():
    return google_signin.status()


@app.get("/google/connect")
def google_connect():
    """Sends you to Google's own sign-in page; your password never passes through here."""
    try:
        return RedirectResponse(google_signin.start())
    except google_signin.SignInError as exc:
        return RedirectResponse(f"{DASHBOARD}?{urlencode({'google': 'error', 'why': str(exc)})}")


@app.get("/google/callback")
def google_callback(later: BackgroundTasks, state: str = "", code: str = "", error: str = ""):
    if error or not code:
        why = "You cancelled on Google's page" if error == "access_denied" else f"Google didn't sign you in ({error or 'no code'})"
        return RedirectResponse(f"{DASHBOARD}?{urlencode({'google': 'error', 'why': why})}")
    try:
        email = google_signin.finish(state, code)
    except google_signin.SignInError as exc:
        return RedirectResponse(f"{DASHBOARD}?{urlencode({'google': 'error', 'why': str(exc)})}")
    for key, biz in BUSINESSES.items():  # fetch the numbers straight away
        if biz.get("site"):
            later.add_task(execute_run, create_run(key, "analytics"))
    return RedirectResponse(f"{DASHBOARD}?{urlencode({'google': 'connected', 'email': email})}")


@app.post("/google/disconnect")
def google_disconnect():
    google_signin.sign_out()
    return google_signin.status()


@app.get("/costs")
def costs():
    """AI use: money and tokens this month, by business and agent, and tokens since the start."""
    month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    used = func.coalesce(func.sum(Run.input_tokens + Run.output_tokens), 0)
    with SessionLocal() as db:
        all_tokens, all_cost = db.execute(select(used, func.coalesce(func.sum(Run.cost_usd), 0))).one()
        models = db.execute(select(Run.model, func.count(Run.id)).where(Run.model.is_not(None))
                            .group_by(Run.model).order_by(func.max(Run.started_at).desc())).all()
        rows = db.execute(
            select(Run.business, Run.agent, func.count(Run.id), func.sum(Run.cost_usd), used)
            .where(Run.started_at >= month_start)
            .group_by(Run.business, Run.agent)
        ).all()
    breakdown = [
        {"business": b, "agent": a, "runs": n, "cost_usd": round(c or 0, 4), "tokens": t} for b, a, n, c, t in rows
    ]
    total = round(sum(r["cost_usd"] for r in breakdown), 4)
    return {
        "month_total_usd": total,
        "month_tokens": sum(r["tokens"] for r in breakdown),
        "all_tokens": all_tokens,
        "all_total_usd": round(all_cost, 4),
        "provider": settings.llm_provider,
        "model": model_for("smart"),
        "models_used": [{"model": m, "runs": n} for m, n in models],  # the newest first
        "budget_usd": settings.monthly_budget_usd,
        "budget_left_usd": round(max(settings.monthly_budget_usd - total, 0), 4),
        "breakdown": breakdown,
    }


if settings.hosted:
    UI = Path("ui").resolve()  # the dashboard's pages, built by website.py

    @app.get("/{path:path}")  # last, so every endpoint above comes first
    def page(path: str):
        file = next((f for f in (UI / (path or "index.html"), UI / f"{path}.html") if f.is_file() and f.resolve().is_relative_to(UI)), None)
        if not file:
            return FileResponse(UI / "404.html", 404)
        lasting = path.startswith("_next/static/")  # these names change with their content
        return FileResponse(file, headers={"Cache-Control": "private, max-age=31536000, immutable"} if lasting else None)
