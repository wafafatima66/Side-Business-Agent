# Website API: Code Craft Space

The blog posts and contact messages live in Side-Business Agent's database. The website reads and sends them through three endpoints.

**Base URL:** `http://localhost:8000` while developing. Once hosted, for example `https://sidebusiness-ai-agent.fatimaamir.com`.

| What | Method | Path | Key needed |
|---|---|---|---|
| All posts | GET | `/api/v1/code-craft-space/posts` | No |
| One post | GET | `/api/v1/code-craft-space/posts/{slug}` | No |
| Contact form | POST | `/api/v1/code-craft-space/contact` | Yes, `X-Api-Key` |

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
| 503 | `CODE_CRAFT_SPACE_API_KEY` isn't set in the API's `.env` |

Call it from the website's **server** (`src/app/api/contact/route.ts`), never from the browser, so the key stays secret.

## Using it in Code Craft Space (Next.js)

Settings, in `.env.local` and in Vercel. Don't start the names with `NEXT_PUBLIC_`:

```
BLOG_API_URL=http://localhost:8000
SITE_API_KEY=<the value of CODE_CRAFT_SPACE_API_KEY in .env>
```

`src/lib/blog.ts`:

```ts
const BASE = `${process.env.BLOG_API_URL}/api/v1/code-craft-space`;

export type PostSummary = {
  slug: string; title: string; description: string; author: string; date: string; updated: string;
  readTime: string; category: string; excerpt: string; meta: string; keywords: string[];
};
export type Post = PostSummary & { content: string; faq: { q: string; a: string }[] };

// Checked again every 5 minutes. If the API is down, visitors keep seeing the last saved page.
const options = { next: { revalidate: 300 } };

export async function getPosts(): Promise<PostSummary[]> {
  const res = await fetch(`${BASE}/posts?limit=500`, options);
  if (!res.ok) throw new Error(`Blog API: ${res.status}`);
  return (await res.json()).posts;
}

export async function getPost(slug: string): Promise<Post | null> {
  const res = await fetch(`${BASE}/posts/${encodeURIComponent(slug)}`, options);
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`Blog API: ${res.status}`);
  return res.json();
}
```

Then change these files:

1. `src/app/blog/page.tsx`: make the page `async` and use `const posts = await getPosts()`.
2. `src/app/blog/[slug]/page.tsx`: use `await getPost(slug)`, and `await getPosts()` for the related posts and `generateStaticParams`. `faq` is now always a list, so check `post.faq.length` instead of `post.faq`.
3. `src/app/sitemap.ts`: add one entry per post. This also fixes "No blog posts in the sitemap":

   ```ts
   const posts = await getPosts();
   return [...staticRoutes, ...posts.map((p) => ({ url: `${baseUrl}/blog/${p.slug}`, lastModified: p.updated }))];
   ```

4. `src/app/api/contact/route.ts`: replace the Google Sheets and Resend parts with:

   ```ts
   const res = await fetch(`${process.env.BLOG_API_URL}/api/v1/code-craft-space/contact`, {
     method: "POST",
     headers: { "Content-Type": "application/json", "X-Api-Key": process.env.SITE_API_KEY ?? "" },
     body: JSON.stringify({ name, email, phone: sanitizedPhone, company, package: selectedPackage, timeline, message }),
     cache: "no-store",
   });
   if (!res.ok) return NextResponse.json({ success: false, error: "Your message couldn't be sent. Please try again." }, { status: 502 });
   return NextResponse.json({ success: true });
   ```

Put the API online before you deploy these changes. Vercel can't reach `localhost`, so the build would fail.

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
- After changing `.env`, or signing in to Google again on your computer, run the `settings` command.
- Instagram images need Chromium, which the host doesn't have, so they are still made on your computer.
- The dashboard on your computer keeps its own drafts and numbers. After `move`, use the online one.
