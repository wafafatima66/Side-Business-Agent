"""The login that protects the online dashboard.

Online, everything needs a login except the paths in OPEN: anything added later is private by itself. On your own
computer (HOSTED is off) there is no login, as only that computer can open it. One password, kept only as a scrypt
hash in host.env (python -m app.website password). Changing it signs everyone out.
"""
import hashlib
import hmac
import secrets
import time
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlsplit

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy import delete, func, select
from starlette.datastructures import MutableHeaders

from .config import settings
from .db import LoginFailure, SessionLocal
from .legal import PAGES, PRIVACY, TERMS
from .public_api import PATCHLET, PATCHLET_APP, admin_key_ok, visitor

OPEN = {"/health", "/login", *PAGES}
OPEN_PREFIX = "/api/v1/"  # the websites' API, which checks its own keys (public_api.py)
COOKIE = "__Host-session"
DAYS = 30
WINDOW, PER_ADDRESS, IN_TOTAL = timedelta(minutes=15), 5, 100

router = APIRouter()


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=5)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}:{_scrypt(password, salt).hex()}"


def _password_ok(password: str) -> bool:
    salt, _, digest = settings.dashboard_password_hash.partition(":")
    return bool(digest) and hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)).hex(), digest)


def _sign(text: str) -> str:
    key = hashlib.sha256(f"{settings.dashboard_password_hash}|{settings.website_admin_key}".encode()).digest()
    return hmac.new(key, text.encode(), hashlib.sha256).hexdigest()


def _signed_in(request: Request) -> bool:
    expires, _, signature = request.cookies.get(COOKIE, "").partition(".")
    if not settings.dashboard_password_hash or not expires.isdecimal():
        return False
    return hmac.compare_digest(_sign(expires).encode(), signature.encode()) and int(expires) > time.time()


def _api_open(path: str, request: Request) -> bool:
    """The websites' API is open. Of Patchlet's part only what its app calls is: the rest shows people's names and emails."""
    if path != PATCHLET and not path.startswith(PATCHLET + "/"):
        return True
    return bool(PATCHLET_APP.fullmatch(path)) or admin_key_ok(request.headers.get("x-admin-key", ""))


class LoginRequired:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self.app(scope, receive, send)
        if scope["type"] != "http":
            return await send({"type": "websocket.close"})
        request, path = Request(scope), scope["path"]

        async def send_private(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.setdefault("Cache-Control", "private, no-store")
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "same-origin"
                headers["X-Robots-Tag"] = "noindex"
            await send(message)

        if path.startswith(OPEN_PREFIX) and _api_open(path, request):
            return await self.app(scope, receive, send)
        origin = request.headers.get("origin")
        if request.method not in ("GET", "HEAD") and origin and urlsplit(origin).netloc != request.headers.get("host"):
            response = JSONResponse({"detail": "This request came from another website"}, 403)
        elif path in OPEN or _signed_in(request):
            return await self.app(scope, receive, send_private)
        elif "text/html" in request.headers.get("accept", ""):
            response = RedirectResponse("/login", 303)
        else:
            response = JSONResponse({"detail": "Please sign in"}, 401)
        await response(scope, receive, send_private)


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sign in · Side Business Backstage</title><style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;padding:16px;background:#f7f7fb;color:#1c1b22;font:16px/1.5 system-ui,sans-serif}
form{width:100%;max-width:360px;background:#fff;border:1px solid #e6e5ee;border-radius:14px;padding:28px}
.logo{display:grid;place-items:center;width:38px;height:38px;border-radius:10px;background:#5b21d6;color:#fff;font-weight:700}
h1{font-size:21px;margin:16px 0 18px}label{display:block;font-weight:600;font-size:14px;margin-bottom:6px}
input,button{width:100%;font:inherit;padding:11px 13px;border-radius:9px;border:1px solid #cfcdda}
button{margin-top:14px;background:#5b21d6;border-color:#5b21d6;color:#fff;font-weight:600;cursor:pointer}
input:focus-visible,button:focus-visible{outline:3px solid #c4b1f5;outline-offset:1px}
.links{margin:18px 0 0;font-size:13px;text-align:center}.links a{color:#5d5b6b}
.bad{margin:0 0 14px;padding:10px 12px;border-radius:9px;background:#fdecec;color:#9b1c1c;font-size:14px}</style></head>
<body><form method="post" action="/login"><div class="logo" aria-hidden="true">S</div><h1>Side Business Backstage</h1>__NOTE__
<input type="text" name="username" value="dashboard" autocomplete="username" hidden>
<label for="p">Password</label><input id="p" name="password" type="password" autocomplete="current-password" required autofocus>
<button>Sign in</button>
<p class="links"><a href="__PRIVACY__">Privacy Policy</a> · <a href="__TERMS__">Terms of Service</a></p></form></body></html>""".replace("__PRIVACY__", PRIVACY).replace("__TERMS__", TERMS)


def _page(note: str = "", status: int = 200) -> HTMLResponse:
    return HTMLResponse(PAGE.replace("__NOTE__", f'<p class="bad" role="alert">{note}</p>' if note else ""), status)


@router.get("/login")
def login_page():
    if not settings.dashboard_password_hash:
        return _page("No password is set yet. Choose one with the password command on your own computer, not in the web host's terminal.", 503)
    return _page()


def _try(password: str, address: str) -> str:
    """"" when the password is right, otherwise what to tell the visitor."""
    since = datetime.utcnow() - WINDOW
    with SessionLocal() as db:
        db.execute(delete(LoginFailure).where(LoginFailure.at < since))
        # Counted before checking, so many guesses at the same moment can't slip through
        attempt = LoginFailure(address=address)
        db.add(attempt)
        db.commit()
        total = db.scalar(select(func.count(LoginFailure.id)))
        here = db.scalar(select(func.count(LoginFailure.id)).where(LoginFailure.address == address))
        if here > PER_ADDRESS or total > IN_TOTAL:
            return "Too many wrong tries. Wait 15 minutes, then try again."
        if not _password_ok(password):
            return "That password isn't right."
        db.execute(delete(LoginFailure).where(LoginFailure.address == address))
        db.commit()
        return ""


@router.post("/login")
async def login(request: Request):
    if not settings.dashboard_password_hash:
        return login_page()
    if int(request.headers.get("content-length") or 10**9) > 5000:
        return _page("That password isn't right.", 401)
    password = parse_qs((await request.body()).decode(errors="replace")).get("password", [""])[0]
    problem = await run_in_threadpool(_try, password, visitor(request))
    if problem:
        return _page(problem, 429 if problem.startswith("Too many") else 401)
    expires = str(int(time.time()) + DAYS * 86400)
    response = RedirectResponse("/", 303)
    response.set_cookie(COOKIE, f"{expires}.{_sign(expires)}", max_age=DAYS * 86400, path="/", secure=True, httponly=True, samesite="lax")
    return response


@router.post("/logout")
def logout():
    response = JSONResponse({"ok": True})
    response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="lax")
    return response
