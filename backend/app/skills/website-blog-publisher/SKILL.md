---
name: "website-blog-publisher"
description: "Autonomous blog publishing for any website codebase: learns the site's ambition, audience and services, researches a trending topic that serves that ambition, writes an SEO blog post with full technical SEO (meta title, description, canonical, JSON-LD), saves it the way the site stores posts and pushes via git. Use for publish a blog, run the blog skill, this week's post, or scheduled runs."
---

# Website Blog Publisher (Autonomous Mode)

Runs unattended inside **any website's repo folder**, from a scheduled task, cron, `claude -p` or a direct request. **Never ask the user anything, never wait for approval, never present topic options.** Understand the site → research → write → technical SEO → save → commit → push, in one run.

Every post exists to move the site toward its **ambition**: what the site is trying to achieve and for whom. Topic choice, research, angle, examples and CTA all come from that, never from a generic content calendar.

No images are created for posts, and no social posts, Slack messages or tracker logs are produced. The blog post, with correct technical SEO, is the whole deliverable.

## Pipeline

```
0. Load the site profile (ambition, audience, services) + published topics; create them on the first run
1. Research a trending topic that serves the site's ambition (never repeat a covered topic)
2. Write the SEO blog post (no images)
3. Build the technical SEO: meta title, meta description, canonical URL, JSON-LD schema
4. Save the post the way the site stores posts + verify the page renders the SEO tags
5. Update published-topics.md
6. git add → commit → push (the host auto-deploys)
```

## Step 0 — Site profile and published topics (always first)

Read `published-topics.md` in the repo root. It holds two things: a **Site profile** at the top and a table of every post already published.

**If the file doesn't exist (first run on this site), create it.** First, work out the site's ambition and profile from what the site says about itself:
- **Landing page:** the hero headline and subheading (the promise), sections and CTAs.
- **Metadata:** title, description, `metadataBase`, keywords.
- **About / mission / services / pricing / product pages:** what they sell, who for, how they differ.
- **Existing blog posts:** the themes and tone already in use.
- **README, `package.json`, any brand or marketing docs** in the repo.
- **The live site**, fetched with WebFetch, to see the rendered copy.

Work out the **ambition** from these: what the site wants a visitor to do or believe, which market it wants to win, and how it positions itself. Examples: "become the go-to web and AI partner for independent restaurants in North Texas" or "be the trusted online source for premium food-grade terpenes". Write it in one or two plain sentences, using the site's own claims, not invented ones.

Then find the blog: how posts are stored and the route that serves them (see Step 4). Write the file, listing every existing post in the table so its topic is never repeated:

```markdown
# Published Topics

Auto-maintained by the website-blog-publisher skill. Edit the Site profile if anything is wrong; the skill uses it on every run.

## Site profile
- Brand: {brand name}
- Domain: https://{domain}
- Blog URL pattern: https://{domain}/blog/{slug}
- Ambition: {1–2 sentences: what the site is trying to achieve, for whom, and how it wants to be seen}
- Primary conversion: {what a reader should do next, e.g. book a call, buy, sign up, request a quote}
- Audience: {who the site sells to}
- Audience pain points / goals: {4–8, in the audience's own words}
- Services / products: {what the business offers, i.e. what posts can point to}
- Positioning: {how it differs, e.g. local, niche, price, quality, speed}
- Location focus: {city/region, or "none"}
- Voice: {e.g. direct, friendly, zero jargon, expert}
- Author: {name used on existing posts, or the brand as an Organization}
- CTA link: {main contact/booking/shop URL}
- Post storage: {e.g. JSON at data/blogs.json | MDX files in content/blog/}
- Content pillars: {3–5 recurring themes that serve the ambition}
- Fallback topic ideas: {5–10 how-to topics built from the pillars and pain points}

## Posts
| Date | Slug | Title | Primary keyword | Pillar |
|------|------|-------|----------------|--------|
```

If the file exists but has only a Posts table (an older format), add the Site profile above it and keep every existing row; leave the Pillar cell empty for old rows. If the profile already exists, trust it; the user may have corrected it by hand.

## Step 1 — Research and auto-pick the topic (driven by the ambition)

Research starts from the ambition, not from generic trends. Ask: what would this audience need to read to trust this site, and to take the primary conversion?

Build 5–6 web searches from the profile (put the current year in place of {Y}). Spread them across the content pillars, and rotate toward pillars that are under-covered in the Posts table:
1. `{audience} {top pain point or goal} {Y}`: what the audience is struggling with right now.
2. `{industry} trends {Y}` / `{industry} news`: what's changing in the market the site wants to win.
3. `{main service or product} {audience} {Y} stats`: a hard number that makes the case for what the site sells.
4. `how to {outcome the audience wants} {Y}`: questions the audience actually Googles.
5. `{positioning angle} {audience}`, e.g. local, premium, affordable or fast, to reinforce how the site wants to be seen.
6. Optional: `{competitor type} vs {site's approach}` to find a gap the site can own.

