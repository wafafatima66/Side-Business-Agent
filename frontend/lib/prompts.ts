import type { Business, Task } from "@/lib/api";

/** To-dos that are solved in the website's code or hosting. */
export const isSiteFix = (t: Task) => t.source === "website";

/** What good looks like for each check. Keys are the findings in backend/app/agents/checks.py. */
const HOW: Record<string, string> = {
  "Website is down": "Find out why the site doesn't answer: check the latest deployment and its build log before changing any code.",
  "Homepage is slow to respond": "Find what makes the server slow to answer (data fetched on every visit, no caching, cold starts) and fix the biggest cause. Measure before and after.",
  "Homepage title is the wrong length for Google": "Rewrite the homepage title to 15-65 characters: main keyword first, then the brand name.",
  "Homepage meta description needs work": "Rewrite the homepage meta description to 50-165 characters. Say what it is, who it is for and why to click. Only claim what the site really offers.",
  "Homepage should have exactly one H1 heading": "Keep one H1 that says what the business does and turn the others into H2s without changing how they look.",
  "Homepage canonical link is missing or wrong": "Set a canonical link on every page that points to that page's own public address. Don't point every page at the homepage, and never at localhost.",
  "No share image for social links": "Add a 1200x630 share image in the site's own style, with og:image, its size and alt text, and a large Twitter card. Use the full public address.",
  "No structured data on the homepage": "Add JSON-LD that fits the business (Organization, SoftwareApplication or similar). Use only facts shown on the site; no invented ratings or prices.",
  "Homepage images have no alt text": "Give each image a short, honest description. Use an empty alt for purely decorative ones.",
  "No visitor tracking found on the homepage": "Check whether analytics is already installed but loaded late. If it really is missing, ask me for the measurement ID before adding it.",
  "robots.txt is missing": "Add a robots.txt that allows crawling and links to the sitemap.",
  "Sitemap is missing": "Add a sitemap.xml that lists every public page and is built from the site's own routes.",
  "Sitemap lists the wrong web address": "Find where the site's address is read. If it comes from an environment variable that isn't set on the host, tell me its exact name and value to add there. Also make the code fall back to the live address, so localhost can never reach production.",
  "Some pages in the sitemap don't open": "For each address, restore the page, redirect it to the right one, or take it out of the sitemap.",
  "No blog posts in the sitemap": "Check whether the site has a blog. If it does, add every post to the sitemap from the place the posts are stored, so new ones are added by themselves. If it doesn't, stop and tell me.",
};

const issue = (t: Task, n: number) =>
  [`${n}. ${t.finding} (${t.severity})`, t.suggestion && `   From the weekly check: ${t.suggestion}`, HOW[t.finding] && `   How to fix it: ${HOW[t.finding]}`].filter(Boolean).join("\n");

const where = (b: Business) => [
  b.site && `Live site: ${b.site}`,
  b.folder ? `Local folder: ${b.folder}` : b.repo && "Local folder: ask me where my copy is, or clone the repo into a new folder.",
  b.repo && `GitHub repo: ${b.repo}`,
].filter(Boolean).join("\n");

const RULES = `Rules:
- First check that each problem still exists on the live site. If one is already fixed, say so and skip it.
- Run git status before you start. Leave any unfinished changes of mine alone, and don't include them in a commit.
- Change only what these problems need, and follow the way the code is already written.
- Never read out or commit passwords, keys or tokens.
- Build the site and check the result in the page's HTML before you call it done.
- Show me what changed and ask before you commit or push, because a push goes live.`;

function sitePrompt(b: Business, tasks: Task[]) {
  return `Fix ${tasks.length === 1 ? "this problem" : `these ${tasks.length} problems`} on my website "${b.name}".

${where(b)}

${tasks.map((t, i) => issue(t, i + 1)).join("\n\n")}

${RULES}

When you finish, list each problem with what you changed, how you checked it, and anything I have to do myself.`;
}

function instagramPrompt(b: Business) {
  return `Help me with this week's Instagram for my business "${b.name}" (@${b.instagram}).
${b.site ? `Website: ${b.site}. Read it first, so you know what I offer.` : "I have no website. Ask me what the account is about if you need to know."}

Give me:
1. Three post ideas for this week. For each: the hook, what to show, and why my audience would care.
2. The best one written out in full: the text on the image, a caption and 5-8 fitting hashtags.
3. Three friendly replies I can adapt for comments and messages.
4. A one-line check of what my bio should say and link to.

Use plain, friendly language. Don't invent customers, numbers, prices or offers. Don't post anything; I'll post it myself.`;
}

function playPrompt(b: Business, t: Task) {
  const ratings = /rating/i.test(t.finding);
  return `Help me with this Google Play problem for my app "${b.name}".

App: https://play.google.com/store/apps/details?id=${b.play_package}
${b.app_folder ? `App code: ${b.app_folder}\n` : ""}
Problem: ${t.finding}
From the weekly check: ${t.suggestion ?? ""}

${ratings ? `Do two things:
1. Add Google's official in-app review prompt. Show it after a happy moment (for example, a finished page), not on first launch, and at most once every few months. Don't ask "do you like the app?" first, and don't offer rewards: Google Play forbids both.
2. Write a short, polite message I can send to people who already use the app, asking for an honest review.` : "Find the likely cause and tell me what to check in Play Console, step by step."}

Rules:
- Look at how the app is built before you change it, and run git status first if it uses git. Leave my unfinished changes alone.
- Test what you can and tell me what needs a real phone or a new release.
- Don't publish a release or commit anything without asking me.`;
}

function blogPrompt(b: Business) {
  return `Write one new blog post for my website "${b.name}".

${where(b)}

- Read the site and its existing posts first. Pick a useful topic we haven't covered that my visitors would search for, and tell me why you chose it.
- Match the existing posts' format, tone and length. Include a title, slug, meta description and links to related pages.
- Check every fact, and don't invent numbers, quotes or customers.
- Show me the draft first. Don't commit or push until I approve it.`;
}

function connectionPrompt(b: Business, t: Task) {
  return `In my Side Business Backstage project (the dashboard), this connection for "${b.name}" stopped working.

Problem: ${t.finding}
What it said: ${t.suggestion ?? ""}

Find out whether the cause is a slow network, an expired sign-in or key, or missing access, then fix it or give me exact steps. The code is in backend/app/connectors.py. Never print my keys or tokens, and don't ask me to paste them in chat.`;
}

/** The request to paste into Claude for one to-do, or for several website to-dos of the same business. */
export function promptFor(b: Business, tasks: Task[]): string {
  const t = tasks[0];
  if (tasks.length > 1 || isSiteFix(t)) return sitePrompt(b, tasks);
  if (t.source === "play") return playPrompt(b, t);
  if (t.source === "blog") return blogPrompt(b);
  if (t.source === "connection") return connectionPrompt(b, t);
  return instagramPrompt(b);
}
