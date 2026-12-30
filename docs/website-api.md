# Website API

Blog posts and contact messages live in one online database, in one table each. The business's name in the address keeps them apart.

**Base URL:** `https://sidebusiness-ai-agent.fatimaamir.com` (on your own computer: `http://localhost:8000`)

| Business | Show posts | Contact form | How the form proves itself |
|---|---|---|---|
| Code Craft Space | `GET /api/v1/code-craft-space/posts` | `POST /api/v1/code-craft-space/contact` | `X-Api-Key`: `CODE_CRAFT_SPACE_API_KEY` |
| Product Shelf | `GET /api/v1/product-shelf/posts` | `POST /api/v1/product-shelf/contact` | `X-Api-Key`: `PRODUCT_SHELF_API_KEY` |
| Patchlet | none | `POST /api/v1/patchlet/contact` | no key: must be sent from Patchlet's own website or app |

One post: add its slug, for example `/api/v1/code-craft-space/posts/restaurant-gift-cards-sell-more`. Reading posts needs no key.

Patchlet's app also keeps its journals, streaks and downloads here: see the [Patchlet API](patchlet-api.md).

Product Shelf's sellers, shops and products can be kept here too: see the [Product Shelf API](product-shelf-api.md). The live site still uses Neon.

What to change in each website: [Code Craft Space](connect-code-craft-space.md), [Product Shelf](connect-product-shelf.md), [Patchlet](connect-patchlet.md). The examples below use Code Craft Space.

## 1. All posts

`GET /api/v1/code-craft-space/posts?limit=100&offset=0&category=Marketing` (every option can be left out)

```json
{
  "posts": [{
    "slug": "restaurant-gift-cards-sell-more", "title": "...", "description": "...", "author": "Fatima Amir",
    "date": "2026-12-18", "updated": "2026-12-18", "readTime": "6 min", "category": "Marketing",
    "excerpt": "...", "meta": "December 2026 | 6 min read", "keywords": ["..."]
  }],
  "total": 14
}
```

Newest first. `content` and `faq` are left out to keep it small.

## 2. One post

`GET /api/v1/code-craft-space/posts/restaurant-gift-cards-sell-more`

The same fields plus `"content"` (HTML) and `"faq": [{ "q": "...", "a": "..." }]`. An unknown slug gives **404**.
The names match `src/data/blog-posts.json`, so the page design doesn't need to change.

## 3. Contact form

`POST /api/v1/code-craft-space/contact` with the headers `Content-Type: application/json` and `X-Api-Key: <your key>`

```json
{ "name": "Jane", "email": "jane@example.com", "phone": "", "company": "", "package": "", "timeline": "", "message": "Hello" }
```

Only `email` and `message` are required (message: up to 5,000 characters). An optional `website` field is a trap for bots: add it to the form as a hidden input, and anything sent with it filled in is dropped.

| Status | Meaning |
|---|---|
| 201 | Saved: `{ "success": true }` |
| 400 | No valid email, or no message: `{ "success": false, "error": "..." }` |
| 401 | Wrong or missing key |
| 422 | A field is too long or the wrong type |
| 429 | More than 20 messages in a minute |
| 503 | The site's key isn't set on the host: run the `keys` command below |

Call it from the website's **server**, never from the browser, so the key stays secret. Only Patchlet's form is sent from the browser: it has a few more optional fields ([Patchlet API](patchlet-api.md)), needs no key, gives **403** from any other website, and takes 3 messages a minute from one visitor.

## Hosting

One Python app on the host serves both parts at the same address:

- **The website API**, open to your websites as described above.
- **The dashboard**, behind a password. Without the login, everything except the API, `/health` and `/login` is refused (`backend/app/login.py`).

Uploads go straight from your computer over SSH. The `DEPLOY_` lines in `.env` say where. Run these in the `backend` folder.

**The first time**

1. `.venv\Scripts\python.exe -m app.website keys` makes the secret keys and `data/host.env`.
2. On the host, create a **PostgreSQL** database. Put its name, user and password in `data/host.env`. `DB_HOST=/run/postgresql` is right for this host: its PostgreSQL has no `localhost` address.
3. `.venv\Scripts\python.exe -m app.website settings` uploads `host.env` to the website's folder, outside `public_html`, so it can't be opened from the web.
4. `.venv\Scripts\python.exe -m app.website deploy` uploads the API to `api`, next to `public_html`.
5. On the host's Python page:

   | Setting | Value |
   |---|---|
   | Python version | Python 3.12 |
   | App folder | `api` |
   | Startup file | `main.py` |
   | Entry point | `app` |
   | App type | ASGI |
   | Requirements file | `requirements.txt` |

   Start it, then press Install requirements, then restart it.
6. `https://<your address>/health` should show `{"ok":true,...}`.
7. `.venv\Scripts\python.exe -m app.website connect https://<your address>` sends all posts online.
8. `.venv\Scripts\python.exe -m app.website password` asks for the dashboard's password, then uploads the settings, the AI key and the Google files.
9. `.venv\Scripts\python.exe -m app.website move` copies your drafts, numbers and to-dos online, once.

**After every change**

`.venv\Scripts\python.exe -m app.website deploy`

It builds the dashboard's pages, checks here and on the host that the new version starts, installs new Python packages, swaps it in, restarts it, and checks that the new version is online. `host.env` and the database stay as they are.

**Good to know**

- Forgot the password, or want to sign everyone out? Run the `password` command again.
- `keys` can be run again: it only adds keys that are missing, for example for a new website.
- `add-video` puts a finished video online as a draft.
- After changing `.env`, or signing in to Google again on your computer, run the `settings` command.
- Instagram images need Chromium, which the host doesn't have, so they are still made on your computer.
- The dashboard on your computer keeps its own drafts and numbers. After `move`, use the online one.
