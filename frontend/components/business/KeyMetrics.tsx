"use client";
import { useState } from "react";
import TrendChart from "@/components/TrendChart";
import { Point } from "@/lib/api";

/** value and before are the totals of the period and of the one before it. late: how many days ago its newest full day is. */
export type KeyMetric = { key: string; label: string; value: number; before: number; daily: Point[]; late?: number };

const iso = (d: Date) => d.toLocaleDateString("en-CA");
export const daysAgo = (n: number) => { const d = new Date(); d.setDate(d.getDate() - n); return iso(d); };
const short = (d: string) => new Date(`${d}T00:00`).toLocaleDateString("en", { month: "short", day: "numeric" });
const amount = (v: number) => v.toLocaleString(undefined, { maximumFractionDigits: 2 });

export function Periods({ options, days, onChange }: { options: number[]; days: number; onChange: (days: number) => void }) {
  return <div className="row periods" role="group" aria-label="Period">{options.map((d) => <button key={d} aria-pressed={d === days} onClick={() => onChange(d)}>Last {d} days</button>)}</div>;
}

/** Days without a number are really 0: Google leaves them out. */
function run(daily: Point[], from: number, days: number, shift = 0): Point[] {
  const value = new Map(daily.map((p) => [p.date, p.value]));
  return Array.from({ length: days }, (_, i) => ({ date: daysAgo(from - i), value: value.get(daysAgo(from + shift - i)) ?? 0 }));
}

/** The main numbers of a period next to the period before. Press one to see its chart. */
export default function KeyMetrics({ metrics, days, color, none }: { metrics: KeyMetric[]; days: number; color: string; none: string }) {
  const [picked, setPicked] = useState("");
  const m = metrics.find((x) => x.key === picked) ?? metrics[0];
  const late = m.late ?? 1;
  const first = late + days - 1;
  return (
    <section>
      <div className="row metrics-head"><h2>Key metrics</h2><span className="muted">Compared to the {days} days before, {short(daysAgo(first + days))} – {short(daysAgo(first + 1))}</span></div>
      <div className="metrics">
        {metrics.map((x) => {
          const by = x.value - x.before;
          return (
            <button key={x.key} aria-pressed={x === m} onClick={() => setPicked(x.key)}>
              <span>{x.label}</span><b>{amount(x.value)}</b>
              <small className={by > 0 ? "up" : by < 0 ? "down" : ""}>{by ? `${by > 0 ? "▲" : "▼"} ${amount(Math.abs(by))}${x.before ? ` (${Math.round(Math.abs(by / x.before) * 100)}%)` : ""}` : "no change"}</small>
            </button>
          );
        })}
      </div>
      {m.value || m.before
        ? <div className="panel"><TrendChart key={`${m.key}${days}`} label={`${m.label} per day`} series={[{ id: "before", name: "Days before", color: "#a3b1c4", dashed: true, points: run(m.daily, first, days, days) }, { id: "now", name: `${m.label}, ${short(daysAgo(first))} – ${short(daysAgo(late))}`, color, points: run(m.daily, first, days) }]} /></div>
        : <p className="empty">{none}<small>Select another number or a longer period.</small></p>}
    </section>
  );
}
