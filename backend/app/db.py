"""Database models. Every run, piece of content, review finding and metric is kept, never overwritten."""
import os
from contextlib import contextmanager
from datetime import datetime

from sqlalchemy import JSON, BigInteger, DateTime, Float, ForeignKey, Integer, LargeBinary, String, Text, UniqueConstraint, URL, create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from .config import settings

if settings.db_name:
    _url = URL.create("postgresql+psycopg", settings.db_user, settings.db_password, settings.db_host, settings.db_port, settings.db_name)
else:  # hosts often give postgres://...; SQLAlchemy needs the driver's name in it
    _url = settings.database_url.replace("postgres://", "postgresql://", 1).replace("postgresql://", "postgresql+psycopg://", 1)
_is_sqlite = str(_url).startswith("sqlite")
engine = create_engine(
    _url,
    connect_args={"check_same_thread": False} if _is_sqlite else {},
    pool_pre_ping=True,  # a host may close idle connections
    hide_parameters=True,  # a failed query must not put messages or journal pages in the log
)
if _is_sqlite:
    @event.listens_for(engine, "connect")
    def _foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")  # PostgreSQL always checks these
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    def to_dict(self) -> dict:
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class Run(Base):
    """One agent run: what ran, how it went, and what it cost."""
    __tablename__ = "runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    business: Mapped[str] = mapped_column(String(64), index=True)
    agent: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(16), default="running")  # running | succeeded | failed
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cache_read_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    latency_s: Mapped[float] = mapped_column(Float, default=0.0)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ContentItem(Base):
    """Something an agent made: an Instagram post, a blog post, a video."""
    __tablename__ = "content_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    business: Mapped[str] = mapped_column(String(64), index=True)
    kind: Mapped[str] = mapped_column(String(32))  # instagram_post | blog_post | video
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    alt_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    hashtags: Mapped[list | None] = mapped_column(JSON, nullable=True)
    media_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    external_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending | approved | posted | rejected
    score: Mapped[float | None] = mapped_column(Float, nullable=True)  # LLM judge score (Phase 3)
    extra: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ReviewFinding(Base):
    """One finding from the weekly Business Review. Open items are re-checked the next week."""
    __tablename__ = "review_findings"
    id: Mapped[int] = mapped_column(primary_key=True)
    business: Mapped[str] = mapped_column(String(64), index=True)
    week: Mapped[str] = mapped_column(String(16), index=True)  # e.g. 2026-W51
    severity: Mapped[str] = mapped_column(String(8), default="medium")  # high | medium | low
    finding: Mapped[str] = mapped_column(Text)
    suggestion: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(8), default="open")  # open | done
    source: Mapped[str] = mapped_column(String(32), default="chrome_review")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class TaskEvent(Base):
    """One step in the history of a to-do (tasks.py)."""
    __tablename__ = "task_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(Integer, index=True)
    action: Mapped[str] = mapped_column(String(16))  # found | fixed | reopened | ignored
    by: Mapped[str] = mapped_column(String(8))  # you | check
    at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Connection(Base):
    """Whether a platform's private numbers can be read for a business."""
    __tablename__ = "connections"
    id: Mapped[int] = mapped_column(primary_key=True)
    business: Mapped[str] = mapped_column(String(64), index=True)
    platform: Mapped[str] = mapped_column(String(32))
    label: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16))  # connected | setup | error
    detail: Mapped[str] = mapped_column(Text, default="")


class Metric(Base):
    """One number on one day, e.g. Instagram reach or Search Console clicks."""
    __tablename__ = "metrics"
    id: Mapped[int] = mapped_column(primary_key=True)
    business: Mapped[str] = mapped_column(String(64), index=True)
    source: Mapped[str] = mapped_column(String(32))  # instagram | search_console | google_analytics | play
    name: Mapped[str] = mapped_column(String(64))
    value: Mapped[float] = mapped_column(Float)
    date: Mapped[str] = mapped_column(String(10), index=True)  # YYYY-MM-DD


