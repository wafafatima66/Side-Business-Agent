"""Puts the dashboard and the website API on the web host, and links this computer to them.

With WEBSITE_API_URL set, publishing, unpublishing and contact messages go through the online API. Without it,
everything stays in the local database.

    python -m app.website keys                 make the secret keys that are missing, and data/host.env, the host's settings file
    python -m app.website pack                 make data/website-api.zip, the files to upload
    python -m app.website deploy               pack, check, upload over SSH, restart and check that it is online
    python -m app.website password             choose the online dashboard's password, then upload the settings
    python -m app.website settings             upload data/host.env, the AI key and the Google files again after a change
    python -m app.website move                 copy this computer's drafts, numbers and to-dos online, once
    python -m app.website add-video BUSINESS FILE.mp4 TITLE CAPTION.txt "#tag #tag"   put a video online as a draft
    python -m app.website import-patchlet DATA.json [USERS.json] [--dry-run]   bring Patchlet's journals from Firebase online
    python -m app.website import-product-shelf [--dry-run] [--replace]   copy Product Shelf's sellers and shops from Neon online
    python -m app.website connect https://...  check the online API, send it all posts, then switch the dashboard over
"""
import getpass
import json
import os
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime
from pathlib import Path

import httpx
from sqlalchemy import select

from .businesses import BUSINESSES
from .config import Settings, settings as current
from .db import BlogPost, SessionLocal

BACKEND = Path(__file__).resolve().parent.parent
ENV = BACKEND.parent / ".env"
HOST_ENV = BACKEND / "data" / "host.env"
ZIP = BACKEND / "data" / "website-api.zip"
FRONTEND = BACKEND.parent / "frontend"
# What the online dashboard needs from this computer: these lines of .env, and these files
COPIED = ["LLM_PROVIDER", "OPENROUTER_API_KEY", "OPENROUTER_MODEL_FAST", "OPENROUTER_MODEL_SMART", "OPENROUTER_MODEL_BACKUP",
          "ANTHROPIC_API_KEY", "GITHUB_TOKEN", "PLAY_BUCKET", "INSTAGRAM_TOKEN_PRODUCT_SHELF", "INSTAGRAM_TOKEN_PATCHLET",
          "INSTAGRAM_TOKEN_FUN_FACTORY", "MONTHLY_BUDGET_USD", "TIMEZONE"]
COPIED_FILES = ["google-key.json", "google-oauth-client.json", "google-user.json"]


class WebsiteError(Exception):
    """Safe to show on the dashboard; never contains a key."""


class TooOld(WebsiteError):
    """Nothing there: a wrong id, or the host runs a version without this endpoint."""


def online() -> bool:
    return bool(Settings().website_api_url)


def call(method: str, path: str, url: str | None = None, **kw):
    s = Settings()
    base = (url or s.website_api_url).rstrip("/")
    try:
        resp = httpx.request(method, f"{base}/api/v1/{path}", headers={"X-Admin-Key": s.website_admin_key}, timeout=25, **kw)
    except httpx.HTTPError as exc:
        raise WebsiteError(f"Couldn't reach the website API ({type(exc).__name__}). Nothing was changed") from None
    if resp.status_code == 401:
        raise WebsiteError("The website API refused the key. WEBSITE_ADMIN_KEY must be the same in .env and on the host")
    if resp.status_code == 400 and isinstance(why := resp.json().get("detail"), str):
        raise WebsiteError(why)
    if resp.status_code >= 400:
        raise (TooOld if resp.status_code in (404, 405) else WebsiteError)(f"The website API answered with error {resp.status_code}. Nothing was changed")
    return resp.json()


def push(post: BlogPost, url: str | None = None) -> None:
    call("PUT", f"{post.business}/posts/{post.slug}", url, json=post.public())


def _set_env(name: str, value: str, file: Path | None = None) -> None:
    """Set one line in .env (or another settings file) and leave every other line as it is."""
    file = file or ENV
    text = file.read_text(encoding="utf-8") if file.exists() else ""
    line = f"{name}={value}"
    if re.search(rf"^{name}=", text, re.MULTILINE):
        text = re.sub(rf"^{name}=.*$", lambda _: line, text, flags=re.MULTILINE)
    else:
        text = f"{text.rstrip()}\n\n{line}\n"
    file.write_text(text, encoding="utf-8")


