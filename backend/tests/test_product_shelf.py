"""Every endpoint of docs/product-shelf-api.md, who may use them, the dashboard's list and the copy from Neon."""
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import bcrypt
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app import import_product_shelf, product_shelf, public_api
from app.db import Base, SessionLocal, ShelfProduct, ShelfRequest, ShelfSession, ShelfShop, ShelfUser, engine, init_db
from app.main import app

API = "/api/v1/product-shelf"
KEY = {"X-Api-Key": "shelf-key-for-tests"}
ADMIN = {"X-Admin-Key": "admin-key-for-tests"}
PHOTO = "https://abc123.public.blob.vercel-storage.com/photos/0123456789abcdef0123.jpg"
SELLER = [("GET", "/me", None), ("PUT", "/me/shop", {"name": "X"}), ("POST", "/me/products", {"name": "X"}), ("PUT", "/me/products/p", {"name": "X"}),
          ("DELETE", "/me/products/p", None), ("POST", "/me/requests", {"email": "a@b.co"})]
OPEN = [("POST", "/signup", {"email": "a@b.co", "password": "secret1"}), ("POST", "/login", {"email": "a@b.co", "password": "secret1"}),
        ("POST", "/logout", None), ("GET", "/shops", None), ("GET", "/shops/ana", None)]


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Base.metadata.drop_all(engine)
        init_db()

    def setUp(self):
        with engine.begin() as conn:
            for table in reversed(Base.metadata.sorted_tables):
                conn.execute(table.delete())
        public_api._recent.clear()
        self.web = TestClient(app, base_url="https://testserver")

    def call(self, method, path, body=None, token=None, status=200, code=None, headers=KEY):
        got = self.web.request(method, API + path, json=body, headers={**headers, **({"X-Session": token} if token else {})})
        self.assertEqual(got.status_code, status, f"{method} {path}: {got.text[:300]}")
        if status >= 400:
            self.assertIs(got.json()["success"], False)
            self.assertTrue(got.json()["error"])
        if code:
            self.assertEqual(got.json()["code"], code)
        return got.json()

    def join(self, email="ana@example.com", password="secret1"):
        return self.call("POST", "/signup", {"email": email, "password": password}, status=201)["token"]


class Access(Case):
    def test_key_is_needed_everywhere(self):
        for method, path, body in SELLER + OPEN:
            for headers in ({}, {"X-Api-Key": "wrong"}, ADMIN, {"X-Api-Key": "ccs-key-for-tests"}):
                with self.subTest(path, headers=headers):
                    self.call(method, path, body, status=401, code="key", headers=headers)

    def test_key_alone_opens_no_shop(self):
        self.join()
        for method, path, body in SELLER:
            for token in (None, "wrong", "0" * 64):
                with self.subTest(path, token=token):
                    self.call(method, path, body, token, 401, "signed_out")

    def test_the_stored_hash_is_not_a_token(self):
        self.join()
        with SessionLocal() as db:
            stored = db.scalar(select(ShelfSession.token_hash))
        self.call("GET", "/me", token=stored, status=401, code="signed_out")

    def test_session_ends(self):
        token = self.join()
        with SessionLocal() as db:
            db.scalar(select(ShelfSession)).expires_at = datetime.utcnow() - timedelta(seconds=1)
            db.commit()
        self.call("GET", "/me", token=token, status=401, code="signed_out")

    def test_dashboard_list_is_private(self):
        for headers in ({}, KEY, {"X-Admin-Key": "wrong"}):
            self.assertEqual(self.web.get(API + "/sellers", headers=headers).status_code, 401)
        self.assertEqual(self.web.get("/product-shelf/sellers", headers=KEY).status_code, 401)

    def test_other_sellers_things_are_out_of_reach(self):
        ana, bob = self.join(), self.join("bob@example.com")
        mine = self.call("POST", "/me/products", {"name": "Mug", "image": PHOTO}, ana, 201)["product"]["id"]
        self.call("PUT", f"/me/products/{mine}", {"name": "Mine now"}, bob, 404, "not_found")
        self.call("DELETE", f"/me/products/{mine}", None, bob, 404, "not_found")
        self.assertEqual(self.call("GET", "/me", token=ana)["products"][0]["name"], "Mug")
        self.assertEqual(self.call("GET", "/me", token=bob)["products"], [])