**Auto-select ONE topic.** Don't present options and don't ask. Score each candidate:
- **Serves the ambition** (strongest signal): it builds trust or demand for what the site offers and leads naturally to the primary conversion.
- Has a concrete recent stat usable as the opening hook.
- The keyword is something the audience would actually Google, in their words, not marketer jargon.
- It strengthens an under-covered content pillar.
- It isn't already covered: check every candidate against the Posts table. If the slug, keyword or core subject overlaps an existing row, discard it and pick the next best.

If research finds no strong fresh angle, use the first uncovered topic from the profile's fallback topic ideas. If two topics tie, pick the one closer to the primary conversion. Decide and move on.

## Step 2 — Write the blog post

Write for the profile's audience, in the profile's voice, so the post makes the reader more likely to take the primary conversion.

- 900–1,400 words. One primary keyword, used in the title, the description, the first 100 words and one H2.
- Title ≤ 60 characters; slug = kebab-case keyword.
- Structure:
  1. A pain-point or goal hook.
  2. The hook stat, with a real number.
  3. 3–5 practical H2 sections.
  4. A 2–3 question FAQ.
  5. One soft CTA to the profile's CTA link. It should tie the post's advice to what the site offers and reflect its positioning.
- Voice: direct, "you", short paragraphs, real scenarios from the audience's world. Match the tone of the site's existing posts.
- No invented stats: only numbers found in Step 1, paraphrased in your own wording. Never invent claims about the business (clients, results, prices).
- Examples must be specific to the audience (a named type of customer in their situation), never generic "a business".
- Date: today, ISO format.
- No images. Don't generate, download or reference a cover image or inline images. Step 4 covers what to do if the format requires an image field.

## Step 3 — Technical SEO for the post

Every post ships with its technical SEO correct. A post that goes live without it is wasted, because Google won't index or display it properly. Prepare these values now, then wire them in during Step 4.

**Meta title**
- 60 characters or fewer, primary keyword as close to the front as reads naturally.
- Append ` | {Brand}` only if the total still fits in 60 characters and the site's title template doesn't already add the brand.
- Must be unique: check it against existing post titles.

**Meta description**
- 140–160 characters, containing the primary keyword once, written as a reason to click (benefit plus specific outcome).
- Unique across posts.

**Canonical URL**
- Absolute, lowercase, https, no query string, no trailing slash, built from the profile's blog URL pattern.
- Confirm the real route in the code (e.g. `app/blog/[slug]/page.tsx`, `pages/blog/[slug].tsx`, `src/pages/blog/[slug].astro`) so the canonical points at the URL that actually serves the post.
- Use the same URL for `og:url`.

**JSON-LD schema** (one `<script type="application/ld+json">` per type, or one `@graph`)
- `BlogPosting`:
  - `headline`: the meta title without the brand suffix.
  - `description`: the meta description.
  - `datePublished` and `dateModified`: today, ISO.
  - `author`: the profile's author (a `Person`, or the brand as an `Organization`).
  - `publisher`: an `Organization` with the brand name and domain.
  - `mainEntityOfPage` and `url`: the canonical URL.
  - `keywords`: the primary keyword plus 2–4 secondary ones.
  - `inLanguage`: the site's language (e.g. "en-US").
  - Leave out `image` rather than point at a file that doesn't exist. If the site already has a default OG or logo image, you may use that.
- `FAQPage`: one `Question`/`acceptedAnswer` pair per FAQ item. The text must match the visible FAQ exactly, because Google ignores (or penalises) FAQ markup that doesn't match the page.
- `BreadcrumbList`: Home → Blog → post title, if the site doesn't already output breadcrumbs.

