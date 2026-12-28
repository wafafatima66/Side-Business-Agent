"use client";
import Link from "next/link";
import { useState } from "react";
import Lists from "@/components/business/Lists";
import KeyMetrics, { KeyMetric, Periods } from "@/components/business/KeyMetrics";
import { COLORS } from "@/components/ui";
import { Analytics, Businesses, Run, ago, post } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

type Row = { name: string; label: string; note?: string; format?: (v: number) => string };
type Data = Analytics[string];

const VISITORS: Row = { name: "visitors_30d", label: "Visitors" };
/** The state of the website now, beside the key metrics. */
const SIDE: Row[] = [
  { name: "health_score", label: "Website health", format: (v) => `${v}%` }, { name: "response_ms", label: "Response time", format: (v) => `${(v / 1000).toFixed(1)} s` },
  { name: "pages", label: "Pages in sitemap" }, { name: "blog_posts_30d", label: "Blog posts, 30 days" }, { name: "search_position", label: "Average place in Google" },
];
/** Totals per period come from the lists "totals_7d" and "search_7d"; the days for the chart from the metric. */
const KEY = [
  { key: "visitors", label: "Visitors", list: "totals", daily: "visitors_daily" }, { key: "views", label: "Page views", list: "totals", daily: "views_daily" },
  { key: "clicks", label: "Google clicks", list: "search", daily: "search_clicks_daily", late: 3 }, { key: "shown", label: "Shown in Google", list: "search", daily: "search_shown_daily", late: 3 },
];
/** The app, for a business that has one. */
const APP: Row[] = [
  { name: "active_devices", label: "Phones with the app", note: "now" }, { name: "store_visitors_30d", label: "Store page visitors", note: "last 30 days" },
  { name: "store_conversion", label: "Visitors who installed", note: "last 30 days", format: (v) => `${v}%` },
  { name: "app_first_opens_28d", label: "First opens", note: "last 28 days, if statistics allowed" }, { name: "app_active_users_28d", label: "Active users", note: "last 28 days, if statistics allowed" },
  { name: "play_ratings", label: "Ratings", note: "Google Play, now" },
];
/** Copied from Play Console by hand, shown until Google Play is connected. */
const COPIED: Row[] = [
  { name: "play_acquisitions", label: "Installs", note: "new devices, 28 days" }, { name: "play_first_opens", label: "First opens", note: "28 days" },
  { name: "play_active_devices", label: "Active devices", note: "28 days" }, { name: "play_release_installs", label: "On the latest version", note: "installs" },
];

const day = (d: string) => new Date(`${d}T00:00`).toLocaleDateString("en", { month: "short", day: "numeric" });
const last = (data: Data, row: Row) => data.metrics[row.name]?.slice(-1)[0]?.value;
const show = (data: Data, row: Row) => { const v = last(data, row)!; return row.format ? row.format(v) : v.toLocaleString(); };
const known = (data: Data, rows: Row[]) => rows.filter((r) => last(data, r) !== undefined);

function KeyNumbers({ data, rows: wanted }: { data: Data; rows: Row[] }) {
  const rows = known(data, wanted);
  if (!rows.length) return <p className="muted">No numbers yet.</p>;
  return <dl className="keys">{rows.map((r) => <div key={r.name}><dt>{r.label}</dt><dd>{show(data, r)}</dd><small>{r.note}</small></div>)}</dl>;
}

/** Home, for a website: its blog and its visitors. */
export function SiteHome({ id, data }: { id: string; data?: Data }) {
  const { data: blog, failed } = usePoll<{ total: number; newest: string | null }>(`/blog-posts?business=${id}`, 60000);
  const visitors = data && last(data, VISITORS);
  return (
    <dl className="keys">
      <div><dt>Blog posts</dt><dd>{blog ? blog.total.toLocaleString() : "–"}</dd><small>{blog ? (blog.newest ? `newest ${day(blog.newest)}` : "none published yet") : failed ? "can't load" : "loading"}</small></div>
      <div><dt>Visitors</dt><dd>{visitors === undefined ? "–" : visitors.toLocaleString()}</dd><small>last 30 days</small></div>
    </dl>
  );
}