def keys() -> None:
    names = ["WEBSITE_ADMIN_KEY"] + [b["api_key"].upper() for b in BUSINESSES.values() if b.get("api_key")]
    for name in names:
        if not getattr(Settings(), name.lower()):
            _set_env(name, secrets.token_hex(32))
    if HOST_ENV.exists():
        there = HOST_ENV.read_text(encoding="utf-8")
        new = [n for n in names if not re.search(rf"^{n}=.+", there, re.MULTILINE)]
        for name in new:
            _set_env(name, getattr(Settings(), name.lower()), HOST_ENV)
        print(f"Added to .env and {HOST_ENV.name}: {', '.join(new) or 'nothing, every key is there already'}")
        if new:
            settings()
        return
    values = "\n".join(f"{n}={getattr(Settings(), n.lower())}" for n in names)
    HOST_ENV.write_text("# Settings for the website API on the web host. Private: never share or commit this file.\n"
                        "# From the host's Databases page (PostgreSQL):\n"
                        f"DB_HOST=/run/postgresql\nDB_PORT=5432\nDB_NAME=\nDB_USER=\nDB_PASSWORD=\n\n# Made for you, don't change:\n{values}\n", encoding="utf-8")
    print(f"Done. The keys are in .env and in {HOST_ENV}. Fill in the DB_ lines there.")


def build_pages() -> Path:
    """The dashboard as plain files, which the online app serves itself."""
    env = {**os.environ, "NEXT_PUBLIC_ONLINE": "1", "NEXT_PUBLIC_API_URL": "", "BUSINESS_IDS": ",".join(BUSINESSES)}
    print("Building the dashboard's pages (about a minute)...", flush=True)
    done = subprocess.run([shutil.which("npm") or "npm", "run", "build"], cwd=FRONTEND, env=env, capture_output=True, encoding="utf-8", errors="replace")
    if done.returncode:
        raise WebsiteError(f"Nothing was uploaded, because the pages don't build:\n{(done.stdout + done.stderr)[-1500:]}")
    return FRONTEND / "out"


def pack() -> str:
    pages = build_pages()
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ("main.py", "requirements.txt"):
            z.write(BACKEND.parent / "website-api" / name, name)
        for top, folder in (("app", BACKEND / "app"), ("ui", pages)):
            for file in sorted(folder.rglob("*")):
                if file.is_file() and "__pycache__" not in file.parts:
                    z.write(file, f"{top}/{file.relative_to(folder).as_posix()}")
        version = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        z.writestr("VERSION", version)  # shown by /health
    print(f"Made {ZIP}")
    return version


# Runs on the host. The app folder and host.env are next to public_html, so nothing in them can be opened from the web.
REMOTE = """set -e
cd {app}
rm -rf tmp/new && mkdir tmp/new && python3 -m zipfile -e tmp/new.zip tmp/new
rm tmp/new.zip
venv=~/virtualenv/{app}/3.12
cd tmp/new
if [ -x $venv/bin/python ]; then
  $venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt </dev/null
  # The new version must start here, on the host, before it may replace the running one
  DB_NAME= DATABASE_URL=sqlite:///check.db $venv/bin/python -c "import main" </dev/null
else echo "NOTE: press Install requirements on the host's Python page once"; fi
cd ../..
for part in app ui main.py requirements.txt VERSION; do rm -rf $part && mv tmp/new/$part $part; done
rm -rf tmp/new
[ -f ../host.env ] || echo "NOTE: host.env isn't on the host yet. Run: python -m app.website settings"
touch tmp/restart.txt
"""


def _ssh(program: str, *args: str, **kw) -> str:
    s = Settings()
    if not (s.deploy_ssh and s.deploy_site):
        raise WebsiteError("Add DEPLOY_SSH and DEPLOY_SITE to .env first (docs/website-api.md)")
    port = ["-P" if program == "scp" else "-p", str(s.deploy_port)]
    key = ["-i", str(Path(s.deploy_key).expanduser()), "-o", "IdentitiesOnly=yes"] if s.deploy_key else []
    command = [program, *port, *key, "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=20", "-o", "ServerAliveInterval=10", *args]
    for pause in (5, 15, None):  # the connection sometimes drops; everything but the last step can safely be sent again
        done = subprocess.run(command, capture_output=True, timeout=600, **kw)
        dropped = b"onnection" in done.stderr
        if not done.returncode or not dropped or pause is None or "bash -s" in args:
            break
        time.sleep(pause)
    if done.returncode:
        raise WebsiteError(f"The upload stopped: {done.stderr.decode(errors='replace').strip()[-400:]}")
    return done.stdout.decode(errors="replace").strip()


