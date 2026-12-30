"""Every endpoint of docs/patchlet-api.md, the rules behind them, the dashboard's endpoints and the import."""
import base64
import json
import re
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from unittest import mock

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from fastapi.testclient import TestClient
from google.auth import crypt, jwt
from google.auth.exceptions import TransportError
from sqlalchemy import inspect, select, text

from app import import_patchlet, login, patchlet, patchlet_login, public_api
from app.db import (Base, BlogPost, ContactMessage, PatchletDay, PatchletDownload, PatchletPage, PatchletUser, SessionLocal, engine, init_db)
from app.main import app

API = "/api/v1/patchlet"
SITE = "https://patchlet-app.vercel.app"
ADMIN = {"X-Admin-Key": "admin-key-for-tests"}
WEBP = b"RIFF\x10\x00\x00\x00WEBPVP8 " + b"picture"
JPEG = b"\xff\xd8\xff\xe0" + b"photo"

# A stand-in for Google: our own key signs the tokens, and its certificate is what "Google" answers with
_key = rsa.generate_private_key(65537, 2048)
_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "test")])
_now = datetime.now(timezone.utc)
_cert = (x509.CertificateBuilder().subject_name(_name).issuer_name(_name).public_key(_key.public_key()).serial_number(1)
         .not_valid_before(_now - timedelta(days=1)).not_valid_after(_now + timedelta(days=1)).sign(_key, hashes.SHA256()))
CERTS = json.dumps({"k1": _cert.public_bytes(serialization.Encoding.PEM).decode()}).encode()


def pem(key):
    return key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption())


SIGNER = crypt.RSASigner.from_string(pem(_key), "k1")


def token(uid="ana", signer=SIGNER, **claims):
    now = int(time.time())
    body = {"sub": uid, "aud": "patchlet", "iss": "https://securetoken.google.com/patchlet", "iat": now - 5, "exp": now + 3600,
            "email": f"{uid}@example.com", "name": uid.title(), **claims}
    return jwt.encode(signer, {k: v for k, v in body.items() if v is not None}).decode()


def auth(uid="ana", **claims):
    return {"Authorization": f"Bearer {token(uid, **claims)}"}


def data_url(data, kind="webp"):
    return f"data:image/{kind};base64,{base64.b64encode(data).decode()}"


def day(n):
    return (datetime.utcnow().date() + timedelta(days=n)).isoformat()


def page(updated=100, **more):
    return {"kind": "day", "date": "2026-12-01", "updated": updated, "meta": {"bg": "lined"}, "preview": data_url(WEBP), **more}


ENDPOINTS = [("GET", "/journal", None), ("PUT", "/journal", {"name": "Ana"}), ("GET", "/journal/pages/p1", None), ("PUT", "/journal/pages/p1", page()),
             ("DELETE", "/journal/pages/p1", None), ("POST", "/activity/day", {"day": day(0), "pages_made": 1}),
             ("POST", "/activity/download", {"event_id": "e1", "day": day(0), "kind": "pdf", "pages": 2}), ("GET", "/activity", None),
             ("GET", "/leaderboard?by=current", None), ("PUT", "/leaderboard/me", {"join": True, "nickname": "Ana"}), ("DELETE", "/journal", None)]
OWNER = [("GET", f"/overview?start={day(-6)}&end={day(0)}"), ("GET", "/people"), ("GET", "/people/ana"), ("GET", "/streaks"),
         ("POST", "/people/ana/hide-nickname"), ("GET", "/messages"), ("DELETE", "/messages/1"), ("POST", "/messages/1/status"), ("GET", "/tasks")]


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
        patchlet_login.certificates.__init__()
        self.fetches = 0

        def fetch(_):
            self.fetches += 1
            return CERTS, 3600
        patch = mock.patch.object(patchlet_login.certificates, "fetch", fetch)
        patch.start()
        self.addCleanup(patch.stop)
        self.web = TestClient(app, base_url="https://testserver")

    def call(self, method, path, who="ana", status=200, **kw):
        headers = {**(auth(who) if who else {}), **kw.pop("headers", {})}
        got = self.web.request(method, API + path, headers=headers, **kw)
        self.assertEqual(got.status_code, status, f"{method} {path}: {got.text[:200]}")
        if status >= 400 and headers.get("X-Admin-Key") is None:
            self.assertEqual(set(got.json()), {"success", "error"})
            self.assertIs(got.json()["success"], False)
        return got.json()

    def made(self, who, *days, pages=1):
        """Put days straight in the database, also ones the app may not send any more."""
        self.call("GET", "/journal", who)
        with SessionLocal() as db:
            for d in days:
                db.add(PatchletDay(uid=who, day=d, pages_made=pages))
            patchlet.count_days(db, db.get(PatchletUser, who))
            db.commit()

    def join(self, who, *days):
        self.made(who, *days)
        self.call("PUT", "/leaderboard/me", who, json={"join": True, "nickname": f"{who} nick"})


