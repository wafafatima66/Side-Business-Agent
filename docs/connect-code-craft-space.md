# Connect Code Craft Space

You can paste this whole file into Claude Code in the Code Craft Space project (`code-craft-room`), or follow it yourself. Nothing here has been done in that project yet.

| What | Endpoint |
|---|---|
| Show all posts | `GET https://sidebusiness-ai-agent.fatimaamir.com/api/v1/code-craft-space/posts` |
| Show one post | `GET https://sidebusiness-ai-agent.fatimaamir.com/api/v1/code-craft-space/posts/{slug}` |
| Send the contact form | `POST https://sidebusiness-ai-agent.fatimaamir.com/api/v1/code-craft-space/contact` with the header `X-Api-Key` |

Fields and error codes: [website-api.md](website-api.md).

## 1. Settings

In `.env.local` on your computer, and in Vercel under Settings > Environment Variables:

```
BLOG_API_URL=https://sidebusiness-ai-agent.fatimaamir.com
SITE_API_KEY=<the value of CODE_CRAFT_SPACE_API_KEY in D:\Business AI AGENT\.env>
```

Never start these names with `NEXT_PUBLIC_`, or the key becomes public.

## 2. New file `src/lib/blog.ts`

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

## 3. Blog pages

The fields have the same names as in `src/data/blog-posts.json`, so the design stays the same.

- `src/app/blog/page.tsx`: make the page `async`, remove the JSON import and use `const posts = await getPosts()`.
- `src/app/blog/[slug]/page.tsx`: use `await getPost(slug)` and call `notFound()` when it is `null`. Use `await getPosts()` for related posts and `generateStaticParams`. `faq` is always a list, so check `post.faq.length`.
- `src/app/sitemap.ts`: add one entry per post: `` `${baseUrl}/blog/${post.slug}` `` with `lastModified: post.updated`.

## 4. Contact form

In `src/app/api/contact/route.ts`, keep the existing checks and replace the Resend and Google Sheets parts with:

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

This stops the emails: messages then appear only in the dashboard.

## 5. Check

Run the site, open `/blog` and one post, and send a test message. It should appear in the dashboard under Code Craft Space > Messages. Add the two settings in Vercel before you deploy.