def _site_folder() -> str:
    return f"websites/{Settings().deploy_site}"


def settings() -> None:
    if not HOST_ENV.exists() or not all(re.search(rf"^{n}=.+", HOST_ENV.read_text(encoding="utf-8"), re.MULTILINE) for n in ("DB_NAME", "DB_USER", "DB_PASSWORD")):
        raise WebsiteError(f"First run the keys command and fill in DB_NAME, DB_USER and DB_PASSWORD in {HOST_ENV}")
    mine = re.findall(rf"^(?:{'|'.join(COPIED)})=.+$", ENV.read_text(encoding="utf-8"), re.MULTILINE)
    text = "\n".join([HOST_ENV.read_text(encoding="utf-8").rstrip(), "", "# Copied from .env by the settings command:", *(m.strip() for m in mine), ""])
    app = shlex.quote(f"{_site_folder()}/api")
    _put(text.encode(), f"{_site_folder()}/host.env")
    _ssh("ssh", Settings().deploy_ssh, f"mkdir -p {app}/data {app}/tmp && chmod 700 {app}/data")
    files = [f for f in COPIED_FILES if (BACKEND / "data" / f).is_file()]
    for name in files:
        _put((BACKEND / "data" / name).read_bytes(), f"{_site_folder()}/api/data/{name}")
    _ssh("ssh", Settings().deploy_ssh, f"touch {app}/tmp/restart.txt")
    print(f"Your settings are on the host, where only the app can read them: host.env, {len(mine)} lines from .env and {len(files)} Google files.")


def _put(content: bytes, to: str) -> None:
    """Private file on the host, replaced in one step."""
    to = shlex.quote(to)
    _ssh("ssh", Settings().deploy_ssh, f"umask 077; cat > {to}.new && mv {to}.new {to}", input=content)


def password() -> None:
    if not HOST_ENV.exists():
        raise WebsiteError("Run the keys command first")
    from .login import hash_password
    first = getpass.getpass("Choose the dashboard's password (12 characters or more, nothing shows while you type): ")
    if len(first) < 12:
        raise WebsiteError("Too short: use 12 characters or more. Nothing was changed")
    if first != getpass.getpass("Type it again: "):
        raise WebsiteError("Those two aren't the same. Nothing was changed")
    _set_env("DASHBOARD_PASSWORD_HASH", hash_password(first), HOST_ENV)
    settings()
    print(f"Sign in at https://{Settings().deploy_site}")


def add_video(business: str, file: str, title: str, caption_file: str, hashtags: str = "") -> None:
    source = Path(file)
    if source.suffix != ".mp4" or not source.is_file():
        raise WebsiteError("Give the path of an .mp4 file")
    if business not in BUSINESSES:
        raise WebsiteError(f"Unknown business. Use one of: {', '.join(BUSINESSES)}")
    name = f"{business}-{re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:60]}-{secrets.token_hex(3)}.mp4"
    app, target = f"{_site_folder()}/api", Settings().deploy_ssh
    _ssh("ssh", target, f"mkdir -p {shlex.quote(app + '/data/media')}")
    _ssh("scp", str(source), f"{target}:{app}/data/media/{name}")
    details = {"business": business, "title": title, "caption": Path(caption_file).read_text(encoding="utf-8").strip(), "hashtags": hashtags.split(), "file": name}
    print(_ssh("ssh", target, f"cd {shlex.quote(app)} && ~/virtualenv/{shlex.quote(app)}/3.12/bin/python -m app.add_video", input=json.dumps(details).encode()))


def move() -> None:
    from .move_data import dump
    app = f"{_site_folder()}/api"
    target = Settings().deploy_ssh
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / "move.json"
        print("From this computer:", dump(str(file)))
        _put(file.read_bytes(), f"{app}/tmp/move.json")
    images = [str(f) for f in Path(current.media_dir).glob("*") if f.is_file()]
    _ssh("ssh", target, f"mkdir -p {shlex.quote(app + '/data/media')}")
    if images:
        _ssh("scp", *images, f"{target}:{app}/data/media/")
    print(_ssh("ssh", target, f"cd {shlex.quote(app)} && ~/virtualenv/{shlex.quote(app)}/3.12/bin/python -m app.move_data tmp/move.json; code=$?; rm -f tmp/move.json; exit $code"))