class Accounts(Case):
    def test_signup_login_logout(self):
        token = self.join(" Ana@Example.com ")
        me = self.call("GET", "/me", token=token)
        self.assertEqual((me["user"]["email"], me["shop"]["slug"], me["shop"]["template"], me["shop"]["currency"], me["maxProducts"]), ("ana@example.com", "ana", "fresh", "USD", 10))
        other = self.call("POST", "/login", {"email": "ANA@example.com", "password": "secret1"})["token"]
        self.assertNotEqual(token, other)
        self.call("POST", "/logout", token=token)
        self.call("GET", "/me", token=token, status=401, code="signed_out")
        self.call("GET", "/me", token=other)

    def test_refused(self):
        self.join()
        for email in ("ana@example.com", "ANA@EXAMPLE.COM"):
            self.call("POST", "/signup", {"email": email, "password": "another"}, status=409, code="exists")
        for email in ("", "ana", "a@b", "a b@c.de"):
            self.call("POST", "/signup", {"email": email, "password": "secret1"}, status=400, code="email")
        self.call("POST", "/signup", {"email": "x@y.co", "password": "12345"}, status=400, code="password")
        self.call("POST", "/login", {"email": "ana@example.com", "password": "Secret1"}, status=401, code="login")
        self.call("POST", "/login", {"email": "nobody@example.com", "password": "secret1"}, status=401, code="login")
        self.call("POST", "/login", {"email": "a\x00@b.co", "password": "a\x00b"}, status=401, code="login")

    def test_nothing_secret_comes_back(self):
        token = self.join()
        self.call("POST", "/me/products", {"name": "Mug"}, token, 201)
        for got in (self.web.get(API + "/me", headers={**KEY, "X-Session": token}), self.web.get(API + "/shops/ana", headers=KEY), self.web.get(API + "/sellers", headers=ADMIN)):
            self.assertEqual(got.status_code, 200)
            for secret in ("$2b$", "password", token):
                self.assertNotIn(secret, got.text)
        self.assertNotIn("example.com", self.web.get(API + "/shops/ana", headers=KEY).text)

    def test_long_password(self):
        long = "é" * 60  # 120 bytes: bcrypt uses the first 72
        self.join(password=long)
        self.call("POST", "/login", {"email": "ana@example.com", "password": long})

    def test_guessing_is_slowed_down(self):
        self.join()
        for _ in range(10):
            self.call("POST", "/login", {"email": "ana@example.com", "password": "guess12"}, status=401, code="login")
        self.call("POST", "/login", {"email": "ana@example.com", "password": "secret1"}, status=429, code="too_many")
        self.call("POST", "/login", {"email": "bob@example.com", "password": "secret1"}, status=401, code="login")

    def test_same_signup_twice_at_once(self):
        def sign(email):
            return self.web.post(API + "/signup", json={"email": email, "password": "secret1"}, headers=KEY).status_code
        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(sorted(pool.map(sign, ["ana@example.com"] * 4)), [201, 409, 409, 409])


class Shops(Case):
    def test_address_follows_the_name_until_there_are_products(self):
        token = self.join()
        shop = lambda **body: self.call("PUT", "/me/shop", body, token)["shop"]  # noqa: E731
        self.assertEqual(shop(name="Café Zoë's Mugs!")["slug"], "cafe-zoes-mugs")
        self.assertEqual(shop(name="ধাকা")["slug"], "cafe-zoes-mugs")  # nothing usable in the name
        self.assertEqual(shop(name="Blog")["slug"], "shop")
        self.call("POST", "/me/products", {"name": "Mug"}, token, 201)
        got = shop(name="New name")
        self.assertEqual((got["slug"], got["slugCustom"]), ("shop", False))

    def test_chosen_address(self):
        ana, bob = self.join(), self.join("bob@example.com")
        got = self.call("PUT", "/me/shop", {"slug": "My-Mugs", "name": "Mugs"}, ana)["shop"]
        self.assertEqual((got["slug"], got["slugCustom"]), ("my-mugs", True))
        self.assertEqual(self.call("PUT", "/me/shop", {"name": "Else"}, ana)["shop"]["slug"], "my-mugs")
        self.call("PUT", "/me/shop", {"slug": "ab"}, bob, 400, "address_short")
        for slug in ("my-mugs", "login", "-abc", "abc-", "a b c", "x" * 41):
            self.call("PUT", "/me/shop", {"slug": slug}, bob, 400, "address")
        self.assertEqual(self.call("PUT", "/me/shop", {"slug": "", "name": "My mugs"}, bob)["shop"]["slug"], "my-mugs-2")

    def test_left_out_stays(self):
        token = self.join()
        self.call("PUT", "/me/shop", {"name": "Mugs", "description": "One\nTwo", "instagram": "@mugs", "currency": "EUR"}, token)
        got = self.call("PUT", "/me/shop", {"template": "bento"}, token)["shop"]
        self.assertEqual((got["name"], got["description"], got["instagram"], got["currency"], got["template"]), ("Mugs", "One\nTwo", "@mugs", "EUR", "bento"))

    def test_bad_values(self):
        token = self.join()
        for body in ({"name": "x" * 81}, {"description": "x" * 601}, {"currency": "usd"}, {"template": "../x"}, {"name": 5}):
            self.call("PUT", "/me/shop", body, token, 422)
        self.assertEqual(self.call("PUT", "/me/shop", {"name": "a\x00b"}, token)["shop"]["name"], "ab")

    def test_public_gallery_and_sitemap(self):
        token = self.join()
        self.join("empty@example.com")
        for name in ("First", "Second"):
            self.call("POST", "/me/products", {"name": name, "price": 9.5}, token, 201)
        got = self.call("GET", "/shops/ANA")
        self.assertEqual([p["name"] for p in got["products"]], ["Second", "First"])
        self.assertEqual([s["slug"] for s in self.call("GET", "/shops")["shops"]], ["ana"])
        self.call("GET", "/shops/nobody", status=404, code="not_found")
        self.call("GET", "/shops/a%00b", status=404, code="not_found")

    def test_seller_without_a_shop_gets_one(self):
        token = self.join()
        with engine.begin() as conn:
            conn.execute(ShelfShop.__table__.delete())
        self.assertEqual(self.call("GET", "/me", token=token)["shop"]["slug"], "ana")