class Login(Case):
    def test_every_endpoint_needs_a_valid_token(self):
        other = crypt.RSASigner.from_string(pem(rsa.generate_private_key(65537, 2048)), "k1")
        now = int(time.time())
        wrong = {
            "none": {}, "empty": {"Authorization": ""}, "not bearer": {"Authorization": "Basic abc"}, "rubbish": {"Authorization": "Bearer abc"},
            "three parts": {"Authorization": "Bearer a.b.c"}, "other signature": auth(signer=other), "other project": auth(aud="other", iss="https://securetoken.google.com/other"),
            "wrong issuer": auth(iss="https://securetoken.google.com/other"), "expired": auth(iat=now - 7200, exp=now - 3600), "no uid": auth(uid=""),
            "admin key instead": {"X-Admin-Key": "admin-key-for-tests"},
        }
        for method, path, body in ENDPOINTS:
            for why, headers in wrong.items():
                with self.subTest(f"{method} {path}", why=why):
                    got = self.web.request(method, API + path, json=body, headers=headers)
                    self.assertEqual(got.status_code, 401)
                    self.assertEqual(set(got.json()), {"success", "error"})
        with SessionLocal() as db:
            self.assertEqual(list(db.scalars(select(PatchletUser))), [])

    def test_every_endpoint_works_with_one(self):
        for method, path, body in [ENDPOINTS[3], *ENDPOINTS]:
            with self.subTest(f"{method} {path}"):
                self.assertEqual(self.web.request(method, API + path, json=body, headers=auth()).status_code, 200)

    def test_person_comes_from_the_token(self):
        first = self.call("GET", "/journal")
        self.assertEqual((first["name"], first["email"], first["avatar"], first["order"], first["pages"]), ("Ana", "ana@example.com", None, [], {}))
        self.call("PUT", "/journal", json={"name": "Annie", "email": "x@example.com", "uid": "ben"})
        again = self.web.get(API + "/journal", headers=auth(email="new@example.com", name="Other")).json()
        self.assertEqual((again["name"], again["email"]), ("Annie", "new@example.com"))
        with SessionLocal() as db:
            self.assertEqual(list(db.scalars(select(PatchletUser.uid))), ["ana"])

    def test_name_is_filled_in_later(self):
        self.assertEqual(self.web.get(API + "/journal", headers=auth(name=None, email=None)).json()["name"], "")
        self.assertEqual(self.call("GET", "/journal")["name"], "Ana")

    def test_certificates(self):
        for _ in range(3):
            self.call("GET", "/journal")
        self.assertEqual(self.fetches, 1)
        patchlet_login.certificates.until = 0
        with mock.patch.object(patchlet_login.certificates, "fetch", side_effect=TransportError("down")):
            self.call("GET", "/journal", status=503)
            self.call("POST", "/contact", status=201, headers={"Origin": SITE}, json={"email": "a@b.co", "message": "Hi"})

    def test_120_a_minute(self):
        for _ in range(120):
            self.call("GET", "/activity")
        self.call("GET", "/activity", status=429)
        self.call("GET", "/activity", "ben")

    def test_first_requests_at_the_same_moment(self):
        with ThreadPoolExecutor(8) as pool:
            got = list(pool.map(lambda i: self.web.put(f"{API}/journal/pages/p{i}", json=page(), headers=auth()).status_code, range(8)))
        self.assertEqual(got, [200] * 8)