def import_patchlet(*given: str) -> None:
    """Runs import_patchlet.py on the host, next to the online database. The files are removed from the host afterwards."""
    files = [Path(g) for g in given if g != "--dry-run"]
    if not 1 <= len(files) <= 2 or not all(f.is_file() for f in files):
        raise WebsiteError("Give the path of the file with the journals, and if you have it the file with the users")
    app, names = f"{_site_folder()}/api", ["tmp/patchlet.json", "tmp/patchlet-users.json"][:len(files)]
    for file, name in zip(files, names):
        _put(file.read_bytes(), f"{app}/{name}")
    options = " --auth ".join(names) + (" --dry-run" if "--dry-run" in given else "")
    print(_ssh("ssh", Settings().deploy_ssh, f"cd {shlex.quote(app)} && ~/virtualenv/{shlex.quote(app)}/3.12/bin/python -m app.import_patchlet {options}; "
                                             f"code=$?; rm -f {' '.join(names)}; exit $code"))


def import_product_shelf(*options: str) -> None:
    """Reads Neon here, and runs import_product_shelf.py on the host. The data goes straight in, without a file on either side."""
    from .import_product_shelf import ImportProblem, read_neon
    if wrong := set(options) - {"--dry-run", "--replace"}:
        raise WebsiteError(f"I don't know {', '.join(sorted(wrong))}. Nothing was changed")
    try:
        data = read_neon(Path(BUSINESSES["product-shelf"]["folder"]) / ".env")
    except ImportProblem as exc:
        raise WebsiteError(str(exc)) from None
    print("In Neon:", ", ".join(f"{name} {len(rows)}" for name, rows in data.items()), flush=True)
    app = f"{_site_folder()}/api"
    print(_ssh("ssh", Settings().deploy_ssh, f"cd {shlex.quote(app)} && ~/virtualenv/{shlex.quote(app)}/3.12/bin/python -m app.import_product_shelf {' '.join(options)}",
               input=json.dumps(data).encode()))


def deploy() -> None:
    s = Settings()
    version = pack()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:  # a broken version must never replace the running one
        with zipfile.ZipFile(ZIP) as z:
            z.extractall(tmp)
        env = {**os.environ, "DATABASE_URL": "sqlite:///check.db", "DB_NAME": ""}
        check = subprocess.run([sys.executable, "main.py"], cwd=tmp, env=env, capture_output=True, text=True, timeout=60)
    if check.returncode:
        raise WebsiteError(f"Nothing was uploaded, because the API doesn't start:\n{check.stderr[-800:]}")
    app = f"{_site_folder()}/api"
    _ssh("ssh", s.deploy_ssh, f"mkdir -p {shlex.quote(app + '/tmp')}")
    _ssh("scp", str(ZIP), f"{s.deploy_ssh}:{app}/tmp/new.zip")
    notes = _ssh("ssh", s.deploy_ssh, "bash -s", input=REMOTE.format(app=shlex.quote(app)).encode())
    print("\n".join(filter(None, ["Uploaded.", notes])), flush=True)
    end = time.time() + 30
    while time.time() < end:
        try:
            if httpx.get(f"https://{s.deploy_site}/health", timeout=8).json().get("version") == version:
                print(f"Online: https://{s.deploy_site} runs version {version}")
                return
        except (httpx.HTTPError, ValueError, AttributeError):
            pass
        time.sleep(3)
    print("The files are on the host, but this version isn't running yet. Start or restart the app on the host's Python page.")


def connect(url: str) -> None:
    if not url.startswith("https://") and "//localhost" not in url and "//127.0.0.1" not in url:
        raise WebsiteError("Use the https:// address, so the keys can't be read on the way")
    sites = [k for k, b in BUSINESSES.items() if (b.get("blog") or {}).get("store") == "database"]
    for site in sites:
        call("GET", f"{site}/messages", url)  # proves the address and the key before anything is sent
    with SessionLocal() as db:
        posts = list(db.scalars(select(BlogPost).where(BlogPost.business.in_(sites)).order_by(BlogPost.date, BlogPost.id)))
        for post in posts:
            push(post, url)
    _set_env("WEBSITE_API_URL", url.rstrip("/"))
    print(f"Connected. {len(posts)} posts are online, and the dashboard now uses {url}")


if __name__ == "__main__":
    try:
        {"keys": keys, "pack": pack, "deploy": deploy, "settings": settings, "password": password, "move": move, "add-video": add_video, "import-patchlet": import_patchlet, "import-product-shelf": import_product_shelf, "connect": connect}[sys.argv[1]](*sys.argv[2:])
    except WebsiteError as exc:
        sys.exit(str(exc))
