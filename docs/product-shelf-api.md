# Product Shelf API

Sellers, shops, products and "I need more products" requests of My Product Shelf, in this project's database instead of Neon. The code is in `backend/app/product_shelf.py`. Photos stay in Vercel Blob.

**The live site doesn't use this yet.** It keeps using Neon until the steps under [Moving over](#moving-over) are done.

**Base address:** `https://sidebusiness-ai-agent.fatimaamir.com/api/v1/product-shelf` (on your own computer: `http://localhost:8000/api/v1/product-shelf`)

| What | Endpoint | Seller logged in |
|---|---|---|
| New account | `POST /signup` | no |
| Log in | `POST /login` | no |
| Log out | `POST /logout` | yes |
| The seller, their shop and products | `GET /me` | yes |
| Change the shop or its template | `PUT /me/shop` | yes |
| Add a product | `POST /me/products` | yes |
| Change a product or its photo | `PUT /me/products/{id}` | yes |
| Delete a product | `DELETE /me/products/{id}` | yes |
| Ask for more products | `POST /me/requests` | yes |
| One public gallery | `GET /shops/{slug}` | no |
| Shops with products, for the sitemap | `GET /shops` | no |

## Every request

```
X-Api-Key: <SITE_API_KEY, the same one as the contact form>
X-Session: <the seller's token, where a login is needed>
Content-Type: application/json          (only when you send a body)
```

Call it only from the website's **server**, never from the browser: the key must stay secret. The seller's token goes in the `pr_session` cookie, as it does today. The seller always comes from the token, never from the request.

Every error looks like this. Use `code` to choose the translated text:

```json
{ "success": false, "code": "exists", "error": "There is already an account with this email." }
```

| Status | `code` | Meaning |
|---|---|---|
| 400 | `email`, `password` | Not a valid email, or fewer than 6 characters |
| 400 | `address_short`, `address` | The shop address is too short, or can't be used |
| 401 | `login` | Wrong email or password |
| 401 | `signed_out` | No login, or it ran out: send the seller to `/login` |
| 401 | `key` | Wrong `X-Api-Key`: a setting is wrong, not the seller |
| 403 | `limit` | The shop is full (10 products) |
| 404 | `not_found` | No such shop, or the product isn't this seller's |
| 409 | `exists` | There is already an account with this email |
| 422 | none | A field is too long or the wrong type |
| 429 | `too_many` | More than about 10 logins a minute with one email |
| 503 | `key` | The key isn't set on the host |

## Accounts

`POST /signup` (201) and `POST /login` (200) take `{ "email", "password" }` and give:

```json
{ "token": "64 characters", "expiresAt": "2027-01-29T10:00:00.000Z" }
```

A login lasts 30 days. Signing up also makes the shop. `POST /logout` ends this login.

## The seller's dashboard

`GET /me`

```json
{
  "user": { "id": "...", "email": "ana@example.com" },
  "shop": { "id": "...", "slug": "anas-mugs", "slugCustom": false, "name": "Ana's Mugs", "description": "", "instagram": "", "facebook": "",
            "whatsapp": "", "messenger": "", "template": "fresh", "currency": "USD", "createdAt": "...", "updatedAt": "..." },
  "products": [{ "id": "...", "name": "Mug", "code": "M1", "price": 12.5, "image": "https://...", "width": 800, "height": 600, "createdAt": "..." }],
  "maxProducts": 10
}
```

The names are the same as in Prisma, so `toGallery` and `toDash` keep working. Products come newest first.

`PUT /me/shop` takes any of `name, description, instagram, facebook, whatsapp, messenger, currency, template, slug` and gives `{ "shop" }`. What you leave out stays as it is. The address follows the name until the shop has a product or the seller picks an address. Check `currency` and `template` against the website's own lists first: the API only checks how they are written.

`POST /me/products` (201) takes `{ "name", "code", "price", "image", "width", "height" }`, all optional, and gives `{ "product" }`. Upload the photo to Blob first and send its address. If the answer is an error, delete the uploaded photo again.

`PUT /me/products/{id}` takes any of the same fields and gives `{ "product", "unusedImage" }`. `DELETE /me/products/{id}` gives `{ "success": true, "unusedImage" }`. When `unusedImage` isn't empty, delete that photo from Blob.

`POST /me/requests` (201) takes `{ "email", "wanted", "note" }`. It shows in the dashboard under Product Shelf > Sellers.

## Public pages

`GET /shops/{slug}` gives `{ "shop", "products" }` without the seller's email. `GET /shops` gives `{ "shops": [{ "slug", "updatedAt" }] }`.

## What changes in Product Shelf

`BLOG_API_URL` and `SITE_API_KEY` are already used there. New file `src/lib/api.ts`:

```ts
import "server-only";

const BASE = `${process.env.BLOG_API_URL || "https://sidebusiness-ai-agent.fatimaamir.com"}/api/v1/product-shelf`;

export class ApiError extends Error {
  constructor(public status: number, public code: string) { super(`Product Shelf API: ${status} ${code}`); }
}

export async function api<T>(method: string, path: string, opts: { body?: unknown; token?: string } = {}): Promise<T> {
  const res = await fetch(BASE + path, {
    method,
    headers: {
      "X-Api-Key": process.env.SITE_API_KEY ?? "",
      ...(opts.token && { "X-Session": opts.token }),
      ...(opts.body !== undefined && { "Content-Type": "application/json" }),
    },
    body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
    cache: "no-store",
    signal: AbortSignal.timeout(15000),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, data.code ?? "");
  return data as T;
}
```

| File | Change |
|---|---|
| `src/lib/auth.ts` | `getUser` calls `GET /me` inside React's `cache()`, so one page asks once. Only `signed_out` means "not logged in"; any other error must show an error page. Hashing goes away. |
| `src/app/actions.ts` | `signup`, `login`, `logout`, `saveBusiness`, `requestMoreProducts` and `chooseTemplate` call the API and turn `code` into the translated text |
| `src/app/api/products/**` | The three routes keep the photo upload and call the API for the rest |
| `src/app/dashboard/page.tsx`, `src/app/preview/[template]/page.tsx` | Use the products from `GET /me` |
| `src/lib/shops.ts` | `getPublicGallery` calls `GET /shops/{slug}`, inside `cache()`. Give `null` only for `not_found`. |
| `src/app/sitemap.ts` | Uses `GET /shops` |
| `src/lib/slug.ts`, `src/lib/db.ts`, `prisma/` | Go away at the very end, with `prisma` in `package.json` and `prisma migrate deploy` in `vercel-build` |

## Moving over

1. Deploy this project, so the endpoints are online.
2. Change Product Shelf in its own branch and test it against `http://localhost:8000`. Don't test against the online address: once anything is saved there, the copy in step 4 refuses to run.
3. Pick a quiet moment, and check first what would be copied:

   ```powershell
   cd "D:\Business AI AGENT\backend"; .venv\Scripts\python.exe -m app.website import-product-shelf --dry-run
   ```

4. Copy for real, then put the new Product Shelf online straight away. What sellers change in Neon between these two is lost.

   ```powershell
   cd "D:\Business AI AGENT\backend"; .venv\Scripts\python.exe -m app.website import-product-shelf
   ```

   Passwords, logins, shop addresses and products come along, so sellers notice nothing. To copy again before the switch, add `--replace`. After the switch it always refuses.
5. Keep Neon for a few weeks, and check that the host backs up its database every day.

To go back in the first minutes, put the old version online again in Vercel: Neon is only read, never changed. Later on, what sellers saved here since the switch would be missing in Neon.