class Breakdown(Base):
    """The newest list behind a number, e.g. visitors per country. Each update replaces the one before."""
    __tablename__ = "breakdowns"
    __table_args__ = (UniqueConstraint("business", "name"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    business: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(64))
    rows: Mapped[list] = mapped_column(JSON)  # [{"label", "value", "before"}], highest first


# Name in the API (and in Code Craft Space's blog-posts.json) -> column
POST_FIELDS = {"slug": "slug", "title": "title", "description": "description", "author": "author", "date": "date",
               "readTime": "read_time", "category": "category", "excerpt": "excerpt", "meta": "meta",
               "keywords": "keywords", "faq": "faq", "content": "content"}


class BlogPost(Base):
    """A published post. Websites read these through public_api.py; unpublishing removes the row."""
    __tablename__ = "blog_posts"
    __table_args__ = (UniqueConstraint("business", "slug"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    business: Mapped[str] = mapped_column(String(64), index=True)
    slug: Mapped[str] = mapped_column(String(200))
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    author: Mapped[str | None] = mapped_column(String(128), nullable=True)
    date: Mapped[str] = mapped_column(String(10), index=True)  # YYYY-MM-DD
    updated: Mapped[str] = mapped_column(String(10))
    read_time: Mapped[str | None] = mapped_column(String(32), nullable=True)
    category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    meta: Mapped[str | None] = mapped_column(String(128), nullable=True)
    keywords: Mapped[list | None] = mapped_column(JSON, nullable=True)
    faq: Mapped[list | None] = mapped_column(JSON, nullable=True)
    content: Mapped[str] = mapped_column(Text)  # HTML

    def public(self, full: bool = True) -> dict:
        out = {key: getattr(self, col) for key, col in POST_FIELDS.items() if full or key not in ("content", "faq")}
        out["keywords"] = out["keywords"] or []
        if full:
            out["faq"] = out["faq"] or []
        return {**out, "updated": self.updated}


class ContactMessage(Base):
    """A message from a website's contact form."""
    __tablename__ = "contact_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    business: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    email: Mapped[str] = mapped_column(String(320))
    phone: Mapped[str] = mapped_column(String(40), default="")
    company: Mapped[str] = mapped_column(String(200), default="")
    package: Mapped[str] = mapped_column(String(200), default="")
    timeline: Mapped[str] = mapped_column(String(200), default="")
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(8), default="new")  # new | read
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    # Only Patchlet sends these (patchlet.py). Empty on older messages. init_db adds the columns to an older table.
    kind: Mapped[str | None] = mapped_column(String(16), nullable=True)  # question | problem | idea
    source: Mapped[str | None] = mapped_column(String(16), nullable=True)  # website | app
    app_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    device: Mapped[str | None] = mapped_column(String(200), nullable=True)
    uid: Mapped[str | None] = mapped_column(String(128), nullable=True)


class PatchletUser(Base):
    """Someone with a Patchlet account. Firebase does the login; there are no passwords here."""
    __tablename__ = "patchlet_users"
    uid: Mapped[str] = mapped_column(String(128), primary_key=True)  # the Firebase user ID
    email: Mapped[str] = mapped_column(String(320), default="")
    name: Mapped[str] = mapped_column(String(200), default="")
    avatar: Mapped[str | None] = mapped_column(Text, nullable=True)  # data:image/...;base64,...
    page_order: Mapped[list] = mapped_column(JSON, default=list)
    nickname: Mapped[str | None] = mapped_column(String(20), nullable=True)
    nickname_key: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=True)  # the nickname in lower case, so Ana and ANA can't both exist
    on_leaderboard: Mapped[bool] = mapped_column(default=False)
    nickname_blocked: Mapped[bool] = mapped_column(default=False)
    current_streak: Mapped[int] = mapped_column(Integer, default=0)  # the run that ends on last_day; over once last_day is before yesterday
    longest_streak: Mapped[int] = mapped_column(Integer, default=0)
    total_days: Mapped[int] = mapped_column(Integer, default=0)
    last_day: Mapped[str | None] = mapped_column(String(10), nullable=True)  # YYYY-MM-DD
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


def _person(**kw):
    return mapped_column(String(128), ForeignKey("patchlet_users.uid", ondelete="CASCADE"), **kw)


class PatchletPage(Base):
    """One journal page: a picture, or the items of a page saved by an old app version. Private to its owner."""
    __tablename__ = "patchlet_pages"
    uid: Mapped[str] = _person(primary_key=True)
    page_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(8), default="day")  # cover | day | back
    date: Mapped[str | None] = mapped_column(String(10), nullable=True)  # YYYY-MM-DD
    updated: Mapped[int] = mapped_column(BigInteger, default=0)  # milliseconds, from the person's device
    meta: Mapped[dict] = mapped_column(JSON, default=dict)
    picture: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    items: Mapped[list | None] = mapped_column(JSON(none_as_null=True), nullable=True)


class PatchletDay(Base):
    """A day on which a person made a page. Streaks are counted from these."""
    __tablename__ = "patchlet_days"
    uid: Mapped[str] = _person(primary_key=True)
    day: Mapped[str] = mapped_column(String(10), primary_key=True, index=True)  # the person's own date, YYYY-MM-DD
    pages_made: Mapped[int] = mapped_column(Integer, default=1)


