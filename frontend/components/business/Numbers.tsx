"use client";
import Link from "next/link";
import { useState } from "react";
import TrendChart from "@/components/TrendChart";
import { COLORS } from "@/components/ui";
import { Analytics, Businesses, Connection, Run, ago, post } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

type Row = { name: string; label: string; format?: (v: number) => string };
const GROUPS: { title: string; platform: string | null; rows: Row[] }[] = [
  { title: "Google Analytics", platform: "google_analytics", rows: [{ name: "visitors_30d", label: "Visitors" }, { name: "views_30d", label: "Page views" }] },
  { title: "Google Search", platform: "search_console", rows: [{ name: "search_clicks_30d", label: "Clicks" }, { name: "search_impressions_30d", label: "Times shown" }, { name: "search_position", label: "Average position" }] },
  { title: "Instagram", platform: "instagram", rows: [{ name: "ig_followers", label: "Followers (now)" }, { name: "ig_reach_30d", label: "People reached" }, { name: "ig_views_30d", label: "Views" }, { name: "ig_posts_30d", label: "Posts" }] },
  { title: "Google Play", platform: "google_play", rows: [{ name: "installs_30d", label: "Installs" }, { name: "active_devices", label: "Active devices (now)" }] },
  { title: "Website and store page", platform: null, rows: [
    { name: "health_score", label: "Website health", format: (v) => `${v}%` }, { name: "response_ms", label: "Response time", format: (v) => `${(v / 1000).toFixed(1)} s` },
    { name: "pages", label: "Pages in sitemap" }, { name: "blog_posts_30d", label: "Blog posts published" }, { name: "play_ratings", label: "Google Play ratings" } ] },
];
const TRENDS = [
  { name: "visitors_daily", label: "Visitors per day" }, { name: "search_clicks_daily", label: "Google clicks per day" },
  { name: "ig_followers", label: "Instagram followers" }, { name: "installs_daily", label: "App installs per day" }, { name: "health_score", label: "Website health" },
];

const PILL: Record<Connection["status"], [string, string]> = { connected: ["succeeded", "connected"], setup: ["", "not connected"], error: ["failed", "needs attention"] };

/** Everything known about one business: a block of numbers per connected platform, then what is still to connect. */
function Blocks({ data }: { data: Analytics[string] }) {
  const last = (row: Row) => data.metrics[row.name]?.slice(-1)[0]?.value;
  const connections = data.connections;
  const blocks = GROUPS.map((g) => ({ ...g, rows: g.rows.filter((r) => last(r) !== undefined), state: connections.find((c) => c.platform === g.platform) })).filter((g) => g.rows.length);
  const missing = connections.filter((c) => c.status !== "connected");
  return (
    <section className="card flush">
      <div className="row between pad"><h3>Numbers</h3><small>Last 30 days unless noted</small></div>
      {blocks.length ? (
        <div className="blocks">
          {blocks.map((g) => (
            <div className="block" key={g.title}>
              <h4>{g.title}</h4>
              <dl>{g.rows.map((r) => <div key={r.name}><dt>{r.label}</dt><dd>{r.format ? r.format(last(r)!) : last(r)!.toLocaleString()}</dd></div>)}</dl>
            </div>
          ))}
        </div>
      ) : <p className="muted pad">No numbers yet. Connect an account to see them here.</p>}
      {missing.length > 0 && (
        <ul className="tasks">
          {missing.map((c) => (
            <li className="task" key={c.platform}>
              <div className="task-body">
                <div className="task-title">{c.label}</div>
                {c.detail && <div className="muted">{c.detail}</div>}
              </div>
              <Link className={`pill ${PILL[c.status][0]}`} href="/connections">{PILL[c.status][1]}</Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export default function Numbers({ id, businesses }: { id: string; businesses: Businesses }) {
  const { data } = usePoll<Analytics>("/analytics", 8000);
  const { data: runs, reload: reloadRuns } = usePoll<Run[]>("/runs?limit=50", 3000);
  const [trend, setTrend] = useState("");
  const mine = data?.[id];
  const busy = !!runs?.some((r) => r.business === id && ["analytics", "weekly_check"].includes(r.agent) && r.status === "running");
  const refresh = async () => { await post("/runs", { business: id, agent: "analytics" }).catch(() => {}); reloadRuns(); };

  // Only the trends this business has numbers for
  const trends = TRENDS.filter((t) => (mine?.metrics[t.name]?.length ?? 0) > 0);
  const chosen = trends.find((t) => t.name === trend) ?? trends[0];

  return (
    <>
      <div className="section-head" id="analytics">
        <h2>Analytics</h2>
        <span className="row"><small>Updated {ago(mine?.last_update ?? null)}</small><button onClick={refresh} disabled={busy}>{busy ? <><span className="spinner" aria-hidden /> Updating…</> : "Update now"}</button></span>
      </div>
      {mine && chosen && (
        <section className="card flush first">
          <div className="row between pad">
            <h3>Trend</h3>
            <select value={chosen.name} onChange={(e) => setTrend(e.target.value)} aria-label="Trend to show">{trends.map((t) => <option key={t.name} value={t.name}>{t.label}</option>)}</select>
          </div>
          <TrendChart label={chosen.label} series={[{ id, name: businesses[id].name, color: COLORS[id], points: mine.metrics[chosen.name] }]} />
        </section>
      )}
      {mine && <Blocks data={mine} />}
    </>
  );
}
