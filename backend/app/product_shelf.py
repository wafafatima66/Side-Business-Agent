"""My Product Shelf's sellers, shops and products (docs/product-shelf-api.md).

Only the website's own server calls this, with the site's X-Api-Key. A seller proves who they are with X-Session, the
token their browser keeps in a cookie, so the key alone doesn't open anyone's shop. Photos stay in Vercel's storage.
"""
import hashlib
import re
import secrets
import unicodedata
from datetime import datetime, timedelta
from typing import Annotated

import bcrypt
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError

from .answers import AppRoute
from .config import Settings
from .db import SessionLocal, ShelfProduct, ShelfRequest, ShelfSession, ShelfShop, ShelfUser
from .public_api import EMAIL, _admin, _too_many

SHELF = "/api/v1/product-shelf"
MAX_PRODUCTS = 10  # for one shop
SESSION_DAYS = 30
TRIES_PER_MINUTE = 10  # logins with one email address
OURS = "s_"  # how ids made here start; the ones from Neon start with c (import_product_shelf.py)
# Addresses of the website itself, so no shop can have them
RESERVED = {"dashboard", "login", "signup", "demo", "preview", "media", "api", "admin", "blog", "contact", "_next", "static", "public",
            "about", "help", "terms", "privacy", "favicon.ico"}
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{1,38}[a-z0-9]")
# Our own Vercel Blob store, or the short name of a photo on the developer's computer
PHOTO = r"^(https://[a-z0-9-]+\.public\.blob\.vercel-storage\.com/[A-Za-z0-9/_-]+\.jpg|[a-f0-9]{20})?$"


def _no(status: int, code: str, error: str) -> HTTPException:
    return HTTPException(status, {"code": code, "error": error})


def _key(x_api_key: str = Header("")):
    key = Settings().product_shelf_api_key.strip()
    if not key:
        raise _no(503, "key", "Product Shelf isn't set up yet: add PRODUCT_SHELF_API_KEY to .env")
    if not secrets.compare_digest(x_api_key.encode(), key.encode()):
        raise _no(401, "key", "Wrong or missing X-Api-Key")


router = APIRouter(prefix=SHELF, tags=["product-shelf"], route_class=AppRoute, dependencies=[Depends(_key)])
owner = APIRouter(prefix=SHELF, tags=["product-shelf dashboard"], dependencies=[Depends(_admin)])