class Products(Case):
    def test_add_change_delete(self):
        token = self.join()
        made = self.call("POST", "/me/products", {"name": " Mug ", "code": "M1", "price": 12.5, "image": PHOTO, "width": 800, "height": 600}, token, 201)["product"]
        self.assertEqual((made["name"], made["code"], made["price"], made["image"], made["width"], made["height"]), ("Mug", "M1", 12.5, PHOTO, 800, 600))
        got = self.call("PUT", f"/me/products/{made['id']}", {"price": None}, token)
        self.assertEqual((got["product"]["price"], got["product"]["name"], got["unusedImage"]), (None, "Mug", ""))
        new = PHOTO.replace("0123.jpg", "4567.jpg")
        self.assertEqual(self.call("PUT", f"/me/products/{made['id']}", {"image": new}, token)["unusedImage"], PHOTO)
        self.assertEqual(self.call("DELETE", f"/me/products/{made['id']}", None, token)["unusedImage"], new)
        self.call("DELETE", f"/me/products/{made['id']}", None, token, 404, "not_found")
        self.assertEqual(self.call("GET", "/me", token=token)["products"], [])

    def test_bad_values(self):
        token = self.join()
        for body in ({"price": -1}, {"price": 1e10}, {"price": "abc"}, {"name": "x" * 121}, {"image": "https://evil.example/x.jpg"}, {"width": -1},
                     {"image": "https://evil.example/.public.blob.vercel-storage.com/x.jpg"}, {"image": "../../etc"}):
            self.call("POST", "/me/products", body, token, 422)

    def test_limit_holds_when_sent_at_once(self):
        token = self.join()
        for _ in range(8):
            self.call("POST", "/me/products", {}, token, 201)
        workers = 6 if engine.dialect.name == "postgresql" else 1  # SQLite has no row locks, and is only used on one's own computer
        with ThreadPoolExecutor(workers) as pool:
            got = list(pool.map(lambda _: self.web.post(API + "/me/products", json={}, headers={**KEY, "X-Session": token}).status_code, range(6)))
        self.assertEqual(sorted(got), [201, 201, 403, 403, 403, 403])
        self.call("POST", "/me/products", {}, token, 403, "limit")


class Dashboard(Case):
    def test_sellers_and_requests(self):
        ana = self.join()
        self.join("bob_1@example.com")
        self.call("PUT", "/me/shop", {"name": "Ana's Mugs"}, ana)
        self.call("POST", "/me/products", {}, ana, 201)
        self.call("POST", "/me/requests", {"email": "ana@example.com", "wanted": "11 to 30", "note": "Please"}, ana, 201)
        self.call("POST", "/me/requests", {"email": "nope"}, ana, 400, "email")
        got = self.web.get(API + "/sellers", headers=ADMIN).json()
        self.assertEqual([got[k] for k in ("sellers", "new_this_week", "with_products", "products", "found")], [2, 2, 1, 1, 2])
        self.assertEqual([(p["email"], p["products"]) for p in got["people"]], [("bob_1@example.com", 0), ("ana@example.com", 1)])
        self.assertEqual([(r["shop_name"], r["wanted"], r["note"]) for r in got["requests"]], [("Ana's Mugs", "11 to 30", "Please")])
        for search, found in (("MUGS", 1), ("b_1", 1), ("_", 1), ("zzz", 0), ("a\x00na", 1)):
            got = self.web.get(API + "/sellers", params={"search": search}, headers=ADMIN).json()
            self.assertEqual((got["found"], len(got["people"])), (found, found), search)


