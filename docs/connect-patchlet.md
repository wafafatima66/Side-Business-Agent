# Connect Patchlet

You can paste this whole file into Claude Code in the Patchlet project (`D:\Scrapbook App\web`), or follow it yourself. Nothing here has been done in that project yet.

| What | Endpoint |
|---|---|
| Send the contact form | `POST https://sidebusiness-ai-agent.fatimaamir.com/api/v1/patchlet/contact` |

**No key is needed, and no settings.** Patchlet is built as plain files, which can't hide a key. The server accepts this form only from `https://patchlet-app.vercel.app`, the Android app and `http://localhost:3000`, and at most 3 messages a minute from one visitor. If the site moves to another address, add it to `contact_from` in Side Business Backstage's `backend/app/businesses.py`.

This project uses a newer Next.js than most guides: read `AGENTS.md` first.

## 1. New file `src/components/ContactForm.tsx`

```tsx
"use client";
import { useState, type FormEvent } from "react";

const CONTACT_URL = "https://sidebusiness-ai-agent.fatimaamir.com/api/v1/patchlet/contact";

export default function ContactForm() {
  const [state, setState] = useState<"idle" | "sending" | "sent">("idle");
  const [error, setError] = useState("");

  const send = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    setState("sending");
    setError("");
    try {
      const res = await fetch(CONTACT_URL, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(fields) });
      if (res.ok) return setState("sent");
      setError((await res.json()).error ?? "Your message couldn't be sent. Please try again.");
    } catch {
      setError("Your message couldn't be sent. Check your connection and try again.");
    }
    setState("idle");
  };

  if (state === "sent") return <p role="status">Thank you! We got your message.</p>;
  return (
    <form onSubmit={send}>
      <label>Name<input name="name" autoComplete="name" maxLength={200} /></label>
      <label>Email<input name="email" type="email" autoComplete="email" maxLength={254} required /></label>
      <label>Message<textarea name="message" rows={5} maxLength={5000} required /></label>
      {/* People never see this field; only bots fill it in */}
      <input name="website" tabIndex={-1} autoComplete="off" aria-hidden="true" style={{ position: "absolute", left: "-9999px" }} />
      {error && <p role="alert">{error}</p>}
      <button disabled={state === "sending"}>{state === "sending" ? "Sending..." : "Send message"}</button>
    </form>
  );
}
```

## 2. New page `src/app/contact/page.tsx`

Show `<ContactForm />` in the same layout and style as the privacy page.

## 3. Link to it

- Add a Contact link next to Privacy in the footers (`Landing.tsx`, `BlogShell.tsx`) and in the profile menu.
- Add `"/contact/"` to the list in `src/app/sitemap.ts`.
- In the privacy policy, say that the contact form sends a name, email and message to you, so you can answer.

## 4. Check

Run the site on `http://localhost:3000`, open `/contact` and send a test message. It should appear in the dashboard under Patchlet > Messages. The Android app gets the page with its next build.