def _sha(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _seller(x_session: str = Header("")) -> str:
    """The id of the seller who is signed in."""
    with SessionLocal() as db:
        user_id = db.scalar(select(ShelfSession.user_id).where(ShelfSession.token_hash == _sha(x_session), ShelfSession.expires_at > datetime.utcnow()))
    if not user_id:
        raise _no(401, "signed_out", "Please log in.")
    return user_id


Seller = Annotated[str, Depends(_seller)]


# --- What the website may send ---

def _clean(value):
    """PostgreSQL can't keep the character with number 0."""
    return value.replace("\x00", "").strip() if isinstance(value, str) else value


def Words(most: int):  # noqa: N802 (used like a type)
    return Annotated[str, BeforeValidator(_clean), Field(max_length=most)]


class Account(BaseModel):
    email: Words(320)
    password: str = Field(max_length=1000)


class ShopIn(BaseModel):
    """Whatever is left out stays as it is."""
    name: Words(80) = ""
    description: Words(600) = ""
    instagram: Words(120) = ""
    facebook: Words(120) = ""
    whatsapp: Words(40) = ""
    messenger: Words(120) = ""
    currency: str = Field("USD", pattern=r"^[A-Z]{3}$")
    template: str = Field("fresh", pattern=r"^[a-z0-9-]{1,32}$")
    slug: Words(60) = ""


class ProductIn(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    name: Words(120) = ""
    code: Words(40) = ""
    price: float | None = Field(None, ge=0, lt=1e10)
    image: str = Field("", max_length=300, pattern=PHOTO)
    width: int = Field(0, ge=0, le=20_000)
    height: int = Field(0, ge=0, le=20_000)


class MoreIn(BaseModel):
    email: Words(320)
    wanted: Words(40) = ""
    note: Words(1000) = ""


# --- What it gets back: the same names as in the website's code ---

def _utc(time: datetime) -> str:
    return time.isoformat(timespec="milliseconds") + "Z"


def _shop(s: ShelfShop) -> dict:
    return {"id": s.id, "slug": s.slug, "slugCustom": s.slug_custom, "name": s.name, "description": s.description, "instagram": s.instagram,
            "facebook": s.facebook, "whatsapp": s.whatsapp, "messenger": s.messenger, "template": s.template, "currency": s.currency,
            "createdAt": _utc(s.created_at), "updatedAt": _utc(s.updated_at)}


def _product(p: ShelfProduct) -> dict:
    return {"id": p.id, "name": p.name, "code": p.code, "price": p.price, "image": p.image, "width": p.width, "height": p.height, "createdAt": _utc(p.created_at)}


def _products(db, shop: ShelfShop) -> list[dict]:
    q = select(ShelfProduct).where(ShelfProduct.shop_id == shop.id).order_by(ShelfProduct.created_at.desc(), ShelfProduct.id.desc())
    return [_product(p) for p in db.scalars(q)]


# --- Accounts ---

def _id() -> str:
    return OURS + secrets.token_hex(12)


def _bytes(password: str) -> bytes:
    return password.encode()[:72]  # bcrypt reads no further, and the website's bcryptjs cut it off there too


def _start_session(db, user_id: str) -> dict:
    token, now = secrets.token_hex(32), datetime.utcnow()
    expires = now + timedelta(days=SESSION_DAYS)
    db.execute(delete(ShelfSession).where(ShelfSession.expires_at < now))
    db.add(ShelfSession(id=_id(), token_hash=_sha(token), user_id=user_id, expires_at=expires))
    return {"token": token, "expiresAt": _utc(expires)}


def slugify(text: str) -> str:
    text = re.sub(r"[\u0300-\u036f'’]", "", unicodedata.normalize("NFKD", text.lower()))
    slug = re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:40].rstrip("-")
    return slug if len(slug) >= 3 else ""


def _free_slug(db, base: str, shop_id: str = "") -> str:
    """The base, or base-2, base-3... until nobody else has it."""
    root = base if base and base not in RESERVED else "shop"
    slug, n = root, 1
    while db.scalar(select(ShelfShop.id).where(ShelfShop.slug == slug, ShelfShop.id != shop_id)):
        n += 1
        slug = f"{root}-{n}"
    return slug


def _again(work):
    """Runs work(db). When someone else took the same address or email in the same moment, looks once more."""
    for left in (2, 1, 0):
        with SessionLocal() as db:
            try:
                return work(db)
            except IntegrityError:
                if not left:
                    raise


def _new_shop(db, user: ShelfUser) -> ShelfShop:
    now = datetime.utcnow()
    shop = ShelfShop(id=_id(), user_id=user.id, slug=_free_slug(db, slugify(user.email.split("@")[0])), created_at=now, updated_at=now)
    db.add(shop)
    db.flush()
    return shop


@router.post("/signup", status_code=201)
def signup(body: Account) -> dict:
    email = body.email.lower()
    if not EMAIL.match(email):
        raise _no(400, "email", "Please enter a valid email.")
    if len(body.password) < 6:
        raise _no(400, "password", "The password needs 6 characters or more.")
    password_hash = bcrypt.hashpw(_bytes(body.password), bcrypt.gensalt(10)).decode()

    def work(db):
        if db.scalar(select(ShelfUser.id).where(ShelfUser.email == email)):
            raise _no(409, "exists", "There is already an account with this email.")
        user = ShelfUser(id=_id(), email=email, password_hash=password_hash)
        db.add(user)
        db.flush()
        _new_shop(db, user)
        session = _start_session(db, user.id)
        db.commit()
        return session
    return _again(work)


@router.post("/login")
def login(body: Account) -> dict:
    email = body.email.lower()
    if _too_many(f"shelf login {email}", TRIES_PER_MINUTE):
        raise _no(429, "too_many", "Too many tries. Wait a minute, then try again.")
    with SessionLocal() as db:
        user = db.scalar(select(ShelfUser).where(ShelfUser.email == email))
        if not user or not bcrypt.checkpw(_bytes(body.password), user.password_hash.encode()):
            raise _no(401, "login", "The email or password isn't right.")
        session = _start_session(db, user.id)
        db.commit()
        return session


@router.post("/logout")
def logout(x_session: str = Header("")) -> dict:
    with SessionLocal() as db:
        db.execute(delete(ShelfSession).where(ShelfSession.token_hash == _sha(x_session)))
        db.commit()
    return {"success": True}


# --- The seller's own shop ---

def _mine(db, user_id: str) -> ShelfShop:
    """The seller's shop, locked until the work is done, so two requests at once can't pass the product limit."""
    shop = db.scalar(select(ShelfShop).where(ShelfShop.user_id == user_id).with_for_update())
    return shop or _new_shop(db, db.get(ShelfUser, user_id))


def _count(db, shop: ShelfShop) -> int:
    return db.scalar(select(func.count(ShelfProduct.id)).where(ShelfProduct.shop_id == shop.id))


@router.get("/me")
def me(user_id: Seller) -> dict:
    """Everything the seller's dashboard needs, in one request."""
    def work(db):
        user = db.get(ShelfUser, user_id)
        shop = db.scalar(select(ShelfShop).where(ShelfShop.user_id == user_id))
        if not shop:
            shop = _new_shop(db, user)
            db.commit()
        return {"user": {"id": user.id, "email": user.email}, "shop": _shop(shop), "products": _products(db, shop), "maxProducts": MAX_PRODUCTS}
    return _again(work)


@router.put("/me/shop")
def change_shop(body: ShopIn, user_id: Seller) -> dict:
    given = body.model_dump(exclude_unset=True)
    wanted = given.pop("slug", "").lower()

    def work(db):
        shop = _mine(db, user_id)
        if wanted and wanted != shop.slug:
            if len(wanted) < 3:
                raise _no(400, "address_short", "The address needs 3 characters or more.")
            if not SLUG.fullmatch(wanted) or wanted in RESERVED or db.scalar(select(ShelfShop.id).where(ShelfShop.slug == wanted)):
                raise _no(400, "address", "This address can't be used, or someone else has it.")
            shop.slug, shop.slug_custom = wanted, True
        elif given.get("name") and not shop.slug_custom and not _count(db, shop) and (auto := slugify(given["name"])):
            # The address follows the name only while nothing can have been shared: with products it stays as it is
            shop.slug = _free_slug(db, auto, shop.id)
        for name, value in given.items():
            setattr(shop, name, value)
        shop.updated_at = datetime.utcnow()
        db.commit()
        return {"shop": _shop(shop)}
    return _again(work)


@router.post("/me/products", status_code=201)
def add_product(body: ProductIn, user_id: Seller) -> dict:
    with SessionLocal() as db:
        shop = _mine(db, user_id)
        if _count(db, shop) >= MAX_PRODUCTS:
            raise _no(403, "limit", f"A shop can have {MAX_PRODUCTS} products.")
        shop.updated_at = datetime.utcnow()
        product = ShelfProduct(id=_id(), shop_id=shop.id, created_at=shop.updated_at, **body.model_dump())
        db.add(product)
        db.commit()
        return {"product": _product(product)}


def _own_product(db, user_id: str, product_id: str) -> ShelfProduct:
    shop = _mine(db, user_id)
    product = db.scalar(select(ShelfProduct).where(ShelfProduct.id == product_id.replace("\x00", ""), ShelfProduct.shop_id == shop.id))
    if not product:
        raise _no(404, "not_found", "This product doesn't exist.")
    shop.updated_at = datetime.utcnow()
    return product


@router.put("/me/products/{product_id}")
def change_product(product_id: str, body: ProductIn, user_id: Seller) -> dict:
    """Whatever is left out stays as it is. unusedImage: a photo that was replaced, for the website to delete."""
    with SessionLocal() as db:
        product = _own_product(db, user_id, product_id)
        before = product.image
        for name, value in body.model_dump(exclude_unset=True).items():
            setattr(product, name, value)
        db.commit()
        return {"product": _product(product), "unusedImage": before if before != product.image else ""}


@router.delete("/me/products/{product_id}")
def delete_product(product_id: str, user_id: Seller) -> dict:
    with SessionLocal() as db:
        product = _own_product(db, user_id, product_id)
        db.delete(product)
        db.commit()
        return {"success": True, "unusedImage": product.image}


@router.post("/me/requests", status_code=201)
def ask_for_more(body: MoreIn, user_id: Seller) -> dict:
    """A seller who wants more products than the limit."""
    if not EMAIL.match(body.email):
        raise _no(400, "email", "Please enter a valid email.")
    with SessionLocal() as db:
        shop = _mine(db, user_id)
        db.add(ShelfRequest(id=_id(), user_id=user_id, email=body.email.lower(), shop_name=shop.name, shop_slug=shop.slug, wanted=body.wanted, note=body.note))
        db.commit()
    return {"success": True}


# --- Public pages ---

@router.get("/shops")
def shops_with_products() -> dict:
    """For the sitemap: only galleries that have something in them."""
    with SessionLocal() as db:
        q = select(ShelfShop.slug, ShelfShop.updated_at).where(ShelfShop.id.in_(select(ShelfProduct.shop_id))).order_by(ShelfShop.updated_at.desc()).limit(5000)
        return {"shops": [{"slug": slug, "updatedAt": _utc(at)} for slug, at in db.execute(q)]}


@router.get("/shops/{slug}")
def gallery(slug: str) -> dict:
    with SessionLocal() as db:
        shop = db.scalar(select(ShelfShop).where(ShelfShop.slug == slug.lower().replace("\x00", "")))
        if not shop:
            raise _no(404, "not_found", "There is no shop here.")
        return {"shop": _shop(shop), "products": _products(db, shop)}


# --- The dashboard ---

@owner.get("/sellers")
def sellers(search: str = Query("", max_length=200), limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)) -> dict:
    """The newest sellers first, and everyone who asked for more products."""
    U, S = ShelfUser, ShelfShop
    text = _clean(search)
    where = [or_(U.email.icontains(text, autoescape=True), S.name.icontains(text, autoescape=True), S.slug.icontains(text, autoescape=True))] if text else []
    made = select(func.count(ShelfProduct.id)).where(ShelfProduct.shop_id == S.id).correlate(S).scalar_subquery()
    q = (select(U.id, U.email, U.created_at.label("joined"), S.name, S.slug, S.template, S.updated_at.label("changed"), made.label("products"))
         .outerjoin(S, S.user_id == U.id).where(*where).order_by(U.created_at.desc(), U.id).limit(limit).offset(offset))
    with SessionLocal() as db:
        def count(column, *only):
            return db.scalar(select(func.count(column)).where(*only))
        return {
            "sellers": count(U.id), "new_this_week": count(U.id, U.created_at >= datetime.utcnow() - timedelta(days=7)),
            "with_products": db.scalar(select(func.count(ShelfProduct.shop_id.distinct()))), "products": count(ShelfProduct.id), "max_products": MAX_PRODUCTS,
            "found": db.scalar(select(func.count(U.id)).outerjoin(S, S.user_id == U.id).where(*where)),
            "people": [dict(r) for r in db.execute(q).mappings()],
            "requests": [r.to_dict() for r in db.scalars(select(ShelfRequest).order_by(ShelfRequest.created_at.desc()).limit(100))],
        }