class Journal(Case):
    def test_page_round_trip(self):
        self.call("PUT", "/journal/pages/p1", json=page())
        self.assertEqual(self.call("GET", "/journal/pages/p1"), {"id": "p1", **page()})
        old = {"id": "p2", "kind": "cover", "date": None, "updated": 0, "meta": {}, "items": [{"id": "i", "kind": "text"}]}
        self.call("PUT", "/journal/pages/p2", json=old)
        self.assertEqual(self.call("GET", "/journal/pages/p2"), old)
        self.call("PUT", "/journal/pages/p2", json=page(5, kind="cover", preview=data_url(JPEG, "webp")))
        new = self.call("GET", "/journal/pages/p2")
        self.assertNotIn("items", new)
        self.assertTrue(new["preview"].startswith("data:image/jpeg;base64,"))
        self.assertEqual(self.call("GET", "/journal")["pages"], {"p1": 100, "p2": 5})

    def test_older_page_is_refused(self):
        stamp = 1_798_000_000_000
        self.call("PUT", "/journal/pages/p1", json=page(stamp))
        self.call("PUT", "/journal/pages/p1", status=409, json=page(stamp - 1))
        self.call("PUT", "/journal/pages/p1", json=page(stamp))
        self.call("PUT", "/journal/pages/p1", json=page(stamp + 1))
        self.assertEqual(self.call("GET", "/journal")["pages"], {"p1": stamp + 1})

    def test_bad_pages(self):
        png = b"\x89PNG\r\n\x1a\n" + b"x" * 20
        big = WEBP + b"x" * (1024 * 1024)
        for status, body in [(400, page(preview=data_url(png))), (400, page(preview=data_url(big))), (400, page(preview="hello")), (400, page(preview="data:image/webp;base64,%%%")),
                             (400, page(items=[])), (400, page(preview=None)), (400, page(id="other")), (422, page(kind="poster")), (422, page(date="2026-02-30")),
                             (422, page(-1)), (422, page(2**60)), (413, page(meta={"a": "x" * 200_000})), (413, page(preview="data:image/webp;base64," + "A" * 4_000_000)), (422, [])]:
            self.call("PUT", "/journal/pages/p1", status=status, json=body)
        self.call("PUT", "/journal/pages/p1", status=422, content=b"{not json")
        self.call("PUT", "/journal/pages/a.b", status=422, json=page())
        self.call("GET", "/journal/pages/p1", status=404)
        exact = WEBP + b"x" * (1024 * 1024 - len(WEBP))
        self.call("PUT", "/journal/pages/p1", json=page(preview=data_url(exact)))

    def test_profile(self):
        self.call("PUT", "/journal", json={"avatar": data_url(JPEG, "jpeg"), "order": ["cover", "p1", "p2", "p1"]})
        got = self.call("PUT", "/journal", json={"name": " Ana \n B "})
        self.assertEqual((got["name"], got["order"], got["avatar"]), ("Ana B", ["cover", "p1", "p2"], data_url(JPEG, "jpeg")))
        self.call("PUT", "/journal", status=400, json={"avatar": data_url(JPEG + b"x" * 100 * 1024, "jpeg")})
        self.call("PUT", "/journal", status=400, json={"name": "  "})
        self.assertIsNone(self.call("PUT", "/journal", json={"avatar": None})["avatar"])

    def test_delete_page(self):
        self.call("PUT", "/journal/pages/p1", json=page())
        self.call("PUT", "/journal", json={"order": ["cover", "p1"]})
        for _ in range(2):  # sending it again is fine
            self.call("DELETE", "/journal/pages/p1")
        got = self.call("GET", "/journal")
        self.assertEqual((got["order"], got["pages"]), (["cover"], {}))

    def test_people_are_apart(self):
        self.call("PUT", "/journal/pages/p1", json=page())
        self.call("PUT", "/journal", json={"order": ["p1"]})
        self.call("POST", "/activity/day", json={"day": day(0)})
        self.call("POST", "/activity/download", json={"event_id": "e", "day": day(0), "kind": "pdf"})
        before = [self.call("GET", p) for p in ("/journal", "/journal/pages/p1", "/activity")]
        self.call("GET", "/journal/pages/p1", "ben", 404)
        self.assertEqual(self.call("GET", "/journal", "ben")["pages"], {})
        self.assertEqual(self.call("GET", "/activity", "ben")["total_days"], 0)
        self.call("DELETE", "/journal/pages/p1", "ben")
        self.call("PUT", "/journal/pages/p1", "ben", json=page(999, uid="ana", meta={"bg": "ben"}))
        self.call("PUT", "/journal?uid=ana", "ben", json={"name": "Ben", "order": [], "uid": "ana"})
        self.assertTrue(self.call("POST", "/activity/download", "ben", json={"event_id": "e", "day": day(0), "kind": "pdf", "uid": "ana"})["counted"])
        self.call("DELETE", "/journal", "ben")
        self.assertEqual([self.call("GET", p) for p in ("/journal", "/journal/pages/p1", "/activity")], before)

    def test_delete_person(self):
        for who in ("ana", "ben"):
            self.call("PUT", "/journal/pages/p1", who, json=page())
            self.join(who, day(0))
            self.call("POST", "/activity/download", who, json={"event_id": "e", "day": day(0), "kind": "pdf"})
            self.call("POST", "/contact", who, 201, headers={"Origin": SITE}, json={"email": "a@b.co", "message": who})
        self.call("DELETE", "/journal")
        with SessionLocal() as db:
            for model in (PatchletUser, PatchletPage, PatchletDay, PatchletDownload):
                self.assertEqual([r.uid for r in db.scalars(select(model))], ["ben"], model.__tablename__)
            self.assertEqual({m.message: m.uid for m in db.scalars(select(ContactMessage))}, {"ana": None, "ben": "ben"})
        self.assertEqual([p["nickname"] for p in self.call("GET", "/leaderboard", "ben")["people"]], ["ben nick"])


