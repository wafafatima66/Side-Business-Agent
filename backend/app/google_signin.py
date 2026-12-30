"""Sign in with your own Google account, for Search Console.

Google won't let the key's email be added to Search Console at the moment, so the owner signs in once instead.
The dashboard asks only to READ Search Console, keeps the sign-in in the git-ignored data folder, and never sees
the password: Google's own page handles it. Needs an OAuth client of type "Desktop app" from the Google Cloud
project, saved as data/google-oauth-client.json.
"""
import base64
import hashlib
import json
import secrets
import time
from pathlib import Path
from urllib.parse import urlencode

import httpx

from .config import Settings

SCOPES = ["openid", "email", "https://www.googleapis.com/auth/webmasters.readonly"]
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REDIRECT = "http://localhost:8000/google/callback"

_pending: dict[str, tuple[str, float]] = {}  # state -> (PKCE verifier, time), lives only while you sign in


class SignInError(Exception):
    """Safe to show: never holds a code or a token."""


def _client() -> dict | None:
    path = Path(Settings().google_oauth_client_file)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text())
        info = data.get("installed") or data.get("web") or {}
        return {"id": info["client_id"], "secret": info.get("client_secret", ""), "desktop": "installed" in data}
    except (ValueError, KeyError):
        raise SignInError("data/google-oauth-client.json isn't the file Google gives for an OAuth client") from None


def _saved() -> dict | None:
    path = Path(Settings().google_user_file)
    try:
        return json.loads(path.read_text()) if path.is_file() else None
    except ValueError:
        return None


def status() -> dict:
    try:
        client = _client()
    except SignInError as exc:
        return {"client": False, "signed_in": False, "problem": str(exc)}
    saved = _saved() or {}
    expired = bool(saved.get("expired"))
    return {"online": Settings().hosted, "client": bool(client), "desktop": bool(client and client["desktop"]),
            "signed_in": bool(saved) and not expired, "expired": expired, "email": saved.get("email")}


def start() -> str:
    """The address of Google's sign-in page."""
    if Settings().hosted:
        raise SignInError("Google only allows this sign-in on your own computer. Sign in there, then send it here with: python -m app.website settings")
    client = _client()
    if not client:
        raise SignInError("Save the OAuth client file as backend/data/google-oauth-client.json first")
    now = time.time()
    for k in [k for k, (_, t) in _pending.items() if now - t > 900]:
        del _pending[k]
    state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    _pending[state] = (verifier, now)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return AUTH_URL + "?" + urlencode({
        "client_id": client["id"], "redirect_uri": REDIRECT, "response_type": "code", "scope": " ".join(SCOPES),
        "access_type": "offline", "prompt": "consent", "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256",
    })


def finish(state: str, code: str) -> str:
    """Swap Google's one-time code for a lasting sign-in. Returns the account's email."""
    entry = _pending.pop(state, None)
    if not entry or time.time() - entry[1] > 900:
        raise SignInError("That sign-in link is old or wasn't started here. Press Sign in with Google again")
    client = _client()
    if not client:
        raise SignInError("The OAuth client file is missing")
    try:
        resp = httpx.post(TOKEN_URL, timeout=30, data={
            "client_id": client["id"], "client_secret": client["secret"], "code": code, "code_verifier": entry[0],
            "grant_type": "authorization_code", "redirect_uri": REDIRECT,
        })
    except httpx.HTTPError:
        raise SignInError("Couldn't reach Google") from None
    body = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
    if resp.is_error or "refresh_token" not in body:
        raise SignInError(f"Google refused the sign-in ({body.get('error_description') or body.get('error') or resp.status_code})")
    if "webmasters.readonly" not in body.get("scope", ""):
        raise SignInError("Tick the Search Console box on Google's page, then sign in again")
    # The ID token comes straight from Google over HTTPS, so its email can be read without checking the signature
    claims = body.get("id_token", "..").split(".")[1]
    email = json.loads(base64.urlsafe_b64decode(claims + "=" * (-len(claims) % 4)) or "{}").get("email", "")
    path = Path(Settings().google_user_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"refresh_token": body["refresh_token"], "email": email, "saved": time.time()}))
    return email


def _mark_expired(saved: dict) -> None:
    """Remembers that Google refused this sign-in, so the dashboard offers to sign in again."""
    now = _saved()
    if now and now.get("refresh_token") == saved["refresh_token"]:  # not when someone just signed in again
        Path(Settings().google_user_file).write_text(json.dumps({**now, "expired": True}))


def headers() -> dict | None:
    """Auth headers for Search Console from the owner's sign-in, or None when nobody has signed in."""
    saved, client = _saved(), _client()
    if not saved or not client:
        return None
    try:
        resp = httpx.post(TOKEN_URL, timeout=30, data={
            "client_id": client["id"], "client_secret": client["secret"],
            "refresh_token": saved["refresh_token"], "grant_type": "refresh_token",
        })
    except httpx.HTTPError:
        raise SignInError("Couldn't reach Google") from None
    if resp.status_code == 400 and resp.json().get("error") == "invalid_grant":
        _mark_expired(saved)
        raise SignInError("Your Google sign-in has expired or was removed. Press Sign in with Google again")
    if resp.is_error:
        raise SignInError(f"Google said {resp.status_code} when renewing the sign-in")
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def sign_out() -> None:
    saved, path = _saved(), Path(Settings().google_user_file)
    if saved:
        try:
            httpx.post("https://oauth2.googleapis.com/revoke", timeout=20, data={"token": saved["refresh_token"]})
        except httpx.HTTPError:
            pass  # deleting the file below is what matters here
    path.unlink(missing_ok=True)
