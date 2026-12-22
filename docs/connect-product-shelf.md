# Connect Product Shelf

You can paste this whole file into Claude Code in the Product Shelf project (`D:\product-rack`), or follow it yourself. Nothing here has been done in that project yet.

| What | Endpoint |
|---|---|
| Show all posts | `GET https://sidebusiness-ai-agent.fatimaamir.com/api/v1/product-shelf/posts` |
| Show one post | `GET https://sidebusiness-ai-agent.fatimaamir.com/api/v1/product-shelf/posts/{slug}` |
| Send the contact form | `POST https://sidebusiness-ai-agent.fatimaamir.com/api/v1/product-shelf/contact` with the header `X-Api-Key` |

The blog is empty until you accept the first post in the dashboard. Fields and error codes: [website-api.md](website-api.md).

This project uses a newer Next.js than most guides: read `AGENTS.md` first. It also has unsaved work in Git, so commit that before you start.

## 1. Settings

In `.env.local` on your computer, and in Vercel under Settings > Environment Variables:

```
BLOG_API_URL=https://sidebusiness-ai-agent.fatimaamir.com
SITE_API_KEY=<the value of PRODUCT_SHELF_API_KEY in D:\Business AI AGENT\.env>
```

Never start these names with `NEXT_PUBLIC_`, or the key becomes public.

## 2. Keep the addresses free

Shops live at `/{slug}`, so a shop called "blog" or "contact" would clash with the new pages. Add `"blog"` and `"contact"` to `RESERVED` in `src/lib/slug.ts`, and check that no shop uses either name already.

## 3. New file `src/lib/blog.ts`

```ts
const BASE = `${process.env.BLOG_API_URL}/api/v1/product-shelf`;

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

## 4. New blog pages

Use the site's own header, colours and components.

- `src/app/blog/page.tsx`: a list from `await getPosts()`, with a friendly line when it is empty.
- `src/app/blog/[slug]/page.tsx`: in this Next.js, `params` is a promise. `content` is ready-made, safe HTML from the dashboard.

```tsx
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getPost } from "@/lib/blog";

type Props = { params: Promise<{ slug: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const post = await getPost((await params).slug);
  if (!post) return {};
  return { title: post.title, description: post.description, keywords: post.keywords, alternates: { canonical: `/blog/${post.slug}` } };
}

export default async function BlogPostPage({ params }: Props) {
  const post = await getPost((await params).slug);
  if (!post) notFound();
  return (
    <article>
      <h1>{post.title}</h1>
      <p>{post.meta}</p>
      <div dangerouslySetInnerHTML={{ __html: post.content }} />
    </article>
  );
}
```

- `src/app/sitemap.ts`: add `/blog`, `/contact` and one entry per post: `` `${SITE}/blog/${post.slug}` `` with `lastModified: post.updated`.
- Link to Blog and Contact from the homepage footer, in both languages (`src/lib/i18n`).

## 5. Contact form

New file `src/app/api/contact/route.ts`, so the key stays on the server:

```ts
export async function POST(request: Request) {
  const form = await request.json().catch(() => ({}));
  const text = (value: unknown) => (typeof value === "string" ? value : "");
  const res = await fetch(`${process.env.BLOG_API_URL}/api/v1/product-shelf/contact`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Api-Key": process.env.SITE_API_KEY ?? "" },
    body: JSON.stringify({ name: text(form.name), email: text(form.email), message: text(form.message), website: text(form.website) }),
    cache: "no-store",
  }).catch(() => null);
  if (res?.ok) return Response.json({ success: true });
  const error = res?.status === 400 ? "Please add a valid email and a message." : "Your message couldn't be sent. Please try again.";
  return Response.json({ success: false, error }, { status: res?.status === 400 ? 400 : 502 });
}
```

Then a page `src/app/contact/page.tsx` with a form that sends `name`, `email`, `message` and the hidden field `website` to `/api/contact`. The form component in [connect-patchlet.md](connect-patchlet.md) works here too: change its `CONTACT_URL` to `"/api/contact"`.

## 6. Check

Run the site, open `/blog`, and send a test message. It should appear in the dashboard under Product Shelf > Messages. Add the two settings in Vercel before you deploy.
