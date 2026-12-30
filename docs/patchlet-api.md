# Patchlet API

Journals, streaks, downloads, the leaderboard and the contact form of Patchlet. The code is in `backend/app/patchlet.py`. Firebase is only used to log in.

**Base address:** `https://sidebusiness-ai-agent.fatimaamir.com/api/v1/patchlet` (on your own computer: `http://localhost:8000/api/v1/patchlet`)

| What | Endpoint | Login |
|---|---|---|
| [The journal's list](#get-journal) | `GET /journal` | yes |
| [Name, picture, page order](#put-journal) | `PUT /journal` | yes |
| [Delete the person](#delete-journal) | `DELETE /journal` | yes |
| [One page](#get-journalpagesid) | `GET /journal/pages/{id}` | yes |
| [Save a page](#put-journalpagesid) | `PUT /journal/pages/{id}` | yes |
| [Delete a page](#delete-journalpagesid) | `DELETE /journal/pages/{id}` | yes |
| [A page was made today](#post-activityday) | `POST /activity/day` | yes |
| [A download](#post-activitydownload) | `POST /activity/download` | yes |
| [Streak, days, downloads](#get-activity) | `GET /activity` | yes |
| [Leaderboard](#get-leaderboard) | `GET /leaderboard` | yes |
| [Join or leave it](#put-leaderboardme) | `PUT /leaderboard/me` | yes |
| [Contact form](#post-contact) | `POST /contact` | optional |

## Every request

**Headers**

```
Authorization: Bearer <Firebase ID token>
Content-Type: application/json          (only when you send a body)
```

Get the token with `await user.getIdToken()` before each request. Firebase renews it by itself; a token lasts one hour. The person always comes from the token: a `uid` or `email` in the request is ignored. The first request creates the person here, with the email and name from the token.

```ts
const API = "https://sidebusiness-ai-agent.fatimaamir.com/api/v1/patchlet";

export async function api<T>(method: string, path: string, body?: unknown): Promise<T> {
  const token = await fbAuth().currentUser!.getIdToken();
  const res = await fetch(API + path, {
    method,
    headers: { Authorization: `Bearer ${token}`, ...(body !== undefined && { "Content-Type": "application/json" }) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) throw Object.assign(new Error(data?.error ?? "Something went wrong. Try again later."), { status: res.status });
  return data;
}
```

**Browsers:** requests are accepted from `https://patchlet-app.vercel.app`, `https://localhost` (the Android app) and `http://localhost:3000`. For a new address, add it to `contact_from` in `backend/app/businesses.py`.

**Errors** always look like this, in plain English that can be shown to the person:

```json
{ "success": false, "error": "Please log in." }
```

| Status | Meaning | What the app should do |
|---|---|---|
| 400 | Something in the request isn't allowed | Show the message. Don't send the same thing again |
| 401 | No token, or it is wrong or too old | Get a new token with `getIdToken(true)` and try once more, then ask to log in |
| 409 | See the endpoint. On any endpoint: the account was just deleted | See the endpoint |
| 413 | Too big | Show the message |
| 422 | A field is missing or has the wrong type | Fix the request |
| 429 | More than 120 requests in a minute | Wait a minute |
| 500 | A problem on the server | Try again later |
| 503 | Google can't be reached to check the login | Try again in a minute. **Don't** log the person out |

400, 401, 413, 422, 429, 500 and 503 aren't repeated below unless there is more to say.

## Journal

### GET /journal

Everything needed to see which pages changed. It has no pictures, so it stays small.

```json
{
  "name": "Ana",
  "email": "ana@example.com",
  "avatar": "data:image/jpeg;base64,/9j/4AAQ...",
  "order": ["cover", "k3f9a1x", "back"],
  "pages": { "cover": 1798000000000, "k3f9a1x": 1798000500000, "back": 0 }
}
```

`avatar` is `null` when there is none. `pages` holds each page's `updated`, in milliseconds.

### PUT /journal

Send only what changed. The answer is the same as `GET /journal`.

```json
{ "name": "Ana", "avatar": "data:image/jpeg;base64,/9j/4AAQ...", "order": ["cover", "k3f9a1x", "back"] }
```

- `name`: 1 to 200 characters.
- `avatar`: WebP or JPEG, 100 KB at most. `null` takes it away.
- `order`: the page ids. This replaces the whole list.

### DELETE /journal

Deletes the person and their pages, days, downloads and place on the leaderboard, for good. Their contact messages stay, but no longer say who sent them.

```json
{ "success": true }
```

Call this **before** `deleteUser()` in Firebase, as it needs the token. Any request made afterwards with the same token creates an empty person again, so stop syncing first.

### GET /journal/pages/{id}

```json
{
  "id": "k3f9a1x",
  "kind": "day",
  "date": "2026-12-30",
  "updated": 1798000500000,
  "meta": { "bg": "lined", "frame": "tape" },
  "preview": "data:image/webp;base64,UklGRiQAAABXRUJQ..."
}
```

A page saved by an old app version has `"items": [...]` instead of `preview`. `date` can be `null`.

| Status | Meaning |
|---|---|
| 404 | This person has no page with this id |

### PUT /journal/pages/{id}

Adds the page, or replaces it. Same shape as above:

```json
{
  "kind": "day",
  "date": "2026-12-30",
  "updated": 1798000500000,
  "meta": { "bg": "lined", "frame": "tape" },
  "preview": "data:image/webp;base64,UklGRiQAAABXRUJQ..."
}
```

- The id: 1 to 64 letters, numbers, `-` or `_`. `id` in the body can be left out.
- `kind`: `cover`, `day` or `back`.
- `date`: `YYYY-MM-DD`, or leave it out.
- `updated`: milliseconds, when the page was last changed on the device.
- `meta`: every other small field of the page, such as `bg` and `frame`. 100 KB at most.
- `preview`: WebP or JPEG, 1 MB at most. Or `items`, up to 1 MB, but not both.

```json
{ "success": true, "id": "k3f9a1x", "updated": 1798000500000 }
```

| Status | Meaning |
|---|---|
| 409 | A newer version of this page is saved already: get that one instead. The same `updated` is accepted, so a retry is safe |

Saving a page doesn't change `order` and doesn't count for the streak. Send `PUT /journal` and `POST /activity/day` for those.

### DELETE /journal/pages/{id}

Deletes the page and takes it out of `order`. It also answers with success when the page is gone already, so a retry is safe.

```json
{ "success": true }
```

## Activity

`day` is always the person's **own local date**, not the date in UTC. It may be from 3 days ago to 1 day ahead of today in UTC, so people who were offline don't lose days. Anything else gives **400**: drop it, as sending it again won't help.

### POST /activity/day

Send this when the person makes a page.

```json
{ "day": "2026-12-30", "pages_made": 2 }
```

`pages_made` (1 to 1000) is how many pages they made on that day **so far**, not how many are new. The highest number is kept, so a retry is safe. A day counts once for the streak.

```json
{ "current_streak": 5, "longest_streak": 12, "total_days": 40 }
```

### POST /activity/download

```json
{ "event_id": "9b2f6c1e-3d0a-4b57-9d53-1a2b3c4d5e6f", "day": "2026-12-30", "kind": "book", "pages": 24 }
```

- `event_id`: make a new one for each download with `crypto.randomUUID()`, and keep it for retries. The same one counts once. 1 to 64 letters, numbers and `. _ : -`.
- `kind`: `image`, `pdf`, `book`, `print` or `share`.
- `pages`: how many pages were in it. 1 if left out.

```json
{ "success": true, "counted": true }
```

`counted` is `false` when this event was saved before.

### GET /activity

`GET /activity?today=2026-12-30`

```json
{
  "current_streak": 5,
  "longest_streak": 12,
  "total_days": 40,
  "days": ["2026-12-26", "2026-12-27", "2026-12-28", "2026-12-29", "2026-12-30"],
  "downloads": { "image": 3, "pdf": 1, "book": 0, "print": 0, "share": 2 }
}
```

- `current_streak`: days in a row that end today or yesterday, otherwise 0.
- `days`: the last 366 days with a page, oldest first.
- `today` (optional): the person's own local date. **Send it.** Without it the date in UTC is used, and in America a streak can look finished every evening although the day isn't over there.

| Status | Meaning |
|---|---|
| 400 | `today` is more than one day away from today in UTC |

## Leaderboard

Nobody is on it until they join. It never shows a uid, email, name or picture, only the nickname.

### GET /leaderboard

`GET /leaderboard?by=current` or `?by=longest` (`current` if left out)

```json
{
  "by": "current",
  "people": [
    { "rank": 1, "nickname": "Sunny", "days": 31 },
    { "rank": 2, "nickname": "Paper Fox", "days": 12 },
    { "rank": 2, "nickname": "Zed", "days": 12 },
    { "rank": 4, "nickname": "Ana_B", "days": 9 }
  ],
  "me": { "rank": 27, "days": 5, "joined": true, "nickname": "Ana", "nickname_blocked": false }
}
```

- `people`: the top 20. The same number of days gives the same rank. People with 0 days aren't shown.
- `me.rank` is `null` when the person didn't join or has 0 days.
- `me.nickname_blocked` is `true` when you hid the nickname in the dashboard: ask the person to choose another one.
- Everybody's current streak is worked out with the date in UTC here, so `me.days` can differ from `GET /activity?today=...` for a few hours.

### PUT /leaderboard/me

```json
{ "join": true, "nickname": "Paper Fox" }
```

To leave: `{ "join": false }`. The person is off the leaderboard at once. The nickname is kept, so they can join again without choosing one.

A nickname has 2 to 20 letters (of any language), numbers, spaces, `-` or `_`. No email addresses, links, phone numbers or rude words.

```json
{ "joined": true, "nickname": "Paper Fox", "nickname_blocked": false }
```

| Status | Meaning |
|---|---|
| 400 | The nickname isn't allowed, is missing, or was hidden. `error` says which |
| 409 | Someone already has this nickname. Upper and lower case count as the same |

## Contact form

### POST /contact

Works without a login. If you send the `Authorization` header with a valid token, the message is linked to that person. A wrong token is ignored, and the message is saved anyway.

```json
{
  "name": "Ana",
  "email": "ana@example.com",
  "message": "The book export stops at page 12",
  "kind": "problem",
  "source": "app",
  "app_version": "1.4.0",
  "device": "Pixel 9, Android 16"
}
```

- Required: `email` and `message` (up to 5,000 characters).
- Optional: `name`, `kind` (`question`, `problem` or `idea`), `source` (`website` or `app`), `app_version` (up to 32 characters) and `device` (up to 200).
- `website` is a trap for bots: a hidden field that people never see. Anything sent with it filled in is dropped.

The answer is **201**:

```json
{ "success": true }
```

| Status | Meaning |
|---|---|
| 400 | No valid email, or no message |
| 403 | Not sent from Patchlet's website or app |
| 429 | More than 3 messages in a minute from one visitor, or 20 from everybody |

The form that is on the website now keeps working without changes.

## Bringing the journals over from Firebase

The new app also moves a person's journal itself, the first time they open it. This import brings everyone at once.

1. In [Google Cloud > IAM](https://console.cloud.google.com/iam-admin/iam?project=patchlet), press Grant access and add the `client_email` from `backend/data/google-key.json` with two roles: **Cloud Datastore Viewer** and **Firebase Authentication Viewer**. Both can only read.
2. In the `backend` folder, save the journals and emails from Firebase:

   ```powershell
   .venv\Scripts\python.exe -m app.export_patchlet
   ```

   This makes `data/patchlet.json` and `data/users.json`, which are never committed. People whose app has moved their journal already are left out.
3. In the `backend` folder, first only count, for the online database:

   ```powershell
   .venv\Scripts\python.exe -m app.website import-patchlet data\patchlet.json data\users.json --dry-run
   ```

4. Run it again without `--dry-run`. It shows what was added, updated and skipped, and which pages couldn't be brought over.
5. Delete the two files, as they hold people's private journals, and remove the two roles again.

It is safe to run again: the page with the newer `updated` stays. But do the last run **before** people use the new version. A page or account that somebody deletes afterwards would come back with another import.

For the database on your own computer, use `python -m app.import_patchlet data\patchlet.json --auth data\users.json --dry-run`.

## After deploying

Check that the web host passes the login on: log in to Patchlet and open `GET /journal` with a token. If it says "Please log in." although a valid token was sent, the host removes the `Authorization` header, and its settings need a change.

## Tests

In the `backend` folder: `.venv\Scripts\python.exe -m unittest discover -s tests -t .`
