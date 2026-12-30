"use client";
import { useEffect, useState } from "react";
import { API, Businesses, ONLINE, Run, post } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

const link = (href: string, text: string) => <a href={href} target="_blank" rel="noreferrer">{text}</a>;
const STEPS: { title: string; gives: string; steps: React.ReactNode[] }[] = [
  {
    title: "1. Google: one key for Analytics, Search Console and Play installs", gives: "Visitors, search clicks and app installs", steps: [
      <>In {link("https://console.cloud.google.com/projectcreate", "Google Cloud")}, create a free project.</>,
      <>Turn on three APIs in it: {link("https://console.cloud.google.com/apis/library/analyticsdata.googleapis.com", "Analytics Data")}, {link("https://console.cloud.google.com/apis/library/analyticsadmin.googleapis.com", "Analytics Admin")} and {link("https://console.cloud.google.com/apis/library/searchconsole.googleapis.com", "Search Console")}.</>,
      <>Under {link("https://console.cloud.google.com/iam-admin/serviceaccounts", "Service accounts")}, create one, then Keys → Add key → JSON. Save the file as <code>backend/data/google-key.json</code>.</>,
      <>Copy the service account&apos;s email. In {link("https://analytics.google.com", "Google Analytics")}, open Admin → Property access management and add it as Viewer, once per website.</>,
      <>In {link("https://search.google.com/search-console", "Search Console")}, add each website if it isn&apos;t there yet, then Settings → Users and permissions → add the same email.</>,
      <>For Patchlet installs: in {link("https://play.google.com/console", "Play Console")}, open Users and permissions → Invite new users, and enter the same email. Under <b>Account permissions</b>, tick <b>View app information and download bulk reports (read-only)</b>. The reports arrive 3 to 7 days late.</>,
      <>For first opens and active users in the app: in {link("https://console.firebase.google.com", "Firebase")}, open the app&apos;s project → Project settings → Users and permissions, and add the same email as Viewer.</>,
    ],
  },
  {
    title: "Search Console: sign in with Google", gives: "Google clicks, times shown and average position", steps: [
      <>In {link("https://console.cloud.google.com/auth/branding", "Google Auth Platform")} (the same Google Cloud project as your key), press Get started. App name: <code>Side-Business Dashboard</code>, your email as support and contact email, audience <b>External</b>.</>,
      <>Under {link("https://console.cloud.google.com/auth/audience", "Audience")}, press <b>Publish app</b>. If you leave it in Testing, Google signs you out every 7 days.</>,
      <>Under {link("https://console.cloud.google.com/auth/clients", "Clients")}, press Create client, choose <b>Desktop app</b>, name it <code>dashboard</code>, then Create and <b>Download JSON</b>.</>,
      <>Rename the file to <code>google-oauth-client.json</code> and put it in <code>backend/data</code>, next to your key file.</>,
      <>Press <b>Sign in with Google</b> above. Google warns that it hasn&apos;t verified the app: it is your own app, so press Advanced, then Go to Side-Business Dashboard. Tick the Search Console box and press Continue.</>,
    ],
  },
  {
    title: "2. Instagram: one token per account", gives: "Followers, reach, views and posts", steps: [
      <>In the Instagram app, make each account public and professional: Settings → Account type and tools → Switch to professional account. It is free, and no Facebook Page is needed.</>,
      <>At {link("https://developers.facebook.com/apps", "Meta for Developers")}, log in with your own Facebook account. No Create App button? Register as a developer first: open {link("https://developers.facebook.com/async/registration", "Meta's registration page")}, press <b>Next</b>, confirm your phone number and email, and choose an occupation.</>,
      <>Press <b>Create App</b> and enter a name and your email. Use case: <b>Other</b>. App type, if it asks: <b>Business</b>. Business portfolio: <b>I don&apos;t want to connect a business portfolio yet</b>.</>,
      <>Scroll to <b>Instagram</b> and press <b>Set up</b>. In the left menu, open Instagram → <b>API setup with Instagram login</b>.</>,
      <>Under <b>Generate access tokens</b>, add your Instagram account and log in to it. Repeat for each account.</>,
      <>Press <b>Generate token</b> next to an account, allow profile and insights, and copy the token. Meta shows a long text: that is the token.</>,
      <>Paste it in <code>.env</code> on your computer, next to its name: <code>INSTAGRAM_TOKEN_PRODUCT_SHELF</code>, <code>INSTAGRAM_TOKEN_PATCHLET</code> or <code>INSTAGRAM_TOKEN_FUN_FACTORY</code>. It lasts 60 days, and the dashboard renews it for you.</>,
    ],
  },
];
type GoogleStatus = { online?: boolean; client: boolean; desktop?: boolean; signed_in: boolean; expired?: boolean; email?: string | null; problem?: string };

