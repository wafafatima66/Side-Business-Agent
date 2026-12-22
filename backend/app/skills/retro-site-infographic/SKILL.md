---
name: "retro-site-infographic"
description: "Make one 1:1 Instagram infographic (1080x1080 PNG, built in HTML, zero credits) about a website's topic (problem, why you need a fix, how-to steps) in one of 20+ design styles, plus a keyword-rich SEO Instagram caption, alt text and hashtags. Use when Fatima asks for an Insta infographic, post or caption for a site, codebase or business."
---

# Site Infographic (multi-style) + SEO caption

One run makes **one 1:1 Instagram infographic** (1080×1080 PNG) about the topic of a website, plus a **keyword-rich, SEO-optimised Instagram caption** to post with it. The infographic shows the problem the site's audience has, why they need a fix, and simple steps to fix it. Each run uses **one design style from the style library below**, and the style changes from run to run so the feed stays varied. It's built in HTML/CSS and rendered to PNG, so it costs zero credits and the text is always spelled correctly.

This skill doesn't change the website, doesn't research competitors, and doesn't commit or push anything.

Don't ask questions during the run. The site is the codebase you're running in, or the URL/business Fatima names. If she names a style ("make it cloudy", "do a cartoon one"), use that style.

## Pipeline

```
1. Understand the site   — what it sells, who it's for, brand name, domain, logo
2. Pick topic + keywords — one problem the audience has, a real stat, the keywords people search
3. Write the content     — problem → why you need it → how-to steps → CTA
4. Pick the style        — the named one, or a fitting one not used recently
5. Build it in HTML      — that style, 1080×1080
6. Render + check        — PNG via Playwright, look at it, fix
7. Write the SEO caption — keyword-rich caption, hashtags, alt text
8. Deliver               — send the PNG + caption package
```

## Step 1 — Understand the site

- **In a codebase:** read the landing page and its sections (e.g. `app/page.tsx`, `src/app/page.tsx`, `pages/index.tsx`, `index.html`), the metadata (title, description, keywords), and find the logo (`public/logo.*`, `favicon.svg`) and the site's primary brand color (Tailwind config or CSS variables).
- **With a URL:** fetch it with WebFetch.
- Note: what the business sells, who it's for, location (if local), the brand name and domain, the main services, and the keywords the site already targets (title, H1, meta description).

## Step 2 — Pick the topic and keywords

Pick one problem the site's audience feels, which the business's service fixes. Example: for a restaurant web agency, "losing orders to delivery-app fees" or "a slow website losing customers".

Run 1–2 quick web searches for a real, recent stat about that problem (e.g. `{problem} statistics {current year}`). Use a stat only if it comes from a credible source, and note the source for the summary. If none is found, leave the stat out rather than inventing one.

Then choose the **keywords** for the caption. Instagram search now matches words in captions, alt text and the post's on-image text, not just hashtags, so real search phrases matter.
- **1 primary keyword:** the phrase the audience would type into Instagram or Google search for this problem, in their own words (e.g. "restaurant online ordering", not "digital order optimisation"). Prefer one that overlaps the site's own target keywords.
- **2–4 secondary keywords:** close variations, the service name, and a location keyword if the business is local (e.g. "Wylie TX restaurants").
- Check them with 1 quick search (e.g. the keyword + "instagram" or the keyword alone) to confirm people actually use that wording.

## Step 3 — Write the infographic content

Use this structure, top to bottom:

1. **Problem** (headline, 4–8 words): the pain, as a question or punchy statement. Include the primary keyword or a close form of it when it reads naturally. Example: "Still losing 30% to delivery apps?"
2. **Why you need it** (one short line, up to ~15 words): the cost of ignoring it, with the stat as a big highlighted number if you have one.
3. **How to fix it** (3–4 numbered steps, each a short bold label plus up to ~8 words): practical steps the reader can actually follow.
4. **CTA footer:** brand name or logo + domain, plus a short action like "Free audit → link in bio".

Keep the total text under about 60 words. It's read on a phone in a few seconds. Write in plain words for the site's real audience, and never invent stats, prices or results.

Some styles reshape this structure; for example, History turns the steps into a timeline and Graphical turns the stat into a chart. That's fine as long as problem → why → steps → CTA still reads clearly.

## Step 4 — Pick the style

