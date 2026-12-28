"""Private analytics: Google Analytics, Search Console, Google Play installs and Instagram.

Each connector takes a business and returns metrics, or raises:
  NotSetUp   nothing is wrong, the account just isn't connected yet
  Problem    it is connected but the platform refused; the text is safe to show on the dashboard
All access is read-only. Keys are read from .env on every run, so adding one needs no restart.
"""
import csv
import hashlib
import io
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlparse

import httpx

from . import google_signin
from .config import Settings

DAYS = 30
GOOGLE_SCOPES = [
    "https://www.googleapis.com/auth/analytics.readonly",
    "https://www.googleapis.com/auth/webmasters.readonly",
    "https://www.googleapis.com/auth/devstorage.read_only",
]
INSTAGRAM = "https://graph.instagram.com"


class NotSetUp(Exception):
    pass


class Problem(Exception):
    pass


def _call(method: str, url: str, **kw) -> httpx.Response:
    """Request that never puts the URL (it can hold a token) into an error message."""
    try:
        resp = httpx.request(method, url, timeout=40, **kw)
    except httpx.HTTPError as exc:
        raise Problem(f"Couldn't reach {urlparse(url).netloc} ({type(exc).__name__})") from None
    if resp.is_error:
        try:
            body = resp.json()
            err = body.get("error")
            message = (err.get("message") if isinstance(err, dict) else err) or body.get("message")
        except (ValueError, AttributeError):
            message = None
        raise Problem(f"{urlparse(url).netloc} said {resp.status_code}: {message or 'no details'}"[:300])
    return resp


def _metric(source: str, name: str, value, day: str | None = None) -> dict:
    m = {"source": source, "name": name, "value": float(value or 0)}
    if day:
        m["date"] = day
    return m


def _host(url: str) -> str:
    return (urlparse(url).netloc or url).lower().removeprefix("www.").rstrip("/")


# --- Google -----------------------------------------------------------------

def _google_headers() -> dict:
    path = Path(Settings().google_key_file)
    if not path.is_file():
        raise NotSetUp("Add the Google key file")
    from google.auth.exceptions import GoogleAuthError
    from google.auth.transport.requests import Request
    from google.oauth2 import service_account

    try:
        creds = service_account.Credentials.from_service_account_file(str(path), scopes=GOOGLE_SCOPES)
        creds.refresh(Request())
    except (GoogleAuthError, ValueError) as exc:
        raise Problem(f"Google didn't accept the key file ({type(exc).__name__})") from None
    return {"Authorization": f"Bearer {creds.token}"}


def _ga4_stream(headers: dict, tag: str) -> tuple[str, str]:
    """Find the property and data stream of a site's G-XXXX tag, or an app's package name, among the ones shared with the key."""
    admin = "https://analyticsadmin.googleapis.com/v1beta"
    summaries = _call("GET", f"{admin}/accountSummaries", headers=headers, params={"pageSize": 200}).json()
    for account in summaries.get("accountSummaries", []):
        for prop in account.get("propertySummaries", []):
            streams = _call("GET", f"{admin}/{prop['property']}/dataStreams", headers=headers).json()
            for s in streams.get("dataStreams", []):
                if tag in (s.get("webStreamData", {}).get("measurementId"), s.get("androidAppStreamData", {}).get("packageName")):
                    return prop["property"], s["name"].rsplit("/", 1)[-1]
    raise NotSetUp(f"Give the Google key's email Viewer access to the Analytics property of {tag}")