/** Home, for the app. Uses Google's own numbers once they are connected, and the copied ones until then. */
export function AppHome({ data }: { data?: Data }) {
  const slots: Row[][] = [
    [{ name: "installs_30d", label: "Installs", note: "last 30 days" }, { name: "play_acquisitions", label: "Installs" }],
    [{ name: "app_active_users_28d", label: "Active users", note: "last 28 days" }, { name: "play_active_devices", label: "Active users" }],
    [{ name: "app_first_opens_28d", label: "First opens", note: "last 28 days" }, { name: "play_first_opens", label: "First opens" }],
  ];
  return (
    <dl className="keys">
      {slots.map((options) => {
        const row = (data && known(data, options)[0]) ?? options[0];
        const has = data && last(data, row) !== undefined;
        return <div key={row.label}><dt>{row.label}</dt><dd>{has ? show(data, row) : "–"}</dd><small>{!has ? "no numbers yet" : row.note ?? `28 days, copied ${day(data.metrics[row.name].slice(-1)[0].date)}`}</small></div>;
      })}
    </dl>
  );
}

export default function Numbers({ id, businesses }: { id: string; businesses: Businesses }) {
  const { data } = usePoll<Analytics>("/analytics?days=70", 8000);
  const { data: runs, reload: reloadRuns } = usePoll<Run[]>("/runs?limit=50", 3000);
  const [days, setDays] = useState(7);
  const mine = data?.[id];
  const busy = !!runs?.some((r) => r.business === id && ["analytics", "weekly_check"].includes(r.agent) && r.status === "running");
  const refresh = async () => { await post("/runs", { business: id, agent: "analytics" }).catch(() => {}); reloadRuns(); };

  const broken = mine?.connections.filter((c) => c.status === "error") ?? [];
  const missing = mine?.connections.filter((c) => c.status === "setup" && c.platform !== "instagram") ?? []; // Instagram is left out on purpose for now
  const connected = mine?.metrics.installs_30d !== undefined;
  const copied = mine && !connected ? mine.metrics.play_acquisitions?.slice(-1)[0]?.date : undefined;

  const metrics: KeyMetric[] = !mine ? [] : KEY.flatMap(({ key, label, list, daily, late }) => {
    const total = mine.breakdowns[`${list}_${days}d`]?.find((r) => r.label === key);
    return total ? [{ key, label, late, value: total.value, before: total.before, daily: mine.metrics[daily] ?? [] }] : [];
  });
  const b = businesses[id];
  const links = [["Open the website", b.site], ["Google Analytics", "https://analytics.google.com"], ["Search Console", "https://search.google.com/search-console"], ...(b.play_package ? [["Play Console", "https://play.google.com/console"]] : [])];

  return (
    <>
      <div className="row between filters">
        <Periods options={[7, 30]} days={days} onChange={setDays} />
        <span className="row"><small>Updated {ago(mine?.last_update ?? null)}</small><button onClick={refresh} disabled={busy}>{busy ? <><span className="spinner" aria-hidden /> Updating…</> : "Update now"}</button></span>
      </div>
      {broken.map((c) => <p className="notice bad" key={c.platform}><b>{c.label} needs attention.</b> {c.detail} <Link href="/connections">Fix it</Link></p>)}
      {!mine && <p className="muted">Loading…</p>}
      {mine && (
        <div className="report">
          <div className="report-main">
            {metrics.length > 0
              ? <KeyMetrics metrics={metrics} days={days} color={COLORS[id]} none="Nothing in this period" />
              : <section><h2>Key metrics</h2><p className="empty">No numbers yet<small>Press Update now to get them from Google.</small></p></section>}
            {b.play_package && (
              <section>
                <h2>App on Google Play</h2>
                <div className="panel"><KeyNumbers data={mine} rows={copied ? [...COPIED, ...APP] : [{ name: "installs_30d", label: "Installs", note: "last 30 days" }, ...APP]} /></div>
                {copied && <p className="muted under">Copied from Play Console on {day(copied)}. These don&apos;t update by themselves until Google Play is connected.</p>}
              </section>
            )}
            <Lists data={mine} days={days} />
          </div>
          <aside className="report-side">
            <h3>Website now</h3>
            <dl className="lines">{known(mine, SIDE).map((r) => <div key={r.name}><dt>{r.label}</dt><dd>{show(mine, r)}</dd></div>)}</dl>
            <h3>Where this comes from</h3>
            <p className="muted">Visitors and page views: Google Analytics. Google clicks and how often you were shown: Search Console, which is about 3 days late.</p>
            {missing.length > 0 && <p className="muted">Not connected yet: {missing.map((c) => c.label).join(", ")}. <Link href="/connections">Connect</Link></p>}
            <h3>View other reports</h3>
            <ul className="links">{links.map(([label, url]) => <li key={label}><a className="view" href={url!} target="_blank" rel="noreferrer">{label}</a></li>)}</ul>
          </aside>
        </div>
      )}
    </>
  );
}
