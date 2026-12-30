"""Saves Patchlet's journals from Firebase as the two files import_patchlet.py reads. Firebase itself is only read.

    python -m app.export_patchlet            makes data/patchlet.json and data/users.json
    python -m app.export_patchlet --check    only counts people

Uses data/google-key.json. Its email needs two roles in the patchlet project: Cloud Datastore Viewer and Firebase
Authentication Viewer. People whose app has moved their journal already (movedAt) are left out, as another copy could
bring back pages they deleted since. The files hold private journals: delete them after the import.
"""
import json
import sys
from pathlib import Path

from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account
from requests import RequestException

from .config import Settings

PROJECT = "patchlet"
USERS = f"https://firestore.googleapis.com/v1/projects/{PROJECT}/databases/(default)/documents/users"
LOGINS = f"https://identitytoolkit.googleapis.com/v1/projects/{PROJECT}/accounts:batchGet"
JOURNALS_FILE, USERS_FILE = Path("data/patchlet.json"), Path("data/users.json")


class ExportProblem(Exception):
    """Safe to show: never holds anything from a journal."""


def value(v: dict):
    """A value the way Firestore's web API writes it, as plain JSON."""
    kind, inner = next(iter(v.items()))
    if kind == "mapValue":
        return fields(inner)
    if kind == "arrayValue":
        return [value(x) for x in inner.get("values", [])]
    return int(inner) if kind == "integerValue" else inner


def fields(doc: dict) -> dict:
    return {name: value(v) for name, v in doc.get("fields", {}).items()}


def _session() -> AuthorizedSession:
    file = Path(Settings().google_key_file)
    if not file.is_file():
        raise ExportProblem(f"There is no key at {file}")
    return AuthorizedSession(service_account.Credentials.from_service_account_file(str(file), scopes=["https://www.googleapis.com/auth/cloud-platform"]))


def _get(web, url: str, **params) -> dict:
    try:
        got = web.get(url, params=params, timeout=60)
    except (RequestException, GoogleAuthError) as exc:
        raise ExportProblem(f"Couldn't reach Firebase ({type(exc).__name__}). Nothing was saved") from None
    if got.status_code == 403:
        raise ExportProblem(f"The Google key may not read Patchlet's {'emails' if url == LOGINS else 'journals'} yet. Nothing was saved")
    if got.status_code != 200:
        raise ExportProblem(f"Firebase answered with error {got.status_code}. Nothing was saved")
    return got.json()


def _all(web, url: str, what: str, **params):
    while True:
        got = _get(web, url, **params)
        yield from got.get(what, [])
        if not got.get("nextPageToken"):
            return
        params["nextPageToken" if url == LOGINS else "pageToken"] = got["nextPageToken"]


def read(web) -> tuple[dict, list[dict], int]:
    """The journals, the logins' emails, and how many people were left out because their app moved them."""
    logins = [{"localId": u["localId"], "email": u["email"]} for u in _all(web, LOGINS, "users", maxResults=500) if u.get("email")]
    journals, moved = {}, 0
    for doc in _all(web, USERS, "documents", pageSize=100, showMissing="true"):
        uid, profile = doc["name"].rsplit("/", 1)[-1], fields(doc)
        if profile.get("movedAt"):
            moved += 1
            continue
        pages = {p["name"].rsplit("/", 1)[-1]: fields(p) for p in _all(web, f"{USERS}/{uid}/pages", "documents", pageSize=8)}
        journals[uid] = {"profile": profile, "pages": pages}
    return journals, logins, moved


def main() -> None:
    web = _session()
    if "--check" in sys.argv:
        logins = sum(1 for _ in _all(web, LOGINS, "users", maxResults=500))
        found = [fields(d) for d in _all(web, USERS, "documents", pageSize=300, showMissing="true", **{"mask.fieldPaths": "movedAt"})]
        print(f"The key works: {logins} logins, {len(found)} journals, {sum(bool(f.get('movedAt')) for f in found)} of them moved by the app already")
        return
    journals, logins, moved = read(web)
    JOURNALS_FILE.write_text(json.dumps(journals), encoding="utf-8")
    USERS_FILE.write_text(json.dumps({"users": logins}), encoding="utf-8")
    print(f"Saved {len(journals)} people with {sum(len(j['pages']) for j in journals.values())} pages, and {len(logins)} emails. Left out: {moved} whose app moved them already")


if __name__ == "__main__":
    try:
        main()
    except ExportProblem as exc:
        sys.exit(str(exc))