def google_analytics(biz: dict) -> list[dict]:
    if not biz.get("ga4"):
        raise NotSetUp("This website has no Google Analytics tag yet. Add one to the site first")
    headers = _google_headers()
    prop, stream = _ga4_stream(headers, biz["ga4"])

    def report(dimensions, days=DAYS):
        return _call("POST", f"https://analyticsdata.googleapis.com/v1beta/{prop}:runReport", headers=headers, json={
            "dateRanges": [{"startDate": f"{days}daysAgo", "endDate": "yesterday"}],
            "dimensions": dimensions,
            # Several websites can share one property, so count only this site's stream
            "dimensionFilter": {"filter": {"fieldName": "streamId", "stringFilter": {"value": stream}}},
            "metrics": [{"name": "activeUsers"}, {"name": "screenPageViews"}],
            "limit": 1000,
        }).json().get("rows", [])

    with ThreadPoolExecutor(6) as pool:  # Google takes seconds per question, so ask them together
        total, daily = pool.submit(report, []), pool.submit(report, [{"name": "date"}], 2 * DAYS)  # twice as long, to compare
        # Visitors can't be added up from days: someone who comes twice is one visitor
        now = {days: pool.submit(report, [], days) for days in (7, 30)}
        before = {days: pool.submit(_ga4_before, headers, prop, stream, days) for days in (7, 30)}
        lists = [pool.submit(_ga4_list, headers, prop, stream, name, days) for name in GA4_LISTS for days in (7, 30)]
    total = total.result()
    values = [v["value"] for v in total[0]["metricValues"]] if total else [0, 0]
    out = [_metric("ga4", "visitors_30d", values[0]), _metric("ga4", "views_30d", values[1])]
    for row in daily.result():
        d = row["dimensionValues"][0]["value"]
        for i, name in enumerate(("visitors_daily", "views_daily")):
            out.append(_metric("ga4", name, row["metricValues"][i]["value"], f"{d[:4]}-{d[4:6]}-{d[6:]}"))
    for days in (7, 30):
        rows = now[days].result()
        counts = [int(v["value"]) for v in rows[0]["metricValues"]] if rows else [0, 0]
        out.append({"source": "ga4", "name": f"totals_{days}d", "rows": [
            {"label": label, "value": counts[i], "before": before[days].result()[i]} for i, label in enumerate(("visitors", "views"))]})
    return out + [f.result() for f in lists]


def _ga4_before(headers: dict, prop: str, stream: str, days: int) -> list[int]:
    """Visitors and views in the same number of days before."""
    rows = _call("POST", f"https://analyticsdata.googleapis.com/v1beta/{prop}:runReport", headers=headers, json={
        "dateRanges": [{"startDate": f"{2 * days}daysAgo", "endDate": f"{days + 1}daysAgo"}],
        "dimensionFilter": {"filter": {"fieldName": "streamId", "stringFilter": {"value": stream}}},
        "metrics": [{"name": "activeUsers"}, {"name": "screenPageViews"}],
    }).json().get("rows", [])
    return [int(v["value"]) for v in rows[0]["metricValues"]] if rows else [0, 0]


GA4_LISTS = {"pages": ("pageTitle", "screenPageViews"), "countries": ("country", "activeUsers"), "sources": ("sessionPrimaryChannelGroup", "sessions")}


def _ga4_list(headers: dict, prop: str, stream: str, name: str, days: int) -> dict:
    """The top of one list, with the same number for the days before it."""
    dimension, metric = GA4_LISTS[name]
    rows = _call("POST", f"https://analyticsdata.googleapis.com/v1beta/{prop}:runReport", headers=headers, json={
        "dateRanges": [{"name": "now", "startDate": f"{days}daysAgo", "endDate": "yesterday"},
                       {"name": "before", "startDate": f"{2 * days}daysAgo", "endDate": f"{days + 1}daysAgo"}],
        "dimensions": [{"name": dimension}],
        "dimensionFilter": {"filter": {"fieldName": "streamId", "stringFilter": {"value": stream}}},
        "metrics": [{"name": metric}], "limit": 1000,
    }).json().get("rows", [])
    seen: dict[str, dict] = {}
    for row in rows:
        label, period = (d["value"] for d in row["dimensionValues"])
        seen.setdefault(label, {"now": 0, "before": 0})[period] = int(row["metricValues"][0]["value"])
    top = sorted(((k, v) for k, v in seen.items() if v["now"]), key=lambda kv: -kv[1]["now"])[:6]
    return {"source": "ga4", "name": f"{name}_{days}d", "rows": [{"label": k, "value": v["now"], "before": v["before"]} for k, v in top]}


def app_analytics(biz: dict) -> list[dict]:
    """How the Android app is used, from Firebase. Counts only people who allowed statistics in the app."""
    headers = _google_headers()
    prop, stream = _ga4_stream(headers, biz["play_package"])
    rows = _call("POST", f"https://analyticsdata.googleapis.com/v1beta/{prop}:runReport", headers=headers, json={
        "dateRanges": [{"startDate": "28daysAgo", "endDate": "yesterday"}],
        "dimensionFilter": {"filter": {"fieldName": "streamId", "stringFilter": {"value": stream}}},
        "metrics": [{"name": "newUsers"}, {"name": "activeUsers"}],
    }).json().get("rows", [])
    first, active = [v["value"] for v in rows[0]["metricValues"]] if rows else (0, 0)
    return [_metric("firebase", "app_first_opens_28d", first), _metric("firebase", "app_active_users_28d", active)]


SEARCH_LATE = 3  # days until Google's search numbers are complete. The dashboard counts back from here too


