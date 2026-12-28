"use client";
import { useState } from "react";
import { Prompt, TaskRow } from "@/components/ui";
import { Analytics, Businesses, Run, Task, ago, post } from "@/lib/api";
import { isSiteFix, promptFor } from "@/lib/prompts";
import { usePoll } from "@/lib/usePoll";

const RANK = { high: 0, medium: 1, low: 2 };
const TABS = [["open", "To do"], ["done", "Fixed"], ["ignored", "Ignored"]] as const;

export default function Todos({ id, businesses }: { id: string; businesses: Businesses }) {
  const { data: tasks, reload } = usePoll<Task[]>("/tasks", 8000);
  const { data: analytics } = usePoll<Analytics>("/analytics");
  const { data: runs, reload: reloadRuns } = usePoll<Run[]>("/runs?limit=50", 3000);
  const [tab, setTab] = useState<string>("open");
  const checking = !!runs?.some((r) => r.business === id && r.agent === "weekly_check" && r.status === "running");
  const check = async () => { await post("/runs", { business: id, agent: "weekly_check" }).catch(() => {}); reloadRuns(); };
  const all = (tasks ?? []).filter((t) => t.business === id);
  const count = (status: string) => all.filter((t) => t.status === status).length;
  const shown = all.filter((t) => t.status === tab).sort((a, b) => RANK[a.severity] - RANK[b.severity]);
  const fixes = tab === "open" ? shown.filter(isSiteFix) : [];

  return (
    <>
      <div className="section-head">
        <h2>To-do list</h2>
        <span className="row"><small>Checked {ago(analytics?.[id]?.last_weekly_check ?? null)}</small><button disabled={checking} onClick={check}>{checking ? <><span className="spinner" aria-hidden /> Checking…</> : "Check now"}</button></span>
      </div>
      {tasks && <p className="muted tally"><b>{count("open")}</b> to fix · <b>{count("done")}</b> fixed · <b>{count("ignored")}</b> ignored</p>}
      <div className="tabs">
        {TABS.map(([k, label]) => (
          <button key={k} className={tab === k ? "active" : ""} aria-pressed={tab === k} onClick={() => setTab(k)}>{label} <span>{count(k)}</span></button>
        ))}
      </div>
      {tasks && (
        <section className="card flush first">
          {fixes.length > 1 && (
            <div className="fix-all pad">
              <b>Fix all {fixes.length} website problems at once</b>
              <p className="muted">Paste this into Claude Code. It asks you before anything goes live.</p>
              <Prompt text={promptFor(businesses[id], fixes)} label="Copy prompt for all" open />
            </div>
          )}
          {shown.length ? <ul className="tasks">{shown.map((t) => <TaskRow key={t.id} task={t} businesses={businesses} onChange={reload} />)}</ul> : <p className="muted pad">{tab === "open" ? "Nothing to do. Nice!" : "Nothing here."}</p>}
        </section>
      )}
    </>
  );
}
