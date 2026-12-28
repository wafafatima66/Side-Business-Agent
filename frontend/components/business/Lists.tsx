"use client";
import { useState } from "react";
import { Analytics, Breakdown } from "@/lib/api";

const SOURCES: Record<string, string> = {
  Direct: "Typed or saved link", "Organic Search": "Google and other search", "Organic Social": "Social media", Referral: "Links on other websites",
  Email: "Email", "Paid Search": "Search ads", "Paid Social": "Social media ads", "Organic Video": "Video sites", "AI Assistant": "AI assistants", Unassigned: "Unknown",
};
const LISTS = [
  { name: "pages", title: "Most viewed pages", unit: "views" },
  { name: "countries", title: "Where visitors live", unit: "visitors" },
  { name: "sources", title: "How they found you", unit: "visits", say: (label: string) => SOURCES[label] ?? label },
];

function Change({ row }: { row: Breakdown }) {
  const by = row.value - row.before;
  if (!row.before) return <small className="change">new</small>;
  if (!by) return <small className="change">same</small>;
  return <small className={`change ${by > 0 ? "up" : "down"}`}>{by > 0 ? "▲" : "▼"} {Math.abs(by).toLocaleString()}</small>;
}

/** The pages, countries and sources behind the visitor number, from Google Analytics. */
export default function Lists({ data }: { data: Analytics[string] }) {
  const [days, setDays] = useState<7 | 30>(7);
  if (!LISTS.some((l) => data.breakdowns?.[`${l.name}_7d`] || data.breakdowns?.[`${l.name}_30d`])) return null;
  return (
    <div className="lists">
      <div className="row between pad">
        <h3>Your visitors</h3>
        <div className="row designs" role="group" aria-label="Period">{([7, 30] as const).map((d) => <button key={d} aria-pressed={days === d} onClick={() => setDays(d)}>Last {d} days</button>)}</div>
      </div>
      <div className="blocks">
        {LISTS.map((l) => {
          const rows = data.breakdowns[`${l.name}_${days}d`] ?? [];
          const most = Math.max(...rows.map((r) => r.value), 1);
          return (
            <div key={l.name}>
              <div className="row between"><h4>{l.title}</h4><small>{l.unit}</small></div>
              {rows.length === 0 && <p className="muted">Nobody in this period.</p>}
              <ul className="bars">
                {rows.map((r) => {
                  const label = l.say ? l.say(r.label) : r.label;
                  return (
                    <li key={r.label}>
                      <span className="bar-label" title={label}>{label}</span><b>{r.value.toLocaleString()}</b><Change row={r} />
                      <div className="bar" aria-hidden><i style={{ width: `${(r.value / most) * 100}%` }} /></div>
                    </li>
                  );
                })}
              </ul>
            </div>
          );
        })}
      </div>
      <p className="muted pad">▲ and ▼ compare with the {days} days before.</p>
    </div>
  );
}