class PatchletDownload(Base):
    """One time a person saved, printed or shared pages. The app's event_id keeps a resent one from counting twice."""
    __tablename__ = "patchlet_downloads"
    __table_args__ = (UniqueConstraint("uid", "event_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[str] = _person()
    event_id: Mapped[str] = mapped_column(String(64))
    day: Mapped[str] = mapped_column(String(10), index=True)
    at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    kind: Mapped[str] = mapped_column(String(8))  # image | pdf | book | print | share
    pages: Mapped[int] = mapped_column(Integer, default=1)


class ShelfUser(Base):
    """A seller with a My Product Shelf account (product_shelf.py)."""
    __tablename__ = "shelf_users"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)  # lower case
    password_hash: Mapped[str] = mapped_column(String(100))  # bcrypt
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ShelfSession(Base):
    """A seller who is signed in. The token itself is only in their browser's cookie."""
    __tablename__ = "shelf_sessions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)  # sha256
    user_id: Mapped[str] = mapped_column(ForeignKey("shelf_users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)


class ShelfShop(Base):
    """A seller's gallery, at my-product-shelf.vercel.app/{slug}."""
    __tablename__ = "shelf_shops"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("shelf_users.id", ondelete="CASCADE"), unique=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True)
    slug_custom: Mapped[bool] = mapped_column(default=False)  # the seller chose it, so it no longer follows the name
    name: Mapped[str] = mapped_column(String(80), default="")
    description: Mapped[str] = mapped_column(String(600), default="")
    instagram: Mapped[str] = mapped_column(String(120), default="")
    facebook: Mapped[str] = mapped_column(String(120), default="")
    whatsapp: Mapped[str] = mapped_column(String(40), default="")
    messenger: Mapped[str] = mapped_column(String(120), default="")
    template: Mapped[str] = mapped_column(String(32), default="fresh")
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)  # also when its products change


class ShelfProduct(Base):
    """A product in a gallery. The photo itself is in Vercel's storage."""
    __tablename__ = "shelf_products"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    shop_id: Mapped[str] = mapped_column(ForeignKey("shelf_shops.id", ondelete="CASCADE"), index=True)
    image: Mapped[str] = mapped_column(String(300), default="")
    width: Mapped[int] = mapped_column(Integer, default=0)
    height: Mapped[int] = mapped_column(Integer, default=0)
    name: Mapped[str] = mapped_column(String(120), default="")
    code: Mapped[str] = mapped_column(String(40), default="")
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ShelfRequest(Base):
    """A seller who wants more products than the limit. Kept even when the account is gone."""
    __tablename__ = "shelf_requests"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(40))
    email: Mapped[str] = mapped_column(String(320))
    shop_name: Mapped[str] = mapped_column(String(80), default="")
    shop_slug: Mapped[str] = mapped_column(String(60), default="")
    wanted: Mapped[str] = mapped_column(String(40), default="")
    note: Mapped[str] = mapped_column(String(1000), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Product(Base):
    """Something a business bought to sell (shop.py)."""
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    business: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(200))
    total_cost: Mapped[float] = mapped_column(Float)  # for all pieces together
    quantity: Mapped[int] = mapped_column(Integer)
    sale_price: Mapped[float] = mapped_column(Float)  # for one piece


class Sale(Base):
    """Money that came in, from a product or something else."""
    __tablename__ = "sales"
    id: Mapped[int] = mapped_column(primary_key=True)
    business: Mapped[str] = mapped_column(String(64), index=True)
    product_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    amount: Mapped[float] = mapped_column(Float)
    date: Mapped[str] = mapped_column(String(10))
    note: Mapped[str] = mapped_column(String(300), default="")


class LoginFailure(Base):
    """A recent wrong password on the online dashboard, to stop guessing (see login.py)."""
    __tablename__ = "login_failures"
    id: Mapped[int] = mapped_column(primary_key=True)
    address: Mapped[str] = mapped_column(String(64), index=True)
    at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


LOCKS = {"tables": 7301, "checks": 7302}


@contextmanager
def only_one(name: str, wait: bool = False):
    """The web host runs the app in several processes. Yields True in just one of them at a time."""
    if engine.dialect.name != "postgresql":
        yield True
        return
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        got = conn.scalar(text(f"SELECT {'pg_advisory_lock' if wait else 'pg_try_advisory_lock'}({LOCKS[name]})")) is not False
        try:
            yield got
        finally:
            if got:
                conn.execute(text(f"SELECT pg_advisory_unlock({LOCKS[name]})"))


def init_db() -> None:
    if _is_sqlite:
        os.makedirs("./data", exist_ok=True)
    os.makedirs(settings.media_dir, exist_ok=True)
    with only_one("tables", wait=True):
        Base.metadata.create_all(engine)
        _add_columns()


# Columns that joined a table after it was first made online. Only added, always empty at first, never changed or dropped.
ADDED = {"contact_messages": ["kind", "source", "app_version", "device", "uid"]}


def _add_columns() -> None:
    for name, columns in ADDED.items():
        with engine.begin() as conn:
            conn.execute(text(f"SELECT 1 FROM {name} LIMIT 1"))  # makes SQLite read the table's newest shape first
            there = {c["name"] for c in inspect(conn).get_columns(name)}
            for column in columns:
                if column not in there:
                    kind = Base.metadata.tables[name].c[column].type.compile(engine.dialect)
                    conn.execute(text(f"ALTER TABLE {name} ADD COLUMN {column} {kind}"))
