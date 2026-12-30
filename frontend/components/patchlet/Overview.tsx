"use client";
import { useState } from "react";
import TrendChart from "@/components/TrendChart";
import { daysAgo } from "@/components/business/KeyMetrics";
import { PatchletOverview } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";
import NotReady from "./NotReady";

const LINES = [
  { id: "pages", name: "Pages made", color: "#533afd" }, { id: "downloads", name: "Downloads", color: "#d9622b" }, { id: "active", name: "Active people", color: "#008a6e" },
] as const;
const PERIODS = [7, 30, 90];
const DAY = 86400000;

/** Patchlet's people in totals, and what they did per day. */
export default function Overview() {
  const [start, setStart] = useState(daysAgo(29));
  const [end, setEnd] = useState(daysAgo(0));
  const length = (Date.parse(end) - Date.parse(start)) / DAY + 1; // not a number while a date is being typed
  const problem = !(length > 0) ? "Choose a start date before the end date." : length > 366 ? "Choose 366 days at most." : "";
  const [asked, setAsked] = useState({ start, end });
  if (!problem && (asked.start !== start || asked.end !== end)) setAsked({ start, end }); // keeps the last good period while typing
  const { data, failed } = usePoll<PatchletOverview>(`/patchlet/overview?start=${asked.start}&end=${asked.end}`, 30000);
  const sum = (key: "pages" | "downloads") => data!.days.reduce((n, d) => n + d[key], 0).toLocaleString();
  const totals: [string, number, string][] = data ? [
    ["People", data.people, "with an account"], ["New this week", data.new_this_week, "joined in the last 7 days"], ["Active today", data.active_today, "opened Patchlet"],
    ["Pages made", data.pages, `${sum("pages")} in this period`], ["Downloads", data.downloads, `${sum("downloads")} in this period`],
  ] : [];
  return (
    <>
      <div className="row filters">
        <div className="row periods" role="group" aria-label="Period">
          {PERIODS.map((d) => <button key={d} aria-pressed={end === daysAgo(0) && start === daysAgo(d - 1)} onClick={() => { setStart(daysAgo(d - 1)); setEnd(daysAgo(0)); }}>Last {d} days</button>)}
        </div>
        <label className="date">From <input type="date" value={start} max={end} onChange={(e) => setStart(e.target.value)} /></label>
        <label className="date">to <input type="date" value={end} min={start} onChange={(e) => setEnd(e.target.value)} /></label>
      </div>
      {problem && <p className="notice bad" role="alert">{problem}</p>}
      {failed && <NotReady />}
      {!data && !failed && <p className="muted">Loading…</p>}
      {data && (
        <>
          <dl className="keys five">{totals.map(([label, value, note]) => <div key={label}><dt>{label}</dt><dd>{value.toLocaleString()}</dd><small>{note}</small></div>)}</dl>
          <div className="section-head"><h2>Per day</h2><small>Active people made a page or downloaded one that day</small></div>
          {data.days.some((d) => d.pages || d.downloads || d.active)
            ? data.days.length > 1 && <div className="panel"><TrendChart key={`${asked.start}${asked.end}`} label="Pages, downloads and active people per day" series={LINES.map((l) => ({ ...l, points: data.days.map((d) => ({ date: d.day, value: d[l.id] })) }))} /></div>
            : <p className="empty">Nothing in this period<small>Numbers appear once the app sends them.</small></p>}
          <details className="how"><summary>Show as a table</summary>
            <div className="scroll"><table className="plain">
              <thead><tr><th>Day</th>{LINES.map((l) => <th key={l.id} className="num">{l.name}</th>)}</tr></thead>
              <tbody>{[...data.days].reverse().map((d) => <tr key={d.day}><td className="nowrap">{d.day}</td>{LINES.map((l) => <td key={l.id} className="num">{d[l.id].toLocaleString()}</td>)}</tr>)}</tbody>
            </table></div>
          </details>
        </>
      )}
    </>
  );
}