def search_console(biz: dict) -> list[dict]:
    # Your own Google sign-in when there is one; otherwise the key file
    try:
        headers = google_signin.headers()
    except google_signin.SignInError as exc:
        raise Problem(str(exc)) from None
    signed_in = headers is not None
    if not signed_in:
        if not Path(Settings().google_key_file).is_file():
            raise NotSetUp("Press Sign in with Google on the Connections page")
        headers = _google_headers()
    base = "https://www.googleapis.com/webmasters/v3/sites"
    sites = [s["siteUrl"] for s in _call("GET", base, headers=headers).json().get("siteEntry", [])
             if s.get("permissionLevel") != "siteUnverifiedUser"]
    host = _host(biz["site"])
    match = next((s for s in sites if s == f"sc-domain:{host}"), None) or next(
        (s for s in sites if not s.startswith("sc-domain:") and _host(s) == host), None)
    if not match:
        raise NotSetUp(f"Add {host} to Search Console with the Google account you signed in with" if signed_in
                       else "Press Sign in with Google on the Connections page")

    def query(dimensions, start=DAYS, end=0):
        today = date.today()
        return _call("POST", f"{base}/{quote(match, safe='')}/searchAnalytics/query", headers=headers, json={
            "startDate": (today - timedelta(days=start)).isoformat(), "endDate": (today - timedelta(days=end)).isoformat(),
            "dimensions": dimensions, "rowLimit": 1000,
        }).json().get("rows", [])

    with ThreadPoolExecutor(6) as pool:
        total, daily = pool.submit(query, []), pool.submit(query, ["date"], 2 * DAYS + SEARCH_LATE)
        periods = {(days, back): pool.submit(query, [], SEARCH_LATE + back * days - 1, SEARCH_LATE + (back - 1) * days) for days in (7, 30) for back in (1, 2)}
    total = (total.result() or [{}])[0]
    out = [_metric("search_console", "search_clicks_30d", total.get("clicks")),
           _metric("search_console", "search_impressions_30d", total.get("impressions"))]
    if total.get("position"):
        out.append(_metric("search_console", "search_position", round(total["position"], 1)))
    for r in daily.result():
        out.append(_metric("search_console", "search_clicks_daily", r.get("clicks"), r["keys"][0]))
        out.append(_metric("search_console", "search_shown_daily", r.get("impressions"), r["keys"][0]))
    for days in (7, 30):
        now, before = ((periods[days, back].result() or [{}])[0] for back in (1, 2))
        out.append({"source": "search_console", "name": f"search_{days}d", "rows": [
            {"label": label, "value": int(now.get(key, 0)), "before": int(before.get(key, 0))} for label, key in (("clicks", "clicks"), ("shown", "impressions"))]})
    return out


def _play_report(headers: dict, bucket: str, kind: str, package: str, dimension: str) -> list[dict] | None:
    """The rows of the last 30 days from one of Google Play's monthly report files. None when there is no file yet."""
    today, rows, found = date.today(), [], False
    since = (today - timedelta(days=DAYS)).isoformat()
    for month in sorted({since[:7].replace("-", ""), today.strftime("%Y%m")}):
        name = quote(f"stats/{kind}/{kind}_{package}_{month}_{dimension}.csv", safe="")
        try:
            resp = _call("GET", f"https://storage.googleapis.com/storage/v1/b/{bucket}/o/{name}", headers=headers, params={"alt": "media"})
        except Problem as exc:
            if " 404" in str(exc):  # this month's file isn't written yet
                continue
            if " 403" in str(exc):
                raise NotSetUp("In Play Console, invite the Google key's email with \"View app information and download bulk reports\"") from None
            raise
        found = True
        rows += [r for r in csv.DictReader(io.StringIO(resp.content.decode("utf-16"))) if r["Date"] >= since]
    return rows if found else None