1. **If Fatima named a style, use it.** Map loose words to the closest style: "bluey" or "blue" → Ocean Blue, "techy" → Tech HUD, "old" → Vintage or History, "clean" → Minimalist, and so on. Combining two ("pink + cartoon") is fine.
2. **Otherwise pick one that fits the topic and audience** and wasn't used recently:
   - Read the style log at `~/.claude/infographic-styles.log` (one line per run: `date | site | style`). Skip any style used in the last 5 runs.
   - Shortlist the 3–4 styles that suit the subject. A tech/AI topic suits Tech HUD, Digital Pixel, Isometric or Synthwave. Food and local business suit Retro, Cartoon, Diner, Hand-drawn or Pink Pastel. Data-heavy topics suit Graphical or Informative. Calm or wellness topics suit Soft, Cloudy or Ocean Blue.
   - Pick one from the shortlist at random (`python3 -c "import random;print(random.choice([...]))"`).
3. Append the choice to the style log (create the file if it's missing).

You may also invent a new style or blend two from the library, as long as you define its palette, fonts and elements just as clearly.

## Style library

Each style lists a **palette**, **fonts** (all available as `@fontsource/<name>` npm packages), and **signature elements**. Use the palette as given; you may swap in the site's brand color as one accent if it fits. Use 2–4 signature elements, not all of them.

1. **Retro 70s poster**
   - Palette: cream `#FFF4E0`, mustard `#F4B942`, burnt orange `#E8743B`, cherry `#D7263D`, teal `#1B998B`, ink `#1A1423`.
   - Fonts: Shrikhand / Righteous + Space Grotesk.
   - Elements: sunburst rays, wavy rainbow stripes, thick outlines with hard offset shadows, starburst stat badge, paper grain.
2. **Synthwave 80s neon**
   - Palette: night `#140A2E`, hot pink `#FF2E97`, cyan `#21E6F7`, purple `#8B2FF5`, sunset yellow `#FFD23F`.
   - Fonts: Monoton / Audiowide + Rajdhani.
   - Elements: perspective grid floor, striped neon sun, glow (`text-shadow` in pink/cyan), chrome gradient headline.
3. **Ocean Blue ("bluey")**
   - Palette: deep navy `#0B2545`, ocean `#13315C`, sky `#8DA9C4`, aqua `#4CC9F0`, white `#F8FBFF`.
   - Fonts: Poppins / Nunito.
   - Elements: layered wave shapes (SVG paths), blue gradients, rounded white cards with soft shadows, bubble dots.
4. **Pink Pastel / bubblegum**
   - Palette: blush `#FFE5EC`, pink `#FFB3C6`, hot pink `#FB6F92`, lilac `#CDB4DB`, plum ink `#3D1A3A`.
   - Fonts: Fredoka / Baloo 2 + Quicksand.
   - Elements: blobby shapes, sparkles and hearts, rounded pill cards, sticker-style numbered badges with white outline.
5. **Tech HUD / futuristic**
   - Palette: black `#05070D`, panel `#0D1626`, cyan `#00E5FF`, electric blue `#2F6BFF`, lime `#B6FF3B`.
   - Fonts: Orbitron / Exo 2 + JetBrains Mono.
   - Elements: dot or line grid background, circuit lines, corner brackets on cards, scanning-line accent, monospace labels like `// STEP 01`.
6. **Graphical / data viz**
   - Palette: white `#FFFFFF`, charcoal `#22223B`, plus 3 accents: blue `#3A86FF`, coral `#FF6B6B`, yellow `#FFBE0B`.
   - Fonts: Inter / Manrope.
   - Elements: the stat as a big bar, donut or progress chart (pure CSS/SVG), arrows, icon chips, thin dividers. Feels like a polished report graphic.
7. **Cartoon / comic**
   - Palette: yellow `#FFE45E`, red `#FF4D4D`, sky `#5BC0EB`, white, black outline `#111`.
   - Fonts: Bangers / Luckiest Guy + Comic Neue.
   - Elements: comic panels for steps, speech bubbles, halftone dots, "POW"-style burst for the stat, thick black outlines.
8. **Figures / illustrated people**
   - Palette: cream `#FAF3E0`, teal `#2A9D8F`, sand `#E9C46A`, coral `#E76F51`, ink `#264653`.
   - Fonts: DM Sans / Work Sans.
   - Elements: simple original flat SVG people (round head, rounded-rectangle body, no faces or simple dot eyes) acting out the problem and the fix; icon props like a phone, shop or laptop.
9. **History / timeline**
   - Palette: parchment `#F3E9D2`, sepia `#704214`, oxblood `#7B2D26`, gold `#C9A227`, ink `#2B2118`.
   - Fonts: Playfair Display / Cinzel + EB Garamond.
   - Elements: a vertical timeline ("Then → Now → Next") for the steps, aged paper texture, ornamental dividers, a seal or stamp for the stat.
10. **Vintage newspaper / letterpress**
    - Palette: newsprint `#EDE6D6`, black `#1C1C1C`, faded red `#B23A48`.
    - Fonts: Abril Fatface / Old Standard TT + IBM Plex Serif.
    - Elements: masthead headline, column rules, "EXTRA!" banner, halftone photo-like blocks, slightly uneven ink texture.
11. **Soft / pastel gradient**
    - Palette: peach `#FFD6A5`, mint `#CAFFBF`, periwinkle `#A0C4FF`, lavender `#BDB2FF`, slate text `#2E3440`.
    - Fonts: Outfit / Plus Jakarta Sans.
    - Elements: blurred gradient orbs, glassmorphism cards (`backdrop-filter: blur`, white at 40% opacity), gentle shadows, lots of air.
12. **Cloudy / dreamy sky**
    - Palette: sky top `#89CFF0`, sky bottom `#E0F4FF`, cloud white `#FFFFFF`, sun `#FFD97D`, navy text `#1E3A5F`.
    - Fonts: Nunito / Comfortaa.
    - Elements: fluffy SVG clouds (overlapping circles) carrying each step, a soft sun, a dreamy gradient, floating motion feel.
13. **Informative / editorial**
    - Palette: off-white `#F7F7F2`, ink `#111111`, one accent (the brand color or `#E63946`).
    - Fonts: Fraunces / DM Serif Display + Inter.
    - Elements: magazine grid, numbered list with big outlined numerals, a pull-quote for the stat, small source caption.
14. **Digital / pixel 8-bit**
    - Palette: black `#0F0F1B`, green `#39FF14`, magenta `#FF00FF`, yellow `#FFF200`, blue `#00A2FF`.
    - Fonts: Press Start 2P / VT323.
    - Elements: pixel borders (`box-shadow` steps), game HUD ("LEVEL 1/2/3" for steps), progress bar, a pixel heart or coin icon, CRT scanlines.
15. **Minimalist**
    - Palette: white `#FFFFFF` or black `#000000`, one accent only.
    - Fonts: Inter / Inter Tight.
    - Elements: huge whitespace, one big number, thin lines, small numbered steps, no decoration beyond the accent.
16. **Swiss / Bauhaus geometric**
    - Palette: red `#E63946`, blue `#1D4ED8`, yellow `#FACC15`, black, off-white `#F5F1E8`.
    - Fonts: Archivo Black / Space Grotesk.
    - Elements: circles, half-circles, triangles and bold blocks, a strict grid, rotated text label, flush-left type.
17. **Neo-brutalism**
    - Palette: lemon `#FDFD96`, lilac `#C4A1FF`, mint `#7FFFD4`, black outlines.
    - Fonts: Space Grotesk / Archivo.
    - Elements: hard black borders (4px), offset solid shadows, raw boxy cards, sticker labels, slightly rotated cards.
18. **Hand-drawn / notebook**
    - Palette: paper `#FFFDF5`, blue lines `#A7C7E7`, marker red `#E4572E`, pencil `#333`.
    - Fonts: Caveat / Patrick Hand + Kalam.
    - Elements: lined-paper background, doodle arrows and circles (SVG with rough strokes), highlighter marks, tape corners.
19. **Chalkboard**
    - Palette: board `#2F3E36`, chalk white `#F2F2F2`, chalk yellow `#F7E07A`, chalk pink `#F4A7B9`.
    - Fonts: Gochi Hand / Architects Daughter.
    - Elements: chalk texture (noise plus opacity), hand-drawn boxes, wooden frame border, chalk underlines.
20. **Isometric 3D**
    - Palette: indigo `#3F37C9`, violet `#7209B7`, sky `#4CC9F0`, light `#F1F5FF`.
    - Fonts: Sora / Lexend.
    - Elements: isometric blocks or platforms built with CSS transforms or SVG, one step per tier, soft long shadows.
21. **Diner / Americana**
    - Palette: cream `#FFF8E7`, red `#E63946`, mint `#A8DADC`, navy `#1D3557`, yellow `#FFC93C`.
    - Fonts: Lobster / Pacifico + Oswald.
    - Elements: checkerboard strip, neon-sign headline, menu-board layout for the steps, star bullets.
22. **Dark luxury**
    - Palette: black `#0A0A0A`, charcoal `#1A1A1A`, gold `#D4AF37`, ivory `#F5F0E6`.
    - Fonts: Cormorant Garamond / Bodoni Moda + Montserrat.
    - Elements: thin gold lines, elegant serif numerals, subtle marble or noise texture, generous spacing.

Any illustrations (figures, characters, icons) must be **original** simple SVG. Never draw known cartoon characters, mascots or brand figures ("bluey" means the blue color style, not the show), and never use real logos other than the site's own.

## Step 5 — Build it in HTML

**Fonts:** load real font files so rendering doesn't depend on Google Fonts:
```bash
mkdir -p /tmp/infographic && cd /tmp/infographic
npm i --silent @fontsource/<display-font> @fontsource/<body-font>
```
Then use `@font-face` with absolute `file://` paths to the `.woff2` files in `node_modules/@fontsource/*/files/`. If npm isn't available, fall back to Google Fonts `<link>` tags and check that they actually rendered.

**Layout (all styles):**
- Exactly 1080×1080 (`html, body { width:1080px; height:1080px; margin:0; overflow:hidden }`), about 64–80px padding.
- Clear hierarchy: headline biggest (~64–90px), the why-line with the stat highlighted in the style's way (badge, chart, seal, bubble), then 3–4 numbered steps, then a footer with logo and domain.
- High contrast. Every piece of text must be easy to read; decorations go behind or around it, never over it.
- Draw everything with HTML/CSS shapes and inline SVG. No stock photos and no AI images.
- Put the logo in the footer if one exists (absolute file path or inline SVG); otherwise set the brand name in the display font.
- Keep all files in `/tmp/infographic/`, never in the site's repo.

## Step 6 — Render and check

Render with Playwright and the installed Chrome:
```python
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome")  # drop executable_path if Playwright's own Chromium is installed
    page = b.new_page(viewport={"width": 1080, "height": 1080})
    page.goto("file:///tmp/infographic/infographic.html")
    page.wait_for_timeout(800)  # let fonts load
    page.screenshot(path="/tmp/infographic/infographic-{site}-{style}-{date}.png")
    b.close()
```
If Playwright isn't available, `wkhtmltoimage --width 1080 --height 1080 in.html out.png` also works.

Open the PNG with the Read tool and check it:
- It clearly looks like the chosen style. Someone shown the style name should agree at a glance.
- The fonts loaded (the headline isn't in a default system font).
- No text overflows, is clipped, overlaps decorations or is hard to read.
- The problem → why → steps flow reads at a glance.
- It is exactly 1080×1080.

Fix anything wrong and re-render.

## Step 7 — Write the SEO caption

Write the caption so the post can be found in Instagram search (and Google, which indexes public Instagram posts), not just seen by followers. Keywords go in naturally, written for people, never as a keyword dump.

**Caption structure (about 120–220 words):**
1. **Hook line (first ~125 characters).** This is what shows before "…more" and what search weighs most, so put the **primary keyword in the first sentence**. Name the problem in the reader's words. Example: "Restaurant online ordering shouldn't cost you 30% of every sale."
2. **Why it matters (1–2 short lines):** the stat from Step 2 (with the source named briefly, e.g. "per Toast's 2026 report") and what it costs the reader.
3. **The steps (3–4 short lines):** the same steps as the infographic, one per line with a number or emoji bullet. Work 1–2 secondary keywords in naturally.
4. **Value line:** one sentence on how the business helps, including the service keyword and the location keyword if local.
5. **CTA:** one clear action, e.g. "Get a free website audit — link in bio", "Save this for later" or "Comment 'ORDER' and we'll send the checklist". Saves, shares and comments help reach.
6. **Hashtags (5–10, at the end):** a mix of:
   - 2–3 niche topic tags matching the keywords (e.g. #restaurantmarketing #onlineordering);
   - 2–3 audience tags (e.g. #restaurantowner #smallbusinessowner);
   - 1–2 location tags if local (e.g. #wylietx #dfwrestaurants);
   - 1 branded tag (e.g. #codecraftspace).
   Avoid huge generic tags (#love, #business) and banned or spammy tags.

**Rules:**
- The primary keyword appears in the first sentence and once more later; each secondary keyword appears at most once or twice. It must still read like a person wrote it.
- Short lines with line breaks; 2–4 emojis at most, used as bullets or accents.
- Same facts as the infographic: no new stats, and never invented claims.

**Also write:**
- **Alt text** (under ~125 characters, keyword included): Instagram uses it for search and accessibility. Describe the image plainly, e.g. "Infographic: 3 steps to cut restaurant online ordering fees, by Code Craft Space".
- **Location tag** suggestion (city or area) if the business is local.

Save the full caption package to `/tmp/infographic/caption-{site}-{date}.txt` as well, so it's easy to copy.

## Step 8 — Deliver

Send the PNG with SendUserFile. Then reply with the caption package, ready to copy:

```
📝 CAPTION
{full caption with line breaks and hashtags}

🖼️ ALT TEXT
{alt text}

📍 LOCATION TAG
{location, or "none"}

🔑 Keywords: {primary} · {secondary, comma-separated}
```

End with one line: the topic picked, the style used, and the source for any stat. Add that Fatima can ask for any other style by name next time.