function GoogleSignIn({ onChange }: { onChange: () => void }) {
  const { data, reload } = usePoll<GoogleStatus>("/google/status", 15000);
  const [note, setNote] = useState<{ bad: boolean; text: string } | null>(null);
  useEffect(() => {
    const q = new URLSearchParams(window.location.search);
    if (q.get("google") === "connected") setNote({ bad: false, text: `Signed in as ${q.get("email") || "your Google account"}. Your Search Console numbers are being fetched now.` });
    if (q.get("google") === "error") setNote({ bad: true, text: q.get("why") || "Google didn't sign you in." });
    if (q.get("google")) window.history.replaceState(null, "", "/connections");
  }, []);
  const signOut = async () => { await post("/google/disconnect", {}); setNote(null); reload(); onChange(); };
  if (!data) return null;
  return (
    <div className="card google">
      <div className="row between">
        <div>
          <b>Search Console</b>
          <div className="muted">
            {data.signed_in ? <>Signed in as {data.email || "your Google account"}. The dashboard can only read search data.</>
              : data.expired && !data.online ? <>Your sign-in has expired. Sign in again as {data.email || "the Google account that owns your websites"}.</>
              : data.online ? <>{data.expired && "Your sign-in has expired. "}Google only allows this sign-in on your own computer. Sign in on the dashboard there, then run <code>python -m app.website settings</code>.</>
              : data.client ? <>Sign in once with the Google account that owns your websites in Search Console.</>
              : data.problem ?? <>First save the sign-in file in <code>backend/data</code>. See &quot;Search Console: sign in with Google&quot; below.</>}
          </div>
          {data.client && data.desktop === false && <div className="muted">This client isn&apos;t a Desktop app, so Google may refuse the sign-in. Create a Desktop app client.</div>}
        </div>
        {data.signed_in ? <button onClick={signOut}>Sign out</button>
          : data.online ? null : <a className={`btn primary${data.client ? "" : " disabled"}`} aria-disabled={!data.client} href={data.client ? `${API}/google/connect` : undefined}>Sign in with Google</a>}
      </div>
      {note && <p className={`notice${note.bad ? " bad" : ""}`} role="status">{note.text}</p>}
    </div>
  );
}

export default function ConnectionsPage() {
  const { data: biz } = usePoll<Businesses>("/businesses", 30000);
  const { data: runs, reload } = usePoll<Run[]>("/runs?limit=50", 3000);
  const ids = Object.keys(biz ?? {});
  const busy = !!runs?.some((r) => ["analytics", "weekly_check"].includes(r.agent) && r.status === "running");
  const refresh = async () => { await Promise.all(ids.map((business) => post("/runs", { business, agent: "analytics" }).catch(() => {}))); reload(); };
  return (
    <>
      <header className="head">
        <div><h1>Connections</h1><p className="muted">Shared by all your businesses, and read-only. Each business&apos;s page shows what it still needs.</p></div>
        <button onClick={refresh} disabled={busy || !ids.length}>{busy ? <><span className="spinner" aria-hidden /> Updating…</> : "Update all numbers"}</button>
      </header>
      <GoogleSignIn onChange={refresh} />
      <h2>How to connect</h2>
      <p className="muted how-note">Put keys in the <code>.env</code> file on your computer yourself, then {ONLINE ? <>run <code>python -m app.website settings</code> there to send them here.</> : "press Update all numbers; no restart needed."}</p>
      {STEPS.map((s) => (
        <details className="card how" key={s.title}>
          <summary><b>{s.title}</b><small>{s.gives}</small></summary>
          <ol>{s.steps.map((step, i) => <li key={i}>{step}</li>)}</ol>
        </details>
      ))}
    </>
  );
}