class Streaks(Case):
    def streak(self, **kw):
        got = self.call("GET", "/activity", **kw)
        return got["current_streak"], got["longest_streak"], got["total_days"]

    def test_rules(self):
        self.assertEqual(patchlet.streaks([]), (0, 0, 0))
        self.assertEqual(patchlet.streaks(["2026-12-30", "2026-12-31", "2027-01-01"]), (3, 3, 3))
        self.assertEqual(patchlet.streaks(["2027-02-27", "2027-02-28", "2027-03-01"]), (3, 3, 3))
        self.assertEqual(patchlet.streaks(["2028-02-28", "2028-03-01"]), (1, 1, 2))  # 2028 has February 29
        self.assertEqual(patchlet.streaks(["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-05"]), (1, 3, 4))

    def test_year_end_through_the_api(self):
        with mock.patch.object(patchlet, "utc_today", lambda: date(2027, 1, 2)):
            for d in ("2026-12-31", "2027-01-01", "2027-01-02", "2026-12-30"):
                got = self.call("POST", "/activity/day", json={"day": d, "pages_made": 1})
            self.assertEqual(got, {"current_streak": 4, "longest_streak": 4, "total_days": 4})
        with mock.patch.object(patchlet, "utc_today", lambda: date(2027, 1, 3)):
            self.assertEqual(self.streak(), (4, 4, 4))  # not done yet today
        with mock.patch.object(patchlet, "utc_today", lambda: date(2027, 1, 4)):
            self.assertEqual(self.streak(), (0, 4, 4))
            self.assertEqual(self.call("GET", "/activity?today=2027-01-03")["current_streak"], 4)  # still the 3rd where they live
            self.call("GET", "/activity?today=2027-01-01", status=400)

    def test_gap(self):
        self.made("ana", day(-5), day(-4), day(-3), day(-1))
        self.assertEqual(self.streak(), (1, 3, 4))
        self.assertEqual(self.call("POST", "/activity/day", json={"day": day(-2)}), {"current_streak": 5, "longest_streak": 5, "total_days": 5})

    def test_two_pages_in_one_day(self):
        for n in (1, 3, 2):
            got = self.call("POST", "/activity/day", json={"day": day(0), "pages_made": n})
        self.assertEqual(got, {"current_streak": 1, "longest_streak": 1, "total_days": 1})
        with SessionLocal() as db:
            self.assertEqual(db.get(PatchletDay, ("ana", day(0))).pages_made, 3)

    def test_which_days(self):
        for n, status in ((-4, 400), (-3, 200), (0, 200), (1, 200), (2, 400)):
            self.call("POST", "/activity/day", status=status, json={"day": day(n)})
            self.call("POST", "/activity/download", status=status, json={"event_id": f"e{n + 9}", "day": day(n), "kind": "pdf"})
        for bad in ("2026-13-01", "yesterday", "20261230", "", None):
            self.call("POST", "/activity/day", status=422, json={"day": bad})
        self.call("POST", "/activity/day", status=422, json={"day": day(0), "pages_made": 0})

    def test_downloads(self):
        send = {"event_id": "abc", "day": day(0), "kind": "book", "pages": 12}
        self.assertEqual([self.call("POST", "/activity/download", json=send)["counted"] for _ in range(3)], [True, False, False])
        self.call("POST", "/activity/download", json={**send, "event_id": "abd", "kind": "print"})
        self.call("POST", "/activity/download", status=422, json={**send, "event_id": "abe", "kind": "fax"})
        self.assertEqual(self.call("GET", "/activity")["downloads"], {"image": 0, "pdf": 0, "book": 1, "print": 1, "share": 0})

    def test_last_366_days(self):
        self.made("ana", *[day(-n) for n in range(400)])
        got = self.call("GET", "/activity")
        self.assertEqual((len(got["days"]), got["days"][-1], got["total_days"], got["current_streak"]), (366, day(0), 400, 400))


