"use client";
import { useState } from "react";
import RunDrawer from "@/components/RunDrawer";
import { BizName } from "@/components/ui";
import { AGENT_LABEL, Businesses, Costs, Run, asDate } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";

export default function Activity() {
  const { data: biz } = usePoll<Businesses>("/businesses", 30000);
  const { data: runs, failed } = usePoll<Run[]>("/runs?limit=100", 5000);
  const { data: costs } = usePoll<Costs>("/costs");
  const [open, setOpen] = useState<number | null>(null);
  return (
    <>
      <header className="head"><div><h1>Activity</h1><p className="muted">Everything that ran, by you or by itself</p></div>{costs && <span className="chip">AI this month: {costs.month_tokens.toLocaleString()} tokens, ${costs.month_total_usd.toFixed(2)}</span>}</header>
      {failed && <p className="notice bad">Can&apos;t reach the backend.</p>}
      <section className="card flush scroll">
        <table>
          <thead><tr><th>When</th><th>Business</th><th>What</th><th>Status</th><th>Result</th><th>Tokens</th><th>Output</th></tr></thead>
          <tbody>
            {runs?.map((r) => (
              <tr key={r.id}>
                <td className="nowrap">{asDate(r.started_at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}</td>
                <td className="nowrap"><BizName id={r.business} businesses={biz} /></td>
                <td className="nowrap">{AGENT_LABEL[r.agent] ?? r.agent}</td>
                <td><span className={`pill ${r.status}`}>{r.status}</span></td>
                <td><span className="clamp">{r.error ?? r.summary}</span></td>
                <td>{r.input_tokens + r.output_tokens > 0 ? (r.input_tokens + r.output_tokens).toLocaleString() : "–"}</td>
                <td><button onClick={() => setOpen(r.id)}>View</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      {open !== null && <RunDrawer key={open} id={open} businesses={biz} onClose={() => setOpen(null)} />}
    </>
  );
}