def google_play(biz: dict) -> list[dict]:
    bucket = Settings().play_bucket.strip().removeprefix("gs://").split("/")[0]
    if not bucket:
        raise NotSetUp("Add PLAY_BUCKET from Play Console")
    headers = _google_headers()
    days = _play_report(headers, bucket, "installs", biz["play_package"], "overview")
    if days is None:
        raise Problem("No install reports in the bucket yet. Google adds them 3 to 7 days late")
    installs = {r["Date"]: float(r.get("Daily User Installs") or r.get("Daily Device Installs") or 0) for r in days}
    out = [_metric("play", "installs_30d", sum(installs.values()))]
    newest = max(days, key=lambda r: r["Date"], default={})
    if active := newest.get("Active Device Installs") or newest.get("Installs on active devices"):
        out.append(_metric("play", "active_devices", active))
    out += [_metric("play", "installs_daily", v, d) for d, v in installs.items()]
    # Column names differ in upper and lower case between Google's reports
    store = [{k.lower(): v for k, v in r.items() if k} for r in _play_report(headers, bucket, "store_performance", biz["play_package"], "country") or []]
    if store:
        visitors = sum(float(r.get("store listing visitors") or 0) for r in store)
        out.append(_metric("play", "store_visitors_30d", visitors))
        if visitors:
            out.append(_metric("play", "store_conversion", round(100 * sum(float(r.get("store listing acquisitions") or 0) for r in store) / visitors, 1)))
    return out


# --- Instagram --------------------------------------------------------------

def _instagram_token(first: str) -> str:
    """Instagram tokens last 60 days. Renew weekly and keep the newest one in the git-ignored data folder."""
    store = Path(Settings().instagram_token_store)
    saved = json.loads(store.read_text()) if store.is_file() else {}
    key = hashlib.sha256(first.encode()).hexdigest()[:16]
    entry = saved.setdefault(key, {"token": first, "renewed": time.time()})
    if time.time() - entry["renewed"] > 7 * 86400:
        try:
            new = _call("GET", f"{INSTAGRAM}/refresh_access_token",
                        params={"grant_type": "ig_refresh_token", "access_token": entry["token"]}).json()
            entry.update(token=new["access_token"], renewed=time.time())
        except Problem:
            pass  # the current token may still work; if not, the next call says so
    store.parent.mkdir(parents=True, exist_ok=True)
    store.write_text(json.dumps(saved))
    return entry["token"]


def instagram(biz: dict) -> list[dict]:
    first = getattr(Settings(), biz["instagram_token"]).strip()
    if not first:
        raise NotSetUp(f"Add {biz['instagram_token'].upper()}")
    auth = {"access_token": _instagram_token(first)}
    me = _call("GET", f"{INSTAGRAM}/me", params={"fields": "user_id,username,followers_count,media_count", **auth}).json()
    me = me["data"][0] if me.get("data") else me
    if me.get("username", "").lower() != biz["instagram"].lower():
        raise Problem(f"This token belongs to @{me.get('username')}, not @{biz['instagram']}")
    now = datetime.now(timezone.utc)
    out = [_metric("instagram", "ig_followers", me.get("followers_count"))]

    media = _call("GET", f"{INSTAGRAM}/me/media", params={"fields": "timestamp", "limit": 50, **auth}).json().get("data", [])
    times = [datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z") for m in media]
    out.append(_metric("instagram", "ig_posts_30d", sum(t > now - timedelta(days=DAYS) for t in times)))
    out.append(_metric("instagram", "ig_days_since_post", (now - max(times)).days if times else 999))

    insights = _call("GET", f"{INSTAGRAM}/me/insights", params={
        "metric": "reach,views", "period": "day", "metric_type": "total_value",
        "since": int((now - timedelta(days=DAYS)).timestamp()), "until": int(now.timestamp()), **auth,
    }).json().get("data", [])
    out += [_metric("instagram", f"ig_{m['name']}_30d", m["total_value"]["value"]) for m in insights if m.get("total_value")]
    return out


# key: (label, which businesses it applies to, function)
CONNECTORS = {
    "google_analytics": ("Google Analytics", lambda b: b.get("site"), google_analytics),
    "search_console": ("Search Console", lambda b: b.get("site"), search_console),
    "instagram": ("Instagram", lambda b: b.get("instagram"), instagram),
    "google_play": ("Google Play installs", lambda b: b.get("play_package"), google_play),
    "app_analytics": ("App use (Firebase)", lambda b: b.get("play_package"), app_analytics),
}


def collect(biz: dict) -> tuple[list[dict], list[dict]]:
    """All metrics, plus the state of each platform: connected, setup (not connected yet) or error."""
    metrics, states = [], []
    for key, (label, applies, fn) in CONNECTORS.items():
        if not applies(biz):
            continue
        try:
            metrics += fn(biz)
            status, detail = "connected", ""
        except NotSetUp as exc:
            status, detail = "setup", str(exc)
        except Problem as exc:
            status, detail = "error", str(exc)
        except Exception as exc:  # unexpected reply shape; the type alone can't leak a token
            status, detail = "error", f"{label} sent something unexpected ({type(exc).__name__})"
        states.append({"platform": key, "label": label, "status": status, "detail": detail})
    return metrics, states
