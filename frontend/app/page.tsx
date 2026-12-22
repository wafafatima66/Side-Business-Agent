"use client";
import Link from "next/link";
import { useState } from "react";
import CreateButtons from "@/components/CreateButtons";
import RunDrawer from "@/components/RunDrawer";
import { BizName, Media, Spark, TaskRow } from "@/components/ui";
import { Analytics, Businesses, ContentItem, Costs, ONLINE, Point, Run, Task, ago } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

const RANK = { high: 0, medium: 1, low: 2 };

export default function Overview() {
  const { data: biz, failed } = usePoll<Businesses>("/businesses", 30000);
  const { data: analytics } = usePoll<Analytics>("/analytics");
  const { data: tasks, reload: reloadTasks } = usePoll<Task[]>("/tasks?status=open");
  const { data: content } = usePoll<ContentItem[]>("/content?limit=300");
  const { data: runs } = usePoll<Run[]>("/runs?limit=50", 4000);
  const { data: costs } = usePoll<Costs>("/costs");
  const [open, setOpen] = useState<number | null>(null);

  const series = (id: string, name: string): Point[] => analytics?.[id]?.metrics[name] ?? [];
  const latest = (id: string, name: string): number | undefined => series(id, name).slice(-1)[0]?.value;
  const ids = Object.keys(biz ?? {});
  const sites = ids.filter((id) => biz![id].site);

  // Average website health per day, over the sites that have a number that day
  const perDay: Record<string, number[]> = {};
  sites.forEach((id) => series(id, "health_score").forEach((p) => (perDay[p.date] ??= []).push(p.value)));
  const health = Object.entries(perDay).sort().map(([date, v]) => ({ date, value: Math.round(v.reduce((a, b) => a + b, 0) / v.length) }));

  const visitors = (id: string) => latest(id, "visitors_30d");
  const total = (read: (id: string) => number | undefined) => {
    const v = ids.map(read).filter((n): n is number => n !== undefined);
    return v.length ? v.reduce((a, n) => a + n, 0).toLocaleString() : undefined;
  };
  const cards: { label: string; value?: string; note: string; trend?: Point[] }[] = [
    { label: "Visitors", value: total(visitors), note: "all sites, last 30 days" },
    { label: "Google clicks", value: total((id) => latest(id, "search_clicks_30d")), note: "from search, last 30 days" },
    { label: "Instagram followers", value: total((id) => latest(id, "ig_followers")), note: "all accounts" },
    { label: "App installs", value: total((id) => latest(id, "installs_30d")), note: "Patchlet, last 30 days" },
    { label: "Website health", value: health.length ? `${health[health.length - 1].value}%` : undefined, note: `average of ${sites.length} sites`, trend: health },
    { label: "Blog posts", value: total((id) => latest(id, "blog_posts_30d")), note: "published, last 30 days" },
    { label: "Open to-dos", value: tasks ? String(tasks.length) : undefined, note: `${tasks?.filter((t) => t.severity === "high").length ?? 0} high priority` },
    { label: "AI spend", value: costs ? `$${costs.month_total_usd.toFixed(2)}` : undefined, note: "this month" },
  ];

  const drafts = (content ?? []).filter((c) => c.status === "pending" && biz?.[c.business]?.agents.length);
  const updates = Object.values(analytics ?? {}).map((a) => a.last_update).filter(Boolean).sort() as string[];
  const checking = runs?.some((r) => r.status === "running" && ["analytics", "weekly_check"].includes(r.agent));
  const top = [...(tasks ?? [])]
    .sort((a, b) => Number(a.source === "by_hand") - Number(b.source === "by_hand") || RANK[a.severity] - RANK[b.severity])
    .slice(0, 6);

  return (
    <>
      <header className="head">
        <div><h1>Overview</h1><p className="muted">All your businesses in one place</p></div>
        <span className="chip">{checking ? <><span className="spinner" aria-hidden /> Checking your sites…</> : `Analytics updated ${ago(updates.slice(-1)[0] ?? null)}`}</span>
      </header>
      {failed && <p className="notice bad">Can&apos;t reach the backend.{!ONLINE && " Is it running on port 8000?"}</p>}

      <section className="stats">
        {cards.map((c) => (
          <div key={c.label} className="card stat">
            <span>{c.label}</span>
            {c.value === undefined ? <><b className="none">–</b><small>{analytics ? "Not connected yet" : "Loading…"}</small></> : <><b>{c.value}</b><small>{c.note}</small></>}
            {c.trend && <Spark points={c.trend} label={c.label} />}
          </div>
        ))}
      </section>

      <h2>Create content</h2>
      <section className="grid">
        {ids.filter((id) => biz![id].agents.length > 0).map((id) => (
          <div className="card" key={id}>
            <strong><BizName id={id} businesses={biz} /></strong>
            <p className="muted one-line">{biz![id].site ? <a href={biz![id].site!} target="_blank" rel="noreferrer">{biz![id].site!.replace(/https:\/\/(www\.)?/, "")}</a> : "No website"}</p>
            <CreateButtons id={id} businesses={biz!} />
          </div>
        ))}
      </section>

      <div className="split">
        <section className="card flush">
          <div className="row between pad"><h2>To-do this week</h2><small>{tasks?.length ?? ""} open</small></div>
          <ul className="tasks">{top.map((t) => <TaskRow key={t.id} task={t} businesses={biz} onChange={reloadTasks} compact />)}</ul>
          {tasks?.length === 0 && <p className="muted pad">{checking ? "Checking your sites now…" : "Nothing to do. Nice!"}</p>}
        </section>
        <section className="card flush">
          <div className="row between pad"><h2>Drafts to review</h2><small>{drafts.length} waiting</small></div>
          {drafts.length === 0 && <p className="muted pad">No drafts. Press a create button above.</p>}
          <ul className="drafts">
            {drafts.slice(0, 5).map((d) => (
              <li key={d.id}>
                <button className="draft" onClick={() => d.run_id && setOpen(d.run_id)}>
                  {d.media_path ? <Media path={d.media_path} /> : <span className="thumb" aria-hidden>Aa</span>}
                  <span><b>{d.title}</b><small><BizName id={d.business} businesses={biz} /> · {ago(d.created_at)}</small></span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section className="card flush">
        <div className="row between pad"><h2>Analytics by business</h2><small>Open a business for its details</small></div>
        <div className="scroll">
          <table>
            <thead><tr><th>Business</th><th className="num">Visitors (30d)</th><th className="num">Google clicks (30d)</th><th className="num">Instagram followers</th><th className="num">Installs (30d)</th><th className="num">Blog posts (30d)</th><th>Website health</th></tr></thead>
            <tbody>
              {ids.map((id) => {
                const h = latest(id, "health_score"), b = biz![id];
                const cell = (v: number | undefined, applies: unknown) => v !== undefined ? v.toLocaleString() : applies ? <Link className="quiet" href="/connections">Connect</Link> : "–";
                return (
                  <tr key={id}>
                    <td className="nowrap"><Link href={`/${id}`}><BizName id={id} businesses={biz} /></Link></td>
                    <td className="num">{cell(visitors(id), b.site)}</td>
                    <td className="num">{cell(latest(id, "search_clicks_30d"), b.site)}</td>
                    <td className="num">{cell(latest(id, "ig_followers"), b.instagram)}</td>
                    <td className="num">{cell(latest(id, "installs_30d"), b.play_package)}</td>
                    <td className="num">{latest(id, "blog_posts_30d") ?? "–"}</td>
                    <td>{h === undefined ? "–" : <div className="meter-row"><div className="meter"><i style={{ width: `${h}%` }} /></div>{h}%</div>}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
      {open !== null && <RunDrawer key={open} id={open} businesses={biz} onClose={() => setOpen(null)} />}
    </>
  );
}