class Leaderboard(Case):
    def test_order_ranks_and_privacy(self):
        self.join("ana", day(0), day(-1))
        self.join("ben", day(-1), day(-2))
        self.join("cat", day(0), day(-1), day(-2))
        self.join("dan", day(0))
        self.join("eve", *[day(-n) for n in range(5, 15)])  # a long one that is over
        self.made("fay", *[day(-n) for n in range(9)])  # didn't join
        got = self.call("GET", "/leaderboard?by=current", "dan")
        self.assertEqual(got["people"], [{"rank": 1, "nickname": "cat nick", "days": 3}, {"rank": 2, "nickname": "ana nick", "days": 2},
                                         {"rank": 2, "nickname": "ben nick", "days": 2}, {"rank": 4, "nickname": "dan nick", "days": 1}])
        self.assertEqual((got["me"]["rank"], got["me"]["days"]), (4, 1))
        self.assertEqual(self.call("GET", "/leaderboard?by=longest", "eve")["me"]["rank"], 1)
        eve = self.call("GET", "/leaderboard", "eve")["me"]
        self.assertEqual((eve["rank"], eve["days"]), (None, 0))
        fay = self.call("GET", "/leaderboard", "fay")
        self.assertEqual((fay["me"]["rank"], fay["me"]["days"], fay["me"]["joined"]), (None, 9, False))
        for private in ("example.com", "avatar", "uid", "Fay", "Cat"):
            self.assertNotIn(private, json.dumps(fay))
        self.call("GET", "/leaderboard?by=name", status=422)

    def test_leaving(self):
        self.join("ana", day(0))
        self.assertEqual(len(self.call("GET", "/leaderboard", "ben")["people"]), 1)
        self.call("PUT", "/leaderboard/me", json={"join": False})
        self.assertEqual(self.call("GET", "/leaderboard", "ben")["people"], [])
        self.assertTrue(self.call("PUT", "/leaderboard/me", json={"join": True})["joined"])  # the nickname was kept

    def test_twenty(self):
        for n in range(23):
            self.join(f"u{n:02}", day(0), *([day(-1)] if n < 5 else []))
        got = self.call("GET", "/leaderboard", "u22")
        self.assertEqual((len(got["people"]), got["me"]["rank"]), (20, 6))

    def test_nicknames(self):
        for good in ("Ana", "ana-b_1", "Cassie", "Nishith", "Grape fan", "Scunny", "Élodie", "ফাতিমা", "山田", "A" * 20, "Class of 2026", "Essex girl"):
            self.assertEqual(patchlet.check_nickname(good), good)
        for bad in ("", "a", "A" * 21, "a@b.co", "www site", "site.com", "http://x", "gmail dot com", "+880 1711", "01711 234567", "0171-123-4567", "hi!", "--", "a\nb", "😀😀",
                    "fuck", "F u c k", "fuuuck", "sh1t", "b1tch", "my ass", "SEXY", "bull shit"):
            with self.subTest(bad), self.assertRaises(ValueError):
                patchlet.check_nickname(bad)
        self.assertEqual(patchlet.check_nickname("  Ana   B "), "Ana B")
        self.call("PUT", "/leaderboard/me", status=400, json={"join": True})
        self.call("PUT", "/leaderboard/me", status=400, json={"join": True, "nickname": "fuck"})
        self.call("PUT", "/leaderboard/me", json={"join": True, "nickname": "Ana"})
        self.call("PUT", "/leaderboard/me", "ben", 409, json={"join": True, "nickname": "aNA"})
        self.call("PUT", "/leaderboard/me", json={"join": True, "nickname": "ANA"})
        self.call("PUT", "/leaderboard/me", "ben", json={"join": True, "nickname": "Élodie"})
        self.call("PUT", "/leaderboard/me", "cat", 409, json={"join": True, "nickname": "élodie"})

    def test_hidden_nickname(self):
        self.join("ana", day(0))
        self.call("POST", "/people/ana/hide-nickname", None, headers=ADMIN)
        got = self.call("GET", "/leaderboard")
        self.assertEqual((got["people"], got["me"]["nickname_blocked"], got["me"]["joined"]), ([], True, False))
        self.call("PUT", "/leaderboard/me", status=400, json={"join": True})
        self.call("PUT", "/leaderboard/me", status=400, json={"join": True, "nickname": "ANA nick"})
        self.assertTrue(self.call("PUT", "/leaderboard/me", json={"join": True, "nickname": "Sunny"})["joined"])
        self.assertEqual(self.call("GET", "/leaderboard")["people"][0]["nickname"], "Sunny")
        self.call("POST", "/people/nobody/hide-nickname", None, 404, headers=ADMIN)


