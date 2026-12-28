"use client";
import { useState } from "react";
import { Point } from "@/lib/api";

type Series = { id: string; name: string; color: string; points: Point[]; dashed?: boolean };
const W = 900, H = 240, L = 44, R = 12, T = 12, B = 28;

function niceMax(v: number) {
  const pow = 10 ** Math.floor(Math.log10(Math.max(v, 1)));
  return [1, 2, 5, 10].map((k) => k * pow).find((k) => k >= v && k >= 4) ?? 10 * pow;
}
const short = (d: string) => new Date(d + "T00:00").toLocaleDateString([], { month: "short", day: "numeric" });

/** One line per business, with a crosshair that reads out every value on that day. */
export default function TrendChart({ series, label }: { series: Series[]; label: string }) {
  const [at, setAt] = useState<number | null>(null);
  const shown = series.filter((s) => s.points.length);
  const days = [...new Set(shown.flatMap((s) => s.points.map((p) => p.date)))].sort();
  if (days.length < 2) return <p className="muted pad">{days.length ? "The trend line starts tomorrow, when there are two days of numbers." : "No numbers yet. Connect this platform first."}</p>;

  const max = niceMax(Math.max(...shown.flatMap((s) => s.points.map((p) => p.value))));
  const x = (i: number) => L + (i * (W - L - R)) / (days.length - 1);
  const y = (v: number) => H - B - (v / max) * (H - T - B);
  const value = (s: Series, d: string) => s.points.find((p) => p.date === d)?.value;
  const ticks = [...new Set([0, Math.floor((days.length - 1) / 2), days.length - 1])];

  return (
    <div className="chart">
      {shown.length > 1 && <div className="legend">{shown.map((s) => <span key={s.id}><i style={{ background: s.color }} />{s.name}</span>)}</div>}
      <div className="plot">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${label}, ${short(days[0])} to ${short(days[days.length - 1])}`}
          onMouseLeave={() => setAt(null)}
          onMouseMove={(e) => {
            const box = e.currentTarget.getBoundingClientRect();
            const px = ((e.clientX - box.left) / box.width) * W;
            setAt(Math.max(0, Math.min(days.length - 1, Math.round(((px - L) / (W - L - R)) * (days.length - 1)))));
          }}>
          {[0, max / 2, max].map((v) => (
            <g key={v}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke="var(--line)" /><text x={L - 8} y={y(v) + 4} textAnchor="end">{v.toLocaleString()}</text></g>
          ))}
          {ticks.map((i) => <text key={i} x={x(i)} y={H - 8} textAnchor={i === 0 ? "start" : i === days.length - 1 ? "end" : "middle"}>{short(days[i])}</text>)}
          {at !== null && <line x1={x(at)} x2={x(at)} y1={T} y2={H - B} stroke="var(--spark)" />}
          {shown.map((s) => (
            <polyline key={s.id} fill="none" stroke={s.color} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" strokeDasharray={s.dashed ? "2 6" : undefined}
              points={s.points.map((p) => `${x(days.indexOf(p.date))},${y(p.value)}`).join(" ")} />
          ))}
          {at !== null && shown.map((s) => { const v = value(s, days[at]); return v === undefined ? null : <circle key={s.id} cx={x(at)} cy={y(v)} r="4.5" fill={s.color} stroke="var(--card)" strokeWidth="2" />; })}
        </svg>
        {at !== null && (
          <div className="chart-tip" style={at > days.length / 2 ? { right: `${100 - (x(at) / W) * 100 + 1.5}%` } : { left: `${(x(at) / W) * 100 + 1.5}%` }}>
            <b>{short(days[at])}</b>
            {shown.map((s) => <span key={s.id}><i style={{ background: s.color }} />{s.name}<em>{value(s, days[at])?.toLocaleString() ?? "–"}</em></span>)}
          </div>
        )}
      </div>
    </div>
  );
}
