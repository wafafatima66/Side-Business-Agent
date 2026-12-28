"use client";
import Link from "next/link";
import { useState } from "react";
import Lists from "@/components/business/Lists";
import TrendChart from "@/components/TrendChart";
import { COLORS } from "@/components/ui";
import { Analytics, Businesses, Point, Run, ago, post } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

type Row = { name: string; label: string; note?: string; format?: (v: number) => string };
type Data = Analytics[string];

/** The numbers that matter most, shown big. A business only shows the ones it has. */
const MAIN: Row[] = [
  { name: "visitors_30d", label: "Visitors", note: "last 30 days" },
  { name: "search_clicks_30d", label: "Google clicks", note: "last 30 days" },
  { name: "ig_followers", label: "Followers", note: "Instagram, now" },
  { name: "ig_reach_30d", label: "People reached", note: "Instagram, last 30 days" },
  { name: "installs_30d", label: "Installs", note: "last 30 days" },
  { name: "health_score", label: "Website health", note: "checks passed", format: (v) => `${v}%` },
];
/** The rest, behind "More numbers". */
const MORE: { title: string; rows: Row[] }[] = [
  { title: "Website", rows: [{ name: "views_30d", label: "Page views" }, { name: "response_ms", label: "Response time", format: (v) => `${(v / 1000).toFixed(1)} s` }, { name: "pages", label: "Pages in sitemap" }, { name: "blog_posts_30d", label: "Blog posts published" }] },
  { title: "Google Search", rows: [{ name: "search_impressions_30d", label: "Times shown" }, { name: "search_position", label: "Average position" }] },
  { title: "Instagram", rows: [{ name: "ig_views_30d", label: "Views" }, { name: "ig_posts_30d", label: "Posts" }] },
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
const TRENDS = [
  { name: "visitors_daily", label: "Visitors per day" }, { name: "search_clicks_daily", label: "Google clicks per day" },
  { name: "ig_followers", label: "Instagram followers" }, { name: "installs_daily", label: "App installs per day" }, { name: "health_score", label: "Website health" },
];

const last = (data: Data, row: Row) => data.metrics[row.name]?.slice(-1)[0]?.value;
const show = (data: Data, row: Row) => { const v = last(data, row)!; return row.format ? row.format(v) : v.toLocaleString(); };
const known = (data: Data, rows: Row[]) => rows.filter((r) => last(data, r) !== undefined);

/** Google leaves out days with nothing to count, so put those days back as 0. */
function everyDay(points: Point[]): Point[] {
  const value = new Map(points.map((p) => [p.date, p.value])), out: Point[] = [];
  const end = points[points.length - 1].date;
  for (const d = new Date(points[0].date); d.toISOString().slice(0, 10) <= end; d.setUTCDate(d.getUTCDate() + 1)) {
    const date = d.toISOString().slice(0, 10);
    out.push({ date, value: value.get(date) ?? 0 });
  }
  return out;
}

export function KeyNumbers({ data, rows: wanted = MAIN }: { data: Data; rows?: Row[] }) {
  const rows = known(data, wanted);
  if (!rows.length) return <p className="muted">No numbers yet. <Link href="/connections">Connect an account</Link></p>;
  return <dl className="keys">{rows.map((r) => <div key={r.name}><dt>{r.label}</dt><dd>{show(data, r)}</dd><small>{r.note}</small></div>)}</dl>;
}

export default function Numbers({ id, businesses }: { id: string; businesses: Businesses }) {
  const { data } = usePoll<Analytics>("/analytics", 8000);
  const { data: runs, reload: reloadRuns } = usePoll<Run[]>("/runs?limit=50", 3000);
  const [trend, setTrend] = useState("");
  const mine = data?.[id];
  const busy = !!runs?.some((r) => r.business === id && ["analytics", "weekly_check"].includes(r.agent) && r.status === "running");
  const refresh = async () => { await post("/runs", { business: id, agent: "analytics" }).catch(() => {}); reloadRuns(); };

  // Only trends with at least two days, as one day is not a line
  const trends = TRENDS.filter((t) => (mine?.metrics[t.name]?.length ?? 0) > 1);
  const chosen = trends.find((t) => t.name === trend) ?? trends[0];
  const more = mine ? MORE.map((g) => ({ ...g, rows: known(mine, g.rows) })).filter((g) => g.rows.length) : [];
  const broken = mine?.connections.filter((c) => c.status === "error") ?? [];
  const missing = mine?.connections.filter((c) => c.status === "setup" && c.platform !== "instagram") ?? []; // Instagram is left out on purpose for now
  const connected = mine?.metrics.installs_30d !== undefined;
  const copied = mine && !connected ? mine.metrics.play_acquisitions?.slice(-1)[0]?.date : undefined;

  return (
    <>
      <div className="section-head" id="analytics">
        <h2>Analytics</h2>
        <span className="row"><small>Updated {ago(mine?.last_update ?? null)}</small><button onClick={refresh} disabled={busy}>{busy ? <><span className="spinner" aria-hidden /> Updating…</> : "Update now"}</button></span>
      </div>
      {broken.map((c) => <p className="notice bad" key={c.platform}><b>{c.label} needs attention.</b> {c.detail} <Link href="/connections">Fix it</Link></p>)}
      {mine && (
        <section className="card flush first">
          <div className="pad"><KeyNumbers data={mine} /></div>
          {chosen && (
            <div className="trend">
              <div className="row between pad">
                {trends.length === 1 ? <h3>{chosen.label}</h3> : <select value={chosen.name} onChange={(e) => setTrend(e.target.value)} aria-label="Chart to show">{trends.map((t) => <option key={t.name} value={t.name}>{t.label}</option>)}</select>}
              </div>
              <TrendChart label={chosen.label} series={[{ id, name: businesses[id].name, color: COLORS[id], points: chosen.name.endsWith("_daily") ? everyDay(mine.metrics[chosen.name]) : mine.metrics[chosen.name] }]} />
            </div>
          )}
          {mine && <Lists data={mine} />}
          {more.length > 0 && (
            <details className="more">
              <summary>More numbers</summary>
              <div className="blocks">
                {more.map((g) => (
                  <div key={g.title}>
                    <h4>{g.title}</h4>
                    <dl>{g.rows.map((r) => <div key={r.name}><dt>{r.label}</dt><dd>{show(mine, r)}</dd></div>)}</dl>
                  </div>
                ))}
              </div>
            </details>
          )}
        </section>
      )}
      {mine && businesses[id].play_package && (
        <section className="card app">
          <h3>App on Google Play</h3>
          <KeyNumbers data={mine} rows={copied ? [...COPIED, ...APP] : APP} />
          {copied && <p className="muted">Copied from Play Console on {new Date(`${copied}T00:00`).toLocaleDateString([], { month: "long", day: "numeric" })}. These don&apos;t update by themselves until Google Play is connected.</p>}
        </section>
      )}
      {missing.length > 0 && mine && known(mine, MAIN).length > 0 && <p className="muted missing">Not connected yet: {missing.map((c) => c.label).join(", ")}. <Link href="/connections">Connect</Link></p>}
    </>
  );
}