T = "2026-11-20T10:00:00.123000"
NEON = {
    "User": [{"id": "cana", "email": "ana@example.com", "passwordHash": bcrypt.hashpw(b"secret1", bcrypt.gensalt(4)).decode(), "createdAt": T}],
    "Session": [{"id": "cses", "tokenHash": product_shelf._sha("old-token"), "userId": "cana", "expiresAt": "2099-01-01T00:00:00"}],
    "Shop": [{"id": "cshop", "userId": "cana", "slug": "mugs", "slugCustom": True, "name": "Mugs", "description": "", "instagram": "", "facebook": "", "whatsapp": "",
              "messenger": "", "template": "bento", "currency": "EUR", "createdAt": T, "updatedAt": T}],
    "Product": [{"id": "cpro", "shopId": "cshop", "image": PHOTO, "width": 8, "height": 6, "name": "Mug", "code": "", "price": 9.5, "createdAt": T}],
    "ProductLimitRequest": [{"id": "creq", "userId": "cgone", "email": "x@y.co", "shopName": "", "shopSlug": "", "wanted": "", "note": "", "createdAt": T}],
}


class CopyFromNeon(Case):
    def run_copy(self, data=NEON, **kw):
        return import_product_shelf.run(data, **kw)

    def refused(self, words, data=NEON, **kw):
        with self.assertRaisesRegex(import_product_shelf.ImportProblem, words):
            self.run_copy(data, **kw)

    def test_sellers_keep_password_login_and_shop(self):
        self.assertEqual(self.run_copy(), {"User": 1, "Session": 1, "Shop": 1, "Product": 1, "ProductLimitRequest": 1})
        me = self.call("GET", "/me", token="old-token")
        self.assertEqual((me["shop"]["slug"], me["shop"]["slugCustom"], me["shop"]["createdAt"]), ("mugs", True, "2026-11-20T10:00:00.123Z"))
        self.assertEqual((me["products"][0]["id"], me["products"][0]["price"], me["products"][0]["image"]), ("cpro", 9.5, PHOTO))
        self.call("POST", "/login", {"email": "ana@example.com", "password": "secret1"})

    def test_dry_run_changes_nothing(self):
        self.assertEqual(self.run_copy(dry_run=True)["User"], 1)
        with SessionLocal() as db:
            self.assertEqual(db.scalar(select(func.count(ShelfUser.id))), 0)

    def test_fresh_copy(self):
        self.run_copy()
        self.refused("--replace")
        newer = {**NEON, "Product": [], "Shop": [{**NEON["Shop"][0], "name": "Cups", "updatedAt": "2026-11-21T10:00:00"}]}
        self.assertEqual(self.run_copy(newer, replace=True)["Product"], 0)
        self.assertEqual(self.call("GET", "/shops/mugs")["shop"]["name"], "Cups")

    def test_refuses_once_the_website_saves_here(self):
        changes = {"change the shop": ("PUT", "/me/shop", {"name": "New"}), "change a product": ("PUT", "/me/products/cpro", {"name": "New"}),
                   "delete a product": ("DELETE", "/me/products/cpro", None), "sign up": ("POST", "/signup", {"email": "b@c.de", "password": "secret1"})}
        for what, (method, path, body) in changes.items():
            with self.subTest(what):
                self.setUp()
                self.run_copy()
                self.call(method, path, body, "old-token", 201 if what == "sign up" else 200)
                self.refused("already saves here", replace=True)

    def test_all_or_nothing(self):
        self.run_copy()
        self.refused("longer than", {**NEON, "Shop": [{**NEON["Shop"][0], "name": "x" * 81}]}, replace=True)
        with self.assertRaises(Exception):
            self.run_copy({**NEON, "Product": [{**NEON["Product"][0], "shopId": "nobody"}]}, replace=True)
        with SessionLocal() as db:
            self.assertEqual([db.scalar(select(func.count(m.id))) for m in (ShelfUser, ShelfShop, ShelfProduct, ShelfRequest)], [1, 1, 1, 1])


if __name__ == "__main__":
    unittest.main()
