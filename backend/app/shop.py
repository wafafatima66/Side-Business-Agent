"""What a business buys and sells: its products, and the money they bring in. For businesses with "shop" on.

Kept in the online database, like the contact messages, so every computer shows the same numbers. Only the dashboard
uses these endpoints (X-Admin-Key).
"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from .businesses import BUSINESSES
from .db import Product, Sale, SessionLocal
from .public_api import _admin

router = APIRouter(prefix="/api/v1/{site}/shop", tags=["shop"], dependencies=[Depends(_admin)])
MONEY = dict(ge=0, le=100_000_000, allow_inf_nan=False)


class ProductIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=200)
    total_cost: float = Field(**MONEY)  # for all pieces together
    quantity: int = Field(ge=1, le=1_000_000)
    sale_price: float = Field(**MONEY)  # for one piece


class SaleIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    product_id: int | None = None  # empty for other income
    quantity: int = Field(1, ge=1, le=1_000_000)
    amount: float = Field(gt=0, le=100_000_000, allow_inf_nan=False)  # the money received for the whole sale
    date: date
    note: str = Field("", max_length=300)


def _shop(site: str) -> None:
    if not BUSINESSES.get(site, {}).get("shop"):
        raise HTTPException(404, "Not found")


def _row(db, model, site: str, row_id: int, lock: bool = False):
    q = select(model).where(model.id == row_id, model.business == site)
    row = db.scalar(q.with_for_update() if lock else q)
    if not row:
        raise HTTPException(404, "Not found")
    return row


def _sold(db, product_id: int) -> int:
    return db.scalar(select(func.coalesce(func.sum(Sale.quantity), 0)).where(Sale.product_id == product_id))


@router.get("")
def overview(site: str) -> dict:
    _shop(site)
    with SessionLocal() as db:
        sales = [s.to_dict() for s in db.scalars(select(Sale).where(Sale.business == site).order_by(Sale.date.desc(), Sale.id.desc()))]
        products = [p.to_dict() for p in db.scalars(select(Product).where(Product.business == site).order_by(Product.id))]
    for p in products:
        mine = [s for s in sales if s["product_id"] == p["id"]]
        p.update(sold=sum(s["quantity"] for s in mine), earned=round(sum(s["amount"] for s in mine), 2))
    return {"products": products, "sales": sales}


@router.post("/products")
def add_product(site: str, body: ProductIn) -> dict:
    _shop(site)
    with SessionLocal() as db:
        product = Product(business=site, **body.model_dump())
        db.add(product)
        db.commit()
        return product.to_dict()


@router.post("/products/{product_id}")
def change_product(site: str, product_id: int, body: ProductIn) -> dict:
    with SessionLocal() as db:
        product = _row(db, Product, site, product_id, lock=True)
        if body.quantity < (sold := _sold(db, product_id)):
            raise HTTPException(400, f"You already sold {sold}, so the quantity can't be lower")
        for key, value in body.model_dump().items():
            setattr(product, key, value)
        db.commit()
        return product.to_dict()


@router.delete("/products/{product_id}")
def delete_product(site: str, product_id: int) -> dict:
    with SessionLocal() as db:
        product = _row(db, Product, site, product_id, lock=True)
        if _sold(db, product_id):
            raise HTTPException(400, "This product has sales. Delete those first")
        db.delete(product)
        db.commit()
        return {"deleted": product_id}


@router.post("/sales")
def add_sale(site: str, body: SaleIn) -> dict:
    _shop(site)
    with SessionLocal() as db:
        if body.product_id is not None:
            product = _row(db, Product, site, body.product_id, lock=True)  # locked, so two sales can't take the last piece
            left = product.quantity - _sold(db, product.id)
            if body.quantity > left:
                raise HTTPException(400, f"Only {left} left of {product.name}" if left else f"{product.name} is sold out")
        sale = Sale(business=site, **{**body.model_dump(), "date": body.date.isoformat()})
        db.add(sale)
        db.commit()
        return sale.to_dict()


@router.delete("/sales/{sale_id}")
def delete_sale(site: str, sale_id: int) -> dict:
    with SessionLocal() as db:
        db.delete(_row(db, Sale, site, sale_id))
        db.commit()
        return {"deleted": sale_id}
