"use client";
import { AGENT_LABEL, Businesses, ContentItem, Run, ago } from "@/lib/api";
import { usePoll } from "@/lib/usePoll";
import Drawer from "./Drawer";
import { BizName, Output } from "./ui";

/** Opens as soon as a button is pressed, shows progress, then the finished output. */
export default function RunDrawer({ id, businesses, onClose }: { id: number; businesses: Businesses | null; onClose: () => void }) {
  const { data: run, failed, reload } = usePoll<Run & { items: ContentItem[] }>(`/runs/${id}`, 3000);
  return (
    <Drawer title={run ? AGENT_LABEL[run.agent] ?? run.agent : "Loading…"} onClose={onClose}>
      {run && <p className="muted"><BizName id={run.business} businesses={businesses} /> · started {ago(run.started_at)}{run.model && ` · ${run.model}`}</p>}
      {failed && <p className="notice bad">Can&apos;t reach the backend.</p>}
      {run?.status === "running" && <p className="notice"><span className="spinner" aria-hidden /> Working on it. This usually takes 1 to 5 minutes. You can close this; the result will be in Content.</p>}
      {run?.status === "failed" && <p className="notice bad"><strong>This run didn&apos;t work.</strong> {run.error?.includes("429") ? "The free models were busy. Try again in a few minutes." : run.error}</p>}
      {run?.status === "succeeded" && run.items.length === 0 && <p className="notice">{run.summary}</p>}
      {run?.items.map((i) => <Output key={i.id} item={i} businesses={businesses} onChange={reload} />)}
    </Drawer>
  );
}