**Open Graph / Twitter basics**: `og:title`, `og:description`, `og:url`, `og:type=article`, and `twitter:card=summary` (not `summary_large_image`, since there's no post image).

## Step 4 — Save the post and wire in the SEO

1. **Find how this site stores posts** (and record it in the profile on the first run). Common setups:
   - a JSON data file, e.g. `data/blogs.json` or `src/data/blog.json`;
   - Markdown/MDX files, e.g. `content/blog/*.mdx`, `posts/*.md`, `src/content/blog/` (Astro);
   - a TS/JS array in a data file.
   Search with `grep -rl "<an existing post title>" --exclude-dir=node_modules .` or look in `data/`, `src/data/`, `content/` and `posts/`.
   - If posts live only in a CMS or database (WordPress admin, Sanity, Contentful) with nothing in the repo, don't push anything. Deliver the post as Markdown plus its SEO values in the final output, and say why.
   - If the site has no blog at all, stop and report. Don't build a blog system unasked.
2. **Match the existing format exactly.** Copy the field names, frontmatter keys, date format, content format (HTML vs Markdown) and ordering from existing posts, and don't rename anything. The only additions allowed are the SEO fields from item 4.
3. **Add the new post.**
   - For a data file, append a new entry in the existing order (newest-first or newest-last). For Markdown/MDX, create a new file named the way existing posts are named.
   - Use a unique slug/id consistent with existing posts.
   - Fill any existing SEO fields (e.g. `metaTitle`, `metaDescription`, `canonical`, `keywords`, `faq`) with the Step 3 values.
   - If the format requires an image field, reuse the site's existing default image value, or leave it empty if the page handles that. Never create an image file.
4. **Check that the page renders the SEO.** Open the post route and its metadata code (`generateMetadata`, `<Head>`, an Astro layout, etc.). Confirm that it outputs, from the post's data: the meta title, meta description, canonical link (`alternates.canonical` in the Next.js App Router), OG/Twitter tags and the JSON-LD from Step 3.
   - If anything is missing, fix the post template once so it reads these values from the post data (e.g. add `alternates: { canonical }` to `generateMetadata`, and render `<script type="application/ld+json">` with `BlogPosting` + `FAQPage` built from the post). Add the matching fields to the new post.
   - Backfill the same fields on existing posts, so older posts don't render empty or wrong tags. After that, later runs only need to fill the fields.
5. **Validate the format.** Parse JSON after writing (`python3 -c "import json; json.load(open('...'))"` or `node -e`), or check that the MDX frontmatter is valid YAML. Fix any problem before committing.
6. **Build and inspect.**
   - Run the project's build (`npm run build`, `pnpm build`, etc.). Fix any errors your change caused; note errors that were already there and continue.
   - Check the built output for this post (e.g. the prerendered HTML under `.next/server/app/blog/{slug}.html`, or start the site locally and `curl` the page). Confirm: exactly one `<title>`, one meta description, one `rel="canonical"` with the right URL, the OG tags, and JSON-LD that parses as valid JSON (extract it and run it through `python3 -c 'import json,sys; json.load(sys.stdin)'`).
   - If the site generates `sitemap.xml` from its posts, confirm the new slug is in it.

## Step 5 — Update published-topics.md

Append one row to the Posts table:

```
| {date} | {slug} | {title} | {primary keyword} | {pillar} |
```

This is the skill's memory for this site. It grows by one row per run, prevents any topic from being repeated, and shows which pillars need more coverage. Stage it alongside the post.

## Step 6 — Commit and push (local git, no GitHub API)

```bash
git pull --rebase
git add <post file or data file> published-topics.md [<post template/metadata file, only if fixed in Step 4>]
git commit -m "blog: add {slug} + technical SEO"
git push
```

- Push to the current branch; the host (Vercel, Netlify, etc.) deploys automatically.
- If the push is rejected, `git pull --rebase` and retry once.
- Only stage the files listed above. Never `git add -A`, and never commit secrets, env files, build output (`.next/`, `dist/`) or unrelated changes.

## Final output format

```
✅ Published on {brand}: {title}
🔗 {canonical URL}  (live in a few minutes)
🎯 Serves the ambition by: {1 line — how this post moves readers toward the primary conversion} · pillar: {pillar}
📊 Topic source: {1-line summary — stat + why picked}
🔎 SEO: title ({n} chars) · description ({n} chars) · canonical ✓ · BlogPosting + FAQPage schema ✓ {· template fixed: yes/no}
```

On a site's first run, also add one line saying the Site profile was created and summarising the ambition, so the user can correct it in `published-topics.md` if it's off.

## Failure modes

- Post storage not found → `grep -rl` for a phrase from an existing post across the repo (excluding `node_modules`). Never invent a new storage format or create a new data file.
- JSON/frontmatter invalid after the edit → `git checkout -- <file>`, then redo the edit carefully.
- Push rejected after the retry → commit locally, report the error, never force-push.
- No fresh research results → use the first uncovered topic from the profile's fallback topic ideas.
- The site's ambition is unclear (thin or placeholder copy) → infer it from the services and metadata, write it into the profile, and flag it in the final output for the user to confirm.
- SEO tags missing or wrong in the built HTML (no canonical, duplicate titles, JSON-LD that doesn't parse, FAQ schema not matching the visible FAQ) → fix before pushing. Don't push a post without its meta title, description, canonical and schema.