class Contact(Case):
    form = {"name": "Ana", "email": "a@b.co", "message": "Hello"}

    def test_form(self):
        here = {"Origin": SITE}
        self.assertEqual(self.call("POST", "/contact", None, 201, json=self.form, headers=here), {"success": True})
        self.call("POST", "/contact", "ana", 201, headers=here, json={**self.form, "kind": "problem", "source": "app", "app_version": "1.2", "device": "Pixel 9", "uid": "ben"})
        self.call("POST", "/contact", None, 201, headers={**here, "Authorization": "Bearer rubbish"}, json={**self.form, "kind": ""})
        with SessionLocal() as db:
            got = [(m.kind, m.source, m.app_version, m.device, m.uid) for m in db.scalars(select(ContactMessage).order_by(ContactMessage.id))]
        self.assertEqual(got, [(None,) * 5, ("problem", "app", "1.2", "Pixel 9", "ana"), (None,) * 5])
        self.call("POST", "/contact", None, 429, json=self.form, headers=here)

    def test_refused(self):
        self.call("POST", "/contact", None, 403, json=self.form)
        self.call("POST", "/contact", None, 400, json={**self.form, "email": "no"}, headers={"Origin": SITE})
        self.call("POST", "/contact", None, 422, json={**self.form, "kind": "spam"}, headers={"Origin": SITE})
        self.call("POST", "/contact", None, 201, json={**self.form, "website": "bot"}, headers={"Origin": SITE})
        with SessionLocal() as db:
            self.assertEqual(list(db.scalars(select(ContactMessage))), [])

    def test_other_websites(self):
        for site, key in (("code-craft-space", "ccs-key-for-tests"), ("product-shelf", "shelf-key-for-tests")):
            url = f"/api/v1/{site}/contact"
            self.assertEqual(self.web.post(url, json=self.form).status_code, 401)
            sent = self.web.post(url, json={**self.form, "source": "home page", "kind": "x"}, headers={"X-Api-Key": key})
            self.assertEqual((sent.status_code, sent.json()), (201, {"success": True}))
            got = self.web.get(f"/api/v1/{site}/messages", headers=ADMIN).json()
            self.assertEqual((len(got["messages"]), got["unread"], got["messages"][0]["source"]), (1, 1, None))
            post = {"title": "T", "date": "2026-12-01", "updated": "2026-12-01", "content": "<p>x</p>"}
            self.assertEqual(self.web.put(f"/api/v1/{site}/posts/a-post", json=post, headers=ADMIN).status_code, 200)
            self.assertEqual(self.web.get(f"/api/v1/{site}/posts").json()["total"], 1)
            self.assertEqual(self.web.get(f"/api/v1/{site}/posts/a-post").json()["content"], "<p>x</p>")


class Doors(Case):
    """Who can reach what online: browsers of other places, people without the password, the dashboard."""

    def test_browsers(self):
        for origin in (SITE, "https://localhost", "http://localhost:3000"):
            for method, path, _ in ENDPOINTS + [("POST", "/contact", None)]:
                ask = {"Origin": origin, "Access-Control-Request-Method": method, "Access-Control-Request-Headers": "authorization,content-type"}
                got = self.web.options(API + path, headers=ask)
                self.assertEqual((got.status_code, got.headers.get("access-control-allow-origin")), (200, origin), path)
        got = self.web.get(API + "/journal", headers={"Origin": SITE})  # the app must be able to read errors too
        self.assertEqual((got.status_code, got.headers.get("access-control-allow-origin")), (401, SITE))
        ask = {"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"}
        self.assertNotIn("access-control-allow-origin", self.web.options(API + "/journal", headers=ask).headers)
        for method, path in OWNER:
            ask = {"Origin": SITE, "Access-Control-Request-Method": method, "Access-Control-Request-Headers": "x-admin-key"}
            self.assertNotIn("access-control-allow-origin", self.web.options(API + path, headers=ask).headers, path)
            self.assertNotIn("access-control-allow-origin", self.web.request(method, API + path, headers={**ADMIN, "Origin": SITE}).headers, path)

    def test_owner_endpoints_are_closed(self):
        self.call("GET", "/journal")
        inside = ["/patchlet/people", "/patchlet/people/ana", "/patchlet/streaks", "/patchlet/overview", "/messages?business=patchlet", "/patchlet"]
        for headers in ({}, auth(), {"X-Admin-Key": "wrong"}):
            for method, path in OWNER:
                self.assertEqual(self.web.request(method, API + path, headers=headers).status_code, 401, path)
            for path in inside:
                self.assertEqual(self.web.get(path, headers=headers).status_code, 401, path)
        for path in ("/journal/../people", "/journal/pages/x/../../../people", "//people", "/people/", "/"):
            self.assertIn(self.web.get(API + path).status_code, (401, 404), path)

    def test_dashboard_after_signing_in(self):
        self.join("ana", day(0), day(-1))
        until = str(int(time.time()) + 100)
        me = {"Cookie": f"{login.COOKIE}={until}.{login._sign(until)}"}
        for path in ("/patchlet/people", "/patchlet/people/ana", "/patchlet/streaks", f"/patchlet/overview?start={day(-6)}&end={day(0)}", "/messages?business=patchlet"):
            self.assertEqual(self.web.get(path, headers=me).status_code, 200, path)
        self.assertEqual(self.web.post("/patchlet/people/ana/hide-nickname", headers=me).status_code, 200)
        self.assertEqual(self.web.post("/patchlet/people/ana/hide-nickname", headers={**me, "Origin": SITE}).status_code, 403)

    def test_nothing_private_in_the_log(self):
        with mock.patch.object(patchlet, "count_days", side_effect=RuntimeError("secret words")), self.assertLogs("patchlet") as log:
            self.call("POST", "/activity/day", status=500, json={"day": day(0)})
        self.assertNotIn("secret", str(log.output))
        self.assertTrue(engine.hide_parameters)


class Owner(Case):
    def get(self, path, status=200):
        return self.call("GET", path, None, status, headers=ADMIN)

    def test_overview(self):
        self.made("ana", day(0), day(-1), day(-40), pages=2)
        self.made("ben", day(0))
        for who, event in (("ana", "e1"), ("ana", "e2"), ("cat", "e1")):
            self.call("POST", "/activity/download", who, json={"event_id": event, "day": day(0), "kind": "pdf"})
        with SessionLocal() as db:
            db.get(PatchletUser, "ben").created_at = db.get(PatchletUser, "ben").last_seen_at = datetime(2026, 1, 1)
            db.commit()
        got = self.get(f"/overview?start={day(-6)}&end={day(0)}")
        self.assertEqual([got[k] for k in ("people", "new_this_week", "active_today", "pages", "downloads")], [3, 2, 2, 7, 3])
        self.assertEqual(len(got["days"]), 7)
        self.assertEqual(got["days"][-2:], [{"day": day(-1), "pages": 2, "downloads": 0, "active": 1}, {"day": day(0), "pages": 3, "downloads": 3, "active": 3}])
        self.get(f"/overview?start={day(0)}&end={day(-1)}", 400)
        self.get(f"/overview?start={day(-900)}&end={day(0)}", 400)

    def test_people(self):
        self.made("ana", day(0), day(-1), pages=3)
        self.made("ben", *[day(-n) for n in range(5, 10)])
        self.call("PUT", "/journal/pages/p1", json=page())
        self.call("POST", "/activity/download", "ben", json={"event_id": "e", "day": day(0), "kind": "share"})
        got = self.get("/people?sort=pages")
        self.assertEqual([(p["name"], p["pages"], p["downloads"], p["current"], p["longest"]) for p in got["people"]], [("Ana", 6, 0, 2, 2), ("Ben", 5, 1, 0, 5)])
        for sort in ("name", "email", "joined", "last_seen", "pages", "downloads", "current", "longest"):
            for down in ("true", "false"):
                self.assertEqual(self.get(f"/people?sort={sort}&down={down}")["total"], 2)
        self.assertEqual([p["uid"] for p in self.get("/people?search=BEN@")["people"]], ["ben"])
        self.assertEqual(self.get("/people?search=%25")["total"], 0)
        self.assertEqual(len(self.get("/people?limit=1&offset=1")["people"]), 1)
        one = self.get("/people/ana")
        self.assertEqual((one["days"][0]["day"], one["days"][0]["pages"], one["current_streak"]), (day(0), 3, 2))
        self.assertNotRegex(json.dumps([one, got]), re.compile("preview|picture|data:image|avatar"))
        self.get("/people/nobody", 404)

    def test_messages(self):
        here = {"Origin": SITE}
        self.call("POST", "/contact", "ana", 201, headers=here, json={"email": "a@b.co", "message": "1", "kind": "idea", "source": "app"})
        self.call("POST", "/contact", None, 201, headers=here, json={"email": "a@b.co", "message": "2", "kind": "question", "source": "website"})
        got = self.get("/messages")
        self.assertEqual((got["total"], got["unread"], [m["uid"] for m in got["messages"]]), (2, 2, [None, "ana"]))
        self.call("POST", f"/messages/{got['messages'][0]['id']}/status", None, headers=ADMIN, json={"status": "read"})
        ideas = self.get("/messages?kind=idea&source=app")
        self.assertEqual((ideas["total"], ideas["unread"]), (1, 1))
        self.assertEqual(self.get("/messages?kind=idea&source=website")["total"], 0)


class Import(Case):
    data = {
        "ana": {"profile": {"name": "Ana", "avatar": data_url(JPEG, "jpeg"), "order": ["cover", "p1", "p2"], "created": 1_780_000_000_000},
                "pages": {"cover": {"id": "cover", "kind": "cover", "bg": "x", "updated": 0, "preview": data_url(WEBP)},
                          "p1": {"id": "p1", "kind": "day", "date": "2026-12-01", "bg": "lined", "updated": 200, "preview": data_url(WEBP)},
                          "p2": {"id": "p2", "date": "2026-12-01", "bg": "lined", "updated": 300, "items": [{"id": "i"}]},
                          "p3": {"id": "p3", "kind": "day", "date": "2026-12-02", "updated": 300, "preview": data_url(b"not a picture")}}},
        "ben": {"profile": {}, "pages": {}},
    }

    def run_import(self, data=None, **kw):
        with open("data.json", "w", encoding="utf-8") as f:
            json.dump(data or self.data, f)
        with open("users.json", "w", encoding="utf-8") as f:
            json.dump({"users": [{"localId": "ana", "email": "ana@old.example", "passwordHash": "x"}]}, f)
        return import_patchlet.run("data.json", "users.json", **kw)

    def everything(self):
        with engine.connect() as conn:
            return {t: sorted(map(repr, conn.execute(text(f"SELECT * FROM {t}")))) for t in ("patchlet_users", "patchlet_pages", "patchlet_days")}

    def test_import(self):
        empty = self.everything()
        dry, _ = self.run_import(dry_run=True)
        self.assertEqual(self.everything(), empty)
        count, problems = self.run_import()
        self.assertEqual(count, dry)
        self.assertEqual(count, {"people added": 2, "pages added": 3, "pages skipped": 1, "days added": 1})
        self.assertEqual(len(problems), 1)
        with SessionLocal() as db:
            ana = db.get(PatchletUser, "ana")
            self.assertEqual((ana.name, ana.email, ana.page_order, ana.total_days, ana.last_day), ("Ana", "ana@old.example", ["cover", "p1", "p2"], 1, "2026-12-01"))
            self.assertEqual(ana.created_at.date(), date(2026, 5, 28))
            self.assertEqual(db.get(PatchletDay, ("ana", "2026-12-01")).pages_made, 2)
        got = self.call("GET", "/journal/pages/p2")
        self.assertEqual((got["kind"], got["meta"], got["items"]), ("day", {"bg": "lined"}, [{"id": "i"}]))

    def test_twice_changes_nothing(self):
        self.run_import()
        before = self.everything()
        count, _ = self.run_import()
        self.assertEqual(self.everything(), before)
        self.assertEqual(count, {"people skipped": 2, "pages skipped": 4, "days skipped": 1})

    def test_newer_page_stays(self):
        self.call("PUT", "/journal", json={"name": "Mine", "order": ["p9"]})
        self.call("PUT", "/journal/pages/p1", json=page(999))
        self.call("PUT", "/journal/pages/p2", json=page(1))
        count, _ = self.run_import()
        self.assertEqual((count["pages updated"], count["pages added"], count["people updated"]), (1, 1, 1))
        got = self.call("GET", "/journal")
        self.assertEqual((got["name"], got["email"], got["pages"], got["order"]), ("Mine", "ana@example.com", {"p1": 999, "p2": 300, "cover": 0}, ["p9", "cover", "p1", "p2"]))


class Upgrade(Case):
    def test_old_messages_and_posts_survive(self):
        with SessionLocal() as db:
            db.add(BlogPost(business="code-craft-space", slug="old", title="Old", date="2026-01-01", updated="2026-01-01", content="x"))
            db.add(ContactMessage(business="patchlet", email="old@b.co", message="Old message"))
            db.commit()
        with engine.begin() as conn:  # the table as it is online today
            for column in ("kind", "source", "app_version", "device", "uid"):
                conn.execute(text(f"ALTER TABLE contact_messages DROP COLUMN {column}"))
        init_db()
        init_db()  # and starting again is fine
        self.assertLessEqual({"kind", "source", "app_version", "device", "uid"}, {c["name"] for c in inspect(engine).get_columns("contact_messages")})
        got = self.web.get(API + "/messages", headers=ADMIN).json()["messages"]
        self.assertEqual([(m["email"], m["message"], m["kind"], m["uid"]) for m in got], [("old@b.co", "Old message", None, None)])
        self.assertEqual(self.web.get("/api/v1/code-craft-space/posts").json()["total"], 1)


if __name__ == "__main__":
    unittest.main()
